from rdflib import URIRef, BNode, Literal, Namespace
from rdflib.namespace import RDF, RDFS  # Added RDFS for subclass logic

from .base_agent import BaseAgent
from suggestion_models import RepairSuggestion, TriplePattern
from core.xpshacl_architecture import ConstraintViolation

# SHACL Namespace
SHACL = Namespace("http://www.w3.org/ns/shacl#")

# Constraint Component URI
SHACL_CLASS_CONSTRAINT_COMPONENT = SHACL.ClassConstraintComponent


class ClassConsistencyAgent(BaseAgent):
    def __init__(self):
        super().__init__()
        self.logger = self._get_logger()

    def can_handle_violation(self, violation: ConstraintViolation) -> bool:
        # Compare against the string representation of the SHACL URI
        expected_constraint_str = str(SHACL_CLASS_CONSTRAINT_COMPONENT)
        if hasattr(violation, 'constraint_id') and violation.constraint_id: # Check constraint_id
            return violation.constraint_id == expected_constraint_str

        # Updated logging message
        log_id = violation.id if hasattr(violation, 'id') else 'UNKNOWN_ID'
        self.logger.warning(
            f"Violation {log_id} does not have a 'constraint_id' attribute, "
            f"or its value does not match {expected_constraint_str}."
        )
        return False

    def propose_repairs(
        self, violation: ConstraintViolation, shapes_graph, data_graph
    ) -> list[RepairSuggestion]:
        """
        Proposes repair suggestions for sh:class violations.
        """
        suggestions = []

        focus_node = violation.focus_node
        value_node = violation.value
        source_shape = violation.source_shape
        result_path = violation.result_path

        target_node = (
            value_node if value_node and value_node != focus_node else focus_node
        )

        if not target_node:
            self.logger.warning(
                f"Could not determine target node for sh:class violation on focus_node {focus_node.n3()}. Skipping."
            )
            return suggestions

        if isinstance(target_node, Literal):
            self.logger.warning(
                f"Target node {target_node.n3()} for sh:class constraint is a Literal. Adding rdf:type is usually incorrect."
            )
            if target_node == value_node and result_path:
                problematic_source_triple = TriplePattern(
                    s=focus_node, p=result_path, o=value_node
                )
                suggestions.append(
                    RepairSuggestion(
                        description=f"Delete triple with literal value because it cannot have an rdf:type asserted.",
                        confidence=0.45,
                        triples_to_delete=[problematic_source_triple],
                        triples_to_add=[],
                        suggesting_agent=self.__class__.__name__,
                    )
                )
            return suggestions

        required_classes = list(shapes_graph.objects(source_shape, SHACL["class"]))

        if not required_classes:
            self.logger.warning(
                f"No sh:class found for shape {source_shape.n3()} in shapes_graph. Cannot propose repair."
            )
            return suggestions

        # High-confidence: Add any missing required superclasses
        for required_class_uri in required_classes:
            if not isinstance(required_class_uri, (URIRef, BNode)):
                continue

            if (target_node, RDF.type, required_class_uri) not in data_graph:
                suggestions.append(
                    RepairSuggestion(
                        description=f"Add required rdf:type <{required_class_uri.n3()}> to node <{target_node.n3()}>.",
                        confidence=0.8,
                        triples_to_add=[
                            TriplePattern(
                                s=target_node, p=RDF.type, o=required_class_uri
                            )
                        ],
                        triples_to_delete=[],
                        suggesting_agent=self.__class__.__name__,
                    )
                )

        # Add lower-confidence subclass suggestions based on heuristics
        suggestions.extend(
            self._propose_subclass_repairs(
                target_node, required_classes, shapes_graph, data_graph
            )
        )

        # Lower-confidence: Offer to delete the triple that introduced the invalid value
        if target_node == value_node and result_path and focus_node != value_node:
            problematic_source_triple = TriplePattern(
                s=focus_node, p=result_path, o=value_node
            )
            suggestions.append(
                RepairSuggestion(
                    description=f"Delete triple with value <{value_node.n3()}> because it does not conform to sh:class requirements.",
                    confidence=0.4,
                    triples_to_delete=[problematic_source_triple],
                    triples_to_add=[],
                    suggesting_agent=self.__class__.__name__,
                )
            )

        return suggestions

    # New helper method for subclass suggestions
    def _propose_subclass_repairs(
        self, target_node, required_classes: list, shapes_graph, data_graph
    ) -> list[RepairSuggestion]:
        """
        Finds subclasses of the required classes and suggests them if the
        target node's properties provide evidence for the subclass.
        """
        suggestions = []

        # Combine graphs to query ontology/schema info from both
        combined_graph = shapes_graph + data_graph

        # Get all properties of the target node from the data graph
        target_node_properties = {p for p in data_graph.predicates(target_node)}

        if not target_node_properties:
            return []  # No properties to base heuristics on

        for req_class in required_classes:
            if not isinstance(req_class, (URIRef, BNode)):
                continue

            # Find all subclasses of the required class
            # Using SPARQL to find subclasses and their characteristic properties
            q = """
                SELECT ?subClass (GROUP_CONCAT(DISTINCT ?prop; SEPARATOR="||") AS ?props)
                WHERE {
                    ?subClass rdfs:subClassOf+ ?required_class .
                    ?shape sh:targetClass ?subClass ;
                           sh:property/sh:path ?prop .
                } GROUP BY ?subClass
                """
            try:
                results = combined_graph.query(
                    q, initBindings={"required_class": req_class}
                )

                for row in results:
                    subclass, props_str = row.subClass, row.props

                    # Don't suggest a type that the node already has
                    if (target_node, RDF.type, subclass) in data_graph:
                        continue

                    characteristic_props = {URIRef(p) for p in props_str.split("||")}

                    # Heuristic: Check for overlap between node's properties and subclass's properties
                    evidence_properties = target_node_properties.intersection(
                        characteristic_props
                    )

                    if evidence_properties:
                        # Confidence increases with more evidence
                        confidence = min(0.7 + (len(evidence_properties) * 0.05), 0.79)
                        prop_names = ", ".join(
                            [f"<{p.split('#')[-1]}>" for p in evidence_properties]
                        )

                        suggestions.append(
                            RepairSuggestion(
                                description=f"Heuristically suggest type <{subclass.n3()}> (subclass of <{req_class.n3()}>) based on presence of properties: {prop_names}.",
                                confidence=confidence,
                                triples_to_add=[
                                    TriplePattern(s=target_node, p=RDF.type, o=subclass)
                                ],
                                triples_to_delete=[],  # Additive suggestion, doesn't remove superclass
                                suggesting_agent=self.__class__.__name__,
                            )
                        )
            except Exception as e:
                self.logger.error(f"SPARQL query for subclasses failed: {e}")

        return suggestions

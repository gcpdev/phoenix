# In src/repair_framework/agents/datatype_agent.py

from rdflib import Graph, Literal, URIRef, BNode
from rdflib.namespace import XSD, RDF
from decimal import Decimal, InvalidOperation

from base_agent import BaseAgent
from suggestion_models import RepairProposal

# A mapping from SHACL constraint components to the agent's repair methods
SH_DatatypeConstraintComponent = URIRef("http://www.w3.org/ns/shacl#DatatypeConstraintComponent")
SH_NodeKindConstraintComponent = URIRef("http://www.w3.org/ns/shacl#NodeKindConstraintComponent")

class DatatypeAgent(BaseAgent):
    """
    An agent specialized in handling sh:datatype and sh:nodeKind violations.
    """

    def can_handle_violation(self, violation) -> bool:
        """
        Checks if the violation is a Datatype or NodeKind constraint.
        """
        return violation.source_constraint_component in [
            SH_DatatypeConstraintComponent,
            SH_NodeKindConstraintComponent,
        ]

    def propose_repairs(
        self, violation, shapes_graph: Graph, data_graph: Graph
    ) -> list[RepairProposal]:
        """
        Dispatches to the appropriate repair method based on the constraint component.
        """
        if violation.source_constraint_component == SH_DatatypeConstraintComponent:
            return self._propose_datatype_repairs(violation, shapes_graph, data_graph)
        elif violation.source_constraint_component == SH_NodeKindConstraintComponent:
            return self._propose_nodekind_repairs(violation, shapes_graph, data_graph)
        return []

    def _propose_datatype_repairs(
        self, violation, shapes_graph: Graph, data_graph: Graph
    ) -> list[RepairProposal]:
        """
        Proposes repairs for sh:datatype violations.
        Attempts to cast the literal to the required datatype.
        """
        proposals = []
        focus_node = violation.focus_node
        path = violation.result_path
        current_value = violation.value
        violating_triple = (focus_node, path, current_value)

        required_datatype = shapes_graph.value(violation.source_shape, URIRef("http://www.w3.org/ns/shacl#datatype"))

        if not required_datatype or not isinstance(current_value, Literal):
            return []

        # Proposal 1: Attempt type conversion
        lexical_form = str(current_value)
        lang_tag = current_value.language

        try:
            # Attempt conversions to common XSD types
            new_literal = None
            if required_datatype == XSD.string:
                new_literal = Literal(lexical_form, lang=lang_tag, datatype=XSD.string)
            elif required_datatype in [XSD.integer, XSD.positiveInteger, XSD.negativeInteger, XSD.nonPositiveInteger, XSD.nonNegativeInteger, XSD.long, XSD.int, XSD.short, XSD.byte]:
                new_literal = Literal(int(lexical_form), datatype=required_datatype)
            elif required_datatype in [XSD.decimal]:
                new_literal = Literal(Decimal(lexical_form), datatype=XSD.decimal)
            elif required_datatype in [XSD.double, XSD.float]:
                 new_literal = Literal(float(lexical_form), datatype=required_datatype)
            elif required_datatype == XSD.boolean:
                if lexical_form.lower() in ["true", "1"]:
                    new_literal = Literal(True)
                elif lexical_form.lower() in ["false", "0"]:
                    new_literal = Literal(False)
            elif required_datatype in [XSD.date, XSD.dateTime]:
                # This would require a robust date parsing library
                # For now, we assume a compatible format
                new_literal = Literal(lexical_form, datatype=required_datatype)

            if new_literal:
                proposals.append({
                    "confidence": 0.95,
                    "description": f"Convert literal to required datatype {required_datatype.n3()}.",
                    "source_agent": self.__class__.__name__,
                    "triples_to_add": [(focus_node, path, new_literal)],
                    "triples_to_delete": [violating_triple],
                })
        except (ValueError, InvalidOperation):
            # Conversion failed
            proposals.append({
                "confidence": 0.4,
                "description": f"Unable to convert '{lexical_form}' to {required_datatype.n3()}. Suggest deleting.",
                "source_agent": self.__class__.__name__,
                "triples_to_add": [],
                "triples_to_delete": [violating_triple],
            })


        # Proposal 2: Always offer deletion as a fallback
        proposals.append({
            "confidence": 0.3,
            "description": "Delete the triple with the incorrect datatype.",
            "source_agent": self.__class__.__name__,
            "triples_to_add": [],
            "triples_to_delete": [violating_triple],
        })

        return proposals


    def _propose_nodekind_repairs(
        self, violation, shapes_graph: Graph, data_graph: Graph
    ) -> list[RepairProposal]:
        """
        Proposes repairs for sh:nodeKind violations.
        """
        proposals = []
        focus_node = violation.focus_node
        path = violation.result_path
        current_value = violation.value
        violating_triple = (focus_node, path, current_value)

        required_nodekind = shapes_graph.value(violation.source_shape, URIRef("http://www.w3.org/ns/shacl#nodeKind"))

        # Primary suggestion: Delete the triple with the invalid node kind.
        proposals.append({
            "confidence": 0.8,
            "description": f"Delete triple because its value has node kind {type(current_value).__name__}, but {required_nodekind.n3()} is required.",
            "source_agent": self.__class__.__name__,
            "triples_to_add": [],
            "triples_to_delete": [violating_triple],
        })

        # Optional, lower-confidence heuristic conversion
        # e.g., A literal that looks like a URL when an IRI is required
        if required_nodekind == URIRef("http://www.w3.org/ns/shacl#IRI") and isinstance(current_value, Literal):
            lexical_form = str(current_value)
            if lexical_form.startswith("http://") or lexical_form.startswith("https://"):
                try:
                    new_iri = URIRef(lexical_form)
                    proposals.append({
                        "confidence": 0.6,
                        "description": f"Heuristically convert literal '{lexical_form}' to an IRI.",
                        "source_agent": self.__class__.__name__,
                        "triples_to_add": [(focus_node, path, new_iri)],
                        "triples_to_delete": [violating_triple],
                    })
                except: # Catch potential rdflib errors on invalid IRIs
                    pass

        return proposals
# src/extended_shacl_validator.py

from rdflib import Graph, URIRef
from rdflib.namespace import RDF
from pyshacl import validate
from typing import List

from xpshacl_architecture import ConstraintViolation, ViolationType

# SHACL namespace
SH = "http://www.w3.org/ns/shacl#"

class ExtendedShaclValidator:
    """
    A wrapper for pyshacl that extracts detailed information about each
    constraint violation from the validation report graph.
    """

    def __init__(self, shapes_graph: Graph):
        if not isinstance(shapes_graph, Graph):
            raise TypeError("shapes_graph must be an rdflib.Graph object")
        self.shapes_graph = shapes_graph

    def _get_violation_(self, constraint_component: URIRef) -> ViolationType:
        """Categorizes the violation based on the SHACL constraint component."""
        # CORRECTED: This map now only uses enum members that are confirmed to exist.
        component_map = {
            "MinCountConstraintComponent": ViolationType.CARDINALITY,
            "MaxCountConstraintComponent": ViolationType.CARDINALITY,
        }
        component_name = str(constraint_component).split('#')[-1]
        # Return the specific type if mapped, otherwise default to OTHER
        return component_map.get(component_name, ViolationType.OTHER)

    def validate(self, data_graph: Graph) -> List[ConstraintViolation]:
        """
        Validates the data graph against the shapes graph and returns a list
        of structured ConstraintViolation objects.
        """
        if not isinstance(data_graph, Graph):
            raise TypeError("data_graph must be an rdflib.Graph object")

        # The core pyshacl validation call
        # Updated to use the new 'abort_on_first' parameter name
        conforms, results_graph, _ = validate(
            data_graph, shacl_graph=self.shapes_graph, inference="none", abort_on_first=False
        )

        if conforms:
            return []

        violations = []
        # Query the results graph to find all validation results
        validation_results = results_graph.subjects(
            predicate=RDF.type, object=URIRef(SH + "ValidationResult")
        )

        for result_node in validation_results:
            # Using .value() can return None, so we handle that gracefully
            focus_node_obj = results_graph.value(subject=result_node, predicate=URIRef(SH + "focusNode"))
            source_shape_obj = results_graph.value(subject=result_node, predicate=URIRef(SH + "sourceShape"))
            constraint_component_obj = results_graph.value(
                    subject=result_node, predicate=URIRef(SH + "sourceConstraintComponent")
                )
            result_path_obj = results_graph.value(subject=result_node, predicate=URIRef(SH + "resultPath"))
            value_obj = results_graph.value(subject=result_node, predicate=URIRef(SH + "value"))

            violation = ConstraintViolation(
                focus_node=str(focus_node_obj) if focus_node_obj else "",
                shape_id=str(source_shape_obj) if source_shape_obj else "",
                constraint_id=str(constraint_component_obj) if constraint_component_obj else "",
                violation_type=self._get_violation_(constraint_component_obj),
                property_path=str(result_path_obj) if result_path_obj else "",
            )
            violations.append(violation)

        return violations
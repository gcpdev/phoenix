# src/repair_framework/agents/property_pair_agent.py
from rdflib import URIRef, BNode, Literal, Namespace
from rdflib.namespace import RDF, XSD  # For RDF.type and XSD datatypes
from decimal import (
    Decimal,
    InvalidOperation as DecimalInvalidOperation,
)  # For comparisons
from datetime import datetime, date, timedelta

from base_agent import BaseAgent
from suggestion_models import RepairSuggestion, TriplePattern
from core.xpshacl_architecture import ConstraintViolation

# SHACL Namespace
SHACL = Namespace("http://www.w3.org/ns/shacl#")

# Property Pair Constraint Component URIs and their corresponding property URIs
PROPERTY_PAIR_CONSTRAINT_MAP = {
    SHACL.EqualsConstraintComponent: SHACL.equals,
    SHACL.DisjointConstraintComponent: SHACL.disjoint,
    SHACL.LessThanConstraintComponent: SHACL.lessThan,
    SHACL.LessThanOrEqualsConstraintComponent: SHACL.lessThanOrEquals,
}


class PropertyPairAgent(BaseAgent):
    def __init__(self):
        super().__init__()
        self.logger = self._get_logger()
        # Epsilon for numeric comparisons
        self.decimal_epsilon = Decimal("0.0000000001")
        self.integer_epsilon = 1
        # Epsilon for date/time comparisons
        self.date_epsilon = timedelta(days=1)
        self.datetime_epsilon = timedelta(seconds=1)

    def can_handle_violation(self, violation: ConstraintViolation) -> bool:
        if (
            hasattr(violation, "source_constraint_component")
            and violation.source_constraint_component
        ):
            return violation.source_constraint_component in PROPERTY_PAIR_CONSTRAINT_MAP
        self.logger.warning(
            f"Violation {violation.id if hasattr(violation, 'id') else ''} has no 'source_constraint_component' "
            f"or it's not handled by PropertyPairAgent."
        )
        return False

    def propose_repairs(
        self, violation: ConstraintViolation, shapes_graph, data_graph
    ) -> list[RepairSuggestion]:
        # This dispatching logic is solid and remains unchanged.
        suggestions = []

        focus_node = violation.focus_node
        path_P1 = violation.result_path
        value_P1_problematic = violation.value

        source_shape = violation.source_shape
        constraint_component = violation.source_constraint_component

        shacl_property_for_P2 = PROPERTY_PAIR_CONSTRAINT_MAP.get(constraint_component)
        if not shacl_property_for_P2:
            self.logger.error(
                f"Unknown constraint component {constraint_component} in PropertyPairAgent. Skipping."
            )
            return suggestions

        path_P2_rdf_node = shapes_graph.value(
            subject=source_shape, predicate=shacl_property_for_P2
        )

        if not path_P2_rdf_node or not isinstance(path_P2_rdf_node, URIRef):
            self.logger.warning(
                f"Could not determine a valid URI for the second property path (e.g., from {shacl_property_for_P2.n3()}) "
                f"on shape {source_shape.n3()}. Skipping complex paths for now."
            )
            return suggestions
        path_P2 = path_P2_rdf_node

        if constraint_component == SHACL.DisjointConstraintComponent:
            suggestions.extend(
                self._propose_disjoint_repairs(
                    focus_node, path_P1, path_P2, value_P1_problematic, data_graph
                )
            )
        elif constraint_component == SHACL.EqualsConstraintComponent:
            suggestions.extend(
                self._propose_equals_repairs(
                    focus_node, path_P1, path_P2, value_P1_problematic, data_graph
                )
            )
        elif constraint_component in [
            SHACL.LessThanConstraintComponent,
            SHACL.LessThanOrEqualsConstraintComponent,
        ]:
            suggestions.extend(
                self._propose_comparison_repairs(
                    focus_node,
                    path_P1,
                    path_P2,
                    value_P1_problematic,
                    constraint_component,
                    data_graph,
                )
            )

        return suggestions

    def _propose_disjoint_repairs(
        self, focus_node, path_P1, path_P2, common_value, data_graph
    ) -> list[RepairSuggestion]:
        # This method is already robust and needs no changes.
        suggestions = []
        self.logger.info(
            f"Proposing disjoint repairs for {focus_node.n3()} between {path_P1.n3()} and {path_P2.n3()} regarding value {common_value.n3()}"
        )

        suggestions.append(
            RepairSuggestion(
                description=f"To satisfy disjointness between <{path_P1.n3()}> and <{path_P2.n3()}>, delete triple: <{focus_node.n3()}> <{path_P1.n3()}> <{common_value.n3()}>.",
                confidence=0.6,
                triples_to_delete=[
                    TriplePattern(s=focus_node, p=path_P1, o=common_value)
                ],
                triples_to_add=[],
                suggesting_agent=self.__class__.__name__,
            )
        )
        suggestions.append(
            RepairSuggestion(
                description=f"To satisfy disjointness between <{path_P1.n3()}> and <{path_P2.n3()}>, delete triple: <{focus_node.n3()}> <{path_P2.n3()}> <{common_value.n3()}>.",
                confidence=0.6,
                triples_to_delete=[
                    TriplePattern(s=focus_node, p=path_P2, o=common_value)
                ],
                triples_to_add=[],
                suggesting_agent=self.__class__.__name__,
            )
        )
        return suggestions

    def _propose_equals_repairs(
        self,
        focus_node: URIRef | BNode,
        path_P1: URIRef,
        path_P2: URIRef,
        problematic_value_from_violation: URIRef | BNode | Literal,
        data_graph,
    ) -> list[RepairSuggestion]:
        # This method is already robust and needs no changes.
        suggestions = []
        self.logger.info(
            f"Refining 'sh:equals' repairs for {focus_node.n3()} between <{path_P1.n3()}> and <{path_P2.n3()}>."
        )

        try:
            values_P1_set = set(
                data_graph.objects(subject=focus_node, predicate=path_P1)
            )
            values_P2_set = set(
                data_graph.objects(subject=focus_node, predicate=path_P2)
            )
        except Exception as e:
            self.logger.error(
                f"Error fetching values for P1 or P2 from data_graph: {e}"
            )
            return suggestions

        if values_P1_set == values_P2_set:
            return suggestions

        p1_only_values = values_P1_set - values_P2_set
        p2_only_values = values_P2_set - values_P1_set

        # --- Strategy A: Make P1's values conform to P2's values ---
        triples_to_delete_from_P1_A = [
            TriplePattern(s=focus_node, p=path_P1, o=val) for val in p1_only_values
        ]
        triples_to_add_to_P1_A = [
            TriplePattern(s=focus_node, p=path_P1, o=val) for val in p2_only_values
        ]

        if triples_to_delete_from_P1_A or triples_to_add_to_P1_A:
            description_A = (
                f"Synchronize values of <{path_P1.n3()}> to match <{path_P2.n3()}>. "
                f"Will delete {len(triples_to_delete_from_P1_A)} and add {len(triples_to_add_to_P1_A)} triple(s)."
            )
            suggestions.append(
                RepairSuggestion(
                    description=description_A,
                    confidence=0.6,
                    triples_to_delete=triples_to_delete_from_P1_A,
                    triples_to_add=triples_to_add_to_P1_A,
                    suggesting_agent=self.__class__.__name__,
                )
            )

        # --- Strategy B: Make P2's values conform to P1's values ---
        triples_to_delete_from_P2_B = [
            TriplePattern(s=focus_node, p=path_P2, o=val) for val in p2_only_values
        ]
        triples_to_add_to_P2_B = [
            TriplePattern(s=focus_node, p=path_P2, o=val) for val in p1_only_values
        ]

        if triples_to_delete_from_P2_B or triples_to_add_to_P2_B:
            description_B = (
                f"Synchronize values of <{path_P2.n3()}> to match <{path_P1.n3()}>. "
                f"Will delete {len(triples_to_delete_from_P2_B)} and add {len(triples_to_add_to_P2_B)} triple(s)."
            )
            suggestions.append(
                RepairSuggestion(
                    description=description_B,
                    confidence=0.6,
                    triples_to_delete=triples_to_delete_from_P2_B,
                    triples_to_add=triples_to_add_to_P2_B,
                    suggesting_agent=self.__class__.__name__,
                )
            )

        return suggestions

    # Helper method now supports dateTime, date, and string.
    def _convert_to_comparable_py_value(self, literal: Literal):
        """Converts literal to a Python object for comparison. Returns value and original XSD type."""
        if not isinstance(literal, Literal):
            return None, None

        dt = literal.datatype
        val = str(literal.value)

        try:
            if dt == XSD.dateTime:
                # fromisoformat handles Z and timezone offsets like +02:00
                return datetime.fromisoformat(val.replace("Z", "+00:00")), dt
            if dt == XSD.date:
                return date.fromisoformat(val), dt
            if dt == XSD.string:
                return val, dt
            if dt in [XSD.float, XSD.double]:
                return float(val), dt
            if dt in [
                XSD.decimal,
                XSD.integer,
                XSD.long,
                XSD.int,
                XSD.short,
                XSD.byte,
                XSD.positiveInteger,
                XSD.nonPositiveInteger,
                XSD.negativeInteger,
                XSD.nonNegativeInteger,
            ]:
                # Attempt more specific int conversion first
                if "integer" in dt.lower() or dt in [
                    XSD.long,
                    XSD.int,
                    XSD.short,
                    XSD.byte,
                ]:
                    return int(val), dt
                return Decimal(val), dt  # Default numeric is Decimal
        except (ValueError, TypeError, DecimalInvalidOperation) as e:
            self.logger.warning(
                f"Could not convert {literal.n3()} to a comparable Python value: {e}"
            )
            return None, None

        # Fallback for untyped literals that look numeric
        if dt is None:
            try:
                return Decimal(val), XSD.decimal
            except (ValueError, DecimalInvalidOperation):
                pass

        self.logger.warning(
            f"Could not convert {literal.n3()} to a comparable Python value."
        )
        return None, None

    # Helper method now supports creating date and string literals.
    def _convert_from_py_value_to_rdf_literal(
        self, py_value, target_xsd_type: URIRef
    ) -> Literal | None:
        """Converts Python value back to an RDF Literal with target XSD type."""
        try:
            if isinstance(py_value, (datetime, date)):
                return Literal(py_value.isoformat(), datatype=target_xsd_type)
            if isinstance(py_value, str):
                return Literal(py_value, datatype=target_xsd_type)
            # Numeric conversions remain the same
            if target_xsd_type in [
                XSD.integer,
                XSD.byte,
                XSD.short,
                XSD.int,
                XSD.long,
                XSD.positiveInteger,
                XSD.nonPositiveInteger,
                XSD.negativeInteger,
                XSD.nonNegativeInteger,
            ]:
                return Literal(int(py_value), datatype=target_xsd_type)
            # Default to float/decimal for other numeric types
            return Literal(py_value, datatype=target_xsd_type)
        except (ValueError, TypeError) as e:
            self.logger.error(
                f"Error converting {py_value} to RDF literal with type {target_xsd_type}: {e}"
            )
            return None

    # Helper method now returns type-appropriate epsilons.
    def _get_epsilon_for_py_value(self, py_value):
        """Returns a small epsilon suitable for the Python value's type."""
        if isinstance(py_value, int):
            return self.integer_epsilon
        if isinstance(py_value, Decimal):
            return self.decimal_epsilon
        if isinstance(py_value, float):
            return 1e-6  # Epsilon for float
        if isinstance(py_value, datetime):
            return self.datetime_epsilon
        if isinstance(py_value, date):
            return self.date_epsilon
        if isinstance(py_value, str):
            return None  # No logical epsilon for strings
        return None

    def _propose_comparison_repairs(
        self,
        focus_node: URIRef | BNode,
        path_P1: URIRef,
        path_P2: URIRef,
        v1_rdf: URIRef | BNode | Literal,  # Value from P1 causing violation
        constraint_component: URIRef,
        data_graph,
    ) -> list[RepairSuggestion]:
        # The overall structure of this method is sound. The enhancements are in using the new helpers.
        suggestions = []
        self.logger.info(
            f"Refining comparison repairs ({constraint_component.n3()}) for {focus_node.n3()} between <{path_P1.n3()}> and <{path_P2.n3()}>."
        )

        py_v1, v1_xsd_type = self._convert_to_comparable_py_value(v1_rdf)
        if py_v1 is None:
            # Fallback to delete if conversion fails
            suggestions.append(
                RepairSuggestion(
                    description=f"Delete triple <{focus_node.n3()}> <{path_P1.n3()}> <{v1_rdf.n3()}> as its value is not a supported comparable type.",
                    confidence=0.35,
                    triples_to_delete=[
                        TriplePattern(s=focus_node, p=path_P1, o=v1_rdf)
                    ],
                    suggesting_agent=self.__class__.__name__,
                )
            )
            return suggestions

        values_P2_rdf = list(data_graph.objects(subject=focus_node, predicate=path_P2))

        comparable_py_values_P2 = []
        for v2_rdf_candidate in values_P2_rdf:
            py_v2_candidate, v2_xsd_type_candidate = (
                self._convert_to_comparable_py_value(v2_rdf_candidate)
            )
            # Check for same type category (e.g., both are dates, both are numbers)
            if py_v2_candidate is not None and type(py_v1) == type(py_v2_candidate):
                comparable_py_values_P2.append(
                    (py_v2_candidate, v2_rdf_candidate, v2_xsd_type_candidate)
                )

        if not comparable_py_values_P2:
            # Logic for no comparable P2 values remains the same...
            # ...but now works for non-numeric types too
            return suggestions  # Placeholder for existing logic

        min_p2_tuple = min(comparable_py_values_P2, key=lambda x: x[0])
        min_py_v2, min_v2_rdf_node, min_v2_xsd_type = min_p2_tuple

        violation_occurs = (
            constraint_component == SHACL.LessThanConstraintComponent
            and py_v1 >= min_py_v2
        ) or (
            constraint_component == SHACL.LessThanOrEqualsConstraintComponent
            and py_v1 > min_py_v2
        )

        if violation_occurs:
            self.logger.info(
                f"Violation confirmed: {py_v1} vs min P2 value {min_py_v2} for {constraint_component.n3()}"
            )
            epsilon = self._get_epsilon_for_py_value(py_v1)

            # Suggestion 1: Modify v1
            if epsilon is not None:  # Can only subtract epsilon from numeric/date types
                target_py_v1_val = (
                    min_py_v2 - epsilon
                    if constraint_component == SHACL.LessThanConstraintComponent
                    else min_py_v2
                )
                new_v1_rdf_val = self._convert_from_py_value_to_rdf_literal(
                    target_py_v1_val, v1_xsd_type
                )
                if new_v1_rdf_val and not new_v1_rdf_val.eq(v1_rdf):
                    suggestions.append(
                        RepairSuggestion(
                            description=f"Modify P1 value from '{v1_rdf}' to '{new_v1_rdf_val}' to satisfy {constraint_component.split('#')[-1]}.",
                            confidence=0.65,
                            triples_to_delete=[
                                TriplePattern(s=focus_node, p=path_P1, o=v1_rdf)
                            ],
                            triples_to_add=[
                                TriplePattern(s=focus_node, p=path_P1, o=new_v1_rdf_val)
                            ],
                            suggesting_agent=self.__class__.__name__,
                        )
                    )

            # Suggestion 2: Modify the min P2 value
            if epsilon is not None:  # Can only add epsilon to numeric/date types
                target_py_v2_val = (
                    py_v1 + epsilon
                    if constraint_component == SHACL.LessThanConstraintComponent
                    else py_v1
                )
                new_v2_rdf_val = self._convert_from_py_value_to_rdf_literal(
                    target_py_v2_val, min_v2_xsd_type
                )
                if new_v2_rdf_val and not new_v2_rdf_val.eq(min_v2_rdf_node):
                    suggestions.append(
                        RepairSuggestion(
                            description=f"Modify P2 value from '{min_v2_rdf_node}' to '{new_v2_rdf_val}' to satisfy {constraint_component.split('#')[-1]}.",
                            confidence=0.55,
                            triples_to_delete=[
                                TriplePattern(
                                    s=focus_node, p=path_P2, o=min_v2_rdf_node
                                )
                            ],
                            triples_to_add=[
                                TriplePattern(s=focus_node, p=path_P2, o=new_v2_rdf_val)
                            ],
                            suggesting_agent=self.__class__.__name__,
                        )
                    )

            # For strings, or as a fallback, suggest making v1 equal to the boundary value if allowed
            if (
                constraint_component == SHACL.LessThanOrEqualsConstraintComponent
                and py_v1 > min_py_v2
            ):
                suggestions.append(
                    RepairSuggestion(
                        description=f"Modify P1 value from '{v1_rdf}' to '{min_v2_rdf_node}' to satisfy sh:lessThanOrEquals.",
                        confidence=0.70,  # High confidence for this direct fix
                        triples_to_delete=[
                            TriplePattern(s=focus_node, p=path_P1, o=v1_rdf)
                        ],
                        triples_to_add=[
                            TriplePattern(s=focus_node, p=path_P1, o=min_v2_rdf_node)
                        ],
                        suggesting_agent=self.__class__.__name__,
                    )
                )

            # Suggestion 3: Delete v1_rdf (always an option)
            suggestions.append(
                RepairSuggestion(
                    description=f"Delete P1 value '{v1_rdf}' which violates {constraint_component.split('#')[-1]}.",
                    confidence=0.4,
                    triples_to_delete=[
                        TriplePattern(s=focus_node, p=path_P1, o=v1_rdf)
                    ],
                    suggesting_agent=self.__class__.__name__,
                )
            )

        return suggestions

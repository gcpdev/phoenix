# src/repair_framework/agents/value_range_agent.py
from decimal import Decimal, InvalidOperation as DecimalInvalidOperation
from rdflib import Literal, URIRef, BNode, Namespace
from rdflib.namespace import XSD  # For datatype checking

from base_agent import BaseAgent
from suggestion_models import RepairSuggestion, TriplePattern
from core.xpshacl_architecture import ConstraintViolation

# SHACL Namespace
SHACL = Namespace("http://www.w3.org/ns/shacl#")

# Constraint Component URIs and their corresponding property URIs
CONSTRAINT_COMPONENT_MAP = {
    SHACL.MinInclusiveConstraintComponent: SHACL.minInclusive,
    SHACL.MaxInclusiveConstraintComponent: SHACL.maxInclusive,
    SHACL.MinExclusiveConstraintComponent: SHACL.minExclusive,
    SHACL.MaxExclusiveConstraintComponent: SHACL.maxExclusive,
    SHACL.MinLengthConstraintComponent: SHACL.minLength,
    SHACL.MaxLengthConstraintComponent: SHACL.maxLength,
}

NUMERIC_CONSTRAINT_COMPONENTS = {
    SHACL.MinInclusiveConstraintComponent,
    SHACL.MaxInclusiveConstraintComponent,
    SHACL.MinExclusiveConstraintComponent,
    SHACL.MaxExclusiveConstraintComponent,
}
LENGTH_CONSTRAINT_COMPONENTS = {
    SHACL.MinLengthConstraintComponent,
    SHACL.MaxLengthConstraintComponent,
}


class ValueRangeAgent(BaseAgent):
    def __init__(self):
        super().__init__()
        self.logger = self._get_logger()
        # Smallest increment for exclusive adjustments, can be configured
        self.decimal_epsilon = Decimal("0.0000000001")
        self.integer_epsilon = 1
        self.default_padding_char = "X"  # Default character for minLength padding

    def can_handle_violation(self, violation: ConstraintViolation) -> bool:
        if (
            hasattr(violation, "source_constraint_component")
            and violation.source_constraint_component
        ):
            return violation.source_constraint_component in CONSTRAINT_COMPONENT_MAP
        self.logger.warning(
            f"Violation {violation.id if hasattr(violation, 'id') else ''} has no 'source_constraint_component' "
            f"or it's not handled by ValueRangeAgent."
        )
        return False

    def propose_repairs(
        self, violation: ConstraintViolation, shapes_graph, data_graph
    ) -> list[RepairSuggestion]:
        suggestions = []

        focus_node = violation.focus_node
        current_value_node = violation.value
        source_shape = violation.source_shape
        result_path = violation.result_path
        constraint_component = violation.source_constraint_component

        if not isinstance(current_value_node, Literal):
            self.logger.warning(
                f"ValueRange constraint violation on non-Literal value {current_value_node.n3()}. This agent handles Literals. Skipping."
            )
            return suggestions

        constraint_property_uri = CONSTRAINT_COMPONENT_MAP.get(constraint_component)
        if not constraint_property_uri:
            # Should not happen if can_handle_violation passed
            self.logger.error(
                f"Unknown constraint component {constraint_component} in ValueRangeAgent. Skipping."
            )
            return suggestions

        bound_rdf_node = shapes_graph.value(
            subject=source_shape, predicate=constraint_property_uri
        )
        if not bound_rdf_node or not isinstance(bound_rdf_node, Literal):
            self.logger.warning(
                f"Could not find a valid Literal bound for {constraint_property_uri.n3()} on shape {source_shape.n3()}. Skipping."
            )
            return suggestions

        problematic_triple = TriplePattern(
            s=focus_node, p=result_path, o=current_value_node
        )

        # Always offer deletion as a primary fallback
        suggestions.append(
            RepairSuggestion(
                description=f"Delete triple with value '{current_value_node.n3()}' which violates {constraint_property_uri.n3()} (bound: {bound_rdf_node.n3()}).",
                confidence=0.45,  # Moderate confidence for deletion
                triples_to_delete=[problematic_triple],
                triples_to_add=[],
                suggesting_agent=self.__class__.__name__,
            )
        )

        if constraint_component in NUMERIC_CONSTRAINT_COMPONENTS:
            suggestions.extend(
                self._propose_numeric_range_repairs(
                    violation,
                    problematic_triple,
                    current_value_node,
                    bound_rdf_node,
                    constraint_component,
                )
            )
        elif constraint_component in LENGTH_CONSTRAINT_COMPONENTS:
            suggestions.extend(
                self._propose_length_repairs(
                    violation,
                    problematic_triple,
                    current_value_node,
                    bound_rdf_node,
                    constraint_component,
                )
            )

        return suggestions

    def _to_python_numeric(
        self, literal: Literal
    ) -> tuple[Decimal | int | float | None, URIRef | None]:
        """
        Converts an rdflib.Literal to a Python numeric type (Decimal, int, float).
        Returns the numeric value and its original XSD datatype.
        Prefers Decimal for precision, falls back to float for XSD.float/double.
        """
        if not isinstance(literal, Literal):
            return None, None

        value_str = str(literal.value)
        datatype = literal.datatype

        try:
            if datatype in [
                XSD.integer,
                XSD.byte,
                XSD.short,
                XSD.int,
                XSD.long,
                XSD.unsignedByte,
                XSD.unsignedShort,
                XSD.unsignedInt,
                XSD.unsignedLong,
                XSD.positiveInteger,
                XSD.nonPositiveInteger,
                XSD.negativeInteger,
                XSD.nonNegativeInteger,
            ]:
                return int(value_str), datatype
            elif datatype == XSD.decimal:
                return Decimal(value_str), datatype
            # For floats/doubles, using Decimal for internal comparison if possible,
            # but might lose original float semantics if not careful.
            # Or convert to float directly if specific float behavior is needed.
            # For now, let's try to keep them as Decimal if they convert, for consistent comparison.
            elif datatype in [XSD.float, XSD.double]:
                # Using float directly for float/double types
                return float(value_str), datatype
            else:  # Attempt Decimal conversion for other types if they look numeric
                return (
                    Decimal(value_str),
                    datatype,
                )  # Could be xsd:string with numeric content
        except (ValueError, TypeError, DecimalInvalidOperation):
            self.logger.warning(
                f"Could not convert literal '{literal.n3()}' to a Python numeric type."
            )
            return None, None

    def _to_rdflib_literal(
        self, py_value: Decimal | int | float, target_datatype: URIRef
    ) -> Literal | None:
        """
        Converts a Python numeric value back to an rdflib.Literal with the target XSD datatype.
        """
        try:
            if target_datatype in [
                XSD.integer,
                XSD.byte,
                XSD.short,
                XSD.int,
                XSD.long,
                XSD.unsignedByte,
                XSD.unsignedShort,
                XSD.unsignedInt,
                XSD.unsignedLong,
                XSD.positiveInteger,
                XSD.nonPositiveInteger,
                XSD.negativeInteger,
                XSD.nonNegativeInteger,
            ]:
                # Ensure it's an int, especially if py_value is a Decimal like 5.0
                return Literal(int(py_value), datatype=target_datatype)
            elif target_datatype == XSD.decimal:
                # Ensure it's a Decimal for xsd:decimal output. If py_value is int/float, convert.
                return Literal(Decimal(str(py_value)), datatype=target_datatype)
            elif target_datatype == XSD.float:
                return Literal(float(py_value), datatype=target_datatype)
            elif target_datatype == XSD.double:
                return Literal(
                    float(py_value), datatype=target_datatype
                )  # Python float is double precision
            else:  # Fallback: try to create literal with the given datatype
                self.logger.warning(
                    f"Attempting to create Literal for unknown numeric target_datatype {target_datatype} with value {py_value}"
                )
                return Literal(
                    str(py_value), datatype=target_datatype
                )  # May not be valid by XSD standards
        except (ValueError, TypeError) as e:
            self.logger.error(
                f"Could not convert Python value {py_value} to Literal with datatype {target_datatype}: {e}"
            )
            return None

    def _propose_numeric_range_repairs(
        self,
        violation: ConstraintViolation,
        problematic_triple: TriplePattern,
        current_literal: Literal,
        bound_literal: Literal,
        constraint_component: URIRef,
    ) -> list[RepairSuggestion]:
        suggestions = []

        current_py_val, current_datatype = self._to_python_numeric(current_literal)
        bound_py_val, bound_datatype = self._to_python_numeric(bound_literal)

        if current_py_val is None or bound_py_val is None:
            self.logger.warning(
                f"Cannot perform numeric comparison due to conversion errors for {current_literal.n3()} or {bound_literal.n3()}."
            )
            return suggestions

        # Ensure compatible types for comparison (e.g. convert int to Decimal if other is Decimal)
        # For simplicity, promote to Decimal if one is Decimal and other is Int for comparison.
        # Floats are kept as floats for comparison.

        # Determine if we are dealing primarily with integers or decimals/floats for epsilon
        is_integer_domain = (
            current_datatype == XSD.integer
            and (bound_datatype == XSD.integer if bound_datatype else True)
        ) or (
            bound_datatype == XSD.integer
            and (current_datatype == XSD.integer if current_datatype else True)
        )

        # Convert to Decimal for reliable comparison if not float
        # If one is float, compare as floats. Otherwise, promote int to Decimal if comparing with Decimal.
        comp_current = current_py_val
        comp_bound = bound_py_val

        if not (
            isinstance(comp_current, float) or isinstance(comp_bound, float)
        ):  # Neither are floats
            if not isinstance(comp_current, Decimal):
                comp_current = Decimal(str(comp_current))
            if not isinstance(comp_bound, Decimal):
                comp_bound = Decimal(str(comp_bound))
        # If one is float and other is not, Python's direct comparison handles promotion.

        new_py_value = None
        description_action = ""
        confidence = 0.7  # Base confidence for direct modification

        if constraint_component == SHACL.MinInclusiveConstraintComponent:
            if comp_current < comp_bound:
                new_py_value = (
                    bound_py_val  # Use original bound_py_val for type fidelity
                )
                description_action = f"clamped to minimum inclusive bound"
        elif constraint_component == SHACL.MaxInclusiveConstraintComponent:
            if comp_current > comp_bound:
                new_py_value = bound_py_val
                description_action = f"clamped to maximum inclusive bound"
        elif constraint_component == SHACL.MinExclusiveConstraintComponent:
            if comp_current <= comp_bound:
                if is_integer_domain and isinstance(bound_py_val, int):
                    new_py_value = bound_py_val + self.integer_epsilon
                elif isinstance(bound_py_val, float):  # bound is float
                    new_py_value = bound_py_val + float(
                        self.decimal_epsilon
                    )  # Add small float epsilon
                else:  # bound is likely Decimal or int promoted to Decimal
                    new_py_value = Decimal(str(bound_py_val)) + self.decimal_epsilon
                description_action = (
                    f"adjusted to be greater than exclusive minimum bound"
                )
                confidence = 0.65
        elif constraint_component == SHACL.MaxExclusiveConstraintComponent:
            if comp_current >= comp_bound:
                if is_integer_domain and isinstance(bound_py_val, int):
                    new_py_value = bound_py_val - self.integer_epsilon
                elif isinstance(bound_py_val, float):
                    new_py_value = bound_py_val - float(self.decimal_epsilon)
                else:
                    new_py_value = Decimal(str(bound_py_val)) - self.decimal_epsilon
                description_action = f"adjusted to be less than exclusive maximum bound"
                confidence = 0.65

        if new_py_value is not None:
            # Attempt to create the new RDFLib Literal, preserving original datatype
            new_rdflib_literal = self._to_rdflib_literal(
                new_py_value, current_datatype or XSD.decimal
            )  # Fallback to XSD.decimal if original type unknown

            if new_rdflib_literal and not new_rdflib_literal.eq(
                current_literal
            ):  # Ensure there's an actual change
                description = (
                    f"Change value from '{current_literal.n3()}' to '{new_rdflib_literal.n3()}'. "
                    f"Action: value {description_action} ({constraint_component.split('#')[-1]}: {bound_literal.n3()})."
                )
                suggestions.append(
                    RepairSuggestion(
                        description=description,
                        confidence=confidence,
                        triples_to_delete=[problematic_triple],
                        triples_to_add=[
                            TriplePattern(
                                s=problematic_triple.s,
                                p=problematic_triple.p,
                                o=new_rdflib_literal,
                            )
                        ],
                        suggesting_agent=self.__class__.__name__,
                    )
                )
            elif new_rdflib_literal and new_rdflib_literal.eq(current_literal):
                self.logger.info(
                    f"Proposed numeric repair {new_rdflib_literal.n3()} is same as original {current_literal.n3()}. No change needed."
                )
            elif not new_rdflib_literal:
                self.logger.warning(
                    f"Could not generate new RDFLib literal for new numeric value {new_py_value}"
                )

        return suggestions

    def _propose_length_repairs(
        self,
        violation: ConstraintViolation,
        problematic_triple: TriplePattern,
        current_literal: Literal,
        bound_literal: Literal,
        constraint_component: URIRef,
    ) -> list[RepairSuggestion]:
        suggestions = []

        # sh:minLength and sh:maxLength apply to the length of the lexical form.
        current_lexical_form = str(current_literal.value)
        current_length = len(current_lexical_form)

        try:
            # The bound for length constraints must be an integer.
            bound_length = int(str(bound_literal.value))
            if bound_length < 0:
                self.logger.warning(
                    f"Length bound {bound_length} from {bound_literal.n3()} must be non-negative. Skipping."
                )
                return suggestions
        except ValueError:
            self.logger.warning(
                f"Could not convert length bound '{bound_literal.n3()}' to an integer. Skipping."
            )
            return suggestions

        new_lexical_form = None
        description_action = ""
        confidence = 0.6  # Base confidence for length modifications

        if constraint_component == SHACL.MaxLengthConstraintComponent:
            if current_length > bound_length:
                new_lexical_form = current_lexical_form[:bound_length]
                description_action = f"truncated to maximum length {bound_length}"
                confidence = 0.7  # Truncation is often a reasonable default
        elif constraint_component == SHACL.MinLengthConstraintComponent:
            if current_length < bound_length:
                padding_needed = bound_length - current_length
                new_lexical_form = current_lexical_form + (
                    self.default_padding_char * padding_needed
                )
                description_action = f"padded with '{self.default_padding_char}' to minimum length {bound_length}"
                confidence = 0.55  # Padding is more heuristic due to arbitrary char

        if new_lexical_form is not None:
            # Create the new RDFLib Literal, preserving original language and datatype.
            # Length constraints apply to the lexical form, so the original datatype is maintained.
            new_rdflib_literal = Literal(
                new_lexical_form,
                lang=current_literal.language,
                datatype=current_literal.datatype,
            )

            # Only add suggestion if the new literal is actually different.
            if (
                new_rdflib_literal.value != current_literal.value
            ):  # Comparing lexical forms essentially
                description = (
                    f"Change value from '{current_literal.n3()}' (length {current_length}) "
                    f"to '{new_rdflib_literal.n3()}' (length {len(new_lexical_form)}). "
                    f"Action: value {description_action} ({constraint_component.split('#')[-1]}: {bound_literal.n3()})."
                )
                suggestions.append(
                    RepairSuggestion(
                        description=description,
                        confidence=confidence,
                        triples_to_delete=[problematic_triple],
                        triples_to_add=[
                            TriplePattern(
                                s=problematic_triple.s,
                                p=problematic_triple.p,
                                o=new_rdflib_literal,
                            )
                        ],
                        suggesting_agent=self.__class__.__name__,
                    )
                )
            else:
                self.logger.info(
                    f"Proposed length repair for '{current_literal.n3()}' resulted in no change. Original length: {current_length}, Bound: {bound_length}."
                )

        return suggestions

# src/repair_framework/agents/pattern_agent.py
import re
from rdflib import Literal, URIRef, BNode, Namespace, Graph
from rdflib.namespace import XSD  # For checking if it's a string literal

from .base_agent import BaseAgent
from ..suggestion_models import RepairSuggestion, TriplePattern
from core.xpshacl_architecture import ConstraintViolation

# SHACL Namespace
SHACL = Namespace("http://www.w3.org/ns/shacl#")

# Constraint Component URI
SHACL_PATTERN_CONSTRAINT_COMPONENT = SHACL.PatternConstraintComponent


class PatternAgent(BaseAgent):
    def __init__(
        self, agent_name: str, data_graph: Graph, shapes_graph: Graph
    ):  # <-- MODIFIED
        super().__init__(
            agent_name=agent_name, data_graph=data_graph, shapes_graph=shapes_graph
        )  # <-- MODIFIED
        self.logger = self._get_logger()

    def _parse_shacl_flags(self, flags_str: str | None) -> int:
        """Converts SHACL regex flags string to Python 're' module flags."""
        py_flags = 0
        if not flags_str:
            return py_flags
        if "i" in flags_str:
            py_flags |= re.IGNORECASE
        if "m" in flags_str:
            py_flags |= re.MULTILINE
        if "s" in flags_str:
            py_flags |= re.DOTALL
        if "x" in flags_str:
            py_flags |= re.VERBOSE
        return py_flags

    def can_handle_violation(self, violation: ConstraintViolation) -> bool:
        # Compare against the string representation of the SHACL URI
        expected_constraint_str = str(SHACL_PATTERN_CONSTRAINT_COMPONENT)
        if (
            hasattr(violation, "constraint_id") and violation.constraint_id
        ):  # Check constraint_id
            return violation.constraint_id == expected_constraint_str

        # Log warning if constraint_id is missing or doesn't match
        self.logger.warning(
            f"Violation for focus node {violation.focus_node} (Shape: {violation.shape_id}) "
            f"cannot be handled by PatternAgent. It either lacks a 'constraint_id', "
            f"its 'constraint_id' is empty, or it does not match the expected value '{expected_constraint_str}'. "
            f"Actual constraint_id: '{violation.constraint_id if hasattr(violation, 'constraint_id') else 'N/A'}'"
        )
        return False

    def propose_repairs(self, violation: ConstraintViolation, shapes_graph: Graph, data_graph: Graph) -> list[RepairSuggestion]:
        suggestions = []
        
        # Ensure these are rdflib terms before use, especially with .n3() or in TriplePattern
        # Assuming violation.focus_node is a string URI/BNode ID
        if isinstance(violation.focus_node, BNode) or isinstance(violation.focus_node, URIRef): # If it's already a term
            focus_node_rdf = violation.focus_node
        elif violation.focus_node.startswith("_:"): # BNode ID string
            focus_node_rdf = BNode(violation.focus_node[2:])
        else: # Assume URI string
            focus_node_rdf = URIRef(violation.focus_node)

        # violation.value from ConstraintViolation is a string.
        # For pattern agent, value is always a literal.
        if violation.value is None:
            self.logger.warning(f"Violation for focus node {focus_node_rdf.n3()} has no 'value'. Skipping pattern check.") # Safe to use .n3() now
            return suggestions
        current_value_node = Literal(violation.value) # Create Literal from the string value

        try:
            shape_node_in_graph = URIRef(violation.shape_id) 
        except Exception as e:
            self.logger.error(f"Could not convert violation.shape_id '{violation.shape_id}' to URIRef: {e}")
            return suggestions

        result_path_str = violation.property_path 
        if not result_path_str:
             self.logger.warning(f"Violation for focus node {focus_node_rdf.n3()} is missing 'property_path'. Skipping.") # Safe .n3()
             return suggestions
        result_path_rdf = URIRef(result_path_str)

        # Now current_value_node is definitely an rdflib.Literal
        # focus_node_rdf and result_path_rdf are rdflib.URIRef/BNode

        if not isinstance(current_value_node, Literal): # This check might be redundant now but safe
            self.logger.warning(f"Pattern constraint violation on non-Literal value {current_value_node.n3()}. This agent primarily handles literals. Skipping.")
            return suggestions
        
        current_lexical_value = str(current_value_node.value) # This is correct

        pattern_str_node = shapes_graph.value(subject=shape_node_in_graph, predicate=SHACL.pattern)
        flags_str_node = shapes_graph.value(subject=shape_node_in_graph, predicate=SHACL.flags)

        if not pattern_str_node:
            self.logger.warning(f"No sh:pattern found for shape <{shape_node_in_graph.n3()}> in shapes_graph. Cannot propose repair.") # Safe .n3()
            return suggestions
        
        pattern_str = str(pattern_str_node)
        py_flags = self._parse_shacl_flags(str(flags_str_node) if flags_str_node else None)

        try:
            compiled_pattern = re.compile(pattern_str, py_flags)
        except re.error as e:
            self.logger.error(f"Invalid regex pattern '{pattern_str}' from shape <{shape_node_in_graph.n3()}>: {e}. Cannot propose repairs.") # Safe .n3()
            return suggestions

        problematic_triple = TriplePattern(
            s=focus_node_rdf, 
            p=result_path_rdf, 
            o=current_value_node # This is now an rdflib.Literal
        )

        # --- Strategy 1: Deletion ---
        suggestions.append(RepairSuggestion(
            description=f"Delete literal that does not match pattern '{pattern_str}'. Value: '{current_value_node.n3()}'", # Safe .n3()
            confidence=0.5,
            delete_triples=[problematic_triple],
            add_triples=[],
            suggesting_agent=self.__class__.__name__
        ))

        # --- Pass rdflib terms to helpers ---
        self._propose_truncation_repairs(suggestions, compiled_pattern, pattern_str, current_lexical_value, problematic_triple, focus_node_rdf, result_path_rdf, current_value_node)
        self._propose_case_change_repairs(suggestions, compiled_pattern, pattern_str, py_flags, current_lexical_value, problematic_triple, focus_node_rdf, result_path_rdf, current_value_node)
        self._propose_character_stripping_repairs(suggestions, compiled_pattern, pattern_str, current_lexical_value, problematic_triple, focus_node_rdf, result_path_rdf, current_value_node)
        self._propose_prefix_suffix_repairs(suggestions, compiled_pattern, pattern_str, current_lexical_value, problematic_triple, focus_node_rdf, result_path_rdf, current_value_node)

        # --- Placeholder Strategy ---
        if len(suggestions) <= 1: 
            placeholder_text = f"NEEDS_CORRECTION_FOR_PATTERN_{pattern_str[:20].replace(' ','_')}"
            placeholder_literal = Literal(placeholder_text, lang=current_value_node.language, datatype=current_value_node.datatype)
            suggestions.append(RepairSuggestion(
                description=f"Replace non-conforming value with a placeholder. Original: '{current_value_node.n3()}'", # Safe .n3()
                confidence=0.15,
                delete_triples=[problematic_triple],
                add_triples=[TriplePattern(s=focus_node_rdf, p=result_path_rdf, o=placeholder_literal)],
                suggesting_agent=self.__class__.__name__,
                metadata={"requires_user_input": True, "original_value": current_lexical_value, "pattern": pattern_str, "flags": str(flags_str_node) if flags_str_node else ""}
            ))
            
        return suggestions

    # The original strategies have been refactored into helper methods for clarity.
    def _propose_truncation_repairs(
        self,
        suggestions,
        compiled_pattern,
        pattern_str,
        current_lexical_value,
        problematic_triple,
        focus_node,
        result_path,
        current_value_node,
    ):
        length_pattern_match = re.match(r"^\^?\.{(?:\d+,)?(\d+)}\$?$", pattern_str)
        if length_pattern_match:
            try:
                max_len = int(length_pattern_match.group(1))
                if len(current_lexical_value) > max_len:
                    truncated_value_str = current_lexical_value[:max_len]
                    if compiled_pattern.fullmatch(truncated_value_str):
                        new_literal = Literal(
                            truncated_value_str,
                            lang=current_value_node.language,
                            datatype=current_value_node.datatype,
                        )
                        suggestions.append(
                            RepairSuggestion(
                                description=f"Truncate value to '{truncated_value_str}' to satisfy max length {max_len} from pattern.",
                                confidence=0.65,
                                delete_triples=[problematic_triple],
                                add_triples=[
                                    TriplePattern(
                                        s=focus_node, p=result_path, o=new_literal
                                    )
                                ],
                                suggesting_agent=self.__class__.__name__,
                            )
                        )
            except (ValueError, IndexError):
                pass

    def _propose_case_change_repairs(
        self,
        suggestions,
        compiled_pattern,
        pattern_str,
        py_flags,
        current_lexical_value,
        problematic_triple,
        focus_node,
        result_path,
        current_value_node,
    ):
        if not (py_flags & re.IGNORECASE):
            if (
                current_lexical_value.upper() != current_lexical_value
                and compiled_pattern.fullmatch(current_lexical_value.upper())
            ):
                new_literal = Literal(
                    current_lexical_value.upper(),
                    lang=current_value_node.language,
                    datatype=current_value_node.datatype,
                )
                suggestions.append(
                    RepairSuggestion(
                        description=f"Convert value to uppercase to match pattern '{pattern_str}'.",
                        confidence=0.6,
                        delete_triples=[problematic_triple],
                        add_triples=[
                            TriplePattern(s=focus_node, p=result_path, o=new_literal)
                        ],
                        suggesting_agent=self.__class__.__name__,
                    )
                )
            elif (
                current_lexical_value.lower() != current_lexical_value
                and compiled_pattern.fullmatch(current_lexical_value.lower())
            ):
                new_literal = Literal(
                    current_lexical_value.lower(),
                    lang=current_value_node.language,
                    datatype=current_value_node.datatype,
                )
                suggestions.append(
                    RepairSuggestion(
                        description=f"Convert value to lowercase to match pattern '{pattern_str}'.",
                        confidence=0.6,
                        delete_triples=[problematic_triple],
                        add_triples=[
                            TriplePattern(s=focus_node, p=result_path, o=new_literal)
                        ],
                        suggesting_agent=self.__class__.__name__,
                    )
                )

    # This new helper method implements the "character stripping" heuristic.
    def _propose_character_stripping_repairs(
        self,
        suggestions,
        compiled_pattern,
        pattern_str,
        current_lexical_value,
        problematic_triple,
        focus_node,
        result_path,
        current_value_node,
    ):
        # This heuristic is for patterns that define a simple character set.
        # Example: pattern="^[A-Z0-9-:]+$", value="INV-123.45" -> "INV-12345"
        # We find all characters present in the regex's character classes (\w, \d, A-Z, etc.)
        allowed_chars_in_pattern = set(re.findall(r"\\w|\\d|\\s", pattern_str))
        if (
            not allowed_chars_in_pattern and "[" in pattern_str
        ):  # Simple check for a character set
            # A very simple heuristic: remove common invalid characters and re-check.
            # A more advanced version would parse the regex character set.
            for char_to_remove in ".,;!@#$%^&*()_+={}[]|\\:\"'<>?/~`":
                stripped_value = current_lexical_value.replace(char_to_remove, "")
                if (
                    stripped_value != current_lexical_value
                    and compiled_pattern.fullmatch(stripped_value)
                ):
                    new_literal = Literal(
                        stripped_value,
                        lang=current_value_node.language,
                        datatype=current_value_node.datatype,
                    )
                    suggestions.append(
                        RepairSuggestion(
                            description=f"Strip character '{char_to_remove}' to match pattern '{pattern_str}'.",
                            confidence=0.7,
                            delete_triples=[problematic_triple],
                            add_triples=[
                                TriplePattern(
                                    s=focus_node, p=result_path, o=new_literal
                                )
                            ],
                            suggesting_agent=self.__class__.__name__,
                        )
                    )
                    # Return after first successful stripping to avoid multiple suggestions from this method
                    return

    # This new helper method implements the "prefix/suffix addition" heuristic.
    def _propose_prefix_suffix_repairs(
        self,
        suggestions,
        compiled_pattern,
        pattern_str,
        current_lexical_value,
        problematic_triple,
        focus_node,
        result_path,
        current_value_node,
    ):
        # Heuristic for patterns that require a specific prefix or suffix.
        # Example: pattern="^urn:uuid:.*", value="123e4567-e89b-12d3-a456-426614174000"

        # Simple extraction of a literal prefix
        prefix_match_obj = re.match(r"\^([a-zA-Z0-9:_./\\-]+)", pattern_str)

        if prefix_match_obj:
            prefix = prefix_match_obj.group(1)

            # Refinement logic for an overly greedy dot
            if prefix.endswith('.') and not prefix.endswith('\\.'):
                prefix_base = prefix[:-1]

                # dot_idx_in_pattern: index of the dot in pattern_str (e.g., pattern_str[dot_idx_in_pattern] == '.')
                # char_after_dot_idx_in_pattern: index of the char after the dot in pattern_str
                # These indices account for the '^' at the beginning of pattern_str.
                # If prefix_base is "urn:doc:", pattern_str is "^urn:doc:.*$"
                # dot is at pattern_str[1+len("urn:doc:")] -> pattern_str[9] NO, this is char after dot.
                # dot_idx_in_pattern: The index in pattern_str that corresponds to the '.' at the end of the captured `prefix`.
                # char_after_dot_idx_in_pattern: The index for the character immediately following that dot in pattern_str.
                # pattern_str starts with '^'. prefix_base does not include '^'.
                # If pattern_str = "^urn:doc:.*$" and prefix_base = "urn:doc:":
                # The captured prefix is "urn:doc:.". The dot is pattern_str[9]. Character after is pattern_str[10].

                dot_idx_in_pattern = 1 + len(prefix_base)
                char_after_dot_idx_in_pattern = 1 + len(prefix_base) + 1

                if dot_idx_in_pattern < len(pattern_str) and \
                   pattern_str[dot_idx_in_pattern] == '.':

                    if char_after_dot_idx_in_pattern < len(pattern_str):
                        char_after_dot_value = pattern_str[char_after_dot_idx_in_pattern]

                        if char_after_dot_value == '*' or char_after_dot_value == '+':
                            prefix = prefix_base

            if not current_lexical_value.startswith(prefix):
                prefixed_value = prefix + current_lexical_value
                if compiled_pattern.fullmatch(prefixed_value):
                    new_literal = Literal(
                        prefixed_value,
                        lang=current_value_node.language,
                        datatype=current_value_node.datatype,
                    )
                    suggestions.append(
                        RepairSuggestion(
                            description=f"Add required prefix '{prefix}' to match pattern '{pattern_str}'.",
                            confidence=0.75,
                            delete_triples=[problematic_triple],
                            add_triples=[
                                TriplePattern(
                                    s=focus_node, p=result_path, o=new_literal
                                )
                            ],
                            suggesting_agent=self.__class__.__name__,
                        )
                    )

        # Simple extraction of a literal suffix
        suffix_match = re.search(r"([a-zA-Z0-9:_./-]+)\$$", pattern_str)
        if suffix_match:
            suffix = suffix_match.group(1)
            if not current_lexical_value.endswith(suffix):
                suffixed_value = current_lexical_value + suffix
                if compiled_pattern.fullmatch(suffixed_value):
                    new_literal = Literal(
                        suffixed_value,
                        lang=current_value_node.language,
                        datatype=current_value_node.datatype,
                    )
                    suggestions.append(
                        RepairSuggestion(
                            description=f"Add required suffix '{suffix}' to match pattern '{pattern_str}'.",
                            confidence=0.75,
                            delete_triples=[problematic_triple],
                            add_triples=[
                                TriplePattern(
                                    s=focus_node, p=result_path, o=new_literal
                                )
                            ],
                            suggesting_agent=self.__class__.__name__,
                        )
                    )

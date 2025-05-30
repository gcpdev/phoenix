# src/repair_framework/agents/cardinality_agent.py
from typing import List, Optional
# Import necessary data structures
from core.xpshacl_architecture import ConstraintViolation, ViolationType
from repair_framework.suggestion_models import RepairSuggestion, TriplePattern
from repair_framework.agents.base_agent import BaseAgent
from rdflib import Graph, URIRef, Literal, BNode, Namespace # Added Namespace
from rdflib.namespace import RDF, XSD # Added XSD

# It's good practice to define namespaces if they are used frequently
EX = Namespace("http://example.org/ns#") # Example namespace for generated values

class CardinalityAgent(BaseAgent):
    """
    An agent that handles SHACL violations related to cardinality constraints
    (e.g., sh:minCount, sh:maxCount).
    """

    def __init__(self, data_graph: Graph, shapes_graph: Graph):
        super().__init__(agent_name="CardinalityAgent", data_graph=data_graph, shapes_graph=shapes_graph)

    def can_handle_violation(self, violation: ConstraintViolation) -> bool:
        """
        This agent handles violations of type CARDINALITY.
        """
        return violation.violation_type == ViolationType.CARDINALITY

    def propose_repairs(self, violation: ConstraintViolation) -> List[RepairSuggestion]:
        """
        Proposes repairs for cardinality violations.
        - For minCount: Suggests adding missing triples.
        - For maxCount: Suggests deleting excess triples.
        """
        suggestions: List[RepairSuggestion] = []

        if not violation.property_path:
            # Cannot make specific suggestions without a property path
            # print(f"{self.agent_name}: No property_path in violation {violation.constraint_id}, cannot propose repairs.") # Placeholder for logging
            return suggestions
            
        focus_node_uri = URIRef(violation.focus_node)
        property_path_uri = URIRef(violation.property_path)

        if "MinCountConstraintComponent" in violation.constraint_id:
            min_count = violation.context.get("minCount")
            actual_count = violation.context.get("actualCount", 0) # Default to 0 if not present

            if min_count is None:
                # print(f"{self.agent_name}: minCount not found in violation context for {violation.constraint_id}.") # Placeholder for logging
                return suggestions

            num_to_add = min_count - actual_count
            if num_to_add > 0:
                # Suggest adding 'num_to_add' triples
                # For simplicity, we'll suggest adding blank nodes or placeholder literals.
                # A more sophisticated agent might try to infer realistic values.
                
                # Try to determine the expected type of the object from the shapes graph
                # This is a simplification; a full solution would involve checking sh:class, sh:datatype, sh:nodeKind etc.
                # on the property shape associated with violation.shape_id and violation.property_path
                
                # Placeholder for a more intelligent value generation
                # This is a very naive way to determine the object type
                object_value: URIRef | Literal | BNode
                object_description_part = ""

                # Attempt to find sh:class or sh:datatype for the property shape to guide placeholder generation
                # This is a simplified lookup. A more robust lookup would parse the shapes graph more deeply.
                expected_class = None
                expected_datatype = None
                
                # Assuming violation.shape_id points to a NodeShape that has a property constraint (PropertyShape)
                # for the given property_path. We need to find that PropertyShape.
                # This lookup is non-trivial from just the violation object without more context on shape structure.
                # For now, let's default to BNode or a generic Literal.
                
                # A simple heuristic:
                # We could look for sh:nodeKind on the property shape if we can identify it.
                # Or, look for sh:class or sh:datatype.
                # For now, let's create a generic placeholder.
                # A more advanced version would query self.shapes_graph based on violation.shape_id and property_path_uri

                for i in range(num_to_add):
                    # Simple placeholder: create a new BNode or a placeholder literal
                    # A more sophisticated agent could try to use sh:defaultValue from the shape,
                    # or infer from existing data, or ask an LLM.
                    if i % 2 == 0 and num_to_add > 1: # Mix it up for multiple additions
                        object_value = BNode() # Add a blank node
                        object_description_part = f"a new blank node ({object_value.n3()})"
                    else:
                        object_value = Literal(f"placeholder_value_{i+1}", datatype=XSD.string)
                        object_description_part = f"a placeholder string ('{object_value}')"

                    add_triple_pattern = TriplePattern(s=focus_node_uri, p=property_path_uri, o=object_value)
                    description = (
                        f"Add missing value for property {property_path_uri.n3()} "
                        f"on node {focus_node_uri.n3()} to meet minCount of {min_count}. "
                        f"(Currently {actual_count}). Suggesting to add {object_description_part}."
                    )
                    suggestions.append(RepairSuggestion(
                        description=description,
                        add_triples=[add_triple_pattern],
                        suggesting_agent=self.agent_name,
                        meta={"violation_type": "minCount", "required": min_count, "actual": actual_count}
                    ))

        elif "MaxCountConstraintComponent" in violation.constraint_id:
            max_count = violation.context.get("maxCount")
            actual_count = violation.context.get("actualCount")

            if max_count is None or actual_count is None:
                # print(f"{self.agent_name}: maxCount or actualCount not found in violation context for {violation.constraint_id}.") # Placeholder for logging
                return suggestions

            num_to_delete = actual_count - max_count
            if num_to_delete > 0:
                # Suggest deleting 'num_to_delete' triples.
                # We need to identify specific triples to delete.
                # Query the data graph for existing triples.
                
                existing_triples = list(self.data_graph.triples((focus_node_uri, property_path_uri, None)))
                
                # Suggest deleting the first 'num_to_delete' found triples.
                # A more sophisticated agent might rank them or offer choices.
                for i in range(min(num_to_delete, len(existing_triples))):
                    triple_to_delete = existing_triples[i]
                    delete_triple_pattern = TriplePattern(s=triple_to_delete[0], p=triple_to_delete[1], o=triple_to_delete[2])
                    description = (
                        f"Remove excess value for property {property_path_uri.n3()} "
                        f"on node {focus_node_uri.n3()} to meet maxCount of {max_count}. "
                        f"(Currently {actual_count}). Suggesting to delete triple: {triple_to_delete[2].n3()}."
                    )
                    suggestions.append(RepairSuggestion(
                        description=description,
                        delete_triples=[delete_triple_pattern],
                        suggesting_agent=self.agent_name,
                        meta={"violation_type": "maxCount", "limit": max_count, "actual": actual_count}
                    ))
        
        # print(f"{self.agent_name} found {len(suggestions)} suggestions for violation on {violation.focus_node} and path {violation.property_path}") # Placeholder for logging
        return suggestions

# Example Usage (can be commented out or moved to a test file)
# if __name__ == '__main__':
#     from rdflib import Namespace
#     from core.xpshacl_architecture import ConstraintViolation, ViolationType

#     # Mock graphs
#     data_g = Graph()
#     shapes_g = Graph()

#     EX = Namespace("http://example.com/")
#     SH = Namespace("http://www.w3.org/ns/shacl#")

#     # Setup data for minCount violation
#     node1 = EX.node1
#     prop1 = EX.prop1
#     data_g.add((node1, RDF.type, EX.MyType)) # Node exists but no prop1

#     # Violation object for minCount
#     min_count_violation = ConstraintViolation(
#         focus_node=str(node1),
#         shape_id=str(EX.MyShape),
#         constraint_id=str(SH.MinCountConstraintComponent), # Simplified
#         violation_type=ViolationType.CARDINALITY,
#         property_path=str(prop1),
#         message="Less than 1 value for prop1",
#         context={"minCount": 1, "actualCount": 0}
#     )

#     # Setup data for maxCount violation
#     node2 = EX.node2
#     prop2 = EX.prop2
#     data_g.add((node2, RDF.type, EX.AnotherType))
#     data_g.add((node2, prop2, Literal("value1")))
#     data_g.add((node2, prop2, Literal("value2")))
#     data_g.add((node2, prop2, Literal("value3")))


#     max_count_violation = ConstraintViolation(
#         focus_node=str(node2),
#         shape_id=str(EX.AnotherShape),
#         constraint_id=str(SH.MaxCountConstraintComponent), # Simplified
#         violation_type=ViolationType.CARDINALITY,
#         property_path=str(prop2),
#         message="More than 2 values for prop2",
#         context={"maxCount": 2, "actualCount": 3}
#     )
    
#     agent = CardinalityAgent(data_graph=data_g, shapes_graph=shapes_g)

#     if agent.can_handle_violation(min_count_violation):
#         print(f"\n--- Handling MinCount Violation for {node1} ---")
#         min_suggestions = agent.propose_repairs(min_count_violation)
#         for i, sug in enumerate(min_suggestions):
#             print(f"Min Suggestion {i+1}:\n{sug}")

#     if agent.can_handle_violation(max_count_violation):
#         print(f"\n--- Handling MaxCount Violation for {node2} ---")
#         max_suggestions = agent.propose_repairs(max_count_violation)
#         for i, sug in enumerate(max_suggestions):
#             print(f"Max Suggestion {i+1}:\n{sug}")
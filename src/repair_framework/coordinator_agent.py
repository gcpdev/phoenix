import logging # Added import
from typing import List, Dict, Type
from rdflib import Graph

# Assuming these are the correct import paths based on our structure
from core.xpshacl_architecture import ConstraintViolation
from repair_framework.agents.base_agent import BaseAgent
from repair_framework.suggestion_models import RepairSuggestion
# from repair_framework.conflict_resolver import ConflictResolver # Will be created next

class CoordinatorAgent:
    """
    Orchestrates the SHACL violation repair process.
    It receives violations, dispatches them to specialized agents,
    collects repair suggestions, and manages conflict resolution.
    """

    def __init__(self, data_graph: Graph, shapes_graph: Graph, conflict_resolver=None): # conflict_resolver type to be ConflictResolver
        """
        Initializes the CoordinatorAgent.

        Args:
            data_graph (Graph): The RDF data graph.
            shapes_graph (Graph): The SHACL shapes graph.
            conflict_resolver (ConflictResolver): An instance of the ConflictResolver.
        """
        self.data_graph = data_graph
        self.shapes_graph = shapes_graph
        self.registered_agents: List[BaseAgent] = []
        # self.conflict_resolver = conflict_resolver or ConflictResolver() # Example instantiation
        self.conflict_resolver = conflict_resolver # Assign when ConflictResolver is defined

        # Initialize logger
        self.logger = logging.getLogger(self.__class__.__name__)
        if not self.logger.hasHandlers():
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

        self.logger.info("CoordinatorAgent initialized.")

    def register_agent(self, agent: BaseAgent) -> None:
        """
        Registers a specialized repair agent with the coordinator.

        Args:
            agent (BaseAgent): An instance of a class derived from BaseAgent.
        """
        if agent not in self.registered_agents:
            self.registered_agents.append(agent)
            self.logger.info(f"Agent {agent.agent_name} registered with CoordinatorAgent.")
        else:
            self.logger.info(f"Agent {agent.agent_name} is already registered.")

    def process_violations(self, violations: List[ConstraintViolation]) -> List[RepairSuggestion]:
        """
        Processes a list of SHACL violations to generate repair suggestions.

        Args:
            violations (List[ConstraintViolation]): A list of detected SHACL violations.

        Returns:
            List[RepairSuggestion]: A list of consolidated and possibly conflict-resolved repair suggestions.
        """
        all_suggestions: List[RepairSuggestion] = []
        
        if not self.registered_agents:
            self.logger.warning("No repair agents registered. Cannot process violations.")
            return []

        for violation in violations:
            violation_handled_by_at_least_one_agent = False
            for agent in self.registered_agents:
                if agent.can_handle_violation(violation):
                    violation_handled_by_at_least_one_agent = True
                    try:
                        agent_suggestions = agent.propose_repairs(violation, self.shapes_graph, self.data_graph)
                        if agent_suggestions:
                            all_suggestions.extend(agent_suggestions)
                    except Exception as e:
                        self.logger.error(f"Error during propose_repairs for agent {agent.agent_name} on violation {violation.focus_node}: {e}")

            if not violation_handled_by_at_least_one_agent:
                # Ensure violation.constraint_id exists and is a string, or adjust access as needed
                constraint_info = violation.constraint_id if hasattr(violation, 'constraint_id') else "UNKNOWN_CONSTRAINT"
                self.logger.warning(f"No registered agent can handle violation for focus node {violation.focus_node}, constraint {constraint_info}")
        
        self.logger.debug(f"Collected {len(all_suggestions)} raw suggestions.")

        # Step 2: Conflict Resolution (if a resolver is provided)
        if self.conflict_resolver and all_suggestions:
            self.logger.debug("Passing suggestions to ConflictResolver.")
            try:
                resolved_suggestions = self.conflict_resolver.resolve(all_suggestions, self.data_graph)
                self.logger.debug(f"Received {len(resolved_suggestions)} resolved suggestions.")
                return resolved_suggestions
            except Exception as e:
                self.logger.error(f"Error during conflict resolution: {e}")
                return all_suggestions # Return raw suggestions in case of error
        else:
            if not self.conflict_resolver:
                 self.logger.info("No conflict resolver configured. Returning raw suggestions.")
            return all_suggestions

    def get_applied_suggestions_preview(self, suggestions: List[RepairSuggestion]) -> Graph:
        """
        Creates a temporary graph showing the state *after* applying a list of suggestions.
        This is useful for previewing changes.

        Args:
            suggestions (List[RepairSuggestion]): The suggestions to apply.

        Returns:
            Graph: A new graph representing the data_graph with suggestions applied.
        """
        preview_graph = Graph()
        # Create a copy of the data graph to apply changes
        for triple in self.data_graph:
            preview_graph.add(triple)

        for suggestion in suggestions:
            if suggestion.sparql_update:
                # Applying SPARQL updates to a temporary graph can be complex
                # For a true preview, one might need to execute this against a copy.
                # This is a simplification; real SPARQL UPDATE execution is stateful.
                self.logger.warning(f"CoordinatorAgent: Previewing SPARQL update is complex and not fully supported here. Changes for '{suggestion.description}' might not be reflected accurately by triple additions/deletions alone if SPARQL is dominant.")
                # A more robust preview would involve parsing and simulating the UPDATE
                # or using a backend that supports transactional previews.

            for del_triple_pattern in suggestion.delete_triples:
                # In a real scenario, BNodes need careful handling if graphs are merged/copied.
                # For preview, we assume direct triple removal.
                if (del_triple_pattern.s, del_triple_pattern.p, del_triple_pattern.o) in preview_graph:
                    preview_graph.remove((del_triple_pattern.s, del_triple_pattern.p, del_triple_pattern.o))
            
            for add_triple_pattern in suggestion.add_triples:
                preview_graph.add((add_triple_pattern.s, add_triple_pattern.p, add_triple_pattern.o))
        
        return preview_graph

# Example Usage (can be commented out or moved to a test file)
# # if __name__ == '__main__':
# #     from rdflib import Namespace, RDF # Added RDF for the example
# #     from core.xpshacl_architecture import ConstraintViolation, ViolationType
# #     from repair_framework.agents.cardinality_agent import CardinalityAgent
# #     # from repair_framework.conflict_resolver import ConflictResolver # When defined

# #     # Mock graphs and resolver
# #     data_g = Graph()
# #     shapes_g = Graph()
# #     # resolver = ConflictResolver() # When defined

# #     EX = Namespace("http://example.com/")
# #     node1 = EX.node1
# #     prop1 = EX.prop1
# #     data_g.add((node1, RDF.type, EX.MyType))

# #     # Instantiate Coordinator and Agents
# #     # coordinator = CoordinatorAgent(data_g, shapes_g, resolver) # When resolver is defined
# #     coordinator = CoordinatorAgent(data_g, shapes_g, None) # For now
# #     card_agent = CardinalityAgent(data_graph=data_g, shapes_graph=shapes_g) # Requires its own logger init
# #     coordinator.register_agent(card_agent)

# #     # Mock violation
# #     min_count_violation = ConstraintViolation(
# #         focus_node=str(node1),
# #         shape_id=str(EX.MyShape),
# #         constraint_id="http://www.w3.org/ns/shacl#MinCountConstraintComponent",
# #         violation_type=ViolationType.CARDINALITY,
# #         property_path=str(prop1),
# #         message="Less than 1 value for prop1",
# #         context={"minCount": 1, "actualCount": 0}
# #     )

# #     violations_list = [min_count_violation]
# #     # Using the logger if this example were to be run:
# #     # coordinator.logger.info(f"Processing violations: {violations_list}")
# #     final_suggestions = coordinator.process_violations(violations_list)

# #     # coordinator.logger.info(f"\n--- Final Suggestions from Coordinator (Count: {len(final_suggestions)}) ---")
# #     for i, sug in enumerate(final_suggestions):
# #         # coordinator.logger.info(f"Suggestion {i+1}:\n{sug}")
# #         # Example of previewing the first suggestion if it exists
# #         if i == 0:
# #             preview = coordinator.get_applied_suggestions_preview([sug])
# #             # coordinator.logger.info(f"\nData graph if suggestion {i+1} is applied (Preview has {len(preview)} triples):")
# #             # for s,p,o in preview.triples((None,None,None)):
# #             #     coordinator.logger.info(f"  {s.n3()} {p.n3()} {o.n3()}.")
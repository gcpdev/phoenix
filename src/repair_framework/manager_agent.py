from rdflib import Graph
# Assuming pyshacl's result structure and our BaseAgent are defined elsewhere
# from pyshacl import ValidationReport
from .agents.base_agent import BaseAgent
from suggestion_models import RepairProposal

class RepairManagerAgent:
    """
    Orchestrates the SHACL violation repair process by managing a pool of
    specialized repair agents.
    """

    def __init__(self, specialized_agents: list[BaseAgent]):
        """
        Initializes the manager with a list of specialized agent instances.
        """
        self.agents = specialized_agents
        print(f"RepairManagerAgent initialized with {len(self.agents)} specialized agents.")

    # --- Public Method ---
    def fix_violations(self, validation_report: ValidationReport, shapes_graph: Graph, data_graph: Graph) -> list[dict]:
        """
        The main entry point for processing a validation report. It iterates
        through violations, orchestrates the repair process, and applies the
        best-ranked fix for each.

        Args:
            validation_report: The report object from a SHACL validator.
            shapes_graph: The graph containing the SHACL shapes.
            data_graph: The data graph to be repaired.

        Returns:
            A list of applied repairs for logging and review.
        """
        applied_repairs_log = []

        for violation in validation_report.violations:
            # 1. Find agents that can handle this type of violation
            handling_agents = self._find_handling_agents(violation)
            if not handling_agents:
                # Log that no agent could handle this violation
                continue

            # 2. Collect and rank all proposed repairs from the agents
            proposals = self._collect_and_rank_proposals(
                violation, handling_agents, shapes_graph, data_graph
            )
            if not proposals:
                # Log that no repairs were suggested
                continue

            # 3. Select the best proposal and apply it
            best_proposal = proposals[0] # Highest confidence
            success = self._apply_repair(best_proposal, data_graph)

            if success:
                # Log the successful repair
                log_entry = {
                    "violation_type": violation.source_constraint_component.split('#')[-1],
                    "focus_node": str(violation.focus_node),
                    "applied_proposal": best_proposal
                }
                applied_repairs_log.append(log_entry)

        return applied_repairs_log

    # --- Internal Helper Methods ---
    def _find_handling_agents(self, violation) -> list[BaseAgent]:
        """Dispatches the violation to find all agents that can handle it."""
        return [agent for agent in self.agents if agent.can_handle_violation(violation)]

    def _collect_and_rank_proposals(self, violation, agents, shapes_graph, data_graph) -> list[RepairProposal]:
        """Gathers all repair proposals from a list of agents and sorts them by confidence."""
        all_proposals = []
        for agent in agents:
            all_proposals.extend(agent.propose_repairs(violation, shapes_graph, data_graph))

        # Sort proposals from highest confidence to lowest
        all_proposals.sort(key=lambda p: p['confidence'], reverse=True)
        return all_proposals

    def _apply_repair(self, proposal: RepairProposal, data_graph: Graph) -> bool:
        """
        Applies a single repair proposal to the data graph by generating
        and executing a SPARQL UPDATE query.
        """
        # (Implementation detail)
        # This method will construct a SPARQL UPDATE query string
        # from the 'triples_to_add' and 'triples_to_delete' fields
        # of the proposal, then execute it on the data_graph.
        # e.g., data_graph.update(sparql_query)
        print(f"Applying repair: {proposal['description']}")
        # Placeholder for actual SPARQL execution
        return True
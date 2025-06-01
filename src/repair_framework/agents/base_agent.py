# src/repair_framework/agents/base_agent.py
from abc import ABC, abstractmethod
from typing import List, Any
import logging # Import the logging module

# Import necessary data structures from xpshacl_architecture
from core.xpshacl_architecture import ConstraintViolation 
from repair_framework.suggestion_models import RepairSuggestion
from rdflib import Graph

class BaseAgent(ABC):
    """
    Abstract base class for all repair agents.
    Each agent is responsible for analyzing specific types of SHACL violations
    and proposing potential repair suggestions.
    """

    def __init__(self, agent_name: str, data_graph: Graph, shapes_graph: Graph):
        """
        Initializes the BaseAgent.

        Args:
            agent_name (str): The unique name of the agent.
            data_graph (Graph): The RDF data graph to be repaired.
            shapes_graph (Graph): The SHACL shapes graph.
        """
        self.agent_name = agent_name
        self.data_graph = data_graph
        self.shapes_graph = shapes_graph
        # The logger is initialized by the specialized agent's __init__ after super()
        # self.logger = self._get_logger() # This line would be in the specialized agents

        # Print statement removed, as logging is preferred
        # print(f"Agent {self.agent_name} initialized.") 

    def _get_logger(self): # Added this method
        """
        Returns a logger instance for the agent.
        The logger is named after the agent's specific class name (e.g., "PatternAgent").
        """
        logger_name = self.__class__.__name__
        logger = logging.getLogger(logger_name)

        # Basic configuration for the logger if it doesn't have handlers yet.
        # In a larger application, logging is typically configured centrally.
        if not logger.hasHandlers():
            handler = logging.StreamHandler() # Output to console
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO) # Set default logging level to INFO
                                          # You can change this to logging.DEBUG for more verbose output.
        return logger

    @abstractmethod
    def can_handle_violation(self, violation: ConstraintViolation) -> bool:
        """
        Determines if this agent is capable of handling the given violation.
        """
        pass

    @abstractmethod
    def propose_repairs(self, violation: ConstraintViolation, shapes_graph: Graph, data_graph: Graph) -> List[RepairSuggestion]:
        """
        Analyzes a SHACL violation and proposes a list of repair suggestions.
        """
        pass

    def __str__(self) -> str:
        return f"Agent({self.agent_name})"
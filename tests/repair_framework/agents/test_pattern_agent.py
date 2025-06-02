import pytest
from rdflib import Graph, Literal, URIRef, Namespace
from pathlib import Path

# Adjust import paths to match your project structure
from repair_framework.coordinator_agent import CoordinatorAgent
from repair_framework.agents.pattern_agent import PatternAgent
# We need to import your project's specific ConstraintViolation class AND ViolationType
from core.xpshacl_architecture import ConstraintViolation, ViolationType # Assuming ViolationType is here

# Import pyshacl for validation
from pyshacl import validate 

EX = Namespace("http://example.com/ns#")
SH = Namespace("http://www.w3.org/ns/shacl#") # For SHACL namespace
TEST_DATA_DIR = Path(__file__).parent / "test_data"

def test_pattern_agent_suggests_prefix():
    """
    Tests that the PatternAgent correctly suggests adding a missing prefix.
    """
    # 1. SETUP: Load the test graphs
    shapes_graph = Graph().parse(str(TEST_DATA_DIR / "pattern_prefix_shapes.ttl"), format="turtle")
    data_graph = Graph().parse(str(TEST_DATA_DIR / "pattern_prefix_data.ttl"), format="turtle")

    # 2. VALIDATION: Perform SHACL validation
    conforms, v_graph, v_text = validate(
        data_graph, shacl_graph=shapes_graph, inference='none', abort_on_first=False,
        allow_infos=False, allow_warnings=False, meta_shacl=False, advanced=False,
        js=False, debug=False
    )
    assert not conforms, "Validation did not find any violations, but one was expected."

    # 3. MOCK VIOLATION OBJECT (Corrected)
    # In a real utility, you would parse v_graph to create these objects.
    # For this test, we are constructing it directly based on known test data.
    mock_violation = ConstraintViolation(
        focus_node=str(EX.doc123),
        shape_id=str(EX.MyPatternPropertyShape), # <-- Use the actual Shape URI
        constraint_id=str(SH.PatternConstraintComponent),
        violation_type=ViolationType.PATTERN,
        property_path=str(EX.documentId),
        value=str(Literal("report-45-final").value),
        message="Document ID must be a string starting with 'urn:doc:'.",
        severity=str(SH.Violation)
    )

    violations_list = [mock_violation]

    # 4. EXECUTION: Instantiate Coordinator, register agent, and process violations
    coordinator = CoordinatorAgent(data_graph=data_graph, shapes_graph=shapes_graph, conflict_resolver=None)
    pattern_agent_instance = PatternAgent(
        agent_name="TestPatternAgent", # Provide a name
        data_graph=data_graph,         # Pass the data_graph
        shapes_graph=shapes_graph      # Pass the shapes_graph
    )
    coordinator.register_agent(pattern_agent_instance)
    all_suggestions = coordinator.process_violations(violations_list)

    # 5. ASSERTION: Check the results (this part remains the same)
    assert len(all_suggestions) >= 1, "Expected at least one repair suggestion."

    prefix_suggestion = None
    for s in all_suggestions:
        if s.suggesting_agent == "PatternAgent" and s.confidence == 0.75:
            prefix_suggestion = s
            break
    
    assert prefix_suggestion is not None, "Did not find the prefix-addition suggestion from the PatternAgent."
    assert "Add required prefix 'urn:doc:'" in prefix_suggestion.description

    assert len(prefix_suggestion.delete_triples) == 1
    delete_triple = prefix_suggestion.delete_triples[0]
    assert delete_triple.s == EX.doc123
    assert delete_triple.p == EX.documentId
    assert delete_triple.o == Literal("report-45-final")

    assert len(prefix_suggestion.add_triples) == 1 # This one was correct
    add_triple = prefix_suggestion.add_triples[0] # This one was correct
    assert add_triple.s == EX.doc123
    assert add_triple.p == EX.documentId
    assert add_triple.o == Literal("urn:doc:report-45-final")
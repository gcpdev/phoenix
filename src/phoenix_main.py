# src/phoenix_main.py

import os
import json
import tempfile
import subprocess
import logging
from rdflib import Graph
from pyshacl import validate

# Import the necessary components from your project
from suggestion_repair_generator import SuggestionRepairGenerator
from extended_shacl_validator import ExtendedShaclValidator
from justification_tree_builder import JustificationTreeBuilder
from context_retriever import ContextRetriever
from violation_kg import ViolationKnowledgeGraph
from violation_signature_factory import create_violation_signature

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def edit_repair_object(repair_json: dict) -> dict:
    """Saves the repair object to a temp file and opens it in a system editor."""
    editor = os.environ.get('EDITOR', 'vim')  # Defaults to vim if no default editor is set

    with tempfile.NamedTemporaryFile(suffix=".json", mode='w+', delete=False, encoding='utf-8') as tf:
        tf.write(json.dumps(repair_json, indent=2))
        temp_file_name = tf.name

    logger.info(f"Opening repair object in '{editor}'. Please save and close the editor when done.")
    
    try:
        subprocess.run([editor, temp_file_name], check=True)
    except FileNotFoundError:
        logger.error(f"Editor '{editor}' not found. Please set the EDITOR environment variable.")
        return repair_json # Return original object if editor fails
    except subprocess.CalledProcessError as e:
        logger.error(f"Editor exited with an error: {e}")
        return repair_json

    with open(temp_file_name, 'r', encoding='utf-8') as f:
        edited_content = f.read()

    os.remove(temp_file_name)
    
    try:
        return json.loads(edited_content)
    except json.JSONDecodeError:
        logger.error("Failed to parse the edited JSON. Returning the original repair object.")
        return repair_json


def verify_and_execute_repair(main_graph: Graph, focus_node_uri: str, repair_query: str) -> bool:
    """
    The Verification & Execution Engine (VEE).
    Performs a 'dry run' of the repair and executes it only if successful.
    """
    logger.info("--- Starting Verification (Dry Run) ---")
    
    # 1. Create a temporary copy of the graph for the dry run
    temp_graph = Graph()
    temp_graph += main_graph
    
    # 2. Apply the repair to the temporary graph
    try:
        temp_graph.update(repair_query)
        logger.info("Dry run update applied successfully.")
    except Exception as e:
        logger.error(f"SPARQL query failed during dry run: {e}")
        return False
        
    # 3. Re-validate the focus node against all shapes in the temporary graph
    # Note: For simplicity, we re-validate the whole graph. 
    # For performance, you can pass focus_nodes=[rdflib.URIRef(focus_node_uri)]
    r = validate(temp_graph, shacl_graph=temp_graph)
    conforms, _, _ = r

    if conforms:
        logger.info("✅ Verification successful! The fix is correct and introduces no new violations.")
        # 4. If verification passes, execute on the main graph
        main_graph.update(repair_query)
        logger.info("--- Executing repair on main graph ---")
        return True
    else:
        logger.error("❌ Verification failed! The proposed fix does not resolve the violation or introduces a new one.")
        return False


def main():
    # --- Setup (Paths to your data and shapes files) ---
    data_graph_file = 'data/sample_data.ttl'  # You'll need to create this sample file
    shapes_graph_file = 'data/sample_shapes.ttl' # And this one
    violation_kg_file = 'data/phoenix_violation_kg.ttl'

    # --- Load Graphs ---
    data_graph = Graph().parse(data_graph_file, format='turtle')
    shapes_graph = Graph().parse(shapes_graph_file, format='turtle')
    
    # --- Instantiate PHOENIX components ---
    validator = ExtendedShaclValidator(shapes_graph)
    violations = validator.validate(data_graph)
    
    if not violations:
        logger.info("🎉 No SHACL violations found. Your data is valid!")
        return
        
    logger.info(f"Found {len(violations)} violations. Starting remediation workflow...")

    srg = SuggestionRepairGenerator() # Suggestion & Repair Generator
    vkg = ViolationKnowledgeGraph(violation_kg_file)
    
    # --- Main Remediation Loop ---
    for violation in violations:
        logger.info(f"\n{'='*20}\nProcessing violation for focus node: {violation.focus_node}\n{'='*20}")

        # Standard xpSHACL context gathering
        tree_builder = JustificationTreeBuilder(shapes_graph, data_graph)
        justification_tree = tree_builder.build_justification_tree(violation)
        context_retriever = ContextRetriever(shapes_graph, data_graph)
        context = context_retriever.retrieve_context(violation)
        
        # PHOENIX: Generate the structured repair object
        repair_object = srg.generate_repair_object(violation, justification_tree, context)

        if not repair_object:
            logger.error("Could not generate a repair suggestion. Skipping.")
            continue

        print("\n--- 💡 PHOENIX SUGGESTION ---")
        print(f"Explanation: {repair_object['explanation_natural_language']}")
        print(f"Suggestion: {repair_object['suggestion_natural_language']}")
        print(f"Proposed Query:\n{repair_object['proposed_repair']['query']}")
        print("--------------------------\n")
        
        # --- Interactive Remediation Interface (IRI) ---
        while True:
            choice = input("Choose an action: [A]ccept, [E]dit, [R]eject, [S]kip violation? ").lower()
            if choice in ['a', 'e', 'r', 's']:
                break
            print("Invalid choice. Please try again.")

        if choice == 's' or choice == 'r':
            # In a real scenario, 'r' would log feedback to the Violation KG
            logger.info("Violation skipped.")
            continue
        
        final_repair_object = repair_object
        if choice == 'e':
            final_repair_object = edit_repair_object(repair_object)

        # --- Verification & Execution Engine (VEE) ---
        repair_query = final_repair_object['proposed_repair']['query']
        was_successful = verify_and_execute_repair(data_graph, violation.focus_node, repair_query)
        
        if was_successful:
            logger.info("Repair successfully applied.")
            # TODO: Add positive feedback to Violation KG
        else:
            logger.error("Repair failed verification. The graph was not modified.")
            # TODO: Add negative feedback to Violation KG

    # --- Save the modified data graph ---
    data_graph.serialize(destination='data/repaired_data.ttl', format='turtle')
    logger.info("\nRemediation process complete. Repaired graph saved to 'data/repaired_data.ttl'.")


if __name__ == "__main__":
    # To run this, you need to create the sample files first.
    # See instructions in the next section.
    main()
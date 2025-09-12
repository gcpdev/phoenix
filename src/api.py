import logging
import time
import os
import subprocess
from flask import Flask, request, jsonify
from flask_cors import CORS
from rdflib import Graph, URIRef
from pyshacl import validate
from dotenv import load_dotenv, find_dotenv, set_key

# Import Phoenix components
from suggestion_repair_generator import SuggestionRepairGenerator
from extended_shacl_validator import ExtendedShaclValidator
from justification_tree_builder import JustificationTreeBuilder
from context_retriever import ContextRetriever
from violation_kg import ViolationKnowledgeGraph
from violation_signature_factory import create_violation_signature
from xpshacl_architecture import ConstraintViolation, ExplanationOutput
import config

# Load environment variables from .env file
load_dotenv()

# Configure logging
log_level = os.environ.get("FLASK_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

@app.route("/")
def index():
    # A simple health-check style endpoint.
    return jsonify({"status": "ok", "message": "Phoenix backend is running."})

# --- Exception Handling ---
class ApiException(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code
    def to_dict(self):
        return {"status": "error", "message": str(self)}

@app.errorhandler(ApiException)
def handle_api_exception(error):
    response = jsonify(error.to_dict())
    response.status_code = error.status_code
    return response

@app.errorhandler(Exception)
def handle_unexpected_error(error):
    logger.error(f"An unexpected error occurred: {error}", exc_info=True)
    response = jsonify({"status": "error", "message": "An internal server error occurred."})
    response.status_code = 500
    return response

# --- Instantiate Components ---
logger.info("--- Initializing Application Components ---")
try:
    logger.info("Initializing ViolationKnowledgeGraph (VKG)...")
    vkg = ViolationKnowledgeGraph(
        ontology_path=config.VIOLATION_KG_ONTOLOGY_PATH,
        kg_path=config.VIOLATION_KG_PATH,
    )
    logger.info("VKG initialized successfully.")

    logger.info("Initializing SuggestionRepairGenerator (SRG)...")
    srg = SuggestionRepairGenerator(vkg=vkg, model_name=config.SRG_MODEL)
    logger.info("SRG initialized successfully.")

    logger.info("--- All components initialized successfully. Application is ready. ---")
except Exception as e:
    logger.error(f"Failed to initialize components: {e}", exc_info=True)
    raise

# --- API Endpoints ---

@app.route("/api/settings", methods=["GET"])
def get_settings():
    dotenv_path = find_dotenv()
    if not os.path.exists(dotenv_path):
        open(dotenv_path, 'a').close()
    load_dotenv(dotenv_path=dotenv_path, override=True)
    settings = {
        "model": os.environ.get("SRG_MODEL") or config.SRG_MODEL,
        "has_openai_key": bool(os.environ.get("OPENAI_API_KEY")),
        "has_gemini_key": bool(os.environ.get("GEMINI_API_KEY")),
        "has_anthropic_key": bool(os.environ.get("ANTHROPIC_API_KEY")),
    }
    return jsonify({"status": "success", "settings": settings})

@app.route("/api/settings", methods=["POST"])
def save_settings():
    data = request.get_json()
    if not data:
        raise ApiException("Invalid JSON payload.")
    dotenv_path = find_dotenv()
    if not os.path.exists(dotenv_path):
        open(dotenv_path, 'a').close()
    if "model" in data:
        set_key(dotenv_path, "SRG_MODEL", data["model"])
    if data.get("openai_api_key"):
        set_key(dotenv_path, "OPENAI_API_KEY", data["openai_api_key"])
    if data.get("gemini_api_key"):
        set_key(dotenv_path, "GEMINI_API_KEY", data["gemini_api_key"])
    if data.get("anthropic_api_key"):
        set_key(dotenv_path, "ANTHROPIC_API_KEY", data["anthropic_api_key"])
    return jsonify({"status": "success", "message": "Settings saved."})

@app.route("/api/restart", methods=["POST"])
def restart_server():
    """
    Triggers a server restart by executing a platform-specific script.
    """
    logger.info("Restart endpoint called.")
    
    try:
        if os.name == 'nt':  # For Windows
            subprocess.Popen(["cmd.exe", "/c", "start", "restart.bat"], cwd=os.path.dirname(os.path.abspath(__file__)))
        else:  # For Linux and macOS
            subprocess.Popen(["/bin/bash", "restart.sh"], cwd=os.path.dirname(os.path.abspath(__file__)))
        
        # Give the script a moment to start before shutting down
        time.sleep(1)
        
        # Shut down the current server instance
        request.environ.get('werkzeug.server.shutdown')()
        
        return jsonify({"status": "success", "message": "Server is restarting."})
    except Exception as e:
        logger.error(f"Failed to trigger restart: {e}", exc_info=True)
        raise ApiException("Failed to trigger restart.", status_code=500)

@app.route("/api/cache", methods=["DELETE"])
def clear_cache():
    try:
        vkg.clear()
        return jsonify({"status": "success", "message": "Violation KG cache cleared successfully."})
    except Exception as e:
        raise ApiException(f"Failed to clear cache: {e}", status_code=500)

@app.route("/api/validate", methods=["POST"])
def validate_data():
    start_time = time.perf_counter()
    logger.debug("Validation request received.")
    data = request.get_json()
    if not data:
        raise ApiException("Invalid JSON payload.")
    data_graph_string = data.get("data_graph_string")
    shapes_graph_string = data.get("shapes_graph_string")
    if not data_graph_string or not shapes_graph_string:
        raise ApiException("Both 'data_graph_string' and 'shapes_graph_string' are required.")
    
    data_graph = Graph().parse(data=data_graph_string, format="turtle")
    shapes_graph = Graph().parse(data=shapes_graph_string, format="turtle")
    
    violations = ExtendedShaclValidator(shapes_graph).validate(data_graph)
    if not violations:
        return jsonify({"status": "success", "violations": []})

    violations_by_signature = {}
    for v in violations:
        signature = create_violation_signature(v)
        if signature not in violations_by_signature:
            violations_by_signature[signature] = []
        violations_by_signature[signature].append(v)
    logger.debug(f"Grouped {len(violations)} violations into {len(violations_by_signature)} unique signatures.")

    explanations_by_signature = {}
    for signature, representative_list in violations_by_signature.items():
        representative_violation = representative_list[0]
        cached = vkg.get_explanation(signature)
        if cached and cached.proposed_repair_query:
            explanations_by_signature[signature] = cached
        else:
            tree_builder = JustificationTreeBuilder(data_graph, shapes_graph)
            justification = tree_builder.build_justification_tree(representative_violation)
            context = ContextRetriever(data_graph, shapes_graph).retrieve_context(representative_violation)
            repair_object = srg.generate_repair_object(representative_violation, justification, context)
            if not repair_object:
                raise ApiException("Failed to generate repair suggestion from the AI model.", status_code=500)
            
            explanation = ExplanationOutput(
                natural_language_explanation=repair_object["explanation_natural_language"],
                correction_suggestions=repair_object["suggestion_natural_language"],
                proposed_repair_query=repair_object.get("proposed_repair", {}).get("query")
            )
            vkg.add_violation(signature, explanation)
            explanations_by_signature[signature] = explanation
    
    vkg.save_kg()

    response_violations = []
    for signature, violation_list in violations_by_signature.items():
        representative_violation = violation_list[0]
        explanation = explanations_by_signature.get(signature)
        if explanation:
            response_violations.append({
                "violation_details": representative_violation.to_dict(),
                "repair_suggestion": {
                    "explanation_natural_language": explanation.natural_language_explanation,
                    "suggestion_natural_language": explanation.correction_suggestions,
                    "proposed_repair": {
                        "type": "SPARQL_UPDATE",
                        "query": explanation.proposed_repair_query,
                    },
                },
            })
    
    end_time = time.perf_counter()
    logger.debug(f"Total validation request processed in {end_time - start_time:.4f} seconds.")
    return jsonify({"status": "success", "violations": response_violations})

@app.route("/api/execute-repair", methods=["POST"])
def execute_repair():
    data = request.get_json()
    if not data:
        raise ApiException("Invalid JSON payload.")
    query = data.get("query")
    data_graph_string = data.get("data_graph_string")
    shapes_graph_string = data.get("shapes_graph_string")
    focus_node_uri = data.get("focus_node")
    if not all([query, data_graph_string, shapes_graph_string, focus_node_uri]):
        raise ApiException("'query', 'data_graph_string', 'shapes_graph_string', and 'focus_node' are required.")

    main_graph = Graph().parse(data=data_graph_string, format="turtle")
    shapes_graph = Graph().parse(data=shapes_graph_string, format="turtle")
    
    logger.info("--- Starting Verification (Dry Run) ---")
    logger.info(f"Focusing validation on node: {focus_node_uri}")
    temp_graph = Graph() + main_graph
    try:
        temp_graph.update(query)
    except Exception as e:
        logger.error(f"SPARQL query failed during dry run: {e}", exc_info=True)
        raise ApiException(f"Invalid SPARQL query: {e}", status_code=422)

    conforms, _, results_text = validate(
        temp_graph,
        shacl_graph=shapes_graph,
        focus_nodes=[URIRef(focus_node_uri)]
    )
    if not conforms:
        logger.error("Verification failed!")
        logger.debug(f"Validation report from dry run:\n{results_text}")
        raise ApiException("Verification failed. The repair would result in an invalid graph.", status_code=422)

    logger.info("✅ Verification successful!")
    main_graph.update(query)
    repaired_data_graph_string = main_graph.serialize(format="turtle")
    return jsonify({"status": "success", "repaired_data_graph_string": repaired_data_graph_string})

@app.route("/api/log-interaction", methods=["POST"])
def log_interaction():
    log_data = request.get_json()
    if not log_data:
        raise ApiException("Invalid JSON payload.")
    logger.info(f"Received user interaction: {log_data}")
    try:
        violation_details = log_data.get("violation", {}).get("violation_details", {})
        if not violation_details:
            raise ApiException("Payload missing 'violation.violation_details'.")
        violation = ConstraintViolation.from_dict(violation_details)
        signature = create_violation_signature(violation)
        action = log_data.get("action")
        query = log_data.get("details", {}).get("editedQuery") or log_data.get("violation", {}).get("repair_suggestion", {}).get("proposed_repair", {}).get("query")
        if not all([action, query]):
            raise ApiException("Payload missing 'action' or repair query.")
        vkg.add_remediation_feedback(signature, query, action)
        logger.info(f"Feedback '{action}' for signature stored in KG.")
        return jsonify({"status": "success", "message": "Feedback logged successfully."})
    except Exception as e:
        logger.error(f"Error processing interaction log: {e}", exc_info=True)
        return (
            jsonify(
                {"status": "error", "message": "Failed to log feedback on server."}
            ),
            200,
        )
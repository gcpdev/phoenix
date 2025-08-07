import logging
from flask import Flask, request, jsonify
from flask_cors import CORS
from rdflib import Graph

from suggestion_repair_generator import SuggestionRepairGenerator
from extended_shacl_validator import ExtendedShaclValidator
from justification_tree_builder import JustificationTreeBuilder
from context_retriever import ContextRetriever
from violation_kg import ViolationKnowledgeGraph
from violation_signature_factory import create_violation_signature
from xpshacl_architecture import ExplanationOutput

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# --- Instantiate Components ---
# These are created once when the app starts and reused for each request
srg = SuggestionRepairGenerator()
vkg = ViolationKnowledgeGraph(
    ontology_path="../data/phoenix_violation_kg.ttl",
    kg_path="../data/phoenix_violation_kg.ttl",
)


@app.route("/api/validate", methods=["POST"])
def validate_data():
    """
    Validates the provided data and shapes graphs and returns violations with repair suggestions.
    This endpoint now uses the Violation Knowledge Graph (vkg) to cache explanations.
    """
    try:
        data = request.get_json()
        data_graph_string = data.get("data_graph_string")
        shapes_graph_string = data.get("shapes_graph_string")

        if not data_graph_string or not shapes_graph_string:
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Both data_graph_string and shapes_graph_string are required.",
                    }
                ),
                400,
            )

        data_graph = Graph().parse(data=data_graph_string, format="turtle")
        shapes_graph = Graph().parse(data=shapes_graph_string, format="turtle")

        validator = ExtendedShaclValidator(shapes_graph)
        violations = validator.validate(data_graph)

        if not violations:
            return jsonify({"status": "success", "violations": []})

        response_violations = []
        for violation in violations:
            signature = create_violation_signature(violation)

            # --- Caching Logic ---
            # 1. Check if an explanation for this signature already exists in the KG
            cached_explanation = vkg.get_explanation(signature)

            if cached_explanation:
                logger.info(f"Cache hit for violation signature: {signature}")
                repair_object = {
                    "explanation_natural_language": cached_explanation.natural_language_explanation,
                    "suggestion_natural_language": cached_explanation.correction_suggestions,
                    "proposed_repair": {
                        "type": "SPARQL_UPDATE",
                        "query": "QUERY_FROM_CACHED_OBJECT",  # You might need to adjust this part depending on how you store the query
                    },
                }
            else:
                # 2. If not cached, generate a new explanation and save it to the KG
                logger.info(
                    f"Cache miss for violation signature: {signature}. Generating new explanation."
                )
                tree_builder = JustificationTreeBuilder(data_graph, shapes_graph)
                justification_tree = tree_builder.build_justification_tree(violation)
                context_retriever = ContextRetriever(data_graph, shapes_graph)
                context = context_retriever.retrieve_context(violation)

                repair_object = srg.generate_repair_object(
                    violation, justification_tree, context
                )

                if repair_object:
                    # Create an ExplanationOutput object to store in the KG
                    explanation_to_cache = ExplanationOutput(
                        natural_language_explanation=repair_object[
                            "explanation_natural_language"
                        ],
                        correction_suggestions=repair_object[
                            "suggestion_natural_language"
                        ],
                        # You would populate the rest of these fields as needed
                    )
                    vkg.add_violation(signature, explanation_to_cache)
                    vkg.save_kg()  # Persist the new entry

            if repair_object:
                response_violations.append(
                    {
                        "violation_details": violation.to_dict(),
                        "repair_suggestion": repair_object,
                    }
                )

        return jsonify({"status": "success", "violations": response_violations})

    except Exception as e:
        logger.error(f"Error during validation: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/execute-repair", methods=["POST"])
def execute_repair():
    """
    Executes a SPARQL repair query on the provided data graph.
    """
    try:
        data = request.get_json()
        query = data.get("query")
        data_graph_string = data.get("data_graph_string")

        if not query or not data_graph_string:
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Query and data_graph_string are required.",
                    }
                ),
                400,
            )

        data_graph = Graph().parse(data=data_graph_string, format="turtle")
        data_graph.update(query)

        repaired_data_graph_string = data_graph.serialize(format="turtle")

        return jsonify(
            {
                "status": "success",
                "repaired_data_graph_string": repaired_data_graph_string,
            }
        )

    except Exception as e:
        logger.error(f"Error executing repair: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/log-interaction", methods=["POST"])
def log_interaction():
    """
    Logs user interaction data to a file.
    """
    try:
        log_data = request.get_json()
        logger.info(f"User interaction: {log_data}")
        # In a real application, you would append this to a log file or database.
        return jsonify({"status": "success"})

    except Exception as e:
        logger.error(f"Error logging interaction: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)

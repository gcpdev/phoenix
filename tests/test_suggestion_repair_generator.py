# tests/test_suggestion_repair_generator.py

import sys
import os
import unittest
import json
from unittest.mock import patch, MagicMock

# Ensure the src directory is in the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

from suggestion_repair_generator import SuggestionRepairGenerator
from xpshacl_architecture import (
    ConstraintViolation,
    JustificationTree,
    JustificationNode,
    DomainContext,
    ViolationType,
)

class TestSuggestionRepairGenerator(unittest.TestCase):

    def setUp(self):
        # Set a dummy API key for initialization
        os.environ["OPENAI_API_KEY"] = "test-api-key"
        self.generator = SuggestionRepairGenerator(model_name="test_model")

    @patch("suggestion_repair_generator.openai.chat.completions.create")
    def test_generate_repair_object_success(self, mock_create):
        # --- Setup ---
        # 1. Define the expected JSON output from the mocked LLM
        expected_sparql_query = 'INSERT DATA { <http://example.org/person123> <http://xmlns.com/foaf/0.1/name> "$user_provided_value$" . }'
        mock_llm_response = {
            "violation_signature": "MinCountConstraintComponent-hasName",
            "explanation_natural_language": "The resource is missing a required name.",
            "suggestion_natural_language": "You should add a 'name' property.",
            "proposed_repair": {
                "type": "SPARQL_UPDATE",
                "query": expected_sparql_query,
            },
        }
        
        # 2. Configure the mock to return a response object with the desired JSON content
        mock_choice = MagicMock()
        mock_choice.message.content = json.dumps(mock_llm_response)
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_create.return_value = mock_response

        # 3. Create dummy input objects for the generator method
        violation = ConstraintViolation(
            focus_node="http://example.org/person123",
            shape_id="http://example.org/PersonShape",
            constraint_id="http://www.w3.org/ns/shacl#MinCountConstraintComponent",
            violation_type=ViolationType.CARDINALITY,
            property_path="http://xmlns.com/foaf/0.1/name",
        )
        justification_tree = JustificationTree(
            root=JustificationNode("Fails minCount", "conclusion"),
            violation=violation
        )
        context = DomainContext()

        # --- Execution ---
        result = self.generator.generate_repair_object(violation, justification_tree, context)

        # --- Assertions ---
        # Check that the result is not None and matches the mocked response
        self.assertIsNotNone(result)
        self.assertEqual(result, mock_llm_response)
        
        # Verify the structure of the returned dictionary
        self.assertIn("proposed_repair", result)
        self.assertIn("query", result["proposed_repair"])
        self.assertEqual(result["proposed_repair"]["query"], expected_sparql_query)

        # Ensure the mock was called
        mock_create.assert_called_once()

    @patch("suggestion_repair_generator.openai.chat.completions.create")
    def test_generate_repair_object_json_decode_error(self, mock_create):
        # --- Setup ---
        # Configure the mock to return invalid JSON
        mock_choice = MagicMock()
        mock_choice.message.content = "This is not valid JSON"
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_create.return_value = mock_response
        
        # Create dummy input objects
        violation = ConstraintViolation(focus_node="n", shape_id="s", constraint_id="c", violation_type=ViolationType.OTHER)
        justification_tree = JustificationTree(root=JustificationNode("r", "t"), violation=violation)
        context = DomainContext()

        # --- Execution & Assertion ---
        result = self.generator.generate_repair_object(violation, justification_tree, context)
        self.assertIsNone(result, "The method should return None when JSON decoding fails")

if __name__ == "__main__":
    unittest.main()
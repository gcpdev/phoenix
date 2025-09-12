import sys, os, unittest
from unittest.mock import patch, MagicMock
import json
from rdflib import Graph

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))
from suggestion_repair_generator import SuggestionRepairGenerator
from xpshacl_architecture import ConstraintViolation, JustificationTree, DomainContext, ViolationType
from justification_tree_builder import JustificationNode
from violation_kg import ViolationKnowledgeGraph

class TestSuggestionRepairGenerator(unittest.TestCase):

    def setUp(self):
        mock_vkg = MagicMock(spec=ViolationKnowledgeGraph)
        self.srg = SuggestionRepairGenerator(vkg=mock_vkg, model_name="mock-response")
        self.violation = ConstraintViolation(
            focus_node="ex:person123",
            shape_id="ex:PersonShape",
            constraint_id="sh:MinCountConstraintComponent",
            violation_type=ViolationType.CARDINALITY,
            property_path="foaf:name"
        )
        self.justification_tree = JustificationTree(
            root=JustificationNode(statement="Test statement", type="conclusion"),
            violation=self.violation
        )
        self.context = DomainContext()

    @patch("litellm.completion")
    def test_generate_repair_object_success(self, mock_completion):
        # Mock the LiteLLM response
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "explanation_natural_language": "The person is missing a name.",
                            "suggestion_natural_language": "Add a name to the person.",
                            "proposed_repair": {
                                "type": "SPARQL_UPDATE",
                                "query": "INSERT DATA { ex:person123 foaf:name 'New Name' . }"
                            }
                        })
                    }
                }
            ]
        }
        mock_completion.return_value = mock_response

        # Call the method
        repair_object = self.srg.generate_repair_object(
            self.violation, self.justification_tree, self.context
        )

        # Assertions
        self.assertIsNotNone(repair_object)
        self.assertEqual(repair_object["explanation_natural_language"], "The person is missing a name.")
        self.assertIn("proposed_repair", repair_object)
        self.assertEqual(repair_object["proposed_repair"]["type"], "SPARQL_UPDATE")
        mock_completion.assert_called_once()

    @patch("litellm.completion")
    def test_generate_repair_object_missing_keys(self, mock_completion):
        # Mock the LiteLLM response with missing keys
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "explanation_natural_language": "The person is missing a name."
                            # Missing suggestion and repair
                        })
                    }
                }
            ]
        }
        mock_completion.return_value = mock_response

        # Call the method
        repair_object = self.srg.generate_repair_object(
            self.violation, self.justification_tree, self.context
        )

        # Assertion
        self.assertIsNone(repair_object)

    @patch("litellm.completion")
    def test_generate_repair_object_invalid_json(self, mock_completion):
        # Mock the LiteLLM response with invalid JSON
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": "This is not JSON"
                    }
                }
            ]
        }
        mock_completion.return_value = mock_response

        # Call the method
        repair_object = self.srg.generate_repair_object(
            self.violation, self.justification_tree, self.context
        )

        # Assertion
        self.assertIsNone(repair_object)

if __name__ == '__main__':
    unittest.main()
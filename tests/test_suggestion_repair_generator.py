import sys, os, unittest
from unittest.mock import patch, MagicMock
import json
from rdflib import Graph

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))
from suggestion_repair_generator import SuggestionRepairGenerator
from xpshacl_architecture import ConstraintViolation, JustificationTree, DomainContext, ViolationType
from justification_tree_builder import JustificationNode

class TestSuggestionRepairGenerator(unittest.TestCase):

    def setUp(self):
        self.srg = SuggestionRepairGenerator(model_name="test-model")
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

    @patch("openai.chat.completions.create")
    def test_generate_repair_object_success(self, mock_create):
        # Mock the OpenAI API response
        mock_response = MagicMock()
        mock_choice = MagicMock()
        mock_message = MagicMock()
        mock_message.content = json.dumps({
            "explanation_natural_language": "The person is missing a name.",
            "suggestion_natural_language": "Add a name to the person.",
            "proposed_repair": {
                "type": "SPARQL_UPDATE",
                "query": "INSERT DATA { ex:person123 foaf:name 'New Name' . }"
            }
        })
        mock_choice.message = mock_message
        mock_response.choices = [mock_choice]
        mock_create.return_value = mock_response

        # Call the method
        repair_object = self.srg.generate_repair_object(
            self.violation, self.justification_tree, self.context
        )

        # Assertions
        self.assertIsNotNone(repair_object)
        self.assertEqual(repair_object["explanation_natural_language"], "The person is missing a name.")
        self.assertIn("proposed_repair", repair_object)
        self.assertEqual(repair_object["proposed_repair"]["type"], "SPARQL_UPDATE")
        mock_create.assert_called_once()

    @patch("openai.chat.completions.create")
    def test_generate_repair_object_missing_keys(self, mock_create):
        # Mock the OpenAI API response with missing keys
        mock_response = MagicMock()
        mock_choice = MagicMock()
        mock_message = MagicMock()
        mock_message.content = json.dumps({
            "explanation_natural_language": "The person is missing a name."
            # Missing suggestion and repair
        })
        mock_choice.message = mock_message
        mock_response.choices = [mock_choice]
        mock_create.return_value = mock_response

        # Call the method
        repair_object = self.srg.generate_repair_object(
            self.violation, self.justification_tree, self.context
        )

        # Assertion
        self.assertIsNone(repair_object)

    @patch("openai.chat.completions.create")
    def test_generate_repair_object_invalid_json(self, mock_create):
        # Mock the OpenAI API response with invalid JSON
        mock_response = MagicMock()
        mock_choice = MagicMock()
        mock_message = MagicMock()
        mock_message.content = "This is not JSON"
        mock_choice.message = mock_message
        mock_response.choices = [mock_choice]
        mock_create.return_value = mock_response

        # Call the method
        repair_object = self.srg.generate_repair_object(
            self.violation, self.justification_tree, self.context
        )

        # Assertion
        self.assertIsNone(repair_object)

if __name__ == '__main__':
    unittest.main()

import sys, os, unittest
import json
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))
import api
from xpshacl_architecture import ConstraintViolation, ViolationType

class TestApi(unittest.TestCase):

    def setUp(self):
        api.app.testing = True
        self.app = api.app.test_client()

    @patch("src.api.ExtendedShaclValidator")
    @patch("src.api.SuggestionRepairGenerator")
    def test_validate_data_success(self, mock_srg, mock_validator):
        # Mock the validator and SRG
        mock_validator.return_value.validate.return_value = [
            ConstraintViolation(
                focus_node="ex:person123",
                shape_id="ex:PersonShape",
                constraint_id="sh:MinCountConstraintComponent",
                violation_type=ViolationType.CARDINALITY,
                property_path="foaf:name"
            )
        ]
        mock_srg.return_value.generate_repair_object.return_value = {
            "explanation_natural_language": "The person is missing a name.",
            "suggestion_natural_language": "Add a name to the person.",
            "proposed_repair": {
                "type": "SPARQL_UPDATE",
                "query": "INSERT DATA { ex:person123 foaf:name 'New Name' . }"
            }
        }

        # Make the request
        response = self.app.post(
            "/api/validate",
            data=json.dumps({
                "data_graph_string": "@prefix ex: <http://example.org/> . @prefix foaf: <http://xmlns.com/foaf/0.1/> . ex:person123 a foaf:Person .",
                "shapes_graph_string": "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix foaf: <http://xmlns.com/foaf/0.1/> . [] a sh:NodeShape ; sh:targetClass foaf:Person ; sh:property [ sh:path foaf:name ; sh:minCount 1 ; ] ."
            }),
            content_type="application/json"
        )

        # Assertions
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data["status"], "success")
        self.assertEqual(len(data["violations"]), 1)
        self.assertIn("repair_suggestion", data["violations"][0])

    def test_validate_data_missing_graphs(self):
        response = self.app.post(
            "/api/validate",
            data=json.dumps({}),
            content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    @patch("api.validate")
    def test_execute_repair_success(self, mock_validate):
        mock_validate.return_value = (True, None, None)
        response = self.app.post(
            "/api/execute-repair",
            data=json.dumps({
                "query": "PREFIX ex: <http://example.org/> PREFIX foaf: <http://xmlns.com/foaf/0.1/> INSERT DATA { ex:person123 foaf:name 'New Name' . }",
                "data_graph_string": "@prefix ex: <http://example.org/> . @prefix foaf: <http://xmlns.com/foaf/0.1/> . ex:person123 a foaf:Person .",
                "shapes_graph_string": "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix foaf: <http://xmlns.com/foaf/0.1/> . [] a sh:NodeShape ; sh:targetClass foaf:Person ; sh:property [ sh:path foaf:name ; sh:minCount 1 ; ] .",
                "focus_node": "ex:person123"
            }),
            content_type="application/json"
        )

        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data["status"], "success")
        self.assertIn("repaired_data_graph_string", data)

    @patch("api.validate")
    def test_execute_repair_verification_failed(self, mock_validate):
        mock_validate.return_value = (False, None, None)
        response = self.app.post(
            "/api/execute-repair",
            data=json.dumps({
                "query": "PREFIX ex: <http://example.org/> PREFIX foaf: <http://xmlns.com/foaf/0.1/> INSERT DATA { ex:person123 foaf:name 'New Name' . }",
                "data_graph_string": "@prefix ex: <http://example.org/> . @prefix foaf: <http://xmlns.com/foaf/0.1/> . ex:person123 a foaf:Person .",
                "shapes_graph_string": "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix foaf: <http://xmlns.com/foaf/0.1/> . [] a sh:NodeShape ; sh:targetClass foaf:Person ; sh:property [ sh:path foaf:name ; sh:minCount 1 ; ] .",
                "focus_node": "ex:person123"
            }),
            content_type="application/json"
        )

        self.assertEqual(response.status_code, 422)
        data = json.loads(response.data)
        self.assertEqual(data["status"], "error")
        self.assertEqual(data["message"], "Verification failed. The repair would result in an invalid graph.")

if __name__ == '__main__':
    unittest.main()
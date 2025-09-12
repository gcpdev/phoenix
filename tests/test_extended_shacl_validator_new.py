import sys, os, unittest
from unittest.mock import patch
from rdflib import Graph, URIRef, Literal, Namespace
from rdflib.namespace import RDF, SH

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))
from extended_shacl_validator import ExtendedShaclValidator
from xpshacl_architecture import ConstraintViolation, ViolationType

class TestExtendedShaclValidator(unittest.TestCase):

    def setUp(self):
        self.shapes_graph = Graph()
        self.data_graph = Graph()
        self.validator = ExtendedShaclValidator(self.shapes_graph)
        self.results_graph = Graph()

    def test_validate_returns_violations(self):
        with patch('src.extended_shacl_validator.validate') as mock_validate:
            # Create a mock validation report graph
            results_graph = Graph()
            result_node = URIRef("http://example.org/result")
            results_graph.add((result_node, RDF.type, SH.ValidationResult))
            results_graph.add((result_node, SH.focusNode, URIRef("http://example.org/focus")))
    def test_validate_returns_violations(self):
        # Create a mock validation report graph
        results_graph = Graph()
        result_node = URIRef("http://example.org/result")
        results_graph.add((result_node, RDF.type, SH.ValidationResult))
        results_graph.add((result_node, SH.focusNode, URIRef("http://example.org/focus")))
        results_graph.add((result_node, SH.sourceShape, URIRef("http://example.org/shape")))
        results_graph.add((result_node, SH.sourceConstraintComponent, SH.MinCountConstraintComponent))
        results_graph.add((result_node, SH.resultPath, URIRef("http://example.org/path")))
        results_graph.add((result_node, SH.value, Literal("test")))

        # Test the private method directly
        # Test the private method directly
        violations = self.validator._extract_violations_from_graph(results_graph, self.data_graph)

        self.assertEqual(len(violations), 1)
        violation = violations[0]
        self.assertIsInstance(violation, ConstraintViolation)
        self.assertEqual(violation.focus_node, "http://example.org/focus")
        self.assertEqual(violation.shape_id, "http://example.org/shape")
        self.assertEqual(violation.constraint_id, str(SH.MinCountConstraintComponent))
        self.assertEqual(violation.violation_type, ViolationType.CARDINALITY)
        self.assertEqual(violation.property_path, "http://example.org/path")

    def test_validate_no_violations(self):
        with patch('src.extended_shacl_validator.validate') as mock_validate:
            mock_validate.return_value = (True, Graph(), "results_text")

            violations = self.validator.validate(self.data_graph)

            self.assertEqual(len(violations), 0)

            results_graph.add((result_node, SH.sourceConstraintComponent, SH.MinCountConstraintComponent))
            results_graph.add((result_node, SH.resultPath, URIRef("http://example.org/path")))
            results_graph.add((result_node, SH.value, Literal("test")))

            mock_validate.return_value = (False, results_graph, "results_text")

            validator = ExtendedShaclValidator(self.shapes_graph)
            violations = validator.validate(self.data_graph)

            self.assertEqual(len(violations), 1)
            violation = violations[0]
            self.assertIsInstance(violation, ConstraintViolation)
            self.assertEqual(violation.focus_node, "http://example.org/focus")
            self.assertEqual(violation.shape_id, "http://example.org/shape")
            self.assertEqual(violation.constraint_id, str(SH.MinCountConstraintComponent))
            self.assertEqual(violation.violation_type, ViolationType.CARDINALITY)
            self.assertEqual(violation.property_path, "http://example.org/path")

    def test_validate_no_violations(self):
        with patch('src.extended_shacl_validator.validate') as mock_validate:
            mock_validate.return_value = (True, Graph(), "results_text")

            violations = self.validator.validate(self.data_graph)

            self.assertEqual(len(violations), 0)

if __name__ == '__main__':
    unittest.main()

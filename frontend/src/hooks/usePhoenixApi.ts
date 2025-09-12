import { useState } from "react";

interface RepairSuggestion {
  explanation_natural_language: string;
  suggestion_natural_language: string;
  proposed_repair: {
    type: string;
    query: string;
  };
}

export interface ViolationDetails {
  focus_node: string;
  property_path: string;
  constraint_id: string;
  value?: string;
  source_constraint_component?: string;
  severity?: string;
  result_message?: string;
  context?: {
    maxCount?: number;
    actualValues?: string[];
    pattern?: string;
    message?: string;
    exampleValue?: string;
    focusNodeDefinition?: string;
  };
}

export interface Violation {
  violation_details: ViolationDetails;
  repair_suggestion: RepairSuggestion;
}

interface ValidationRequest {
  data_graph_string?: string;
  shapes_graph_string?: string;
}

interface ValidationResponse {
  status: string;
  violations: Violation[];
}

interface ExecuteRepairRequest {
  query: string;
  data_graph_string: string;
  shapes_graph_string: string;
  focus_node: string;
}

interface ExecuteRepairResponse {
  status: string;
  message?: string;
  error?: string;
  repaired_data_graph_string?: string;
}

const API_BASE_URL = "http://127.0.0.1:5000";

export function usePhoenixApi() {
  const [violations, setViolations] = useState<Violation[]>([]);
  const [currentDataGraph, setCurrentDataGraph] = useState<string>("");
  const [currentShapesGraph, setCurrentShapesGraph] = useState<string>("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasValidated, setHasValidated] = useState(false);
  const [resolvedViolations, setResolvedViolations] = useState<Set<string>>(new Set());
  const [resultsTimestamp, setResultsTimestamp] = useState<number | null>(null);

  const validateData = async (dataGraphString?: string, shapesGraphString?: string, showLoading = true) => {
    if (showLoading) {
      setIsLoading(true);
    }
    setError(null);
    setViolations([]);
    setResolvedViolations(new Set());
    setHasValidated(false);
    
    try {
      const requestBody: ValidationRequest = {};
      
      if (dataGraphString?.trim()) {
        requestBody.data_graph_string = dataGraphString;
        setCurrentDataGraph(dataGraphString);
      } else {
        requestBody.data_graph_string = currentDataGraph;
      }
      
      if (shapesGraphString?.trim()) {
        requestBody.shapes_graph_string = shapesGraphString;
        setCurrentShapesGraph(shapesGraphString);
      } else {
        requestBody.shapes_graph_string = currentShapesGraph;
      }

      const response = await fetch(`${API_BASE_URL}/api/validate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(requestBody),
      });
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data: ValidationResponse = await response.json();
      setViolations(data.violations || []);
      setHasValidated(true);
      
      // Set timestamp when validation results are displayed
      if (data.violations && data.violations.length > 0) {
        setResultsTimestamp(Date.now());
      }
    } catch (err) {
      console.error("Validation API error:", err);
      setError(err instanceof Error ? err.message : "Failed to validate data");
      setViolations([]); // Clear any old results
      setHasValidated(false); // Ensure the success message is not shown
    } finally {
      setIsLoading(false);
    }
  };

  const [isVerifying, setIsVerifying] = useState<string | null>(null); // focusNode of the violation being verified

  const executeRepair = async (query: string, focusNode: string): Promise<void> => {
    if (!currentDataGraph || !focusNode) {
      throw new Error("Data graph and focus node are required for repair execution");
    }

    setIsVerifying(focusNode);

    const requestBody: ExecuteRepairRequest = {
      query,
      data_graph_string: currentDataGraph,
      shapes_graph_string: currentShapesGraph,
      focus_node: focusNode,
    };

    try {
      const response = await fetch(`${API_BASE_URL}/api/execute-repair`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        const errorData: ExecuteRepairResponse = await response.json();
        throw new Error(errorData.error || `HTTP error! status: ${response.status}`);
      }

      const data: ExecuteRepairResponse = await response.json();
      
      if (data.status !== "success") {
        throw new Error(data.error || "Repair execution failed");
      }

      // Mark this violation as resolved ONLY on success
      if (focusNode) {
        setResolvedViolations(prev => new Set(prev).add(focusNode));
      }

      // Update the current data graph with the repaired version
      if (data.repaired_data_graph_string) {
        setCurrentDataGraph(data.repaired_data_graph_string);
      }
    } catch (err) {
      console.error("Execute repair API error:", err);
      throw err; // Re-throw the error so the component can catch it
    } finally {
      setIsVerifying(null);
    }
  };

  const logUserAction = async (action: string, violation: Violation, details: Record<string, any> = {}) => {
    const logData = {
      timestamp: new Date().toISOString(),
      action: action,
      focusNode: violation.violation_details.focus_node,
      violationType: violation.violation_details.constraint_id,
      ...details
    };

    try {
      await fetch(`${API_BASE_URL}/api/log-interaction`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(logData),
      });
    } catch (error) {
      console.error("Failed to log user action:", error);
    }
  };

  const getViolationTypes = () => {
    const types: { [key: string]: number } = {};
    violations.forEach(violation => {
      const constraint = violation.violation_details.constraint_id;
      let type = "Unknown";
      
      if (constraint.includes("MinCount")) type = "Missing Property";
      else if (constraint.includes("MaxCount")) type = "Too Many Values";
      else if (constraint.includes("Datatype")) type = "Datatype Mismatch";
      else if (constraint.includes("Pattern")) type = "Pattern Violation";
      else if (constraint.includes("Class")) type = "Class Constraint";
      
      types[type] = (types[type] || 0) + 1;
    });
    return types;
  };

  return {
    violations,
    isLoading,
    error,
    hasValidated,
    validateData,
    executeRepair,
    resolvedViolations,
    violationTypes: getViolationTypes(),
    currentDataGraph,
    resultsTimestamp,
    logUserAction,
    isVerifying,
    fetchSettings,
    saveSettings,
    restartServer,
    clearCache,
  };
}

async function clearCache() {
  const response = await fetch(`${API_BASE_URL}/api/cache`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error("Failed to clear cache");
  }
  const data = await response.json();
  return data;
}

async function fetchSettings() {
  const response = await fetch(`${API_BASE_URL}/api/settings`);
  if (!response.ok) {
    throw new Error("Failed to fetch settings");
  }
  const data = await response.json();
  return data.settings;
}

async function saveSettings(settings: Record<string, any>) {
  await fetch(`${API_BASE_URL}/api/settings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
}

async function restartServer() {
  try {
    await fetch(`${API_BASE_URL}/api/restart`, { method: "POST" });
  } catch (e) {
    // It's expected for this call to fail because the server shuts down
    // before it can send a response. We can safely ignore the error.
    console.log("Restart command sent.");
  }
}

// Mock data graph for development
function getMockDataGraph(): string {
  return `@prefix ex: <http://example.org/ns#> .
@prefix foaf: <http://xmlns.com/foaf/0.1/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:person123 a foaf:Person .
ex:person456 a foaf:Person ;
    foaf:name "John Doe", "Janet Doe" .
ex:person789 a foaf:Person ;
    foaf:name "Alice Smith" ;
    foaf:age "twenty-five" .`;
}

// Mock data for development when API is not available
function getMockViolations(): Violation[] {
  return [
    {
      violation_details: {
        focus_node: "http://example.org/ns#person123",
        property_path: "http://xmlns.com/foaf/0.1/name",
        constraint_id: "http://www.w3.org/ns/shacl#MinCountConstraintComponent",
      },
      repair_suggestion: {
        explanation_natural_language: "This Person node is missing a required name property. According to the SHACL shape, every Person must have at least one foaf:name.",
        suggestion_natural_language: "Add a foaf:name property with the person's full name to satisfy the constraint.",
        proposed_repair: {
          type: "SPARQL_UPDATE",
          query: 'INSERT DATA { <http://example.org/ns#person123> <http://xmlns.com/foaf/0.1/name> "$user_provided_value" . }',
        },
      },
    },
    {
      violation_details: {
        focus_node: "http://example.org/ns#person456",
        property_path: "http://xmlns.com/foaf/0.1/name",
        constraint_id: "http://www.w3.org/ns/shacl#MaxCountConstraintComponent",
        value: "Janet Doe",
      },
      repair_suggestion: {
        explanation_natural_language: "This Person has multiple name values, but the constraint allows only one. The shape specifies maxCount=1 for foaf:name.",
        suggestion_natural_language: "Remove one of the excess name values to comply with the maximum count constraint.",
        proposed_repair: {
          type: "SPARQL_UPDATE",
          query: 'DELETE DATA { <http://example.org/ns#person456> <http://xmlns.com/foaf/0.1/name> "Janet Doe" . }',
        },
      },
    },
    {
      violation_details: {
        focus_node: "http://example.org/ns#person789",
        property_path: "http://xmlns.com/foaf/0.1/age",
        constraint_id: "http://www.w3.org/ns/shacl#DatatypeConstraintComponent",
        value: "twenty-five",
      },
      repair_suggestion: {
        explanation_natural_language: "The age property has an invalid datatype. Expected an integer value but found a string literal.",
        suggestion_natural_language: "Replace the text value with a numeric age value.",
        proposed_repair: {
          type: "SPARQL_UPDATE",
          query: 'DELETE DATA { <http://example.org/ns#person789> <http://xmlns.com/foaf/0.1/age> "twenty-five" . } ; INSERT DATA { <http://example.org/ns#person789> <http://xmlns.com/foaf/0.1/age> "$user_provided_value"^^<http://www.w3.org/2001/XMLSchema#integer> . }',
        },
      },
    },
  ];
}
# PHOENIX: Automated SHACL Violation Repair Framework

[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) PHOENIX is an intelligent, multi-agent framework designed to automatically detect SHACL (Shapes Constraint Language) violations in RDF graphs and propose, or even apply, targeted repair suggestions. It aims to help maintain data quality and consistency in semantic web applications.

## ✨ Features

* **Automated SHACL Validation:** Leverages `pyshacl` to identify violations against a given shapes graph.
* **Intelligent Repair Suggestions:** Employs a suite of specialized agents, each designed to handle specific types of SHACL constraints.
* **Multi-Agent Architecture:** A modular design where a `CoordinatorAgent` manages the overall workflow, and a `ManagerAgent` dispatches tasks to specialized repair agents.
* **Extensible Agent System:** New agents can be easily added to handle more SHACL constraints or to provide alternative repair strategies.
* **Covers Various Constraint Types:**
    * Datatype and NodeKind (`DatatypeAgent`)
    * Class consistency (`ClassConsistencyAgent`)
    * Pattern matching for literals (`PatternAgent`)
    * Value ranges and string lengths (`ValueRangeAgent`)
    * Property pair comparisons (equals, disjoint, lessThan, etc.) (`PropertyPairAgent`)
    * Cardinality constraints (`CardinalityAgent`)
* **Confidence-Scored Suggestions:** Each repair suggestion comes with a confidence score to help prioritize or select the most appropriate fix.
* **Detailed Violation and Repair Information:** Uses custom data structures (`ConstraintViolation`, `RepairSuggestion`) to manage violation and repair details.

## 🏗️ Architecture Overview

PHOENIX operates through a layered agent system:

1.  **Input:** An RDF data graph and a SHACL shapes graph are provided.
2.  **Validation:** The `CoordinatorAgent` (or an external process) uses `pyshacl` to validate the data graph against the shapes graph, producing a validation report.
3.  **Violation Processing:** The `CoordinatorAgent` takes this report and processes each violation.
4.  **Dispatch to Manager:** The `CoordinatorAgent` (potentially via an internal `ManagerAgent` or directly, based on your current `coordinator_agent.py`'s internal logic - the file list also contains `manager_agent.py` which might be used by the coordinator) identifies which specialized agents can handle a specific violation.
5.  **Specialized Agents:** Each relevant specialized agent (`PatternAgent`, `DatatypeAgent`, etc.) analyzes the violation and proposes one or more `RepairSuggestion` objects. These suggestions detail the proposed changes (triples to add/delete) and a confidence score.
6.  **Consolidation & Conflict Resolution (Future):** Suggestions from various agents for the same violation are collected. A (future) `ConflictResolver` component will be responsible for resolving conflicting suggestions or ranking them.
7.  **Output:** A list of ranked and potentially resolved `RepairSuggestion` objects is produced. These can then be reviewed by a user or automatically applied to the data graph.

### System Flow (Mermaid Diagram)

```mermaid
graph TD
    A[RDF Data Graph] --> V{SHACL Validator (pyshacl)};
    B[SHACL Shapes Graph] --> V;
    V --> VR[Validation Report];
    VR --> CA(CoordinatorAgent);
    CA --> MA(ManagerAgent / Dispatch Logic);
    MA -- Violation --> SA1[DatatypeAgent];
    MA -- Violation --> SA2[PatternAgent];
    MA -- Violation --> SA3[ClassConsistencyAgent];
    MA -- Violation --> SAn[...other agents...];
    SA1 -- RepairSuggestion --> MA;
    SA2 -- RepairSuggestion --> MA;
    SA3 -- RepairSuggestion --> MA;
    SAn -- RepairSuggestion --> MA;
    MA --> CR{Conflict Resolver (Future)};
    CR --> FinalSugs[Ranked Repair Suggestions];
    CA --> FinalSugs;
    FinalSugs --> Output{User Review / Apply to Graph};
    Output --> RepairedG[Repaired RDF Graph];
```
Okay, here is the Markdown source code for the "PHOENIX README (Tech Stack Onwards)" document:

```markdown
## 🛠️ Tech Stack

* **Python** (3.9+ recommended)
* **RDFLib:** For RDF graph manipulation and parsing.
* **PySHACL:** For SHACL validation.
* **Pytest:** For running automated tests.
* Standard Python libraries (logging, dataclasses, etc.)

## 🚀 Getting Started

### Prerequisites

* Python 3.9 or higher.
* `pip` for package installation.

### Installation

1.  **Clone the repository:**
    ```bash
    git clone <your-repository-url>
    cd PHOENIX
    ```

2.  **Create and activate a virtual environment (recommended):**
    ```bash
    python -m venv .venv
    source .venv/bin/activate  # On Windows: .venv\Scripts\activate
    ```

3.  **Install dependencies:**
    The project uses a `requirements.txt` file to manage dependencies.
    ```bash
    pip install -r requirements.txt
    ```

### Configuration

*(Add any project-specific configuration steps here, e.g., environment variables, API keys if applicable, paths to ontologies, etc. For now, assuming none are strictly needed beyond code and data.)*

### Running the Framework

The main entry point for the repair process is typically through the `CoordinatorAgent`. You would need a script to:
1.  Load your data graph and shapes graph.
2.  Instantiate the `CoordinatorAgent` with these graphs.
3.  Register all specialized repair agents with the `CoordinatorAgent`.
4.  Perform SHACL validation (e.g., using `pyshacl`) to get a list of `ConstraintViolation` objects.
5.  Pass the list of violations to the `CoordinatorAgent`'s processing method (e.g., `process_violations`).
6.  Handle the returned `RepairSuggestion` objects.

**Example (Conceptual - adapt to your main script):**
```python
# main_script.py (example)
from rdflib import Graph
from pyshacl import validate # For validation
from repair_framework.coordinator_agent import CoordinatorAgent
from repair_framework.agents.datatype_agent import DatatypeAgent
from repair_framework.agents.pattern_agent import PatternAgent
# ... import other agents and your ConstraintViolation, ViolationType
from core.xpshacl_architecture import ConstraintViolation, ViolationType # Adjust path if needed

def run_phoenix(data_file_path, shapes_file_path):
    data_g = Graph().parse(data_file_path, format="turtle")
    shapes_g = Graph().parse(shapes_file_path, format="turtle")

    # 1. Perform SHACL Validation
    conforms, v_graph, v_text = validate(data_g, shacl_graph=shapes_g, inference='none')
    if conforms:
        print("No violations found!")
        return

    # 2. Convert pyshacl results to your ConstraintViolation objects
    #    This is a CRITICAL step and needs a robust parser for v_graph
    #    For example:
    #    violations_list = parse_validation_graph_to_constraint_violations(v_graph)
    #    For now, we'll use a placeholder if you don't have this parser yet.
    #    You'd need to create your ConstraintViolation objects based on the v_graph contents.
    print("Placeholder: Implement parsing of pyshacl validation graph (v_graph) to your ConstraintViolation objects.")
    violations_list = [] # Replace with actual parsed violations

    if not violations_list:
         print("No violations were parsed from the validation report to process.")
         return


    # 3. Setup Coordinator and Agents
    coordinator = CoordinatorAgent(data_graph=data_g, shapes_graph=shapes_g, conflict_resolver=None)
    
    # Register all agents
    # Ensure agents are initialized with required arguments if their __init__ changed
    agent_args = {"data_graph": data_g, "shapes_graph": shapes_g}
    coordinator.register_agent(DatatypeAgent(agent_name="DatatypeAgent", **agent_args))
    coordinator.register_agent(PatternAgent(agent_name="PatternAgent", **agent_args))
    # ... register all other agents ...

    # 4. Process Violations
    repair_suggestions = coordinator.process_violations(violations_list)

    # 5. Handle Suggestions
    print(f"\nFound {len(repair_suggestions)} repair suggestions:")
    for i, suggestion in enumerate(repair_suggestions):
        print(f"\n--- Suggestion {i+1} ---")
        print(suggestion) # Relies on your RepairSuggestion.__str__ method

if __name__ == "__main__":
    # Replace with your actual file paths
    # run_phoenix("path/to/your/data.ttl", "path/to/your/shapes.ttl")
    print("PHOENIX framework conceptual run. Please adapt with actual data and violation parsing.")
```
*(You'll need to ensure the `main_script.py` example is adapted with your actual violation parsing logic and agent initializations).*

## 🧪 Running Tests

The project uses `pytest` for automated testing. Test files are located in the `tests/` directory.

To run the tests:
1.  Ensure you have installed the development dependencies (including `pytest`) from `requirements.txt`.
2.  Navigate to the project root directory (`PHOENIX/`).
3.  Run the command:
    ```bash
    pytest
    ```

## 📂 Directory Structure

```
PHOENIX/
│   .gitignore
│   LICENSE
│   requirements.txt
│   pytest.ini
│
└───src/
│   ├───caching/                # Caching mechanisms (if any)
│   │       cache_manager.py
│   │       __init__.py
│   │
│   ├───core/                   # Core architecture, data models like ConstraintViolation
│   │       xpshacl_architecture.py
│   │       __init__.py
│   │
│   └───repair_framework/       # The main repair framework logic
│       │   coordinator_agent.py  # Top-level orchestration
│       │   manager_agent.py      # Manages specialized agents (could be part of coordinator)
│       │   suggestion_models.py  # Defines RepairSuggestion, TriplePattern
│       │   __init__.py           # Note: Your file list had __initi__.py, likely a typo for __init__.py
│       │
│       └───agents/               # Specialized repair agents
│               base_agent.py     # Abstract base class for agents
│               cardinality_agent.py
│               class_consistency_agent.py
│               datatype_agent.py
│               pattern_agent.py
│               property_pair_agent.py
│               value_range_agent.py
│               __init__.py
│
└───tests/                        # Automated tests
    └───repair_framework/
        └───agents/
            │   test_pattern_agent.py # Example test script
            │   __init__.py
            │
            └───test_data/        # Test RDF and SHACL files
                    pattern_prefix_shapes.ttl
                    pattern_prefix_data.ttl
```

## 💡 Current Agent Capabilities Summary

Based on our development discussions:

* **`DatatypeAgent`**: Handles `sh:datatype` and `sh:nodeKind`. Attempts type conversions for common XSD types, literal preservation, and offers deletion.
* **`ClassConsistencyAgent`**: Addresses `sh:class`. Adds missing `rdf:type` triples. Enhanced to heuristically suggest more specific subclasses based on existing properties.
* **`PatternAgent`**: Manages `sh:pattern` with flags. Offers deletion, heuristic truncation, case changes. Enhanced to suggest character stripping and prefix/suffix additions.
* **`ValueRangeAgent`**: Handles numeric ranges (`sh:min/max*`) and string lengths (`sh:min/maxLength`). Clamps values, adjusts by epsilon for exclusive ranges, truncates/pads strings.
* **`PropertyPairAgent`**: Handles property comparisons (`sh:equals`, `sh:disjoint`, `sh:lessThan`, etc.). `sh:equals` uses set synchronization. `sh:lessThan/OrEquals` comparison logic enhanced to support numeric, date/time, and string types.
* **`CardinalityAgent`**: (Assumed functionality) Likely handles `sh:minCount` and `sh:maxCount` violations by suggesting additions or deletions of triples to meet count requirements.

## 🗺️ Future Work / Roadmap

* **Implement `ConflictResolver`:** Develop the component responsible for resolving or ranking conflicting suggestions from different agents.
* **New Agents:**
    * `HasValueAgent`: For `sh:hasValue` and `sh:in` (list of allowed values).
    * `QualifiedValueShapeAgent`: For `sh:qualifiedValueShape` and related cardinality constraints.
    * Agents for logical constraints (`sh:and`, `sh:or`, `sh:not`, `sh:xone`).
* **Enhance Heuristics:** Improve the intelligence of existing agents.
* **Comprehensive Test Suite:** Expand test coverage for all agents and edge cases.
* **User Interface / Reporting:** Develop a way to present suggestions to users and allow them to apply fixes.
* **Performance Optimization:** For large graphs and complex shapes.
* **Full pyshacl Validation Report Parsing:** Implement a robust parser to convert `pyshacl`'s validation graph output into the project's `ConstraintViolation` objects for use in tests and the main application.

## 🤝 Contributing

Contributions are welcome! If you'd like to contribute, please follow these general steps:

1.  Fork the repository.
2.  Create a new branch for your feature or bug fix (`git checkout -b feature/your-feature-name` or `bugfix/issue-number`).
3.  Make your changes.
4.  Write or update tests for your changes.
5.  Ensure all tests pass (`pytest`).
6.  Commit your changes with a clear and descriptive commit message.
7.  Push your branch to your fork (`git push origin feature/your-feature-name`).
8.  Open a Pull Request against the `main` (or `develop`) branch of this repository.

Please ensure your code adheres to any existing coding styles and includes relevant documentation.

## 📄 License

This project is licensed under the MIT License - see the `LICENSE` file for details.
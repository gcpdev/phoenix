# PHOENIX Project

![Phoenix Logo](frontend/public/phoenix-logo.svg)

**Proposing Human-in-the-loop Ontology Enhancement through NLP-driven Interactive eXplanation**

---

## Project Status

This is a functional prototype of the PHOENIX framework, a socio-technical system designed for the interactive remediation of Knowledge Graph (KG) data quality issues. The application allows users, especially those from non-technical business domains, to validate RDF data against SHACL shapes, understand violations through plain-language explanations, and apply AI-suggested fixes with a single click.

## Core Features

*   **Explainable Validation:** Translates cryptic SHACL validation reports into clear, business-oriented explanations of data quality problems.
*   **AI-Powered Repair Suggestions:** Leverages Large Language Models (LLMs) to generate not only explanations but also actionable suggestions and formal SPARQL queries to fix violations.
*   **Interactive Remediation UI:** A user-friendly interface where users can:
    *   Upload or paste their RDF data and SHACL shapes.
    *   Review violations in a clear, card-based layout.
    *   Apply fixes for missing values.
    *   Correct datatype mismatches.
    *   Fix formatting errors with guided, pattern-aware inputs.
    *   Resolve "Too many values" violations by selecting which values to keep from a dropdown or checklist.
*   **Focused Verification Engine (VEE):** A safety-net that performs a "dry run" of every repair. It validates the proposed fix against the specific record being changed, ensuring the fix is correct without being blocked by other, unrelated errors in the dataset.
*   **Learning from Feedback:** The system records all user interactions (accepting, rejecting, or editing fixes) into a persistent Violation Knowledge Graph. This historical data is then used to augment future prompts to the AI, improving the quality of its suggestions over time.
*   **Configurable Backend:** A settings panel allows users to securely provide their own API keys for different LLM providers (OpenAI, Gemini, Anthropic) and select the model they wish to use. Changes can be applied with a one-click server restart triggered from the UI.

## Getting Started

### Prerequisites

*   Python 3.10+
*   Node.js and npm

### Backend Setup

1.  **Navigate to the project root:**
    ```bash
    cd D:\dev\phoenix
    ```

2.  **Install Python dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configure Settings (First Time):**
    *   The application is configured via a `.env` file in the `src` directory. You can create this file manually, but it's easier to let the application do it for you.
    *   Start the backend for the first time. It will create the `.env` file if it doesn't exist.
    *   Open the frontend (see below), click the **Settings** icon, and enter your desired AI model and API keys.

4.  **Run the Backend Server:**
    *   Navigate to the `src` directory:
        ```bash
        cd src
        ```
    *   Run the Flask application:
        ```bash
        python api.py
        ```
    *   The backend will be available at `http://127.0.0.1:5000`.

5.  **Running in DEBUG Mode (Optional):**
    To see detailed performance logs and debugging information, set the `FLASK_LOG_LEVEL` environment variable before starting the server.
    *   **PowerShell:** `$env:FLASK_LOG_LEVEL="DEBUG"; python api.py`
    *   **CMD:** `set FLASK_LOG_LEVEL=DEBUG && python api.py`
    *   **Linux/macOS:** `FLASK_LOG_LEVEL=DEBUG python api.py`

### Frontend Setup

1.  **Navigate to the frontend directory:**
    ```bash
    cd D:\dev\phoenix\frontend
    ```

2.  **Install Node.js dependencies:**
    ```bash
    npm install
    ```

3.  **Run the Development Server:**
    ```bash
    npm run dev
    ```
    *   The frontend will be available at `http://localhost:8080` (or another port if 8080 is in use).

## How to Use the Application

1.  Open the application in your browser.
2.  Use the **Settings** panel to configure your API keys and desired model. Restart the backend when prompted.
3.  Load your data and shapes by pasting the content into the text areas or by uploading files. You can also use the "Load Sample Data" button to test with a pre-configured example.
4.  Click **"Validate Data Quality"**.
5.  Review the summary of violations in the accordion. Click on a row to scroll to the detailed card for that violation.
6.  For each violation card, review the explanation and suggested fix.
7.  Use the interactive controls (e.g., text inputs, dropdowns) to provide the correct data.
8.  Click **"Accept Fix"**. The system will verify the fix and, if successful, mark the violation as resolved and update the data in the text area.
9.  Once all violations are addressed, you can copy the corrected data from the text area.

## Technology Stack

*   **Backend:**
    *   Python, Flask
    *   `rdflib` for RDF graph manipulation
    *   `pyshacl` for SHACL validation
    *   `openai` library for LLM interaction
    *   `python-dotenv` for configuration management
*   **Frontend:**
    *   React, TypeScript, Vite
    *   `tailwindcss` for styling
    *   `shadcn/ui` for the component library
    *   `tanstack/react-query` for server state management

## Roadmap

*   Full integration with version control systems like Git to allow for branch-based validation and pull request integration.
*   Advanced analysis of user feedback to automatically rank or prioritize different repair strategies.
*   Batch processing and non-interactive modes for use in automated CI/CD pipelines.
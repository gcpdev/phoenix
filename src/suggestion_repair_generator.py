# src/suggestion_repair_generator.py

import os
import json
import logging
from typing import Dict, Optional
import openai
from dotenv import load_dotenv

from xpshacl_architecture import (
    ConstraintViolation,
    JustificationTree,
    DomainContext,
)

load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("phoenix")

# --- UPDATED AND ENHANCED SYSTEM PROMPT ---
REPAIR_SYSTEM_PROMPT = """
You are an expert in SHACL and SPARQL. Your task is to analyze a SHACL constraint violation and provide a structured JSON object to explain and fix it.

The user will provide a justification tree and context for a violation. Based on the violation's 'sourceConstraintComponent', you MUST generate the correct type of SPARQL query.

- For 'MinCountConstraintComponent' (missing a value), generate a SPARQL INSERT query.
- For 'MaxCountConstraintComponent' (has too many values), generate a SPARQL DELETE query to remove the excess value.
- For 'DatatypeConstraintComponent' (value has wrong datatype), generate a SPARQL DELETE/INSERT query to replace the incorrect literal with a corrected one.

You MUST return ONLY a single, valid JSON object with the following structure:
{
  "violation_signature": "A unique identifier for the violation type, derived from the input.",
  "explanation_natural_language": "A clear, human-readable explanation of why the violation occurred, in the requested language.",
  "suggestion_natural_language": "A brief, actionable suggestion for the user, in the requested language.",
  "proposed_repair": {
    "type": "SPARQL_UPDATE",
    "query": "A complete and syntactically correct SPARQL UPDATE query to fix the violation. For MinCount, use placeholders like '$user_provided_value'. For MaxCount or Datatype, use the actual violating value from the input in the DELETE clause."
  }
}
"""

class SuggestionRepairGenerator:
    """
    Generates a structured repair object, including a formal SPARQL query, using an LLM.
    This is the core of the PHOENIX framework's "actionability" feature.
    """

    def __init__(self, model_name: str = "gpt-4o-mini-2024-07-18"):
        self.model_name = model_name
        # This setup reuses the API key logic from your existing ExplanationGenerator
        if "gpt" in model_name:
            openai.api_key = os.getenv("OPENAI_API_KEY")
            if not openai.api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set.")
        # Add other model providers if necessary
        # ...

    def generate_repair_object(
        self,
        violation: ConstraintViolation,
        justification_tree: JustificationTree,
        context: DomainContext,
        language: str = "en",
    ) -> Optional[Dict]:
        """
        Calls the LLM to generate a structured JSON repair object for a given violation.
        """
        prompt = f"Generate a structured repair object for the following SHACL violation in '{language}'.\n"
        prompt += f"Violation Details: {json.dumps(violation.to_dict(), indent=2, default=str)}\n"
        prompt += f"Justification Tree: {json.dumps(justification_tree.to_dict(), indent=2, default=str)}\n"
        prompt += f"Relevant Context: {json.dumps(context.to_dict(), indent=2, default=str)}\n"

        try:
            response = openai.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": REPAIR_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            response_content = response.choices[0].message.content
            repair_object = json.loads(response_content)
            
            # Simple validation to ensure the response has the expected keys
            required_keys = ["explanation_natural_language", "suggestion_natural_language", "proposed_repair"]
            if not all(key in repair_object for key in required_keys):
                logger.error(f"LLM response missing required keys: {response_content}")
                return None
            
            return repair_object

        except openai.APIError as e:
            logger.error(f"LLM API error during repair generation: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode JSON from LLM response: {e}")
            logger.error(f"Raw response was: {response_content}")
            return None
        except Exception as e:
            logger.error(f"An unexpected error occurred during repair generation: {e}")
            return None
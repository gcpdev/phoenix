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

# The crucial new prompt that instructs the LLM to return a structured JSON repair object.
REPAIR_SYSTEM_PROMPT = """
You are an expert in SHACL and SPARQL. Your task is to analyze a SHACL constraint violation and provide a structured JSON object to explain and fix it.

The user will provide a justification tree and context for a violation. Based on this, you MUST return ONLY a single, valid JSON object with the following structure:
{
  "violation_signature": "A unique identifier for the violation type, derived from the input.",
  "explanation_natural_language": "A clear, human-readable explanation of why the violation occurred, in the requested language.",
  "suggestion_natural_language": "A brief, actionable suggestion for the user, in the requested language.",
  "proposed_repair": {
    "type": "SPARQL_UPDATE",
    "query": "A complete and syntactically correct SPARQL UPDATE query to fix the violation. Use placeholders like '$user_provided_value' if user input is needed for a literal value."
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
        elif "gemini" in model_name:
            openai.api_key = os.getenv("GEMINI_API_KEY")
            if not openai.api_key:
                raise ValueError("GEMINI_API_KEY environment variable not set.")
        elif "claude" in model_name:
            openai.api_key = os.getenv("ANTHROPIC_API_KEY")
            if not openai.api_key:
                raise ValueError("ANTHROPIC_API_KEY environment variable not set.")


    def generate_repair_object(
        self,
        violation: ConstraintViolation,
        justification_tree: JustificationTree,
        context: DomainContext,
        language: str = "en",
    ) -> Optional[Dict]:
        """
        Calls the LLM to generate a structured JSON repair object for a given violation.

        Args:
            violation: The constraint violation to be repaired.
            justification_tree: The logical explanation of the violation.
            context: The domain context surrounding the violation.
            language: The desired language for the textual explanations (ISO 639-1).

        Returns:
            A dictionary matching the structured repair object format, or None if an error occurs.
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
                # Enforce JSON output from compatible models
                response_format={"type": "json_object"},
            )
            response_content = response.choices[0].message.content
            repair_object = json.loads(response_content)
            
            # TODO: Add validation logic here to ensure the received JSON matches the expected schema
            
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
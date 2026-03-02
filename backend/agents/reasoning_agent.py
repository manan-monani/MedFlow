"""
Reasoning Agent — Agent 2 in the MedFlow pipeline.
Analyzes SOAP notes to generate differential diagnoses using MedGemma.
"""

import json
import logging
from pathlib import Path
from schemas.diagnosis import Diagnosis, DiagnosisList, Severity
from schemas.soap_note import SOAPNote
from models.medgemma_client import get_medgemma_client

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "reasoning_system.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")


async def run_reasoning_agent(soap_note: SOAPNote) -> DiagnosisList:
    """
    Generate differential diagnoses from a SOAP note.

    Args:
        soap_note: Structured SOAP note from the Scribe Agent

    Returns:
        DiagnosisList with primary diagnosis and differentials
    """
    logger.info("Reasoning Agent: Analyzing SOAP note for differential diagnosis")

    client = get_medgemma_client()

    user_prompt = f"""
SOAP Note to Analyze:
---
Subjective: {soap_note.subjective.content}

Objective: {soap_note.objective.content}

Assessment: {soap_note.assessment.content}

Plan: {soap_note.plan.content}

Summary: {soap_note.summary}
---

Generate a differential diagnosis list with clinical reasoning.
"""

    try:
        result = await client.generate_structured(
            prompt=user_prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        # Parse primary diagnosis
        primary_data = result.get("primary_diagnosis", {})
        primary = Diagnosis(
            condition=primary_data.get("condition", "Unknown"),
            icd10_code=primary_data.get("icd10_code", ""),
            confidence=primary_data.get("confidence", 0.0),
            severity=_parse_severity(primary_data.get("severity", "moderate")),
            reasoning=primary_data.get("reasoning", ""),
            recommended_tests=primary_data.get("recommended_tests", []),
            red_flags=primary_data.get("red_flags", []),
        )

        # Parse differentials
        differentials = []
        for diff_data in result.get("differentials", []):
            diff = Diagnosis(
                condition=diff_data.get("condition", "Unknown"),
                icd10_code=diff_data.get("icd10_code", ""),
                confidence=diff_data.get("confidence", 0.0),
                severity=_parse_severity(diff_data.get("severity", "moderate")),
                reasoning=diff_data.get("reasoning", ""),
                recommended_tests=diff_data.get("recommended_tests", []),
                red_flags=diff_data.get("red_flags", []),
            )
            differentials.append(diff)

        diagnosis_list = DiagnosisList(
            primary_diagnosis=primary,
            differentials=differentials,
            clinical_notes=result.get("clinical_notes", ""),
            raw_response=json.dumps(result),
        )

        logger.info(f"Reasoning Agent: Primary diagnosis = {primary.condition} ({primary.confidence:.0%})")
        return diagnosis_list

    except Exception as e:
        logger.error(f"Reasoning Agent error: {e}")
        return DiagnosisList(
            clinical_notes=f"Error generating diagnosis: {str(e)}",
            raw_response=str(e),
        )


def _parse_severity(value: str) -> Severity:
    """Safely parse severity string to enum."""
    try:
        return Severity(value.lower())
    except ValueError:
        return Severity.MODERATE

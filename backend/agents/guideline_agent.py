"""
Guideline Agent — Agent 3 in the MedFlow pipeline.
Verifies treatment plans against clinical guidelines using MedGemma.
"""

import json
import logging
from pathlib import Path
from schemas.diagnosis import GuidelineCheck, GuidelineResult, GuidelineStatus, DiagnosisList
from schemas.soap_note import SOAPNote
from models.medgemma_client import get_medgemma_client

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "guideline_system.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")


async def run_guideline_agent(
    soap_note: SOAPNote,
    diagnoses: DiagnosisList,
) -> GuidelineCheck:
    """
    Verify treatment plan against clinical guidelines.

    Args:
        soap_note: Structured SOAP note
        diagnoses: Differential diagnoses from the Reasoning Agent

    Returns:
        GuidelineCheck with adherence results
    """
    logger.info("Guideline Agent: Checking plan against clinical guidelines")

    client = get_medgemma_client()

    primary_dx = diagnoses.primary_diagnosis.condition if diagnoses.primary_diagnosis else "Unknown"

    user_prompt = f"""
Diagnosis: {primary_dx}

Treatment Plan (from SOAP note):
---
Plan: {soap_note.plan.content}
Assessment: {soap_note.assessment.content}
---

Patient Context:
- Subjective: {soap_note.subjective.content}
- Objective: {soap_note.objective.content}

Additional diagnoses considered: {', '.join(d.condition for d in diagnoses.differentials)}

Verify this treatment plan against relevant clinical guidelines. Check for adherence, missing steps, and contraindications.
"""

    try:
        result = await client.generate_structured(
            prompt=user_prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        # Parse results
        guideline_results = []
        for item in result.get("results", []):
            gr = GuidelineResult(
                guideline_name=item.get("guideline_name", "Unknown"),
                status=_parse_status(item.get("status", "review_needed")),
                finding=item.get("finding", ""),
                recommendation=item.get("recommendation", ""),
                source=item.get("source", ""),
            )
            guideline_results.append(gr)

        check = GuidelineCheck(
            results=guideline_results,
            overall_status=_parse_status(result.get("overall_status", "review_needed")),
            contraindications=result.get("contraindications", []),
            missing_steps=result.get("missing_steps", []),
            raw_response=json.dumps(result),
        )

        logger.info(f"Guideline Agent: {check.overall_status.value} — {len(guideline_results)} guidelines checked")
        return check

    except Exception as e:
        logger.error(f"Guideline Agent error: {e}")
        return GuidelineCheck(
            overall_status=GuidelineStatus.REVIEW_NEEDED,
            raw_response=str(e),
        )


def _parse_status(value: str) -> GuidelineStatus:
    """Safely parse guideline status string to enum."""
    mapping = {
        "adherent": GuidelineStatus.ADHERENT,
        "partial": GuidelineStatus.PARTIAL,
        "non_adherent": GuidelineStatus.NON_ADHERENT,
        "review_needed": GuidelineStatus.REVIEW_NEEDED,
    }
    return mapping.get(value.lower(), GuidelineStatus.REVIEW_NEEDED)

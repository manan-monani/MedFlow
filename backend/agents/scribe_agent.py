"""
Scribe Agent — Agent 1 in the MedFlow pipeline.
Converts raw doctor-patient transcripts into structured SOAP notes using MedGemma.
"""

import json
import logging
from pathlib import Path
from schemas.soap_note import SOAPNote, SOAPSection
from models.medgemma_client import get_medgemma_client

logger = logging.getLogger(__name__)

# Load system prompt
PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "scribe_system.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")


async def run_scribe_agent(transcript: str, chief_complaint: str = "") -> SOAPNote:
    """
    Generate a SOAP note from a clinical transcript.

    Args:
        transcript: Raw text of doctor-patient conversation
        chief_complaint: Initial chief complaint if available

    Returns:
        SOAPNote with structured sections
    """
    logger.info(f"Scribe Agent: Processing transcript ({len(transcript)} chars)")

    client = get_medgemma_client()

    user_prompt = f"""
Clinical Transcript:
---
{transcript}
---
"""
    if chief_complaint:
        user_prompt += f"\nChief Complaint: {chief_complaint}\n"

    user_prompt += "\nGenerate a structured SOAP note from this transcript."

    try:
        result = await client.generate_structured(
            prompt=user_prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        # Parse into SOAPNote schema
        soap = SOAPNote(
            subjective=SOAPSection(
                content=result.get("subjective", {}).get("content", "Not documented"),
                confidence=result.get("subjective", {}).get("confidence", 0.0),
            ),
            objective=SOAPSection(
                content=result.get("objective", {}).get("content", "Not documented"),
                confidence=result.get("objective", {}).get("confidence", 0.0),
            ),
            assessment=SOAPSection(
                content=result.get("assessment", {}).get("content", "Not documented"),
                confidence=result.get("assessment", {}).get("confidence", 0.0),
            ),
            plan=SOAPSection(
                content=result.get("plan", {}).get("content", "Not documented"),
                confidence=result.get("plan", {}).get("confidence", 0.0),
            ),
            summary=result.get("summary", ""),
            raw_response=json.dumps(result),
        )

        logger.info(f"Scribe Agent: SOAP note generated — {soap.summary}")
        return soap

    except Exception as e:
        logger.error(f"Scribe Agent error: {e}")
        return SOAPNote(
            summary=f"Error generating SOAP note: {str(e)}",
            raw_response=str(e),
        )

"""
Imaging Agent — Agent 4 in the MedFlow pipeline.
Analyzes medical images using CXR Foundation + MedSigLIP + MedGemma interpretation.
This is the novel multi-model fusion component.
"""

import json
import logging
import base64
from pathlib import Path
from schemas.imaging import ImagingResult, Finding, ImagingModality
from models.cxr_client import get_cxr_client
from models.medsiglip_client import get_medsiglip_client
from models.medgemma_client import get_medgemma_client

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "imaging_system.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")


async def run_imaging_agent(
    image_base64: str,
    modality: str = "chest_xray",
    clinical_context: str = "",
) -> ImagingResult:
    """
    Analyze a medical image using multiple HAI-DEF models.

    Pipeline:
    1. CXR Foundation → embeddings + classification
    2. MedSigLIP → zero-shot classification with clinical labels
    3. MedGemma → natural language interpretation of combined results

    Args:
        image_base64: Base64-encoded image
        modality: Imaging modality (chest_xray, dermatology, etc.)
        clinical_context: Patient context for correlation

    Returns:
        ImagingResult with findings, impression, and recommendations
    """
    logger.info(f"Imaging Agent: Analyzing {modality} image")

    image_bytes = base64.b64decode(image_base64)
    imaging_modality = ImagingModality(modality) if modality in ImagingModality.__members__.values() else ImagingModality.CHEST_XRAY

    # Step 1: CXR Foundation classification (for chest X-rays)
    cxr_results = []
    if modality == "chest_xray":
        try:
            cxr_client = get_cxr_client()
            cxr_results = await cxr_client.classify(image_bytes)
            logger.info(f"CXR Foundation: {len(cxr_results)} findings")
        except Exception as e:
            logger.warning(f"CXR Foundation unavailable: {e}")

    # Step 2: MedSigLIP zero-shot classification
    siglip_results = []
    try:
        siglip_client = get_medsiglip_client()
        siglip_results = await siglip_client.zero_shot_classify(
            image_bytes=image_bytes,
            modality=modality,
        )
        logger.info(f"MedSigLIP: {len(siglip_results)} classifications")
    except Exception as e:
        logger.warning(f"MedSigLIP unavailable: {e}")

    # Step 3: MedGemma interpretation of combined results
    medgemma_client = get_medgemma_client()

    interpretation_prompt = f"""
Medical Image Analysis Results:
---
Modality: {modality}

CXR Foundation Results:
{json.dumps(cxr_results, indent=2) if cxr_results else "Not available"}

MedSigLIP Zero-Shot Classification:
{json.dumps(siglip_results, indent=2) if siglip_results else "Not available"}

Clinical Context:
{clinical_context if clinical_context else "No additional context provided"}
---

Interpret these AI classification results and provide a clinical assessment.
"""

    try:
        result = await medgemma_client.generate_structured(
            prompt=interpretation_prompt,
            system_prompt=SYSTEM_PROMPT,
        )

        # Parse findings
        findings = []
        for f in result.get("findings", []):
            findings.append(Finding(
                finding=f.get("finding", ""),
                confidence=f.get("confidence", 0.0),
                location=f.get("location", ""),
                severity=f.get("severity", "unknown"),
            ))

        # If no parsed findings but we have raw model results, create findings from them
        if not findings and siglip_results:
            for r in siglip_results[:5]:  # Top 5
                if r["score"] > 0.1:
                    findings.append(Finding(
                        finding=r["label"],
                        confidence=r["score"],
                    ))

        imaging_result = ImagingResult(
            modality=imaging_modality,
            findings=findings,
            impression=result.get("impression", "Unable to generate impression"),
            recommendations=result.get("recommendations", []),
            model_used="CXR Foundation + MedSigLIP + MedGemma 4B",
            raw_response=json.dumps(result),
        )

        logger.info(f"Imaging Agent: {len(findings)} findings, impression generated")
        return imaging_result

    except Exception as e:
        logger.error(f"Imaging Agent error: {e}")
        return ImagingResult(
            modality=imaging_modality,
            impression=f"Error analyzing image: {str(e)}",
            model_used="error",
            raw_response=str(e),
        )

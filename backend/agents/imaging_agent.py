"""
Imaging Agent — Agent 4 in the MedFlow pipeline.
Analyzes medical images using CXR Foundation + MedSigLIP + MedGemma interpretation.
Also handles HeAR respiratory audio analysis when lung audio is provided.
This is the novel multi-model fusion component (5 HAI-DEF models).
"""

import json
import logging
import base64
from pathlib import Path
from schemas.imaging import ImagingResult, Finding, ImagingModality, HearResult, HearClassification
from models.cxr_client import get_cxr_client
from models.medsiglip_client import get_medsiglip_client
from models.medgemma_client import get_medgemma_client
from models.hear_client import get_hear_client
from config import get_settings

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "imaging_system.txt"
SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8")


async def run_imaging_agent(
    image_base64: str = None,
    modality: str = "chest_xray",
    clinical_context: str = "",
    audio_base64: str = None,
) -> ImagingResult:
    """
    Analyze a medical image and/or lung audio using multiple HAI-DEF models.

    Pipeline:
    1. CXR Foundation → embeddings + classification (if image)
    2. MedSigLIP → zero-shot classification with clinical labels (if image)
    3. HeAR → respiratory audio embedding + classification (if audio)
    4. MedGemma → natural language interpretation of ALL combined results

    Args:
        image_base64: Base64-encoded image (optional)
        modality: Imaging modality (chest_xray, dermatology, etc.)
        clinical_context: Patient context for correlation
        audio_base64: Base64-encoded lung audio WAV (optional)

    Returns:
        ImagingResult with findings, impression, recommendations, and HeAR result
    """
    logger.info(f"Imaging Agent: Analyzing {modality} (image={'yes' if image_base64 else 'no'}, audio={'yes' if audio_base64 else 'no'})")

    imaging_modality = ImagingModality(modality) if modality in ImagingModality.__members__.values() else ImagingModality.CHEST_XRAY
    models_used = []

    # Step 1: CXR Foundation classification (for chest X-rays)
    cxr_results = []
    if image_base64 and modality == "chest_xray":
        try:
            image_bytes = base64.b64decode(image_base64)
            cxr_client = get_cxr_client()
            cxr_results = await cxr_client.classify(image_bytes)
            if cxr_results:
                models_used.append("CXR Foundation")
            logger.info(f"CXR Foundation: {len(cxr_results)} findings")
        except Exception as e:
            logger.warning(f"CXR Foundation unavailable: {e}")

    # Step 2: MedSigLIP zero-shot classification
    siglip_results = []
    if image_base64:
        try:
            image_bytes = base64.b64decode(image_base64)
            siglip_client = get_medsiglip_client()
            siglip_results = await siglip_client.zero_shot_classify(
                image_bytes=image_bytes,
                modality=modality,
            )
            if siglip_results:
                models_used.append("MedSigLIP")
            logger.info(f"MedSigLIP: {len(siglip_results)} classifications")
        except Exception as e:
            logger.warning(f"MedSigLIP unavailable: {e}")

    # Step 3: HeAR respiratory audio analysis
    hear_result = None
    settings = get_settings()
    if audio_base64 and settings.ENABLE_HEAR:
        try:
            hear_client = get_hear_client()
            audio_bytes = base64.b64decode(audio_base64)
            hear_data = await hear_client.classify(audio_bytes)
            if hear_data:
                classifications = [
                    HearClassification(label=c["label"], score=c["score"])
                    for c in hear_data.get("classifications", [])
                ]
                primary = hear_data.get("primary_finding", "")
                hear_result = HearResult(
                    classifications=classifications,
                    primary_finding=primary,
                    confidence=classifications[0].score if classifications else 0.0,
                    model_used="HeAR",
                )
                models_used.append("HeAR")
                logger.info(f"HeAR: primary={primary}")
        except Exception as e:
            logger.warning(f"HeAR unavailable: {e}")

    # Step 4: MedGemma interpretation of combined results
    medgemma_client = get_medgemma_client()
    models_used.append("MedGemma 4B")

    hear_section = ""
    if hear_result:
        hear_section = f"""
HeAR Respiratory Audio Analysis:
Primary Finding: {hear_result.primary_finding} (confidence: {hear_result.confidence:.2f})
Classifications: {json.dumps([{"label": c.label, "score": c.score} for c in hear_result.classifications], indent=2)}
"""

    interpretation_prompt = f"""
Medical Image/Audio Analysis Results:
---
Modality: {modality}

CXR Foundation Results:
{json.dumps(cxr_results, indent=2) if cxr_results else "Not available (no image or model unavailable)"}

MedSigLIP Zero-Shot Classification:
{json.dumps(siglip_results, indent=2) if siglip_results else "Not available (no image or model unavailable)"}
{hear_section}
Clinical Context:
{clinical_context if clinical_context else "No additional context provided"}
---

Interpret these AI classification results and provide a clinical assessment.
Include respiratory/lung audio findings in your assessment if HeAR results are available.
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

        # Add HeAR finding if present and no image findings exist
        if not findings and hear_result and hear_result.primary_finding:
            findings.append(Finding(
                finding=f"Respiratory: {hear_result.primary_finding}",
                confidence=hear_result.confidence,
                location="Lungs",
                severity="moderate" if hear_result.primary_finding != "normal_breathing" else "normal",
            ))

        imaging_result = ImagingResult(
            modality=imaging_modality,
            findings=findings,
            impression=result.get("impression", "Unable to generate impression"),
            recommendations=result.get("recommendations", []),
            model_used=" + ".join(models_used),
            raw_response=json.dumps(result),
            hear_result=hear_result,
        )

        logger.info(f"Imaging Agent: {len(findings)} findings, impression generated")
        return imaging_result

    except Exception as e:
        logger.error(f"Imaging Agent error: {e}")
        return ImagingResult(
            modality=imaging_modality,
            impression=f"Error analyzing image/audio: {str(e)}",
            model_used="error",
            raw_response=str(e),
            hear_result=hear_result,
        )

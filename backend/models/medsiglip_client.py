"""
MedSigLIP API Client
Connects to Google's MedSigLIP model for medical image-text understanding.
Enables zero-shot classification across radiology, dermatology, pathology.
"""

import logging
import base64
from typing import Optional
from huggingface_hub import AsyncInferenceClient
from config import get_settings

logger = logging.getLogger(__name__)

# Common clinical labels for zero-shot classification by modality
CHEST_XRAY_LABELS = [
    "normal chest x-ray",
    "pneumonia",
    "pleural effusion",
    "cardiomegaly",
    "pulmonary edema",
    "atelectasis",
    "pneumothorax",
    "consolidation",
    "lung nodule",
    "fracture",
]

DERMATOLOGY_LABELS = [
    "normal skin",
    "melanoma",
    "basal cell carcinoma",
    "dermatitis",
    "psoriasis",
    "acne",
    "rash",
    "eczema",
]


class MedSigLIPClient:
    """
    Client for Google's MedSigLIP model.
    Fine-tuned SigLIP for medical image-text matching.
    Supports zero-shot classification across multiple imaging modalities.
    """

    def __init__(self):
        settings = get_settings()
        self.model_id = settings.MEDSIGLIP_MODEL_ID
        self.enabled = settings.ENABLE_IMAGING
        endpoint = settings.MEDSIGLIP_ENDPOINT or None

        if self.enabled:
            self.client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            logger.info(f"MedSigLIP client initialized: {self.model_id}")
        else:
            self.client = None
            logger.info("MedSigLIP disabled")

    async def zero_shot_classify(
        self,
        image_bytes: bytes,
        candidate_labels: list[str] = None,
        modality: str = "chest_xray",
    ) -> list[dict]:
        """
        Perform zero-shot classification on a medical image.

        Args:
            image_bytes: Raw image bytes
            candidate_labels: Custom labels to classify against
            modality: Image type for default label selection

        Returns:
            List of dicts with 'label' and 'score', sorted by score descending
        """
        if not self.enabled or self.client is None:
            return []

        # Select appropriate labels
        if candidate_labels is None:
            if modality == "dermatology":
                candidate_labels = DERMATOLOGY_LABELS
            else:
                candidate_labels = CHEST_XRAY_LABELS

        try:
            results = await self.client.zero_shot_image_classification(
                image_bytes,
                candidate_labels=candidate_labels,
            )
            classifications = sorted(
                [{"label": r.label, "score": round(r.score, 4)} for r in results],
                key=lambda x: x["score"],
                reverse=True,
            )
            logger.info(f"MedSigLIP classification: top={classifications[0] if classifications else 'none'}")
            return classifications

        except Exception as e:
            logger.error(f"MedSigLIP classification error: {e}")
            return []

    async def zero_shot_classify_base64(
        self,
        image_base64: str,
        candidate_labels: list[str] = None,
        modality: str = "chest_xray",
    ) -> list[dict]:
        """Classify from base64-encoded image."""
        image_bytes = base64.b64decode(image_base64)
        return await self.zero_shot_classify(image_bytes, candidate_labels, modality)


# Singleton
_client: Optional[MedSigLIPClient] = None


def get_medsiglip_client() -> MedSigLIPClient:
    """Get or create the MedSigLIP client singleton."""
    global _client
    if _client is None:
        _client = MedSigLIPClient()
    return _client

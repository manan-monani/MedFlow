"""
MedSigLIP API Client
Connects to Google's MedSigLIP model for medical image-text understanding.
Supports HuggingFace (dev) and Vertex AI Model Garden (production).
"""

import logging
import base64
from typing import Optional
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
        self.backend = settings.MODEL_BACKEND

        if not self.enabled:
            self.hf_client = None
            self.vertex_client = None
            logger.info("MedSigLIP disabled")
            return

        self.sagemaker_client = None
        self.vertex_client = None
        self.hf_client = None

        if self.backend == "sagemaker":
            from models.sagemaker_client import SageMakerClient
            self.sagemaker_client = SageMakerClient(settings.SAGEMAKER_MEDSIGLIP_ENDPOINT)
            logger.info(f"MedSigLIP client initialized: SageMaker (endpoint={settings.SAGEMAKER_MEDSIGLIP_ENDPOINT})")
        elif self.backend == "vertex_ai":
            from models.vertex_ai_base import VertexAIClient
            self.vertex_client = VertexAIClient()
            self.vertex_endpoint_id = settings.VERTEX_MEDSIGLIP_ENDPOINT_ID
            logger.info(f"MedSigLIP client initialized: Vertex AI (endpoint={self.vertex_endpoint_id})")
        else:
            from huggingface_hub import AsyncInferenceClient
            endpoint = settings.MEDSIGLIP_ENDPOINT or None
            self.hf_client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            logger.info(f"MedSigLIP client initialized: {self.model_id}")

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
        if not self.enabled or (self.hf_client is None and self.vertex_client is None and self.sagemaker_client is None):
            return []

        # Select appropriate labels
        if candidate_labels is None:
            if modality == "dermatology":
                candidate_labels = DERMATOLOGY_LABELS
            else:
                candidate_labels = CHEST_XRAY_LABELS

        try:
            if self.sagemaker_client:
                image_b64 = base64.b64encode(image_bytes).decode("utf-8")
                result = await self.sagemaker_client.invoke_async({
                    "image_bytes": {"b64": image_b64},
                    "candidate_labels": candidate_labels,
                })
                classifications = []
                preds = result if isinstance(result, list) else result.get("predictions", [])
                for pred in preds:
                    if isinstance(pred, dict):
                        classifications.append({
                            "label": pred.get("label", "unknown"),
                            "score": round(pred.get("score", 0.0), 4),
                        })
                classifications.sort(key=lambda x: x["score"], reverse=True)
                logger.info(f"MedSigLIP classification (SageMaker): top={classifications[0] if classifications else 'none'}")
                return classifications
            elif self.vertex_client:
                image_b64 = base64.b64encode(image_bytes).decode("utf-8")
                result = await self.vertex_client.predict(
                    endpoint_id=self.vertex_endpoint_id,
                    instances=[{
                        "image_bytes": {"b64": image_b64},
                        "candidate_labels": candidate_labels,
                    }],
                )
                predictions = result.get("predictions", [])
                classifications = []
                for pred in predictions:
                    if isinstance(pred, dict):
                        classifications.append({
                            "label": pred.get("label", "unknown"),
                            "score": round(pred.get("score", 0.0), 4),
                        })
                classifications.sort(key=lambda x: x["score"], reverse=True)
                logger.info(f"MedSigLIP classification (Vertex AI): top={classifications[0] if classifications else 'none'}")
                return classifications
            else:
                results = await self.hf_client.zero_shot_image_classification(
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

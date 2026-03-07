"""
CXR Foundation API Client
Connects to Google's CXR Foundation model for chest X-ray analysis.
Supports HuggingFace (dev) and Vertex AI Model Garden (production).
"""

import logging
import base64
from typing import Optional
from config import get_settings

logger = logging.getLogger(__name__)


class CXRClient:
    """
    Client for Google's CXR Foundation model.
    Pre-trained on 800K+ chest X-rays using EfficientNet-L2.
    Generates embeddings that can be used for classification and similarity search.
    """

    def __init__(self):
        settings = get_settings()
        self.model_id = settings.CXR_MODEL_ID
        self.enabled = settings.ENABLE_IMAGING
        self.backend = settings.MODEL_BACKEND

        if not self.enabled:
            self.hf_client = None
            self.vertex_client = None
            logger.info("CXR Foundation disabled")
            return

        self.sagemaker_client = None
        self.vertex_client = None
        self.hf_client = None

        if self.backend == "sagemaker":
            from models.sagemaker_client import SageMakerClient
            self.sagemaker_client = SageMakerClient(settings.SAGEMAKER_CXR_ENDPOINT)
            logger.info(f"CXR Foundation client initialized: SageMaker (endpoint={settings.SAGEMAKER_CXR_ENDPOINT})")
        elif self.backend == "vertex_ai":
            from models.vertex_ai_base import VertexAIClient
            self.vertex_client = VertexAIClient()
            self.vertex_endpoint_id = settings.VERTEX_CXR_ENDPOINT_ID
            logger.info(f"CXR Foundation client initialized: Vertex AI (endpoint={self.vertex_endpoint_id})")
        else:
            from huggingface_hub import AsyncInferenceClient
            endpoint = settings.CXR_ENDPOINT or None
            self.hf_client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            logger.info(f"CXR Foundation client initialized: {self.model_id}")

    async def get_embeddings(self, image_bytes: bytes) -> Optional[list[float]]:
        """
        Extract feature embeddings from a chest X-ray image.

        Args:
            image_bytes: Raw image bytes (PNG, JPEG, DICOM)

        Returns:
            List of float embeddings, or None if extraction fails
        """
        if not self.enabled or (self.hf_client is None and self.vertex_client is None and self.sagemaker_client is None):
            logger.warning("CXR Foundation not enabled")
            return None

        try:
            if self.sagemaker_client:
                image_b64 = base64.b64encode(image_bytes).decode("utf-8")
                result = await self.sagemaker_client.feature_extraction(
                    {"image_bytes": {"b64": image_b64}}
                )
                if isinstance(result, list) and len(result) > 0:
                    embeddings = result[0] if isinstance(result[0], list) else result
                    logger.info(f"CXR embeddings extracted (SageMaker): {len(embeddings)} dimensions")
                    return embeddings
                return None
            elif self.vertex_client:
                image_b64 = base64.b64encode(image_bytes).decode("utf-8")
                result = await self.vertex_client.predict(
                    endpoint_id=self.vertex_endpoint_id,
                    instances=[{"image_bytes": {"b64": image_b64}}],
                )
                predictions = result.get("predictions", [])
                embeddings = predictions[0] if predictions else None
                if embeddings and isinstance(embeddings, list):
                    logger.info(f"CXR embeddings extracted (Vertex AI): {len(embeddings)} dimensions")
                    return embeddings
                return None
            else:
                # Use feature extraction pipeline
                result = await self.hf_client.feature_extraction(image_bytes)
                if isinstance(result, list):
                    # Flatten if nested
                    if isinstance(result[0], list):
                        embeddings = result[0]
                    else:
                        embeddings = result
                    logger.info(f"CXR embeddings extracted: {len(embeddings)} dimensions")
                    return embeddings
                return None

        except Exception as e:
            logger.error(f"CXR Foundation error: {e}")
            return None

    async def classify(self, image_bytes: bytes) -> list[dict]:
        """
        Classify a chest X-ray image into common findings.

        Args:
            image_bytes: Raw image bytes

        Returns:
            List of dicts with 'label' and 'score'
        """
        if not self.enabled or (self.hf_client is None and self.vertex_client is None and self.sagemaker_client is None):
            return []

        try:
            if self.sagemaker_client:
                image_b64 = base64.b64encode(image_bytes).decode("utf-8")
                result = await self.sagemaker_client.invoke_async(
                    {"image_bytes": {"b64": image_b64}, "task": "classification"}
                )
                classifications = []
                preds = result if isinstance(result, list) else result.get("predictions", [])
                for pred in preds:
                    if isinstance(pred, dict):
                        classifications.append({
                            "label": pred.get("label", "unknown"),
                            "score": round(pred.get("score", 0.0), 4),
                        })
                logger.info(f"CXR classification (SageMaker): {len(classifications)} findings")
                return classifications
            elif self.vertex_client:
                image_b64 = base64.b64encode(image_bytes).decode("utf-8")
                result = await self.vertex_client.predict(
                    endpoint_id=self.vertex_endpoint_id,
                    instances=[{"image_bytes": {"b64": image_b64}, "task": "classification"}],
                )
                predictions = result.get("predictions", [])
                classifications = []
                for pred in predictions:
                    if isinstance(pred, dict):
                        classifications.append({
                            "label": pred.get("label", "unknown"),
                            "score": round(pred.get("score", 0.0), 4),
                        })
                logger.info(f"CXR classification (Vertex AI): {len(classifications)} findings")
                return classifications
            else:
                results = await self.hf_client.image_classification(image_bytes)
                classifications = [
                    {"label": r.label, "score": round(r.score, 4)}
                    for r in results
                ]
                logger.info(f"CXR classification: {len(classifications)} findings")
                return classifications

        except Exception as e:
            logger.error(f"CXR classification error: {e}")
            return []

    async def classify_base64(self, image_base64: str) -> list[dict]:
        """Classify from base64-encoded image."""
        image_bytes = base64.b64decode(image_base64)
        return await self.classify(image_bytes)


# Singleton
_client: Optional[CXRClient] = None


def get_cxr_client() -> CXRClient:
    """Get or create the CXR Foundation client singleton."""
    global _client
    if _client is None:
        _client = CXRClient()
    return _client

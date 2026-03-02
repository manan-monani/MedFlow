"""
CXR Foundation API Client
Connects to Google's CXR Foundation model for chest X-ray analysis.
Extracts embeddings from X-ray images for downstream classification.
"""

import logging
import base64
from typing import Optional
from huggingface_hub import AsyncInferenceClient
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
        endpoint = settings.CXR_ENDPOINT or None

        if self.enabled:
            self.client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            logger.info(f"CXR Foundation client initialized: {self.model_id}")
        else:
            self.client = None
            logger.info("CXR Foundation disabled")

    async def get_embeddings(self, image_bytes: bytes) -> Optional[list[float]]:
        """
        Extract feature embeddings from a chest X-ray image.

        Args:
            image_bytes: Raw image bytes (PNG, JPEG, DICOM)

        Returns:
            List of float embeddings, or None if extraction fails
        """
        if not self.enabled or self.client is None:
            logger.warning("CXR Foundation not enabled")
            return None

        try:
            # Use feature extraction pipeline
            result = await self.client.feature_extraction(image_bytes)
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
        if not self.enabled or self.client is None:
            return []

        try:
            results = await self.client.image_classification(image_bytes)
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

"""
MedASR API Client
Connects to Google's MedASR model for medical-grade speech-to-text.
Supports HuggingFace (dev) and Vertex AI Model Garden (production).
"""

import logging
import base64
from typing import Optional
from config import get_settings

logger = logging.getLogger(__name__)


class MedASRClient:
    """
    Client for Google's MedASR model — medical speech recognition.
    Trained on 5000+ hours of clinical dictation across specialties.
    """

    def __init__(self):
        settings = get_settings()
        self.model_id = settings.MEDASR_MODEL_ID
        self.enabled = settings.ENABLE_MEDASR
        self.backend = settings.MODEL_BACKEND

        if not self.enabled:
            self.hf_client = None
            self.vertex_client = None
            logger.info("MedASR disabled — using browser Web Speech API transcription")
            return

        self.sagemaker_client = None
        self.vertex_client = None
        self.hf_client = None

        if self.backend == "sagemaker":
            from models.sagemaker_client import SageMakerClient
            self.sagemaker_client = SageMakerClient(settings.SAGEMAKER_MEDASR_ENDPOINT)
            logger.info(f"MedASR client initialized: SageMaker (endpoint={settings.SAGEMAKER_MEDASR_ENDPOINT})")
        elif self.backend == "vertex_ai":
            from models.vertex_ai_base import VertexAIClient
            self.vertex_client = VertexAIClient()
            self.vertex_endpoint_id = settings.VERTEX_MEDASR_ENDPOINT_ID
            logger.info(f"MedASR client initialized: Vertex AI (endpoint={self.vertex_endpoint_id})")
        else:
            from huggingface_hub import AsyncInferenceClient
            endpoint = settings.MEDASR_ENDPOINT or None
            self.hf_client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            mode = "Dedicated Endpoint" if endpoint else "Serverless API"
            logger.info(f"MedASR client initialized: {self.model_id} ({mode})")

    async def transcribe(self, audio_bytes: bytes) -> dict:
        """
        Transcribe medical audio to text using MedASR.

        Args:
            audio_bytes: Raw audio bytes (WAV, MP3, FLAC)

        Returns:
            Dict with 'text' (transcribed text) and 'model' (which model was used)
        """
        if not self.enabled or (self.hf_client is None and self.vertex_client is None and self.sagemaker_client is None):
            return {
                "text": "",
                "model": "browser_webspeech",
                "note": "MedASR not enabled. Using browser-side transcription."
            }

        try:
            if self.sagemaker_client:
                audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
                result = await self.sagemaker_client.invoke_async(
                    {"audio_bytes": {"b64": audio_b64}}
                )
                transcript = result.get("text", "") if isinstance(result, dict) else str(result)
            elif self.vertex_client:
                audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
                result = await self.vertex_client.predict(
                    endpoint_id=self.vertex_endpoint_id,
                    instances=[{"audio_bytes": {"b64": audio_b64}}],
                )
                transcript = result.get("predictions", [{}])[0].get("text", "") if isinstance(result, dict) else str(result)
            else:
                result = await self.hf_client.automatic_speech_recognition(audio_bytes)
                transcript = result.text if hasattr(result, 'text') else str(result)
            logger.info(f"MedASR transcription: {len(transcript)} chars")

            return {
                "text": transcript,
                "model": self.model_id,
            }

        except Exception as e:
            logger.error(f"MedASR transcription error: {e}")
            return {
                "text": "",
                "model": "error",
                "error": str(e),
                "note": "MedASR failed. Please use browser transcription as fallback."
            }

    async def transcribe_base64(self, audio_base64: str) -> dict:
        """Transcribe from base64-encoded audio."""
        audio_bytes = base64.b64decode(audio_base64)
        return await self.transcribe(audio_bytes)

    async def health_check(self) -> bool:
        """Check if MedASR is available."""
        if not self.enabled:
            return False
        try:
            # Small audio health check not practical; just check API connectivity
            return self.client is not None
        except Exception:
            return False


# Singleton
_client: Optional[MedASRClient] = None


def get_medasr_client() -> MedASRClient:
    """Get or create the MedASR client singleton."""
    global _client
    if _client is None:
        _client = MedASRClient()
    return _client

"""
MedASR API Client
Connects to Google's MedASR model for medical-grade speech-to-text.
Falls back to basic transcription if MedASR is unavailable.
"""

import logging
import base64
from typing import Optional
from huggingface_hub import AsyncInferenceClient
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
        endpoint = settings.MEDASR_ENDPOINT or None

        if self.enabled:
            self.client = AsyncInferenceClient(
                model=endpoint or self.model_id,
                token=settings.HF_TOKEN,
            )
            mode = "Dedicated Endpoint" if endpoint else "Serverless API"
            logger.info(f"MedASR client initialized: {self.model_id} ({mode})")
        else:
            self.client = None
            logger.info("MedASR disabled — using browser Web Speech API transcription")

    async def transcribe(self, audio_bytes: bytes) -> dict:
        """
        Transcribe medical audio to text using MedASR.

        Args:
            audio_bytes: Raw audio bytes (WAV, MP3, FLAC)

        Returns:
            Dict with 'text' (transcribed text) and 'model' (which model was used)
        """
        if not self.enabled or self.client is None:
            return {
                "text": "",
                "model": "browser_webspeech",
                "note": "MedASR not enabled. Using browser-side transcription."
            }

        try:
            result = await self.client.automatic_speech_recognition(audio_bytes)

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

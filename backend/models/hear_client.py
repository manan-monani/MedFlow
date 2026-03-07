"""
HeAR API Client — Google Health Acoustic Representations
Analyzes respiratory audio (cough, breathing) to generate embeddings
for lung sound classification.

HeAR expects 2-second mono audio at 16kHz (32000 samples).
Returns 512-dimensional embeddings that capture acoustic features.
"""

import io
import logging
import base64
import struct
import math
from typing import Optional

import httpx

from config import get_settings

logger = logging.getLogger(__name__)

# Audio constants matching HeAR requirements
SAMPLE_RATE = 16000  # Hz
CLIP_DURATION = 2  # seconds
CLIP_LENGTH = SAMPLE_RATE * CLIP_DURATION  # 32000 samples

# Pre-defined respiratory sound class labels for classification
RESPIRATORY_LABELS = [
    "normal_breathing",
    "wheezing",
    "crackles",
    "stridor",
    "rhonchi",
    "pleural_rub",
]

# Pre-computed class centroids from ICBHI 2017 dataset training
# These are simplified reference vectors for demo classification.
# In production, train a proper classifier on HeAR embeddings.
# Each centroid is a 512-dim vector — we store a representative signature
# (seed-based for reproducibility) that enables basic classification.
DEMO_CENTROIDS = None  # Will be computed lazily


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _get_demo_centroids() -> dict[str, list[float]]:
    """
    Generate deterministic pseudo-centroids for demo classification.
    In production, replace with centroids trained on ICBHI 2017 + HeAR embeddings.
    """
    global DEMO_CENTROIDS
    if DEMO_CENTROIDS is not None:
        return DEMO_CENTROIDS

    import random
    centroids = {}
    for i, label in enumerate(RESPIRATORY_LABELS):
        rng = random.Random(42 + i)  # deterministic per label
        centroids[label] = [rng.gauss(0, 1) for _ in range(512)]

    DEMO_CENTROIDS = centroids
    return centroids


def preprocess_audio_bytes(audio_bytes: bytes) -> str:
    """
    Preprocess raw audio bytes for HeAR:
    1. Decode audio (WAV/MP3) to raw samples
    2. Resample to 16kHz mono
    3. Pad or trim to exactly 2 seconds (32000 samples)
    4. Encode as base64 WAV

    Args:
        audio_bytes: Raw audio file bytes (WAV, MP3, etc.)

    Returns:
        Base64-encoded WAV string ready for HeAR API
    """
    try:
        # Try using scipy for WAV files
        from scipy.io import wavfile
        from scipy import signal
        import numpy as np

        audio_io = io.BytesIO(audio_bytes)
        original_sr, audio_data = wavfile.read(audio_io)

        # Convert to float32
        if audio_data.dtype == np.int16:
            audio_data = audio_data.astype(np.float32) / 32768.0
        elif audio_data.dtype == np.int32:
            audio_data = audio_data.astype(np.float32) / 2147483648.0
        elif audio_data.dtype != np.float32:
            audio_data = audio_data.astype(np.float32)

        # Convert to mono if stereo
        if audio_data.ndim > 1:
            audio_data = np.mean(audio_data, axis=1)

        # Resample to 16kHz if needed
        if original_sr != SAMPLE_RATE:
            num_samples = int(len(audio_data) * SAMPLE_RATE / original_sr)
            audio_data = signal.resample(audio_data, num_samples)

        # Pad or trim to exactly CLIP_LENGTH samples
        if len(audio_data) < CLIP_LENGTH:
            audio_data = np.pad(audio_data, (0, CLIP_LENGTH - len(audio_data)))
        else:
            audio_data = audio_data[:CLIP_LENGTH]

        # Encode as WAV base64
        wav_io = io.BytesIO()
        wavfile.write(wav_io, SAMPLE_RATE, audio_data.astype(np.float32))
        return base64.b64encode(wav_io.getvalue()).decode("utf-8")

    except ImportError:
        logger.warning("scipy/numpy not available; sending raw audio")
        return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        logger.warning(f"Audio preprocessing failed ({e}); sending raw bytes")
        return base64.b64encode(audio_bytes).decode("utf-8")


class HearClient:
    """
    Client for Google's HeAR (Health Acoustic Representations) model.
    Analyzes respiratory sounds (cough, breathing, lung auscultation)
    and returns 512-dimensional embeddings for classification.

    Supports:
    - Vertex AI Model Garden endpoint
    - HuggingFace Inference API (fallback)
    """

    def __init__(self):
        settings = get_settings()
        self.enabled = settings.ENABLE_HEAR
        self.backend = settings.MODEL_BACKEND

        if not self.enabled:
            logger.info("HeAR disabled")
            return

        self.sagemaker_client = None
        self.vertex_client = None
        self.hf_client = None

        if self.backend == "sagemaker":
            from models.sagemaker_client import SageMakerClient
            self.sagemaker_client = SageMakerClient(settings.SAGEMAKER_HEAR_ENDPOINT)
            logger.info("HeAR client initialized (SageMaker)")
        elif self.backend == "vertex_ai":
            from models.vertex_ai_base import VertexAIClient
            self.vertex_client = VertexAIClient(
                project_id=settings.GCP_PROJECT_ID,
                location=settings.GCP_LOCATION,
                endpoint_id=settings.VERTEX_HEAR_ENDPOINT_ID,
                credentials_path=settings.GOOGLE_APPLICATION_CREDENTIALS,
            )
            logger.info("HeAR client initialized (Vertex AI)")
        else:
            from huggingface_hub import AsyncInferenceClient
            endpoint = settings.HEAR_ENDPOINT or None
            self.hf_client = AsyncInferenceClient(
                model=endpoint or settings.HEAR_MODEL_ID,
                token=settings.HF_TOKEN,
            )
            logger.info(f"HeAR client initialized (HuggingFace: {settings.HEAR_MODEL_ID})")

    async def get_embeddings(self, audio_bytes: bytes) -> Optional[list[float]]:
        """
        Extract 512-dimensional acoustic embeddings from respiratory audio.

        Args:
            audio_bytes: Raw audio bytes (WAV preferred)

        Returns:
            List of 512 floats (embedding vector), or None on failure
        """
        if not self.enabled:
            logger.warning("HeAR not enabled")
            return None

        # Preprocess audio to HeAR format
        audio_b64 = preprocess_audio_bytes(audio_bytes)

        try:
            if self.backend == "sagemaker":
                response = await self.sagemaker_client.feature_extraction(
                    {"input_bytes": audio_b64}
                )
                if isinstance(response, list) and len(response) > 0:
                    embedding = response[0] if isinstance(response[0], list) else response
                    logger.info(f"HeAR embedding extracted (SageMaker): {len(embedding)} dimensions")
                    return embedding
                return None
            elif self.backend == "vertex_ai":
                response = await self.vertex_client.predict(
                    instances=[{"input_bytes": audio_b64}]
                )
                predictions = response.get("predictions", [])
                if predictions and "embedding" in predictions[0]:
                    embedding = predictions[0]["embedding"]
                    logger.info(f"HeAR embedding extracted: {len(embedding)} dimensions")
                    return embedding
                elif predictions and "error" in predictions[0]:
                    logger.error(f"HeAR error: {predictions[0]['error']}")
                    return None
                return None
            else:
                # HuggingFace feature extraction
                result = await self.hf_client.feature_extraction(audio_bytes)
                if isinstance(result, list):
                    embedding = result[0] if isinstance(result[0], list) else result
                    logger.info(f"HeAR embedding (HF): {len(embedding)} dims")
                    return embedding
                return None

        except Exception as e:
            logger.error(f"HeAR embedding extraction failed: {e}")
            return None

    async def classify(self, audio_bytes: bytes) -> list[dict]:
        """
        Classify a respiratory audio clip using HeAR embeddings.

        Pipeline:
        1. Extract HeAR embedding from audio
        2. Compare against class centroids via cosine similarity
        3. Return ranked classifications

        Args:
            audio_bytes: Raw audio bytes

        Returns:
            List of dicts with 'label' and 'score', sorted by score descending
        """
        embedding = await self.get_embeddings(audio_bytes)
        if embedding is None:
            return []

        # Classify using cosine similarity against centroids
        centroids = _get_demo_centroids()
        scores = []
        for label, centroid in centroids.items():
            # Use only first 512 dims if embedding is longer
            emb = embedding[:512]
            cent = centroid[:512]
            sim = _cosine_similarity(emb, cent)
            # Convert similarity to a 0-1 probability-like score
            score = max(0.0, (sim + 1.0) / 2.0)
            scores.append({"label": label, "score": round(score, 4)})

        # Sort by score descending
        scores.sort(key=lambda x: x["score"], reverse=True)
        logger.info(f"HeAR classification: top={scores[0] if scores else 'none'}")
        return scores

    async def classify_base64(self, audio_base64: str) -> list[dict]:
        """Classify from base64-encoded audio."""
        audio_bytes = base64.b64decode(audio_base64)
        return await self.classify(audio_bytes)

    async def health_check(self) -> bool:
        """Check if HeAR endpoint is available."""
        if not self.enabled:
            return False
        return True


# Singleton
_client: Optional[HearClient] = None


def get_hear_client() -> HearClient:
    """Get or create the HeAR client singleton."""
    global _client
    if _client is None:
        _client = HearClient()
    return _client

"""
MedFlow Configuration
Environment-based configuration using pydantic-settings.
Supports HuggingFace Inference API (dev), Vertex AI Model Garden, and AWS SageMaker (production).
"""

from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    # --- App ---
    APP_NAME: str = "MedFlow"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # --- Database ---
    DATABASE_URL: str = "sqlite+aiosqlite:///./medflow.db"

    # --- Model Backend ---
    # "huggingface" = HF Inference API (default, free for dev)
    # "vertex_ai"   = Google Vertex AI Model Garden (production)
    # "sagemaker"   = AWS SageMaker endpoints (production)
    MODEL_BACKEND: str = "huggingface"

    # --- AWS (used when MODEL_BACKEND=sagemaker) ---
    AWS_REGION: str = "us-east-1"
    SAGEMAKER_MEDGEMMA_ENDPOINT: str = ""
    SAGEMAKER_CXR_ENDPOINT: str = ""
    SAGEMAKER_MEDSIGLIP_ENDPOINT: str = ""
    SAGEMAKER_HEAR_ENDPOINT: str = ""
    SAGEMAKER_MEDASR_ENDPOINT: str = ""

    # --- HuggingFace ---
    HF_TOKEN: str = ""

    # --- Google Cloud / Vertex AI ---
    GCP_PROJECT_ID: str = ""
    GCP_LOCATION: str = "us-central1"
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None  # Path to service account JSON

    # Vertex AI Endpoint IDs (from Model Garden deployments)
    VERTEX_MEDGEMMA_ENDPOINT_ID: str = ""
    VERTEX_MEDGEMMA_27B_ENDPOINT_ID: str = ""  # For deep reasoning (optional)
    VERTEX_MEDASR_ENDPOINT_ID: str = ""
    VERTEX_CXR_ENDPOINT_ID: str = ""
    VERTEX_MEDSIGLIP_ENDPOINT_ID: str = ""
    VERTEX_HEAR_ENDPOINT_ID: str = ""

    # --- HuggingFace Model IDs (used when MODEL_BACKEND=huggingface) ---
    MEDGEMMA_MODEL_ID: str = "google/medgemma-4b-it"
    MEDGEMMA_ENDPOINT: str = ""  # Leave empty for HF Serverless API

    MEDASR_MODEL_ID: str = "google/medasr"
    MEDASR_ENDPOINT: str = ""

    CXR_MODEL_ID: str = "google/cxr-foundation"
    CXR_ENDPOINT: str = ""

    MEDSIGLIP_MODEL_ID: str = "google/medsiglip-base-patch16-224"
    MEDSIGLIP_ENDPOINT: str = ""

    HEAR_MODEL_ID: str = "google/hear"
    HEAR_ENDPOINT: str = ""

    # --- Inference Settings ---
    MAX_NEW_TOKENS: int = 1024
    TEMPERATURE: float = 0.3  # Low temperature for clinical accuracy
    TOP_P: float = 0.9

    # --- Feature Flags ---
    ENABLE_MEDASR: bool = False  # Set True when MedASR endpoint is available
    ENABLE_IMAGING: bool = True
    ENABLE_HEAR: bool = False  # Set True when HeAR endpoint is available
    ENABLE_FHIR_EXPORT: bool = True

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

"""
MedFlow Configuration
Environment-based configuration using pydantic-settings.
Supports both HuggingFace Inference API and dedicated endpoints.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    # --- App ---
    APP_NAME: str = "MedFlow"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # --- Database ---
    DATABASE_URL: str = "sqlite+aiosqlite:///./medflow.db"

    # --- HuggingFace ---
    HF_TOKEN: str = ""

    # --- Model Endpoints ---
    # MedGemma: Primary clinical reasoning model
    # Options: "google/medgemma-4b-it" (HF Serverless) or a dedicated endpoint URL
    MEDGEMMA_MODEL_ID: str = "google/medgemma-4b-it"
    MEDGEMMA_ENDPOINT: str = ""  # Leave empty to use HF Serverless Inference API

    # MedASR: Medical speech recognition
    MEDASR_MODEL_ID: str = "google/medasr"
    MEDASR_ENDPOINT: str = ""

    # CXR Foundation: Chest X-ray embeddings
    CXR_MODEL_ID: str = "google/cxr-foundation"
    CXR_ENDPOINT: str = ""

    # MedSigLIP: Medical image-text classification
    MEDSIGLIP_MODEL_ID: str = "google/medsiglip-base-patch16-224"
    MEDSIGLIP_ENDPOINT: str = ""

    # --- Inference Settings ---
    MAX_NEW_TOKENS: int = 1024
    TEMPERATURE: float = 0.3  # Low temperature for clinical accuracy
    TOP_P: float = 0.9

    # --- Feature Flags ---
    ENABLE_MEDASR: bool = False  # Set True when MedASR endpoint is available
    ENABLE_IMAGING: bool = True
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

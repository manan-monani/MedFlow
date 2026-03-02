"""
Pydantic schemas for medical imaging analysis.
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class ImagingModality(str, Enum):
    CHEST_XRAY = "chest_xray"
    DERMATOLOGY = "dermatology"
    PATHOLOGY = "pathology"
    OTHER = "other"


class ImagingRequest(BaseModel):
    """Request to analyze a medical image."""
    session_id: str
    image_base64: str = Field(description="Base64-encoded image data")
    modality: ImagingModality = Field(default=ImagingModality.CHEST_XRAY)
    clinical_context: str = Field(default="", description="Additional clinical context for analysis")


class Finding(BaseModel):
    """A single finding from image analysis."""
    finding: str = Field(description="Description of the finding")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    location: str = Field(default="", description="Anatomical location if applicable")
    severity: str = Field(default="unknown")


class ImagingResult(BaseModel):
    """Results from medical image analysis."""
    modality: ImagingModality
    findings: list[Finding] = Field(default_factory=list)
    impression: str = Field(default="", description="Overall clinical impression")
    recommendations: list[str] = Field(default_factory=list, description="Recommended follow-up actions")
    model_used: str = Field(default="", description="Which HAI-DEF model(s) were used")
    raw_response: str = Field(default="", description="Raw model response for debugging")

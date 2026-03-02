"""
Pydantic schemas for clinical sessions.
"""

from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Optional


class SessionStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class SessionCreate(BaseModel):
    """Request to create a new clinical session."""
    patient_id: str = Field(default="anonymous", description="Patient identifier (anonymized)")
    clinician_name: str = Field(default="Dr. Demo", description="Clinician name")
    chief_complaint: str = Field(default="", description="Initial chief complaint")


class SessionResponse(BaseModel):
    """Response containing session details."""
    id: str
    patient_id: str
    clinician_name: str
    chief_complaint: str
    status: SessionStatus
    created_at: datetime
    updated_at: datetime
    transcript: str = ""
    soap_note: Optional[dict] = None
    diagnoses: Optional[list] = None
    guideline_results: Optional[list] = None
    imaging_results: Optional[list] = None
    fhir_bundle: Optional[dict] = None


class SessionState(BaseModel):
    """
    Internal state passed through the LangGraph agent pipeline.
    This is the central data structure that accumulates results from each agent.
    """
    session_id: str = ""
    transcript: str = ""
    chief_complaint: str = ""
    
    # Agent 1: Scribe output
    soap_note: Optional[dict] = None
    
    # Agent 2: Reasoning output
    diagnoses: Optional[list] = None
    
    # Agent 3: Guideline output
    guideline_results: Optional[list] = None
    
    # Agent 4: Imaging output
    imaging_results: Optional[list] = None
    has_imaging: bool = False
    image_data: Optional[str] = None  # Base64 encoded image
    
    # Pipeline metadata
    current_agent: str = ""
    errors: list[str] = Field(default_factory=list)
    completed_agents: list[str] = Field(default_factory=list)

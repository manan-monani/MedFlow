"""
Pydantic schemas for SOAP notes.
"""

from pydantic import BaseModel, Field
from typing import Optional


class SOAPSection(BaseModel):
    """Individual section of a SOAP note."""
    content: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Model confidence in this section")


class SOAPNote(BaseModel):
    """
    Structured SOAP Note — the standard medical documentation format.
    S = Subjective: Patient's reported symptoms and history
    O = Objective: Measurable clinical findings
    A = Assessment: Clinical interpretation and diagnosis
    P = Plan: Treatment and follow-up plan
    """
    subjective: SOAPSection = Field(default_factory=SOAPSection, description="Patient-reported symptoms, history, complaints")
    objective: SOAPSection = Field(default_factory=SOAPSection, description="Measurable findings: vitals, exam results, lab values")
    assessment: SOAPSection = Field(default_factory=SOAPSection, description="Clinical interpretation, working diagnosis")
    plan: SOAPSection = Field(default_factory=SOAPSection, description="Treatment plan, medications, follow-up instructions")
    
    summary: str = Field(default="", description="One-line summary of the encounter")
    raw_response: str = Field(default="", description="Raw model response for debugging")

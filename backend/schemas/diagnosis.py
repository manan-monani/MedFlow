"""
Pydantic schemas for diagnosis and guideline verification.
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class Severity(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class Diagnosis(BaseModel):
    """A single differential diagnosis suggestion."""
    condition: str = Field(description="Name of the suspected condition")
    icd10_code: str = Field(default="", description="ICD-10 code if available")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confidence score")
    severity: Severity = Field(default=Severity.MODERATE)
    reasoning: str = Field(default="", description="Clinical reasoning for this diagnosis")
    recommended_tests: list[str] = Field(default_factory=list, description="Suggested diagnostic tests")
    red_flags: list[str] = Field(default_factory=list, description="Urgent warning signs to watch for")


class DiagnosisList(BaseModel):
    """Collection of differential diagnoses from the reasoning agent."""
    primary_diagnosis: Optional[Diagnosis] = None
    differentials: list[Diagnosis] = Field(default_factory=list)
    clinical_notes: str = Field(default="", description="Additional clinical reasoning notes")
    raw_response: str = Field(default="", description="Raw model response for debugging")


class GuidelineStatus(str, Enum):
    ADHERENT = "adherent"
    PARTIAL = "partial"
    NON_ADHERENT = "non_adherent"
    REVIEW_NEEDED = "review_needed"


class GuidelineResult(BaseModel):
    """Result of checking one guideline against the treatment plan."""
    guideline_name: str = Field(description="Name of the clinical guideline (e.g., AHA, WHO, NICE)")
    status: GuidelineStatus = Field(default=GuidelineStatus.REVIEW_NEEDED)
    finding: str = Field(default="", description="What was found")
    recommendation: str = Field(default="", description="What the guideline recommends")
    source: str = Field(default="", description="Reference source")


class GuidelineCheck(BaseModel):
    """Full guideline verification results from the guideline agent."""
    results: list[GuidelineResult] = Field(default_factory=list)
    overall_status: GuidelineStatus = Field(default=GuidelineStatus.REVIEW_NEEDED)
    contraindications: list[str] = Field(default_factory=list, description="Flagged contraindications")
    missing_steps: list[str] = Field(default_factory=list, description="Standard steps not in the plan")
    raw_response: str = Field(default="", description="Raw model response for debugging")

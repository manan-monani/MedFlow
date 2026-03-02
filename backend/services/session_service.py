"""
Session Service — Manages clinical session state with SQLite persistence.
"""

import json
import logging
from datetime import datetime
from uuid import uuid4
from typing import Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# In-memory session store (for MVP; replace with SQLAlchemy + SQLite for persistence)
_sessions: dict[str, dict] = {}


def create_session(
    patient_id: str = "anonymous",
    clinician_name: str = "Dr. Demo",
    chief_complaint: str = "",
) -> dict:
    """Create a new clinical session."""
    session_id = str(uuid4())[:8]  # Short ID for convenience
    now = datetime.utcnow().isoformat()

    session = {
        "id": session_id,
        "patient_id": patient_id,
        "clinician_name": clinician_name,
        "chief_complaint": chief_complaint,
        "status": "active",
        "created_at": now,
        "updated_at": now,
        "transcript": "",
        "soap_note": None,
        "diagnoses": None,
        "guideline_results": None,
        "imaging_results": None,
        "fhir_bundle": None,
    }

    _sessions[session_id] = session
    logger.info(f"Session created: {session_id}")
    return session


def get_session(session_id: str) -> Optional[dict]:
    """Get a session by ID."""
    return _sessions.get(session_id)


def update_session(session_id: str, updates: dict) -> Optional[dict]:
    """Update a session with new data."""
    session = _sessions.get(session_id)
    if not session:
        return None

    session.update(updates)
    session["updated_at"] = datetime.utcnow().isoformat()
    _sessions[session_id] = session
    logger.info(f"Session updated: {session_id}")
    return session


def list_sessions() -> list[dict]:
    """List all sessions (most recent first)."""
    sessions = sorted(
        _sessions.values(),
        key=lambda s: s["created_at"],
        reverse=True,
    )
    # Return summary without large fields
    return [
        {
            "id": s["id"],
            "patient_id": s["patient_id"],
            "clinician_name": s["clinician_name"],
            "chief_complaint": s["chief_complaint"],
            "status": s["status"],
            "created_at": s["created_at"],
            "updated_at": s["updated_at"],
            "has_soap": s["soap_note"] is not None,
            "has_diagnosis": s["diagnoses"] is not None,
            "has_imaging": s["imaging_results"] is not None,
        }
        for s in sessions
    ]


def complete_session(session_id: str) -> Optional[dict]:
    """Mark a session as completed."""
    return update_session(session_id, {"status": "completed"})

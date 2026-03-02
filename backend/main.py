"""
MedFlow — FastAPI Application
Multi-Modal Agentic Clinical Intelligence Platform

Exposes REST + WebSocket endpoints for the clinical assistant pipeline.
"""

import json
import logging
import asyncio
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import get_settings
from agents.orchestrator import run_pipeline
from services.session_service import (
    create_session, get_session, update_session,
    list_sessions, complete_session,
)
from services.fhir_service import generate_fhir_bundle
from models.medgemma_client import get_medgemma_client
from models.medasr_client import get_medasr_client
from models.hear_client import get_hear_client
from schemas.session import SessionCreate

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-20s | %(levelname)-7s | %(message)s",
)
logger = logging.getLogger("medflow")

settings = get_settings()


# --- App Lifecycle ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("=" * 60)
    logger.info(f"  MedFlow v{settings.APP_VERSION} Starting")
    logger.info(f"  Debug: {settings.DEBUG}")
    logger.info(f"  Model Backend: {settings.MODEL_BACKEND}")
    logger.info(f"  MedGemma: {settings.MEDGEMMA_MODEL_ID}")
    logger.info(f"  MedASR: {'Enabled' if settings.ENABLE_MEDASR else 'Disabled (Browser WebSpeech)'}")
    logger.info(f"  Imaging: {'Enabled' if settings.ENABLE_IMAGING else 'Disabled'}")
    logger.info(f"  HeAR: {'Enabled' if settings.ENABLE_HEAR else 'Disabled'}")
    logger.info("=" * 60)
    yield
    logger.info("MedFlow shutting down")


# --- Create App ---

app = FastAPI(
    title="MedFlow API",
    description="Multi-Modal Agentic Clinical Intelligence Platform powered by Google's HAI-DEF models",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- WebSocket connections ---
active_connections: dict[str, WebSocket] = {}


# ================================================
# Health & Info Endpoints
# ================================================

@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "MedFlow API",
        "version": settings.APP_VERSION,
        "model_backend": settings.MODEL_BACKEND,
        "powered_by": [
            "MedGemma (Clinical Reasoning)",
            "MedASR (Medical Speech Recognition)",
            "CXR Foundation (Chest X-Ray Analysis)",
            "MedSigLIP (Medical Image Classification)",
            "HeAR (Respiratory Audio Analysis)",
        ],
        "status": "operational",
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint with model status."""
    medgemma_ok = False
    try:
        client = get_medgemma_client()
        medgemma_ok = await client.health_check()
    except Exception:
        pass

    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "backend": settings.MODEL_BACKEND,
        "models": {
            "medgemma": medgemma_ok,
            "medasr": settings.ENABLE_MEDASR,
            "imaging": settings.ENABLE_IMAGING,
            "hear": settings.ENABLE_HEAR,
        }
    }


# ================================================
# Session Management Endpoints
# ================================================

@app.post("/api/sessions")
async def create_new_session(req: SessionCreate):
    """Create a new clinical session."""
    session = create_session(
        patient_id=req.patient_id,
        clinician_name=req.clinician_name,
        chief_complaint=req.chief_complaint,
    )
    return session


@app.get("/api/sessions")
async def get_all_sessions():
    """List all sessions."""
    return list_sessions()


@app.get("/api/sessions/{session_id}")
async def get_session_by_id(session_id: str):
    """Get a specific session with all data."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


# ================================================
# Core Pipeline Endpoint
# ================================================

@app.post("/api/sessions/{session_id}/analyze")
async def analyze_session(
    session_id: str,
    transcript: str = Form(...),
    chief_complaint: str = Form(""),
    image: Optional[UploadFile] = File(None),
    lung_audio: Optional[UploadFile] = File(None),
):
    """
    Run the full MedFlow agent pipeline on a clinical transcript.

    This is the main endpoint that triggers all agents:
    1. Scribe Agent → SOAP Note
    2. Reasoning Agent → Differential Diagnosis 
    3. Guideline Agent → Compliance Check
    4. Imaging Agent → Image Analysis (if image provided) + HeAR (if audio provided)
    """
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Process image if provided
    image_base64 = None
    imaging_modality = "chest_xray"
    if image:
        import base64
        image_bytes = await image.read()
        image_base64 = base64.b64encode(image_bytes).decode("utf-8")

    # Process lung audio if provided
    audio_base64 = None
    if lung_audio:
        import base64
        audio_bytes = await lung_audio.read()
        audio_base64 = base64.b64encode(audio_bytes).decode("utf-8")

    # WebSocket callback for real-time updates
    ws = active_connections.get(session_id)

    async def status_callback(agent_name: str, status: str, message: str):
        if ws:
            try:
                await ws.send_json({
                    "type": "agent_status",
                    "agent": agent_name,
                    "status": status,
                    "message": message,
                    "timestamp": datetime.utcnow().isoformat(),
                })
            except Exception:
                pass

    # Run the pipeline
    logger.info(f"Starting pipeline for session {session_id}")

    result = await run_pipeline(
        session_id=session_id,
        transcript=transcript,
        chief_complaint=chief_complaint,
        image_base64=image_base64,
        imaging_modality=imaging_modality,
        audio_base64=audio_base64,
        status_callback=status_callback,
    )

    # Update session with results
    update_session(session_id, {
        "transcript": transcript,
        "chief_complaint": chief_complaint,
        "soap_note": result.get("soap_note"),
        "diagnoses": result.get("diagnoses"),
        "guideline_results": result.get("guideline_results"),
        "imaging_results": result.get("imaging_results"),
        "hear_results": result.get("hear_results"),
        "status": "completed",
    })

    # Notify via WebSocket
    if ws:
        try:
            await ws.send_json({"type": "pipeline_complete", "session_id": session_id})
        except Exception:
            pass

    return {
        "session_id": session_id,
        "status": "completed",
        "soap_note": result.get("soap_note"),
        "diagnoses": result.get("diagnoses"),
        "guideline_results": result.get("guideline_results"),
        "imaging_results": result.get("imaging_results"),
        "hear_results": result.get("hear_results"),
        "errors": result.get("errors", []),
        "completed_agents": result.get("completed_agents", []),
    }


# ================================================
# Individual Agent Endpoints (for testing/demo)
# ================================================

@app.post("/api/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)):
    """Transcribe medical audio using MedASR."""
    medasr = get_medasr_client()
    audio_bytes = await audio.read()
    result = await medasr.transcribe(audio_bytes)
    return result


@app.post("/api/chat")
async def chat_with_medgemma(prompt: str = Form(...), system_prompt: str = Form("")):
    """Direct chat with MedGemma (for testing/demo)."""
    client = get_medgemma_client()
    response = await client.generate(
        prompt=prompt,
        system_prompt=system_prompt or "You are a helpful medical AI assistant.",
    )
    return {"response": response}


@app.post("/api/analyze-audio")
async def analyze_lung_audio(audio: UploadFile = File(...)):
    """Analyze lung audio using HeAR model (standalone endpoint)."""
    if not settings.ENABLE_HEAR:
        raise HTTPException(status_code=400, detail="HeAR model is not enabled. Set ENABLE_HEAR=true in .env")

    hear = get_hear_client()
    audio_bytes = await audio.read()
    result = await hear.classify(audio_bytes)
    return result


# ================================================
# FHIR Export Endpoint
# ================================================

@app.post("/api/sessions/{session_id}/export/fhir")
async def export_fhir(session_id: str):
    """Export session data as a FHIR R4 Bundle."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if not session.get("soap_note"):
        raise HTTPException(status_code=400, detail="Session has no analysis results to export")

    bundle = generate_fhir_bundle(
        session_id=session_id,
        patient_id=session["patient_id"],
        clinician_name=session["clinician_name"],
        soap_note=session.get("soap_note"),
        diagnoses=session.get("diagnoses"),
        imaging_results=session.get("imaging_results"),
    )

    # Store bundle in session
    update_session(session_id, {"fhir_bundle": bundle})

    return bundle


# ================================================
# WebSocket for Real-Time Updates
# ================================================

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """WebSocket for real-time agent status updates during pipeline execution."""
    await websocket.accept()
    active_connections[session_id] = websocket
    logger.info(f"WebSocket connected: {session_id}")

    try:
        while True:
            # Keep connection alive, receive any client messages
            data = await websocket.receive_text()
            logger.debug(f"WS message from {session_id}: {data}")
    except WebSocketDisconnect:
        active_connections.pop(session_id, None)
        logger.info(f"WebSocket disconnected: {session_id}")


# ================================================
# Run with Uvicorn
# ================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )

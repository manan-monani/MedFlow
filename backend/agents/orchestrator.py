"""
MedFlow Agent Orchestrator — LangGraph State Machine
Coordinates the 4 agents in a pipeline: Scribe → Reasoning → Guideline → Imaging (optional).
This is the core "agentic workflow" that targets the Agentic Workflow Prize.
"""

import logging
import json
from typing import TypedDict, Optional, Annotated
from langgraph.graph import StateGraph, END

from agents.scribe_agent import run_scribe_agent
from agents.reasoning_agent import run_reasoning_agent
from agents.guideline_agent import run_guideline_agent
from agents.imaging_agent import run_imaging_agent
from schemas.soap_note import SOAPNote
from schemas.diagnosis import DiagnosisList, GuidelineCheck
from schemas.imaging import ImagingResult

logger = logging.getLogger(__name__)


# --- State Definition ---

class PipelineState(TypedDict):
    """State that flows through the LangGraph pipeline."""
    session_id: str
    transcript: str
    chief_complaint: str

    # Agent outputs
    soap_note: Optional[dict]
    diagnoses: Optional[dict]
    guideline_results: Optional[dict]
    imaging_results: Optional[dict]
    hear_results: Optional[dict]

    # Imaging input
    has_imaging: bool
    image_base64: Optional[str]
    imaging_modality: str

    # Lung audio input (HeAR)
    has_audio: bool
    audio_base64: Optional[str]

    # Metadata
    current_agent: str
    completed_agents: list[str]
    errors: list[str]

    # Callback for real-time updates
    status_callback: Optional[object]


# --- Node Functions ---

async def scribe_node(state: PipelineState) -> dict:
    """Node 1: Run the Scribe Agent to generate SOAP note."""
    logger.info("Pipeline: Running Scribe Agent")

    callback = state.get("status_callback")
    if callback:
        await callback("scribe", "running", "Generating SOAP note from transcript...")

    try:
        soap = await run_scribe_agent(
            transcript=state["transcript"],
            chief_complaint=state.get("chief_complaint", ""),
        )

        completed = state.get("completed_agents", []) + ["scribe"]

        if callback:
            await callback("scribe", "completed", f"SOAP note generated: {soap.summary}")

        return {
            "soap_note": soap.model_dump(),
            "current_agent": "reasoning",
            "completed_agents": completed,
        }

    except Exception as e:
        logger.error(f"Scribe node error: {e}")
        errors = state.get("errors", []) + [f"Scribe: {str(e)}"]
        if callback:
            await callback("scribe", "error", str(e))
        return {"errors": errors, "current_agent": "reasoning"}


async def reasoning_node(state: PipelineState) -> dict:
    """Node 2: Run the Reasoning Agent for differential diagnosis."""
    logger.info("Pipeline: Running Reasoning Agent")

    callback = state.get("status_callback")
    if callback:
        await callback("reasoning", "running", "Analyzing for differential diagnosis...")

    soap_data = state.get("soap_note")
    if not soap_data:
        errors = state.get("errors", []) + ["Reasoning: No SOAP note available"]
        if callback:
            await callback("reasoning", "skipped", "No SOAP note to analyze")
        return {"errors": errors, "current_agent": "guideline"}

    try:
        soap = SOAPNote(**soap_data)
        diagnoses = await run_reasoning_agent(soap)

        completed = state.get("completed_agents", []) + ["reasoning"]

        primary = diagnoses.primary_diagnosis.condition if diagnoses.primary_diagnosis else "Unknown"
        if callback:
            await callback("reasoning", "completed", f"Primary: {primary}")

        return {
            "diagnoses": diagnoses.model_dump(),
            "current_agent": "guideline",
            "completed_agents": completed,
        }

    except Exception as e:
        logger.error(f"Reasoning node error: {e}")
        errors = state.get("errors", []) + [f"Reasoning: {str(e)}"]
        if callback:
            await callback("reasoning", "error", str(e))
        return {"errors": errors, "current_agent": "guideline"}


async def guideline_node(state: PipelineState) -> dict:
    """Node 3: Run the Guideline Agent for compliance checking."""
    logger.info("Pipeline: Running Guideline Agent")

    callback = state.get("status_callback")
    if callback:
        await callback("guideline", "running", "Verifying against clinical guidelines...")

    soap_data = state.get("soap_note")
    dx_data = state.get("diagnoses")

    if not soap_data or not dx_data:
        errors = state.get("errors", []) + ["Guideline: Missing SOAP or diagnosis data"]
        if callback:
            await callback("guideline", "skipped", "Missing prerequisite data")
        return {"errors": errors, "current_agent": "imaging"}

    try:
        soap = SOAPNote(**soap_data)
        diagnoses = DiagnosisList(**dx_data)
        guidelines = await run_guideline_agent(soap, diagnoses)

        completed = state.get("completed_agents", []) + ["guideline"]

        if callback:
            await callback("guideline", "completed", f"Status: {guidelines.overall_status.value}")

        return {
            "guideline_results": guidelines.model_dump(),
            "current_agent": "imaging",
            "completed_agents": completed,
        }

    except Exception as e:
        logger.error(f"Guideline node error: {e}")
        errors = state.get("errors", []) + [f"Guideline: {str(e)}"]
        if callback:
            await callback("guideline", "error", str(e))
        return {"errors": errors, "current_agent": "imaging"}


async def imaging_node(state: PipelineState) -> dict:
    """Node 4: Run the Imaging Agent (conditional — only if image or audio is provided)."""
    logger.info("Pipeline: Running Imaging Agent")

    callback = state.get("status_callback")
    if callback:
        await callback("imaging", "running", "Analyzing medical image/audio...")

    image_b64 = state.get("image_base64")
    audio_b64 = state.get("audio_base64")

    if not image_b64 and not audio_b64:
        if callback:
            await callback("imaging", "skipped", "No image or audio provided")
        return {"current_agent": "done"}

    try:
        clinical_context = ""
        if state.get("soap_note"):
            soap = SOAPNote(**state["soap_note"])
            clinical_context = f"Chief complaint: {state.get('chief_complaint', '')}. Assessment: {soap.assessment.content}"

        result = await run_imaging_agent(
            image_base64=image_b64,
            modality=state.get("imaging_modality", "chest_xray"),
            clinical_context=clinical_context,
            audio_base64=audio_b64,
        )

        completed = state.get("completed_agents", []) + ["imaging"]

        impression_text = result.impression[:100] if result.impression else "Analysis complete"
        if callback:
            await callback("imaging", "completed", impression_text)

        return_state = {
            "imaging_results": result.model_dump(),
            "current_agent": "done",
            "completed_agents": completed,
        }

        if result.hear_result:
            return_state["hear_results"] = result.hear_result.model_dump() if hasattr(result.hear_result, 'model_dump') else result.hear_result

        return return_state

    except Exception as e:
        logger.error(f"Imaging node error: {e}")
        errors = state.get("errors", []) + [f"Imaging: {str(e)}"]
        if callback:
            await callback("imaging", "error", str(e))
        return {"errors": errors, "current_agent": "done"}


def should_run_imaging(state: PipelineState) -> str:
    """Conditional edge: only run imaging if an image or lung audio was provided."""
    if (state.get("has_imaging") and state.get("image_base64")) or \
       (state.get("has_audio") and state.get("audio_base64")):
        return "imaging"
    return "end"


# --- Build the Graph ---

def build_pipeline() -> StateGraph:
    """
    Build the LangGraph agent pipeline.

    Flow:
        scribe → reasoning → guideline → (imaging if image provided) → END
    """
    workflow = StateGraph(PipelineState)

    # Add nodes
    workflow.add_node("scribe", scribe_node)
    workflow.add_node("reasoning", reasoning_node)
    workflow.add_node("guideline", guideline_node)
    workflow.add_node("imaging", imaging_node)

    # Set entry point
    workflow.set_entry_point("scribe")

    # Linear edges: scribe → reasoning → guideline
    workflow.add_edge("scribe", "reasoning")
    workflow.add_edge("reasoning", "guideline")

    # Conditional edge after guideline: imaging or END
    workflow.add_conditional_edges(
        "guideline",
        should_run_imaging,
        {
            "imaging": "imaging",
            "end": END,
        },
    )

    # Imaging always goes to END
    workflow.add_edge("imaging", END)

    return workflow


# Compiled pipeline (singleton)
_pipeline = None


def get_pipeline():
    """Get or compile the agent pipeline."""
    global _pipeline
    if _pipeline is None:
        workflow = build_pipeline()
        _pipeline = workflow.compile()
    return _pipeline


async def run_pipeline(
    session_id: str,
    transcript: str,
    chief_complaint: str = "",
    image_base64: str = None,
    imaging_modality: str = "chest_xray",
    audio_base64: str = None,
    status_callback=None,
) -> dict:
    """
    Run the full MedFlow agent pipeline.

    Args:
        session_id: Unique session identifier
        transcript: Raw clinical transcript
        chief_complaint: Initial chief complaint
        image_base64: Optional base64-encoded medical image
        imaging_modality: Type of medical image
        audio_base64: Optional base64-encoded lung audio (WAV) for HeAR analysis
        status_callback: Async function(agent_name, status, message) for real-time updates

    Returns:
        Complete pipeline state with all agent results
    """
    logger.info(f"Pipeline: Starting for session {session_id}")

    pipeline = get_pipeline()

    initial_state: PipelineState = {
        "session_id": session_id,
        "transcript": transcript,
        "chief_complaint": chief_complaint,
        "soap_note": None,
        "diagnoses": None,
        "guideline_results": None,
        "imaging_results": None,
        "hear_results": None,
        "has_imaging": image_base64 is not None,
        "image_base64": image_base64,
        "imaging_modality": imaging_modality,
        "has_audio": audio_base64 is not None,
        "audio_base64": audio_base64,
        "current_agent": "scribe",
        "completed_agents": [],
        "errors": [],
        "status_callback": status_callback,
    }

    # Run the pipeline
    final_state = await pipeline.ainvoke(initial_state)

    logger.info(f"Pipeline: Completed. Agents: {final_state.get('completed_agents', [])}")

    # Remove non-serializable callback from result
    result = {k: v for k, v in final_state.items() if k != "status_callback"}
    return result

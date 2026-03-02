/**
 * MedFlow API Client — Frontend → Backend communication
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface Session {
    id: string;
    patient_id: string;
    clinician_name: string;
    chief_complaint: string;
    status: string;
    created_at: string;
    updated_at: string;
    transcript?: string;
    soap_note?: SOAPNote;
    diagnoses?: DiagnosisList;
    guideline_results?: GuidelineCheck;
    imaging_results?: ImagingResult;
    fhir_bundle?: any;
}

export interface SOAPSection {
    content: string;
    confidence: number;
}

export interface SOAPNote {
    subjective: SOAPSection;
    objective: SOAPSection;
    assessment: SOAPSection;
    plan: SOAPSection;
    summary: string;
}

export interface Diagnosis {
    condition: string;
    icd10_code: string;
    confidence: number;
    severity: string;
    reasoning: string;
    recommended_tests: string[];
    red_flags: string[];
}

export interface DiagnosisList {
    primary_diagnosis: Diagnosis | null;
    differentials: Diagnosis[];
    clinical_notes: string;
}

export interface GuidelineResult {
    guideline_name: string;
    status: string;
    finding: string;
    recommendation: string;
    source: string;
}

export interface GuidelineCheck {
    results: GuidelineResult[];
    overall_status: string;
    contraindications: string[];
    missing_steps: string[];
}

export interface Finding {
    finding: string;
    confidence: number;
    location: string;
    severity: string;
}

export interface HearClassification {
    label: string;
    score: number;
}

export interface HearResult {
    classifications: HearClassification[];
    primary_finding: string;
    confidence: number;
    model_used: string;
}

export interface ImagingResult {
    modality: string;
    findings: Finding[];
    impression: string;
    recommendations: string[];
    model_used: string;
    hear_result: HearResult | null;
}

export interface AnalysisResult {
    session_id: string;
    status: string;
    soap_note: SOAPNote | null;
    diagnoses: DiagnosisList | null;
    guideline_results: GuidelineCheck | null;
    imaging_results: ImagingResult | null;
    hear_results: HearResult | null;
    errors: string[];
    completed_agents: string[];
}

// --- API Functions ---

export async function createSession(data: {
    patient_id?: string;
    clinician_name?: string;
    chief_complaint?: string;
}): Promise<Session> {
    const res = await fetch(`${API_BASE}/api/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error('Failed to create session');
    return res.json();
}

export async function getSessions(): Promise<Session[]> {
    const res = await fetch(`${API_BASE}/api/sessions`);
    if (!res.ok) throw new Error('Failed to fetch sessions');
    return res.json();
}

export async function getSession(id: string): Promise<Session> {
    const res = await fetch(`${API_BASE}/api/sessions/${id}`);
    if (!res.ok) throw new Error('Session not found');
    return res.json();
}

export async function analyzeSession(
    sessionId: string,
    transcript: string,
    chiefComplaint: string = '',
    image?: File,
    lungAudio?: File,
): Promise<AnalysisResult> {
    const formData = new FormData();
    formData.append('transcript', transcript);
    formData.append('chief_complaint', chiefComplaint);
    if (image) {
        formData.append('image', image);
    }
    if (lungAudio) {
        formData.append('lung_audio', lungAudio);
    }

    const res = await fetch(`${API_BASE}/api/sessions/${sessionId}/analyze`, {
        method: 'POST',
        body: formData,
    });
    if (!res.ok) throw new Error('Analysis failed');
    return res.json();
}

export async function exportFHIR(sessionId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/api/sessions/${sessionId}/export/fhir`, {
        method: 'POST',
    });
    if (!res.ok) throw new Error('FHIR export failed');
    return res.json();
}

export async function healthCheck(): Promise<any> {
    const res = await fetch(`${API_BASE}/api/health`);
    return res.json();
}

// --- WebSocket ---

export function connectWebSocket(
    sessionId: string,
    onMessage: (data: any) => void,
): WebSocket {
    const wsUrl = API_BASE.replace('http', 'ws');
    const ws = new WebSocket(`${wsUrl}/ws/${sessionId}`);

    ws.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            onMessage(data);
        } catch {
            console.warn('Non-JSON WS message:', event.data);
        }
    };

    ws.onerror = (error) => {
        console.error('WebSocket error:', error);
    };

    return ws;
}

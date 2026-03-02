'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { useParams, useSearchParams } from 'next/navigation';
import {
    analyzeSession,
    exportFHIR,
    connectWebSocket,
    type SOAPNote,
    type DiagnosisList,
    type GuidelineCheck,
    type ImagingResult,
    type HearResult,
} from '@/lib/api';

// Agent status type
interface AgentStatus {
    name: string;
    label: string;
    icon: string;
    status: 'idle' | 'running' | 'completed' | 'error' | 'skipped';
    message: string;
}

export default function SessionPage() {
    const params = useParams();
    const sessionId = params.id as string;

    // Input state
    const [transcript, setTranscript] = useState('');
    const [chiefComplaint, setChiefComplaint] = useState('');
    const [isRecording, setIsRecording] = useState(false);
    const [selectedImage, setSelectedImage] = useState<File | null>(null);
    const [imagePreview, setImagePreview] = useState<string | null>(null);
    const [selectedAudio, setSelectedAudio] = useState<File | null>(null);
    const [audioName, setAudioName] = useState<string | null>(null);

    // Analysis results
    const [isAnalyzing, setIsAnalyzing] = useState(false);
    const [soapNote, setSoapNote] = useState<SOAPNote | null>(null);
    const [diagnoses, setDiagnoses] = useState<DiagnosisList | null>(null);
    const [guidelines, setGuidelines] = useState<GuidelineCheck | null>(null);
    const [imaging, setImaging] = useState<ImagingResult | null>(null);
    const [hearResult, setHearResult] = useState<HearResult | null>(null);
    const [errors, setErrors] = useState<string[]>([]);

    // Agent status tracking
    const [agents, setAgents] = useState<AgentStatus[]>([
        { name: 'scribe', label: 'Medical Scribe', icon: '📝', status: 'idle', message: 'Waiting' },
        { name: 'reasoning', label: 'Clinical Reasoning', icon: '🧠', status: 'idle', message: 'Waiting' },
        { name: 'guideline', label: 'Guideline Check', icon: '✅', status: 'idle', message: 'Waiting' },
        { name: 'imaging', label: 'Image Analysis', icon: '🫁', status: 'idle', message: 'Waiting' },
    ]);

    // FHIR export
    const [fhirBundle, setFhirBundle] = useState<any>(null);

    // Active panel
    const [activePanel, setActivePanel] = useState<string>('soap');

    // Speech recognition reference
    const recognitionRef = useRef<any>(null);

    // WebSocket
    const wsRef = useRef<WebSocket | null>(null);

    // Connect WebSocket on mount
    useEffect(() => {
        try {
            const ws = connectWebSocket(sessionId, (data) => {
                if (data.type === 'agent_status') {
                    setAgents((prev) =>
                        prev.map((a) =>
                            a.name === data.agent
                                ? { ...a, status: data.status, message: data.message }
                                : a
                        )
                    );
                }
            });
            wsRef.current = ws;
        } catch (e) {
            console.warn('WebSocket not available');
        }

        return () => {
            wsRef.current?.close();
        };
    }, [sessionId]);

    // Speech recognition
    const toggleRecording = useCallback(() => {
        if (isRecording) {
            recognitionRef.current?.stop();
            setIsRecording(false);
        } else {
            const SpeechRecognition =
                (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
            if (!SpeechRecognition) {
                alert('Speech recognition not supported in this browser. Please use Chrome.');
                return;
            }

            const recognition = new SpeechRecognition();
            recognition.continuous = true;
            recognition.interimResults = true;
            recognition.lang = 'en-US';

            recognition.onresult = (event: any) => {
                let interim = '';
                let final = '';
                for (let i = event.resultIndex; i < event.results.length; i++) {
                    if (event.results[i].isFinal) {
                        final += event.results[i][0].transcript + ' ';
                    } else {
                        interim = event.results[i][0].transcript;
                    }
                }
                if (final) {
                    setTranscript((prev) => prev + final);
                }
            };

            recognition.onerror = (event: any) => {
                console.error('Speech recognition error:', event.error);
                setIsRecording(false);
            };

            recognition.onend = () => {
                setIsRecording(false);
            };

            recognition.start();
            recognitionRef.current = recognition;
            setIsRecording(true);
        }
    }, [isRecording]);

    // Image upload handler
    function handleImageUpload(e: React.ChangeEvent<HTMLInputElement>) {
        const file = e.target.files?.[0];
        if (file) {
            setSelectedImage(file);
            const reader = new FileReader();
            reader.onload = () => setImagePreview(reader.result as string);
            reader.readAsDataURL(file);
        }
    }

    // Lung audio upload handler
    function handleAudioUpload(e: React.ChangeEvent<HTMLInputElement>) {
        const file = e.target.files?.[0];
        if (file) {
            setSelectedAudio(file);
            setAudioName(file.name);
        }
    }

    // Run analysis
    async function handleAnalyze() {
        if (!transcript.trim()) {
            alert('Please enter or record a clinical transcript first.');
            return;
        }

        setIsAnalyzing(true);
        setErrors([]);

        // Reset agents
        setAgents((prev) =>
            prev.map((a) => ({
                ...a,
                status: a.name === 'imaging' && !selectedImage ? 'idle' : 'idle',
                message: 'Queued',
            }))
        );

        try {
            const result = await analyzeSession(
                sessionId,
                transcript,
                chiefComplaint,
                selectedImage || undefined,
                selectedAudio || undefined,
            );

            if (result.soap_note) setSoapNote(result.soap_note);
            if (result.diagnoses) setDiagnoses(result.diagnoses);
            if (result.guideline_results) setGuidelines(result.guideline_results);
            if (result.imaging_results) setImaging(result.imaging_results);
            if (result.hear_results) setHearResult(result.hear_results);
            if (result.imaging_results?.hear_result) setHearResult(result.imaging_results.hear_result);
            if (result.errors?.length) setErrors(result.errors);

            // Update agent statuses from result
            setAgents((prev) =>
                prev.map((a) => {
                    const completed = result.completed_agents || [];
                    if (completed.includes(a.name)) {
                        return { ...a, status: 'completed', message: 'Done' };
                    }
                    if (result.errors?.some((e: string) => e.toLowerCase().includes(a.name))) {
                        return { ...a, status: 'error', message: 'Error' };
                    }
                    if (a.name === 'imaging' && !selectedImage) {
                        return { ...a, status: 'skipped', message: 'No image' };
                    }
                    return a;
                })
            );
        } catch (error: any) {
            setErrors([error.message || 'Analysis failed']);
            setAgents((prev) => prev.map((a) => ({ ...a, status: 'error', message: 'Failed' })));
        } finally {
            setIsAnalyzing(false);
        }
    }

    // FHIR Export
    async function handleFHIRExport() {
        try {
            const bundle = await exportFHIR(sessionId);
            setFhirBundle(bundle);
            // Download as JSON
            const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `medflow-fhir-${sessionId}.json`;
            a.click();
            URL.revokeObjectURL(url);
        } catch (error) {
            console.error('FHIR export error:', error);
        }
    }

    // Load sample transcript
    function loadSample() {
        setChiefComplaint('Persistent dry cough and shortness of breath for 3 weeks');
        setTranscript(
            `Doctor: Good morning. What brings you in today?

Patient: Hi doctor. I've been having this persistent dry cough for about three weeks now. It's getting worse, especially at night. And I've been feeling short of breath when I climb stairs or do any physical activity.

Doctor: I see. Have you had any fever, chills, or night sweats?

Patient: No fever, but I have been sweating at night occasionally. I've also noticed I've lost about 5 pounds without trying.

Doctor: Any history of smoking?

Patient: Yes, I smoked for about 15 years, about a pack a day. I quit 2 years ago.

Doctor: Any other medical conditions? Are you on any medications?

Patient: I have high blood pressure. I take lisinopril 10mg daily. Also, my father died of lung cancer at age 62.

Doctor: Let me examine you. Your blood pressure is 138/88. Heart rate 82, regular. Oxygen saturation 95% on room air. On auscultation, I can hear some decreased breath sounds in the right lower lobe. No wheezing. Heart sounds are normal.

Doctor: Based on your symptoms, smoking history, family history, and the exam findings, I'm concerned about several possibilities. I'd like to order a chest X-ray, complete blood count, and basic metabolic panel. We should also get a CT scan of the chest if the X-ray shows anything concerning. I'm going to start you on a course of dextromethorphan for the cough in the meantime.`
        );
    }

    return (
        <main style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
            {/* Header */}
            <header style={{
                padding: '12px 24px',
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                borderBottom: '1px solid rgba(255,255,255,0.06)',
                background: 'rgba(10, 14, 26, 0.9)', backdropFilter: 'blur(12px)',
                position: 'sticky', top: 0, zIndex: 50,
            }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <a href="/" style={{ display: 'flex', alignItems: 'center', gap: '8px', textDecoration: 'none' }}>
                        <div style={{
                            width: '30px', height: '30px', borderRadius: '8px',
                            background: 'linear-gradient(135deg, #3b82f6, #06b6d4)',
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                            fontSize: '14px', fontWeight: '800', color: 'white',
                        }}>M</div>
                        <span style={{ fontSize: '16px', fontWeight: '700', color: 'var(--text-primary)' }}>MedFlow</span>
                    </a>
                    <span style={{ color: 'var(--text-muted)', fontSize: '14px' }}>›</span>
                    <span style={{ fontSize: '14px', color: 'var(--text-secondary)' }}>Session {sessionId}</span>
                </div>

                <div style={{ display: 'flex', gap: '8px' }}>
                    <button className="btn-secondary" onClick={loadSample} style={{ fontSize: '12px', padding: '6px 12px' }}>
                        📋 Load Sample
                    </button>
                    {soapNote && (
                        <button className="btn-secondary" onClick={handleFHIRExport} style={{ fontSize: '12px', padding: '6px 12px' }}>
                            🏥 Export FHIR
                        </button>
                    )}
                </div>
            </header>

            {/* Agent Status Bar */}
            <div style={{
                padding: '12px 24px',
                display: 'flex', gap: '12px', overflowX: 'auto',
                borderBottom: '1px solid rgba(255,255,255,0.04)',
                background: 'rgba(17, 24, 39, 0.5)',
            }}>
                {agents.map((agent) => (
                    <div key={agent.name} className={`agent-status ${agent.status}`}>
                        <div className={`status-dot ${agent.status}`} />
                        <span>{agent.icon}</span>
                        <div>
                            <div style={{ fontSize: '12px', fontWeight: '600' }}>{agent.label}</div>
                            <div style={{ fontSize: '10px', opacity: 0.7 }}>{agent.message}</div>
                        </div>
                    </div>
                ))}
            </div>

            {/* Main Content */}
            <div style={{
                flex: 1, display: 'grid',
                gridTemplateColumns: '1fr 1fr',
                gap: '0',
            }}>

                {/* Left Panel — Input */}
                <div style={{
                    borderRight: '1px solid rgba(255,255,255,0.06)',
                    padding: '20px', display: 'flex', flexDirection: 'column', gap: '16px',
                    overflowY: 'auto', maxHeight: 'calc(100vh - 120px)',
                }}>
                    {/* Chief Complaint */}
                    <div>
                        <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            Chief Complaint
                        </label>
                        <input
                            value={chiefComplaint}
                            onChange={(e) => setChiefComplaint(e.target.value)}
                            placeholder="e.g., Persistent cough for 3 weeks"
                            style={{
                                width: '100%', padding: '10px 14px', marginTop: '6px',
                                borderRadius: '10px', background: 'rgba(255,255,255,0.04)',
                                border: '1px solid rgba(255,255,255,0.08)', color: 'var(--text-primary)',
                                fontSize: '14px', outline: 'none', fontFamily: 'inherit',
                            }}
                        />
                    </div>

                    {/* Voice Recording */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                        <button
                            className={`voice-btn ${isRecording ? 'recording' : ''}`}
                            onClick={toggleRecording}
                        >
                            <span style={{ fontSize: '28px' }}>{isRecording ? '⏹' : '🎙️'}</span>
                        </button>
                        <div>
                            <div style={{ fontSize: '14px', fontWeight: '600' }}>
                                {isRecording ? 'Recording...' : 'Voice Capture'}
                            </div>
                            <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                                {isRecording ? 'Click to stop recording' : 'Click to start recording conversation'}
                            </div>
                        </div>
                    </div>

                    {/* Transcript */}
                    <div style={{ flex: 1 }}>
                        <label style={{ fontSize: '12px', fontWeight: '600', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                            Clinical Transcript
                        </label>
                        <textarea
                            value={transcript}
                            onChange={(e) => setTranscript(e.target.value)}
                            placeholder="Type or dictate the clinical conversation here...&#10;&#10;Doctor: ...&#10;Patient: ..."
                            style={{
                                width: '100%', minHeight: '300px', padding: '14px', marginTop: '6px',
                                borderRadius: '12px', background: 'rgba(255,255,255,0.04)',
                                border: '1px solid rgba(255,255,255,0.08)', color: 'var(--text-primary)',
                                fontSize: '14px', lineHeight: 1.6, resize: 'vertical',
                                outline: 'none', fontFamily: 'inherit',
                            }}
                        />
                    </div>

                    {/* Image Upload */}
                    <div className="glass-card" style={{ padding: '16px' }}>
                        <div style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px' }}>
                            🫁 Medical Image (Optional)
                        </div>
                        <input
                            type="file"
                            accept="image/*"
                            onChange={handleImageUpload}
                            style={{ fontSize: '12px', color: 'var(--text-secondary)' }}
                        />
                        {imagePreview && (
                            <div style={{ marginTop: '8px' }}>
                                <img
                                    src={imagePreview}
                                    alt="Uploaded medical image"
                                    style={{
                                        maxWidth: '200px', maxHeight: '150px', borderRadius: '8px',
                                        border: '1px solid rgba(255,255,255,0.1)',
                                    }}
                                />
                            </div>
                        )}
                    </div>

                    {/* Lung Audio Upload (HeAR) */}
                    <div className="glass-card" style={{ padding: '16px' }}>
                        <div style={{ fontSize: '13px', fontWeight: '600', marginBottom: '4px' }}>
                            🎧 Lung Audio — HeAR Analysis (Optional)
                        </div>
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '8px' }}>
                            Upload a WAV recording of respiratory sounds for AI-powered auscultation
                        </div>
                        <input
                            type="file"
                            accept="audio/wav,audio/*"
                            onChange={handleAudioUpload}
                            style={{ fontSize: '12px', color: 'var(--text-secondary)' }}
                        />
                        {audioName && (
                            <div style={{ marginTop: '6px', fontSize: '12px', color: 'var(--accent-secondary)' }}>
                                🎵 {audioName}
                            </div>
                        )}
                    </div>

                    {/* Analyze Button */}
                    <button
                        className="btn-primary"
                        onClick={handleAnalyze}
                        disabled={isAnalyzing || !transcript.trim()}
                        style={{ justifyContent: 'center', padding: '16px', fontSize: '15px' }}
                    >
                        {isAnalyzing ? (
                            <><div className="spinner" /> Running AI Pipeline...</>
                        ) : (
                            <>🚀 Analyze with MedFlow</>
                        )}
                    </button>

                    {/* Errors */}
                    {errors.length > 0 && (
                        <div style={{
                            padding: '12px', borderRadius: '10px',
                            background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.2)',
                        }}>
                            <div style={{ fontSize: '13px', fontWeight: '600', color: '#ef4444', marginBottom: '6px' }}>⚠️ Errors</div>
                            {errors.map((err, i) => (
                                <div key={i} style={{ fontSize: '12px', color: '#fca5a5' }}>{err}</div>
                            ))}
                        </div>
                    )}
                </div>

                {/* Right Panel — Results */}
                <div style={{
                    padding: '20px', display: 'flex', flexDirection: 'column',
                    overflowY: 'auto', maxHeight: 'calc(100vh - 120px)',
                }}>
                    {/* Panel tabs */}
                    <div style={{
                        display: 'flex', gap: '4px', marginBottom: '16px',
                        padding: '4px', background: 'rgba(255,255,255,0.03)', borderRadius: '12px',
                    }}>
                        {[
                            { id: 'soap', label: '📋 SOAP Note' },
                            { id: 'diagnosis', label: '🧠 Diagnosis' },
                            { id: 'guidelines', label: '✅ Guidelines' },
                            { id: 'imaging', label: '🫁 Imaging' },
                        ].map((tab) => (
                            <button
                                key={tab.id}
                                onClick={() => setActivePanel(tab.id)}
                                style={{
                                    flex: 1, padding: '10px', borderRadius: '10px', border: 'none',
                                    background: activePanel === tab.id ? 'rgba(59,130,246,0.15)' : 'transparent',
                                    color: activePanel === tab.id ? 'var(--accent-primary)' : 'var(--text-muted)',
                                    fontSize: '13px', fontWeight: '600', cursor: 'pointer',
                                    transition: 'all 0.2s ease',
                                }}
                            >
                                {tab.label}
                            </button>
                        ))}
                    </div>

                    {/* SOAP Note Panel */}
                    {activePanel === 'soap' && (
                        <div>
                            {!soapNote ? (
                                <EmptyState icon="📋" title="SOAP Note" desc="Run the pipeline to generate a structured clinical note." />
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                    {soapNote.summary && (
                                        <div style={{
                                            padding: '12px 16px', background: 'rgba(59,130,246,0.08)',
                                            borderRadius: '10px', fontSize: '14px', fontWeight: '500',
                                            color: 'var(--accent-primary)', marginBottom: '8px',
                                        }}>
                                            💡 {soapNote.summary}
                                        </div>
                                    )}
                                    {[
                                        { key: 'subjective', label: 'Subjective', data: soapNote.subjective },
                                        { key: 'objective', label: 'Objective', data: soapNote.objective },
                                        { key: 'assessment', label: 'Assessment', data: soapNote.assessment },
                                        { key: 'plan', label: 'Plan', data: soapNote.plan },
                                    ].map((section) => (
                                        <div key={section.key} className={`soap-section ${section.key}`}>
                                            <h4>{section.label}</h4>
                                            <p style={{ fontSize: '14px', lineHeight: 1.6, color: 'var(--text-primary)', margin: 0 }}>
                                                {section.data.content}
                                            </p>
                                            <div className="confidence-bar">
                                                <div className="fill" style={{ width: `${section.data.confidence * 100}%` }} />
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}

                    {/* Diagnosis Panel */}
                    {activePanel === 'diagnosis' && (
                        <div>
                            {!diagnoses ? (
                                <EmptyState icon="🧠" title="Differential Diagnosis" desc="Run the pipeline to generate diagnostic suggestions." />
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                                    {diagnoses.primary_diagnosis && (
                                        <DiagnosisCard diagnosis={diagnoses.primary_diagnosis} isPrimary />
                                    )}
                                    {diagnoses.differentials.map((dx, i) => (
                                        <DiagnosisCard key={i} diagnosis={dx} />
                                    ))}
                                    {diagnoses.clinical_notes && (
                                        <div className="glass-card" style={{ padding: '14px', fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                                            <strong>Clinical Notes:</strong> {diagnoses.clinical_notes}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    )}

                    {/* Guidelines Panel */}
                    {activePanel === 'guidelines' && (
                        <div>
                            {!guidelines ? (
                                <EmptyState icon="✅" title="Guideline Verification" desc="Run the pipeline to check guideline compliance." />
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                                    <div style={{
                                        padding: '14px', borderRadius: '12px',
                                        background: guidelines.overall_status === 'adherent' ? 'rgba(16,185,129,0.08)' :
                                            guidelines.overall_status === 'partial' ? 'rgba(245,158,11,0.08)' : 'rgba(239,68,68,0.08)',
                                        border: `1px solid ${guidelines.overall_status === 'adherent' ? 'rgba(16,185,129,0.2)' :
                                            guidelines.overall_status === 'partial' ? 'rgba(245,158,11,0.2)' : 'rgba(239,68,68,0.2)'}`,
                                    }}>
                                        <span className={`badge badge-${guidelines.overall_status}`}>
                                            {guidelines.overall_status.replace('_', ' ')}
                                        </span>
                                        <span style={{ fontSize: '13px', marginLeft: '10px', color: 'var(--text-secondary)' }}>
                                            Overall Guideline Adherence
                                        </span>
                                    </div>

                                    {guidelines.results.map((result, i) => (
                                        <div key={i} className="glass-card" style={{ padding: '14px' }}>
                                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                                                <span style={{ fontSize: '14px', fontWeight: '600' }}>{result.guideline_name}</span>
                                                <span className={`badge badge-${result.status}`}>{result.status.replace('_', ' ')}</span>
                                            </div>
                                            {result.finding && <p style={{ fontSize: '13px', color: 'var(--text-secondary)', margin: '4px 0' }}><strong>Finding:</strong> {result.finding}</p>}
                                            {result.recommendation && <p style={{ fontSize: '13px', color: 'var(--text-secondary)', margin: '4px 0' }}><strong>Recommendation:</strong> {result.recommendation}</p>}
                                            {result.source && <p style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0' }}>Source: {result.source}</p>}
                                        </div>
                                    ))}

                                    {guidelines.contraindications.length > 0 && (
                                        <div style={{
                                            padding: '14px', borderRadius: '12px',
                                            background: 'rgba(239, 68, 68, 0.08)',
                                            border: '1px solid rgba(239, 68, 68, 0.2)',
                                        }}>
                                            <div style={{ fontSize: '13px', fontWeight: '600', color: '#ef4444', marginBottom: '6px' }}>⚠️ Contraindications</div>
                                            {guidelines.contraindications.map((c, i) => (
                                                <div key={i} style={{ fontSize: '13px', color: '#fca5a5', padding: '2px 0' }}>• {c}</div>
                                            ))}
                                        </div>
                                    )}

                                    {guidelines.missing_steps.length > 0 && (
                                        <div style={{
                                            padding: '14px', borderRadius: '12px',
                                            background: 'rgba(245, 158, 11, 0.08)',
                                            border: '1px solid rgba(245, 158, 11, 0.2)',
                                        }}>
                                            <div style={{ fontSize: '13px', fontWeight: '600', color: '#f59e0b', marginBottom: '6px' }}>📌 Missing Standard Steps</div>
                                            {guidelines.missing_steps.map((s, i) => (
                                                <div key={i} style={{ fontSize: '13px', color: '#fcd34d', padding: '2px 0' }}>• {s}</div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    )}

                    {/* Imaging Panel */}
                    {activePanel === 'imaging' && (
                        <div>
                            {!imaging && !hearResult ? (
                                <EmptyState icon="🫁" title="Medical Image & Audio Analysis" desc="Upload a medical image or lung audio and run the pipeline to analyze it." />
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                                    {/* HeAR Lung Audio Results */}
                                    {hearResult && (
                                        <>
                                            <div className="glass-card" style={{ padding: '14px', borderLeft: '3px solid #06b6d4' }}>
                                                <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '4px' }}>🎧 HeAR — Respiratory Audio Analysis</div>
                                                <div style={{ fontSize: '15px', fontWeight: '600', color: 'var(--accent-secondary)' }}>
                                                    {hearResult.primary_finding?.replace(/_/g, ' ').replace(/\b\w/g, (c: string) => c.toUpperCase()) || 'No findings'}
                                                </div>
                                                <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '2px' }}>
                                                    Confidence: {(hearResult.confidence * 100).toFixed(0)}%
                                                </div>
                                            </div>
                                            {hearResult.classifications?.length > 0 && (
                                                <div className="glass-card" style={{ padding: '14px' }}>
                                                    <div style={{ fontSize: '13px', fontWeight: '600', marginBottom: '10px' }}>Respiratory Sound Classifications</div>
                                                    {hearResult.classifications.map((c, i) => (
                                                        <div key={i} style={{
                                                            padding: '8px', marginBottom: '4px',
                                                            background: 'rgba(255,255,255,0.03)', borderRadius: '8px',
                                                        }}>
                                                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                                                <span style={{ fontSize: '13px', fontWeight: '500' }}>
                                                                    {c.label.replace(/_/g, ' ').replace(/\b\w/g, (ch: string) => ch.toUpperCase())}
                                                                </span>
                                                                <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{(c.score * 100).toFixed(0)}%</span>
                                                            </div>
                                                            <div className="confidence-bar" style={{ marginTop: '4px' }}>
                                                                <div className="fill" style={{ width: `${c.score * 100}%` }} />
                                                            </div>
                                                        </div>
                                                    ))}
                                                </div>
                                            )}
                                        </>
                                    )}

                                    {/* Image Analysis Results */}
                                    {imaging && (
                                        <>
                                            <div className="glass-card" style={{ padding: '14px' }}>
                                                <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '4px' }}>Models Used</div>
                                                <div style={{ fontSize: '13px', fontWeight: '600', color: 'var(--accent-secondary)' }}>{imaging.model_used}</div>
                                            </div>

                                    <div className="glass-card" style={{ padding: '14px' }}>
                                        <div style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px' }}>Impression</div>
                                        <p style={{ fontSize: '14px', lineHeight: 1.6, color: 'var(--text-primary)', margin: 0 }}>
                                            {imaging.impression}
                                        </p>
                                    </div>

                                    {imaging.findings.length > 0 && (
                                        <div className="glass-card" style={{ padding: '14px' }}>
                                            <div style={{ fontSize: '13px', fontWeight: '600', marginBottom: '10px' }}>Findings</div>
                                            {imaging.findings.map((f, i) => (
                                                <div key={i} style={{
                                                    padding: '10px', marginBottom: '6px',
                                                    background: 'rgba(255,255,255,0.03)', borderRadius: '8px',
                                                }}>
                                                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                                        <span style={{ fontSize: '13px', fontWeight: '500' }}>{f.finding}</span>
                                                        <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{(f.confidence * 100).toFixed(0)}%</span>
                                                    </div>
                                                    {f.location && <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '2px' }}>📍 {f.location}</div>}
                                                    <div className="confidence-bar" style={{ marginTop: '4px' }}>
                                                        <div className="fill" style={{ width: `${f.confidence * 100}%` }} />
                                                    </div>
                                                </div>
                                            ))}
                                        </div>
                                    )}

                                    {imaging.recommendations.length > 0 && (
                                        <div className="glass-card" style={{ padding: '14px' }}>
                                            <div style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px' }}>Recommendations</div>
                                            {imaging.recommendations.map((r, i) => (
                                                <div key={i} style={{ fontSize: '13px', color: 'var(--text-secondary)', padding: '3px 0' }}>→ {r}</div>
                                            ))}
                                        </div>
                                    )}
                                        </>
                                    )}
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </main>
    );
}

// --- Sub-components ---

function EmptyState({ icon, title, desc }: { icon: string; title: string; desc: string }) {
    return (
        <div style={{
            display: 'flex', flexDirection: 'column', alignItems: 'center',
            justifyContent: 'center', padding: '60px 20px', textAlign: 'center',
        }}>
            <div style={{ fontSize: '48px', marginBottom: '12px', opacity: 0.3 }}>{icon}</div>
            <div style={{ fontSize: '16px', fontWeight: '600', color: 'var(--text-secondary)', marginBottom: '6px' }}>{title}</div>
            <div style={{ fontSize: '13px', color: 'var(--text-muted)', maxWidth: '300px' }}>{desc}</div>
        </div>
    );
}

function DiagnosisCard({ diagnosis, isPrimary = false }: { diagnosis: any; isPrimary?: boolean }) {
    return (
        <div className="glass-card" style={{
            padding: '16px',
            borderLeft: isPrimary ? '3px solid var(--accent-primary)' : undefined,
        }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '8px' }}>
                <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        {isPrimary && <span style={{ fontSize: '11px', color: 'var(--accent-primary)', fontWeight: '700' }}>PRIMARY</span>}
                        <span style={{ fontSize: '15px', fontWeight: '600' }}>{diagnosis.condition}</span>
                    </div>
                    {diagnosis.icd10_code && (
                        <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>ICD-10: {diagnosis.icd10_code}</span>
                    )}
                </div>
                <div style={{ textAlign: 'right' }}>
                    <span className={`badge badge-${diagnosis.severity}`}>{diagnosis.severity}</span>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px' }}>
                        {(diagnosis.confidence * 100).toFixed(0)}% confidence
                    </div>
                </div>
            </div>

            {diagnosis.reasoning && (
                <p style={{ fontSize: '13px', color: 'var(--text-secondary)', lineHeight: 1.5, margin: '8px 0' }}>
                    {diagnosis.reasoning}
                </p>
            )}

            {diagnosis.recommended_tests?.length > 0 && (
                <div style={{ marginTop: '8px' }}>
                    <div style={{ fontSize: '11px', fontWeight: '600', color: 'var(--text-muted)', marginBottom: '4px' }}>RECOMMENDED TESTS</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
                        {diagnosis.recommended_tests.map((test: string, i: number) => (
                            <span key={i} style={{
                                padding: '3px 8px', borderRadius: '6px', fontSize: '11px',
                                background: 'rgba(6, 182, 212, 0.1)', color: 'var(--accent-secondary)',
                            }}>
                                {test}
                            </span>
                        ))}
                    </div>
                </div>
            )}

            {diagnosis.red_flags?.length > 0 && (
                <div style={{ marginTop: '8px' }}>
                    <div style={{ fontSize: '11px', fontWeight: '600', color: '#ef4444', marginBottom: '4px' }}>🚨 RED FLAGS</div>
                    {diagnosis.red_flags.map((flag: string, i: number) => (
                        <div key={i} style={{ fontSize: '12px', color: '#fca5a5', padding: '1px 0' }}>• {flag}</div>
                    ))}
                </div>
            )}
        </div>
    );
}

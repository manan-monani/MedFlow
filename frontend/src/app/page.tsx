'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { createSession } from '@/lib/api';

export default function Home() {
  const router = useRouter();
  const [isCreating, setIsCreating] = useState(false);
  const [chiefComplaint, setChiefComplaint] = useState('');

  async function handleNewSession() {
    setIsCreating(true);
    try {
      const session = await createSession({
        chief_complaint: chiefComplaint,
      });
      router.push(`/session/${session.id}`);
    } catch (error) {
      console.error('Failed to create session:', error);
      // Fallback: use a local ID
      const fallbackId = Math.random().toString(36).substring(2, 10);
      router.push(`/session/${fallbackId}?offline=true`);
    } finally {
      setIsCreating(false);
    }
  }

  return (
    <main style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <header style={{
        padding: '20px 40px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div style={{
            width: '36px', height: '36px', borderRadius: '10px',
            background: 'linear-gradient(135deg, #3b82f6, #06b6d4)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: '18px', fontWeight: '800', color: 'white',
          }}>M</div>
          <span style={{ fontSize: '20px', fontWeight: '700', color: 'var(--text-primary)' }}>MedFlow</span>
          <span style={{
            fontSize: '11px', padding: '2px 8px', borderRadius: '6px',
            background: 'rgba(59, 130, 246, 0.15)', color: 'var(--accent-primary)',
            fontWeight: '600',
          }}>AI</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Powered by</span>
          <span style={{ fontSize: '12px', color: 'var(--accent-secondary)', fontWeight: '600' }}>Google HAI-DEF</span>
        </div>
      </header>

      {/* Hero Section */}
      <div style={{
        flex: 1, display: 'flex', flexDirection: 'column',
        alignItems: 'center', justifyContent: 'center',
        padding: '60px 20px', textAlign: 'center',
      }}>
        {/* Glow background */}
        <div style={{
          position: 'absolute', width: '500px', height: '500px',
          background: 'radial-gradient(circle, rgba(59,130,246,0.08) 0%, transparent 70%)',
          borderRadius: '50%', filter: 'blur(60px)', pointerEvents: 'none',
        }} />

        <h1 style={{
          fontSize: '56px', fontWeight: '800', lineHeight: 1.1,
          marginBottom: '16px', position: 'relative',
          background: 'linear-gradient(135deg, #f1f5f9, #94a3b8)',
          WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
        }}>
          Clinical Intelligence,<br />
          <span style={{
            background: 'linear-gradient(135deg, #3b82f6, #06b6d4)',
            WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
          }}>Reimagined.</span>
        </h1>

        <p style={{
          fontSize: '18px', color: 'var(--text-secondary)', maxWidth: '600px',
          lineHeight: 1.6, marginBottom: '40px', position: 'relative',
        }}>
          Transform clinical conversations into structured SOAP notes, differential diagnoses,
          and guideline-verified care plans — powered by 4 specialized medical AI models.
        </p>

        {/* Model badges */}
        <div style={{
          display: 'flex', flexWrap: 'wrap', gap: '10px',
          justifyContent: 'center', marginBottom: '40px',
        }}>
          {[
            { name: 'MedGemma', desc: 'Clinical Reasoning', color: '#3b82f6' },
            { name: 'MedASR', desc: 'Medical Speech', color: '#8b5cf6' },
            { name: 'CXR Foundation', desc: 'Chest X-Ray', color: '#06b6d4' },
            { name: 'MedSigLIP', desc: 'Image Classification', color: '#10b981' },
          ].map((model) => (
            <div key={model.name} style={{
              padding: '8px 16px', borderRadius: '10px',
              background: `${model.color}10`, border: `1px solid ${model.color}30`,
              display: 'flex', alignItems: 'center', gap: '8px',
            }}>
              <div style={{
                width: '6px', height: '6px', borderRadius: '50%',
                background: model.color,
              }} />
              <span style={{ fontSize: '13px', fontWeight: '600', color: model.color }}>{model.name}</span>
              <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{model.desc}</span>
            </div>
          ))}
        </div>

        {/* New Session Card */}
        <div className="glass-card" style={{
          maxWidth: '480px', width: '100%', textAlign: 'left',
        }}>
          <h3 style={{ fontSize: '16px', fontWeight: '600', marginBottom: '16px' }}>
            🩺 Start New Clinical Session
          </h3>

          <label style={{ fontSize: '13px', color: 'var(--text-secondary)', display: 'block', marginBottom: '6px' }}>
            Chief Complaint (optional)
          </label>
          <textarea
            value={chiefComplaint}
            onChange={(e) => setChiefComplaint(e.target.value)}
            placeholder="e.g., Patient presents with persistent dry cough for 2 weeks..."
            style={{
              width: '100%', padding: '12px', borderRadius: '10px',
              background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
              color: 'var(--text-primary)', fontSize: '14px', resize: 'vertical',
              minHeight: '80px', outline: 'none', fontFamily: 'inherit',
            }}
          />

          <button
            className="btn-primary"
            onClick={handleNewSession}
            disabled={isCreating}
            style={{ width: '100%', justifyContent: 'center', marginTop: '16px', padding: '14px' }}
          >
            {isCreating ? (
              <><div className="spinner" style={{ width: '18px', height: '18px' }} /> Creating...</>
            ) : (
              <>▶ Begin Session</>
            )}
          </button>
        </div>

        {/* Features grid */}
        <div style={{
          display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '16px', maxWidth: '800px', width: '100%', marginTop: '60px',
        }}>
          {[
            { icon: '🎙️', title: 'Voice Capture', desc: 'Real-time speech-to-text with medical terminology' },
            { icon: '📋', title: 'SOAP Notes', desc: 'Auto-generated structured clinical documentation' },
            { icon: '🧠', title: 'Diagnosis', desc: 'AI-powered differential diagnosis with reasoning' },
            { icon: '✅', title: 'Guidelines', desc: 'Real-time clinical guideline verification' },
            { icon: '🫁', title: 'Imaging', desc: 'Chest X-ray analysis with CXR Foundation' },
            { icon: '🏥', title: 'FHIR Export', desc: 'HL7 FHIR R4 compliant data export' },
          ].map((feat) => (
            <div key={feat.title} className="glass-card" style={{ padding: '20px', textAlign: 'center' }}>
              <div style={{ fontSize: '28px', marginBottom: '8px' }}>{feat.icon}</div>
              <div style={{ fontSize: '14px', fontWeight: '600', marginBottom: '4px' }}>{feat.title}</div>
              <div style={{ fontSize: '12px', color: 'var(--text-muted)', lineHeight: 1.4 }}>{feat.desc}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Footer */}
      <footer style={{
        padding: '20px 40px', borderTop: '1px solid rgba(255,255,255,0.06)',
        textAlign: 'center', fontSize: '12px', color: 'var(--text-muted)',
      }}>
        MedFlow — Built for the MedGemma Impact Challenge ·
        Powered by Google Health AI Developer Foundations ·
        ⚠️ For demonstration purposes only — not for clinical use
      </footer>
    </main>
  );
}

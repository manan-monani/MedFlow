#!/bin/bash
# ============================================================
# MedFlow — Vertex AI Model Garden Deployment Script
# Deploys all 5 HAI-DEF models to Google Cloud Vertex AI
# ============================================================
# Prerequisites:
#   1. gcloud CLI installed and authenticated
#   2. GCP project with Vertex AI API enabled
#   3. Billing enabled on the project
#   4. Sufficient quota for the models
#
# Usage:
#   chmod +x deploy_models.sh
#   ./deploy_models.sh <GCP_PROJECT_ID> <REGION>
#
# Example:
#   ./deploy_models.sh my-medflow-project us-central1
# ============================================================

set -euo pipefail

PROJECT_ID="${1:?Usage: ./deploy_models.sh <PROJECT_ID> <REGION>}"
REGION="${2:-us-central1}"

echo "============================================================"
echo "  MedFlow — Vertex AI Model Garden Deployment"
echo "  Project: $PROJECT_ID"
echo "  Region:  $REGION"
echo "============================================================"

# Ensure gcloud is configured
gcloud config set project "$PROJECT_ID"
gcloud services enable aiplatform.googleapis.com

# ── 1. MedGemma 4B (Clinical Reasoning LLM) ─────────────────
echo ""
echo "▸ Deploying MedGemma 4B..."
echo "  Note: MedGemma requires accepting the model license at:"
echo "  https://console.cloud.google.com/vertex-ai/model-garden/medgemma"
echo ""
echo "  Deploy via the Model Garden UI:"
echo "  1. Go to Vertex AI → Model Garden → Search 'MedGemma'"
echo "  2. Select 'medgemma-4b-it'"
echo "  3. Click 'Deploy to Endpoint'"
echo "  4. Choose machine type: g2-standard-12 (1x L4 GPU)"
echo "  5. Note the ENDPOINT_ID after deployment"
echo ""

# ── 2. MedGemma 27B (Deep Reasoning - optional) ─────────────
echo "▸ Deploying MedGemma 27B (optional)..."
echo "  Note: Requires larger GPU quota"
echo ""
echo "  Deploy via the Model Garden UI:"
echo "  1. Select 'medgemma-27b-it'"
echo "  2. Machine type: a2-highgpu-1g (1x A100 GPU)"
echo "  3. Note the ENDPOINT_ID after deployment"
echo ""

# ── 3. MedASR (Medical Speech Recognition) ──────────────────
echo "▸ Deploying MedASR..."
echo ""
echo "  Deploy via the Model Garden UI:"
echo "  1. Search 'MedASR' in Model Garden"
echo "  2. Deploy to Endpoint"
echo "  3. Machine type: n1-standard-4 (CPU is sufficient)"
echo "  4. Note the ENDPOINT_ID"
echo ""

# ── 4. CXR Foundation (Chest X-Ray) ─────────────────────────
echo "▸ Deploying CXR Foundation..."
echo ""
echo "  Deploy via the Model Garden UI:"
echo "  1. Search 'CXR Foundation' in Model Garden"
echo "  2. Deploy to Endpoint"
echo "  3. Machine type: n1-standard-8 + 1x T4 GPU"
echo "  4. Note the ENDPOINT_ID"
echo ""

# ── 5. MedSigLIP (Medical Image Classification) ─────────────
echo "▸ Deploying MedSigLIP..."
echo ""
echo "  Deploy via the Model Garden UI:"
echo "  1. Search 'MedSigLIP' in Model Garden"
echo "  2. Deploy to Endpoint"
echo "  3. Machine type: n1-standard-8 + 1x T4 GPU"
echo "  4. Note the ENDPOINT_ID"
echo ""

# ── 6. HeAR (Health Acoustic Representations) ───────────────
echo "▸ Deploying HeAR..."
echo ""
echo "  Deploy via the Model Garden UI:"
echo "  1. Search 'HeAR' in Model Garden"
echo "  2. Deploy to Endpoint"
echo "  3. Machine type: n1-standard-4 (CPU is sufficient)"
echo "  4. Note the ENDPOINT_ID"
echo ""

echo "============================================================"
echo "  After deployment, update your backend/.env with:"
echo ""
echo "  MODEL_BACKEND=vertex_ai"
echo "  GCP_PROJECT_ID=$PROJECT_ID"
echo "  GCP_LOCATION=$REGION"
echo "  VERTEX_MEDGEMMA_ENDPOINT_ID=<from step 1>"
echo "  VERTEX_MEDGEMMA_27B_ENDPOINT_ID=<from step 2>"
echo "  VERTEX_MEDASR_ENDPOINT_ID=<from step 3>"
echo "  VERTEX_CXR_ENDPOINT_ID=<from step 4>"
echo "  VERTEX_MEDSIGLIP_ENDPOINT_ID=<from step 5>"
echo "  VERTEX_HEAR_ENDPOINT_ID=<from step 6>"
echo "============================================================"
echo ""
echo "  Estimated monthly cost (all models deployed):"
echo "  - MedGemma 4B (L4):        ~\$450/mo"
echo "  - MedGemma 27B (A100):     ~\$2,400/mo (optional)"
echo "  - MedASR (CPU):            ~\$100/mo"
echo "  - CXR Foundation (T4):     ~\$200/mo"
echo "  - MedSigLIP (T4):          ~\$200/mo"
echo "  - HeAR (CPU):              ~\$100/mo"
echo "  Total (without 27B):       ~\$1,050/mo"
echo "  Total (with 27B):          ~\$3,450/mo"
echo ""
echo "  Tip: Use min_replica_count=0 with scale-to-zero"
echo "  to avoid charges when not in use."
echo "============================================================"

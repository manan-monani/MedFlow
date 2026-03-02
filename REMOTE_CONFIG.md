# MedFlow — Remote Configuration Guide

## Overview

MedFlow uses **5 Google HAI-DEF models** that run remotely on either:
- **HuggingFace Inference API** (free tier, good for development)
- **Google Vertex AI Model Garden** (production, requires GCP project + billing)

No models run locally. Your local machine only runs the FastAPI backend + Next.js frontend.

---

## Option A: HuggingFace (Quick Start / Free)

This is the fastest way to get MedFlow running. Uses HuggingFace's free serverless inference.

### Steps:

1. **Create a HuggingFace account** at https://huggingface.co/join

2. **Get an API token** at https://huggingface.co/settings/tokens
   - Create a new token with "Read" access
   
3. **Accept model licenses** (required for gated models):
   - MedGemma: https://huggingface.co/google/medgemma-4b-it → Click "Agree and access"
   - MedASR: https://huggingface.co/google/medasr (if available)
   - CXR Foundation: https://huggingface.co/google/cxr-foundation
   - MedSigLIP: https://huggingface.co/google/medsiglip-base-patch16-224
   - HeAR: https://huggingface.co/google/hear

4. **Configure your `.env`**:
   ```
   MODEL_BACKEND=huggingface
   HF_TOKEN=hf_your_actual_token_here
   ENABLE_MEDASR=false
   ENABLE_IMAGING=true
   ENABLE_HEAR=false
   ```

### Limitations:
- Free tier has rate limits (may timeout on busy models)
- MedGemma 27B not available on free tier
- Some models may not be available on HF Serverless yet
- HeAR may require a dedicated HF Inference Endpoint ($$$)

---

## Option B: Google Vertex AI Model Garden (Production)

This is the recommended setup for the competition submission. All 5 models run on Vertex AI.

### Prerequisites:
- Google Cloud account with billing enabled
- `gcloud` CLI installed: https://cloud.google.com/sdk/docs/install

### Step 1: Set Up GCP Project

```bash
# Create or select a project
gcloud projects create medflow-project --name="MedFlow"
gcloud config set project medflow-project

# Enable required APIs
gcloud services enable aiplatform.googleapis.com
gcloud services enable compute.googleapis.com

# Enable billing (via console)
# https://console.cloud.google.com/billing
```

### Step 2: Create a Service Account

```bash
# Create service account
gcloud iam service-accounts create medflow-sa \
    --display-name="MedFlow Service Account"

# Grant Vertex AI permissions
gcloud projects add-iam-policy-binding medflow-project \
    --member="serviceAccount:medflow-sa@medflow-project.iam.gserviceaccount.com" \
    --role="roles/aiplatform.user"

# Create and download key
gcloud iam service-accounts keys create gcp-key.json \
    --iam-account=medflow-sa@medflow-project.iam.gserviceaccount.com

# Move key to backend directory
mv gcp-key.json backend/gcp-key.json
```

### Step 3: Deploy Models from Model Garden

Go to **Vertex AI → Model Garden** in the Google Cloud Console:
https://console.cloud.google.com/vertex-ai/model-garden

Deploy each model and note the **Endpoint ID** (a number like `1234567890123456789`):

| Model | Search Term | Machine Type | Est. Cost/mo |
|-------|------------|--------------|--------------|
| MedGemma 4B | `medgemma` | g2-standard-12 (1x L4) | ~$450 |
| MedGemma 27B | `medgemma` | a2-highgpu-1g (1x A100) | ~$2,400 |
| MedASR | `medasr` | n1-standard-4 (CPU) | ~$100 |
| CXR Foundation | `cxr-foundation` | n1-standard-8 + T4 | ~$200 |
| MedSigLIP | `medsiglip` | n1-standard-8 + T4 | ~$200 |
| HeAR | `hear` | n1-standard-4 (CPU) | ~$100 |

**Tips:**
- Set `minReplicaCount: 0` to enable scale-to-zero (saves $ when idle)
- Start with just MedGemma 4B to verify the setup works
- MedGemma 27B is optional (4B handles most tasks well)

### Step 4: Configure `.env`

```env
MODEL_BACKEND=vertex_ai
GCP_PROJECT_ID=medflow-project
GCP_LOCATION=us-central1
GOOGLE_APPLICATION_CREDENTIALS=gcp-key.json

VERTEX_MEDGEMMA_ENDPOINT_ID=1234567890123456789
VERTEX_MEDGEMMA_27B_ENDPOINT_ID=
VERTEX_MEDASR_ENDPOINT_ID=2345678901234567890
VERTEX_CXR_ENDPOINT_ID=3456789012345678901
VERTEX_MEDSIGLIP_ENDPOINT_ID=4567890123456789012
VERTEX_HEAR_ENDPOINT_ID=5678901234567890123

ENABLE_MEDASR=true
ENABLE_IMAGING=true
ENABLE_HEAR=true
ENABLE_FHIR_EXPORT=true
```

### Step 5: Verify Connection

```bash
cd backend
python -c "
from config import get_settings
s = get_settings()
print(f'Backend: {s.MODEL_BACKEND}')
print(f'Project: {s.GCP_PROJECT_ID}')
print(f'MedGemma endpoint: {s.VERTEX_MEDGEMMA_ENDPOINT_ID}')
"
```

---

## Model Details & What You're Getting

| Model | What It Does | Input | Output |
|-------|-------------|-------|--------|
| **MedGemma 4B** | Clinical reasoning, SOAP notes, diagnosis, guidelines | Text | Text (JSON) |
| **MedGemma 27B** | Deep reasoning (optional, higher accuracy) | Text | Text (JSON) |
| **MedASR** | Medical speech-to-text | Audio (WAV/MP3) | Transcript text |
| **CXR Foundation** | Chest X-ray embedding + classification | Image (DICOM/PNG) | Embeddings + labels |
| **MedSigLIP** | Zero-shot medical image classification | Image + text labels | Label scores |
| **HeAR** | Respiratory audio analysis | Audio (WAV) | Sound classifications |

---

## Troubleshooting

### "403 Permission Denied" from Vertex AI
- Ensure the service account has `roles/aiplatform.user`
- Check that the model endpoint is in the same region as `GCP_LOCATION`

### "Model endpoint not found"
- Verify the endpoint ID is correct (just the number, not the full resource name)
- Ensure the endpoint is deployed and status is "Ready" in the console

### "Quota exceeded"
- Request GPU quota increase at: https://console.cloud.google.com/iam-admin/quotas
- Filter by "NVIDIA" to find GPU quotas for your region

### HuggingFace "Model is loading" (503)
- Free serverless models take 30-60s to cold start
- Retry after a minute — the model needs to load into memory

### HeAR audio format errors
- HeAR expects WAV format, 16kHz mono
- The client automatically resamples, but input must be valid audio

---

## Cost Optimization Tips

1. **Use HuggingFace for development** — it's free
2. **Scale-to-zero** on Vertex AI endpoints (set min replicas to 0)
3. **Deploy only models you need** — Start with MedGemma 4B only
4. **Undeploy endpoints when not in use** during development
5. **Use spot/preemptible instances** for non-production testing

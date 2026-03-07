# MedFlow — AWS Deployment Guide

Complete guide to deploying MedFlow on AWS with Infrastructure as Code (Terraform) and CI/CD (GitHub Actions).

## Architecture Overview

```
                         ┌─────────────────────────────────────────────────┐
                         │                   AWS Cloud                     │
                         │                                                 │
  Users ──── Internet ───┼──► ALB (HTTPS) ──┬──► ECS Fargate (Frontend)   │
                         │                  │    Next.js :3000             │
                         │                  │                              │
                         │                  └──► ECS Fargate (Backend)     │
                         │                       FastAPI :8000             │
                         │                       │                         │
                         │     ┌─────────────────┼──────────────┐          │
                         │     │                 │              │          │
                         │     ▼                 ▼              ▼          │
                         │  SageMaker        SageMaker      RDS Postgres  │
                         │  MedGemma(GPU)    CXR/SigLIP/    (Sessions)    │
                         │                   HeAR/MedASR                  │
                         │                                                 │
                         │  Secrets Manager   CloudWatch    ECR            │
                         │  (API keys)        (Logs)        (Images)      │
                         └─────────────────────────────────────────────────┘
```

## Prerequisites

1. **AWS Account** with admin access
2. **AWS CLI v2** installed and configured (`aws configure`)
3. **Terraform >= 1.5** installed
4. **Docker** installed
5. **GitHub repository** with push access
6. **Domain name** (optional, for HTTPS)

## Step-by-Step Deployment

### 1. Bootstrap Terraform State

This creates the S3 bucket and DynamoDB table for remote state management.
Run this only once:

```bash
cd infra/terraform
chmod +x bootstrap.sh
./bootstrap.sh us-east-1
```

After bootstrap, uncomment the `backend "s3"` block in `infra/terraform/main.tf`.

### 2. Create GitHub OIDC Provider for CI/CD

Create an IAM OIDC identity provider so GitHub Actions can authenticate without long-lived keys:

```bash
# Create OIDC provider
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1

# Create the deploy role (replace YOUR_GITHUB_ORG/YOUR_REPO)
cat > /tmp/trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:YOUR_GITHUB_ORG/YOUR_REPO:*"
        }
      }
    }
  ]
}
EOF

# Replace ACCOUNT_ID with your AWS account ID
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
sed -i "s/ACCOUNT_ID/$ACCOUNT_ID/g" /tmp/trust-policy.json

aws iam create-role \
  --role-name medflow-github-deploy-role \
  --assume-role-policy-document file:///tmp/trust-policy.json

# Attach necessary policies
aws iam attach-role-policy --role-name medflow-github-deploy-role \
  --policy-arn arn:aws:iam::aws:policy/AmazonECS_FullAccess
aws iam attach-role-policy --role-name medflow-github-deploy-role \
  --policy-arn arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryPowerUser
aws iam attach-role-policy --role-name medflow-github-deploy-role \
  --policy-arn arn:aws:iam::aws:policy/AmazonSageMakerFullAccess
aws iam attach-role-policy --role-name medflow-github-deploy-role \
  --policy-arn arn:aws:iam::aws:policy/SecretsManagerReadWrite
```

### 3. Set GitHub Secrets

Go to your GitHub repo → Settings → Secrets and variables → Actions, and add:

| Secret Name | Value |
|---|---|
| `AWS_DEPLOY_ROLE_ARN` | `arn:aws:iam::<ACCOUNT_ID>:role/medflow-github-deploy-role` |
| `API_URL` | `https://medflow.example.com` (your domain) |

### 4. Configure Terraform Variables

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` with your values:
- `domain_name` — your domain
- `certificate_arn` — ACM certificate ARN (create via AWS Certificate Manager)
- `hf_token` — your HuggingFace token
- Model deployment flags (`deploy_medgemma`, `deploy_cxr`, etc.)

### 5. Deploy Infrastructure

```bash
cd infra/terraform

# Initialize Terraform
terraform init

# Preview changes
terraform plan -var-file="terraform.tfvars"

# Apply (creates all AWS resources)
terraform apply -var-file="terraform.tfvars"
```

This creates:
- **VPC** with public/private subnets, NAT gateway
- **ECS Fargate** cluster with backend + frontend services
- **ALB** with HTTPS, path-based routing (/api/* → backend, /* → frontend)
- **RDS PostgreSQL** in private subnet
- **SageMaker endpoints** for all medical AI models
- **ECR repositories** for Docker images
- **IAM roles** with least-privilege permissions
- **CloudWatch** log groups with 30-day retention
- **Auto-scaling** for ECS services and SageMaker

### 6. Build & Push Initial Docker Images

After Terraform creates ECR repositories, push the initial images:

```bash
# Get ECR URLs from Terraform output
BACKEND_ECR=$(terraform output -raw backend_ecr_url)
FRONTEND_ECR=$(terraform output -raw frontend_ecr_url)
REGION=us-east-1

# Login to ECR
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $BACKEND_ECR

# Build and push backend
docker build -t $BACKEND_ECR:latest -f Dockerfile.backend .
docker push $BACKEND_ECR:latest

# Build and push frontend
docker build -t $FRONTEND_ECR:latest -f Dockerfile.frontend \
  --build-arg NEXT_PUBLIC_API_URL=https://medflow.example.com .
docker push $FRONTEND_ECR:latest

# Force ECS to pull new images
aws ecs update-service --cluster medflow-prod-cluster --service medflow-prod-backend --force-new-deployment
aws ecs update-service --cluster medflow-prod-cluster --service medflow-prod-frontend --force-new-deployment
```

### 7. Configure DNS

Point your domain to the ALB:
```bash
ALB_DNS=$(terraform output -raw alb_dns_name)
echo "Create a CNAME record: medflow.example.com → $ALB_DNS"
```

In your DNS provider, create:
- **CNAME** `medflow.example.com` → `<ALB_DNS_NAME>`

## CI/CD Pipeline

### How It Works

The CI/CD pipeline is fully automated via GitHub Actions:

```
Push to main ──► Lint & Test ──► Build Docker Images ──► Push to ECR ──► Deploy to ECS
                                                                          (rolling update)
```

**On Pull Requests:**
- Runs lint (Ruff for Python, ESLint for TypeScript)
- Builds frontend to catch compile errors
- Terraform plan (if infra changes) — posts plan as PR comment

**On Merge to Main:**
- All of the above, plus:
- Builds Docker images tagged with commit SHA
- Pushes to ECR
- Updates ECS task definitions with new image
- Rolling deployment with health checks
- Auto-rollback on failure (circuit breaker)

### Infrastructure Changes

Terraform changes follow the same workflow:
- **PR**: `terraform plan` runs automatically, output posted as comment
- **Merge**: `terraform apply` runs automatically

### Files

| File | Purpose |
|---|---|
| `.github/workflows/ci-cd.yml` | App CI/CD (lint, build, deploy to ECS) |
| `.github/workflows/terraform.yml` | Infra CI/CD (plan on PR, apply on merge) |

## Infrastructure as Code Structure

```
infra/terraform/
├── main.tf                     # Root module — wires everything together
├── variables.tf                # All configurable parameters
├── outputs.tf                  # Deployment output values
├── terraform.tfvars.example    # Example configuration
├── bootstrap.sh                # One-time state backend setup
└── modules/
    ├── networking/             # VPC, subnets, NAT, routing
    ├── ecr/                    # Docker image repositories
    ├── ecs/                    # Fargate cluster, services, auto-scaling
    ├── alb/                    # Load balancer, HTTPS, routing rules
    ├── rds/                    # PostgreSQL database
    ├── sagemaker/              # ML model endpoints (5 models)
    ├── iam/                    # Roles & policies
    └── secrets/                # Secrets Manager entries
```

## Model Backend Configuration

The backend now supports three model backends via the `MODEL_BACKEND` env var:

| Backend | Use Case | Config |
|---|---|---|
| `huggingface` | Development (free tier) | Set `HF_TOKEN` |
| `vertex_ai` | GCP production | Set `GCP_PROJECT_ID`, `VERTEX_*_ENDPOINT_ID` |
| `sagemaker` | AWS production | Set `AWS_REGION`, `SAGEMAKER_*_ENDPOINT` |

For AWS deployment, the ECS task definition sets `MODEL_BACKEND=sagemaker` and passes SageMaker endpoint names automatically from Terraform outputs.

## Cost Estimates

| Resource | Monthly Cost (approx.) |
|---|---|
| ECS Fargate (2 backend + 2 frontend) | ~$75 |
| ALB | ~$25 |
| RDS db.t3.micro | ~$15 |
| NAT Gateway | ~$35 |
| SageMaker MedGemma (ml.g5.2xlarge) | ~$900 |
| SageMaker CXR + MedSigLIP (ml.m5.xlarge) | ~$350 |
| ECR, CloudWatch, Secrets | ~$10 |
| **Total (all models)** | **~$1,410/mo** |
| **Total (MedGemma only)** | **~$1,060/mo** |

> Tip: Use SageMaker Serverless Inference or scale-to-zero for dev environments.

## Troubleshooting

### View logs
```bash
# Backend logs
aws logs tail /ecs/medflow-prod-backend --follow

# Frontend logs
aws logs tail /ecs/medflow-prod-frontend --follow
```

### Check ECS service status
```bash
aws ecs describe-services \
  --cluster medflow-prod-cluster \
  --services medflow-prod-backend medflow-prod-frontend
```

### Check SageMaker endpoint status
```bash
aws sagemaker describe-endpoint --endpoint-name medflow-prod-medgemma
```

### Force redeploy
```bash
aws ecs update-service --cluster medflow-prod-cluster \
  --service medflow-prod-backend --force-new-deployment
```

### Rollback
ECS has automatic rollback via circuit breaker. For manual rollback:
```bash
# List recent task definitions
aws ecs list-task-definitions --family-prefix medflow-prod-backend --sort DESC

# Update service to use a previous task definition
aws ecs update-service --cluster medflow-prod-cluster \
  --service medflow-prod-backend \
  --task-definition medflow-prod-backend:<PREVIOUS_REVISION>
```

## Destroying Infrastructure

To tear down all AWS resources:
```bash
cd infra/terraform
terraform destroy -var-file="terraform.tfvars"
```

> **Warning**: This deletes everything including the database. Make sure to back up data first.

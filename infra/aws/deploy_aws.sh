#!/bin/bash
# ============================================================
# MedFlow — AWS ECS Fargate Deployment Script
# Deploys the MedFlow backend + frontend to AWS ECS
# ============================================================
# Prerequisites:
#   1. AWS CLI configured (aws configure)
#   2. Docker installed
#   3. ECR repositories created
#   4. ECS cluster created
#   5. Secrets stored in AWS Secrets Manager
#
# Usage:
#   chmod +x deploy_aws.sh
#   ./deploy_aws.sh <AWS_ACCOUNT_ID> <AWS_REGION>
# ============================================================

set -euo pipefail

ACCOUNT_ID="${1:?Usage: ./deploy_aws.sh <AWS_ACCOUNT_ID> <AWS_REGION>}"
REGION="${2:-us-east-1}"
ECR_BACKEND="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/medflow-backend"
ECR_FRONTEND="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/medflow-frontend"
CLUSTER_NAME="medflow-cluster"

echo "============================================================"
echo "  MedFlow — AWS ECS Deployment"
echo "  Account: $ACCOUNT_ID"
echo "  Region:  $REGION"
echo "============================================================"

# ── Step 1: Authenticate Docker to ECR ───────────────────────
echo "▸ Logging into ECR..."
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"

# ── Step 2: Build and push backend image ─────────────────────
echo "▸ Building backend image..."
docker build -t medflow-backend -f Dockerfile.backend .
docker tag medflow-backend:latest "$ECR_BACKEND:latest"
docker push "$ECR_BACKEND:latest"

# ── Step 3: Build and push frontend image ────────────────────
echo "▸ Building frontend image..."
docker build -t medflow-frontend -f Dockerfile.frontend \
    --build-arg NEXT_PUBLIC_API_URL="https://api.medflow.example.com" .
docker tag medflow-frontend:latest "$ECR_FRONTEND:latest"
docker push "$ECR_FRONTEND:latest"

# ── Step 4: Register task definition ─────────────────────────
echo "▸ Registering ECS task definition..."
# Replace ACCOUNT_ID placeholder in task definition
sed "s/ACCOUNT_ID/$ACCOUNT_ID/g" infra/aws/ecs-task-definition.json > /tmp/task-def.json
aws ecs register-task-definition --cli-input-json file:///tmp/task-def.json --region "$REGION"

# ── Step 5: Update service ───────────────────────────────────
echo "▸ Updating ECS service..."
aws ecs update-service \
    --cluster "$CLUSTER_NAME" \
    --service medflow-backend \
    --task-definition medflow-backend \
    --force-new-deployment \
    --region "$REGION"

echo ""
echo "============================================================"
echo "  Deployment initiated!"
echo "  Monitor: https://$REGION.console.aws.amazon.com/ecs"
echo "============================================================"

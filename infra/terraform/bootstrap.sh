#!/bin/bash
# ============================================================
# MedFlow — Terraform State Bootstrap
# Creates S3 bucket + DynamoDB table for remote state management
# Run this ONCE before first terraform init
# ============================================================
# Usage: ./bootstrap.sh <AWS_REGION>
# ============================================================

set -euo pipefail

REGION="${1:-us-east-1}"
STATE_BUCKET="medflow-terraform-state"
LOCK_TABLE="medflow-terraform-locks"

echo "============================================================"
echo "  MedFlow — Terraform State Bootstrap"
echo "  Region: $REGION"
echo "============================================================"

# Create S3 bucket for state
echo "Creating S3 bucket: $STATE_BUCKET"
if [ "$REGION" = "us-east-1" ]; then
  aws s3api create-bucket \
    --bucket "$STATE_BUCKET" \
    --region "$REGION"
else
  aws s3api create-bucket \
    --bucket "$STATE_BUCKET" \
    --region "$REGION" \
    --create-bucket-configuration LocationConstraint="$REGION"
fi

# Enable versioning
aws s3api put-bucket-versioning \
  --bucket "$STATE_BUCKET" \
  --versioning-configuration Status=Enabled

# Enable encryption
aws s3api put-bucket-encryption \
  --bucket "$STATE_BUCKET" \
  --server-side-encryption-configuration '{
    "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms"}}]
  }'

# Block public access
aws s3api put-public-access-block \
  --bucket "$STATE_BUCKET" \
  --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

# Create DynamoDB table for state locking
echo "Creating DynamoDB table: $LOCK_TABLE"
aws dynamodb create-table \
  --table-name "$LOCK_TABLE" \
  --attribute-definitions AttributeName=LockID,AttributeType=S \
  --key-schema AttributeName=LockID,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region "$REGION"

echo ""
echo "Bootstrap complete! Now uncomment the backend block in main.tf"
echo "and run: cd infra/terraform && terraform init"

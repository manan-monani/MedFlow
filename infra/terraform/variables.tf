# ============================================================
# MedFlow — Terraform Variables
# ============================================================

# ── General ──────────────────────────────────────────────────

variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "medflow"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "domain_name" {
  description = "Domain name for the application (e.g., medflow.example.com)"
  type        = string
}

variable "certificate_arn" {
  description = "ARN of ACM certificate for HTTPS (must cover domain_name)"
  type        = string
  default     = ""
}

# ── Networking ───────────────────────────────────────────────

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

# ── Database ─────────────────────────────────────────────────

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.micro"
}

# ── Secrets ──────────────────────────────────────────────────

variable "hf_token" {
  description = "HuggingFace API token"
  type        = string
  sensitive   = true
}

# ── ECS Configuration ────────────────────────────────────────

variable "backend_desired_count" {
  description = "Number of backend ECS tasks"
  type        = number
  default     = 2
}

variable "frontend_desired_count" {
  description = "Number of frontend ECS tasks"
  type        = number
  default     = 2
}

variable "backend_cpu" {
  description = "Backend task CPU units (1024 = 1 vCPU)"
  type        = number
  default     = 1024
}

variable "backend_memory" {
  description = "Backend task memory in MiB"
  type        = number
  default     = 2048
}

variable "frontend_cpu" {
  description = "Frontend task CPU units"
  type        = number
  default     = 512
}

variable "frontend_memory" {
  description = "Frontend task memory in MiB"
  type        = number
  default     = 1024
}

# ── SageMaker Model Deployment ───────────────────────────────

variable "deploy_medgemma" {
  description = "Deploy MedGemma model on SageMaker"
  type        = bool
  default     = true
}

variable "deploy_cxr" {
  description = "Deploy CXR Foundation model on SageMaker"
  type        = bool
  default     = true
}

variable "deploy_medsiglip" {
  description = "Deploy MedSigLIP model on SageMaker"
  type        = bool
  default     = true
}

variable "deploy_hear" {
  description = "Deploy HeAR model on SageMaker"
  type        = bool
  default     = false
}

variable "deploy_medasr" {
  description = "Deploy MedASR model on SageMaker"
  type        = bool
  default     = false
}

variable "medgemma_instance_type" {
  description = "SageMaker instance type for MedGemma (needs GPU)"
  type        = string
  default     = "ml.g5.2xlarge"
}

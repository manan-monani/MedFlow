# ============================================================
# MedFlow — SageMaker Module
# Deploys medical AI models as SageMaker real-time endpoints
# ============================================================
#
# Models deployed from HuggingFace Hub via SageMaker HuggingFace DLC:
#   - MedGemma 4B (clinical reasoning) — GPU required
#   - CXR Foundation (chest X-ray embeddings)
#   - MedSigLIP (medical image classification)
#   - HeAR (respiratory audio analysis)
#   - MedASR (medical speech-to-text)
# ============================================================

variable "project_name" { type = string }
variable "environment" { type = string }
variable "sagemaker_execution_role_arn" { type = string }
variable "deploy_medgemma" { type = bool }
variable "deploy_cxr" { type = bool }
variable "deploy_medsiglip" { type = bool }
variable "deploy_hear" { type = bool }
variable "deploy_medasr" { type = bool }
variable "medgemma_instance_type" {
  type    = string
  default = "ml.g5.2xlarge"
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
}

# ============================================================
# MedGemma 4B — Primary Clinical Reasoning Model
# ============================================================

resource "aws_sagemaker_model" "medgemma" {
  count              = var.deploy_medgemma ? 1 : 0
  name               = "${local.name_prefix}-medgemma"
  execution_role_arn = var.sagemaker_execution_role_arn

  primary_container {
    image = "763104351884.dkr.ecr.us-east-1.amazonaws.com/huggingface-pytorch-tgi-inference:2.4.0-tgi2.4.0-gpu-py311-cu124-ubuntu22.04"
    environment = {
      HF_MODEL_ID             = "google/medgemma-4b-it"
      SM_NUM_GPUS             = "1"
      MAX_INPUT_LENGTH        = "4096"
      MAX_TOTAL_TOKENS        = "8192"
      HF_TOKEN                = "" # Set via AWS Secrets Manager in ECS
    }
  }

  tags = { Name = "${local.name_prefix}-medgemma" }
}

resource "aws_sagemaker_endpoint_configuration" "medgemma" {
  count = var.deploy_medgemma ? 1 : 0
  name  = "${local.name_prefix}-medgemma-config"

  production_variants {
    variant_name           = "primary"
    model_name             = aws_sagemaker_model.medgemma[0].name
    instance_type          = var.medgemma_instance_type
    initial_instance_count = 1
    initial_variant_weight = 1.0
  }

  tags = { Name = "${local.name_prefix}-medgemma-config" }
}

resource "aws_sagemaker_endpoint" "medgemma" {
  count                = var.deploy_medgemma ? 1 : 0
  name                 = "${local.name_prefix}-medgemma"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.medgemma[0].name

  tags = { Name = "${local.name_prefix}-medgemma" }
}

# ============================================================
# CXR Foundation — Chest X-Ray Analysis
# ============================================================

resource "aws_sagemaker_model" "cxr" {
  count              = var.deploy_cxr ? 1 : 0
  name               = "${local.name_prefix}-cxr"
  execution_role_arn = var.sagemaker_execution_role_arn

  primary_container {
    image = "763104351884.dkr.ecr.us-east-1.amazonaws.com/huggingface-pytorch-inference:2.4.0-transformers4.47.1-cpu-py311-ubuntu22.04"
    environment = {
      HF_MODEL_ID = "google/cxr-foundation"
      HF_TASK     = "feature-extraction"
    }
  }

  tags = { Name = "${local.name_prefix}-cxr" }
}

resource "aws_sagemaker_endpoint_configuration" "cxr" {
  count = var.deploy_cxr ? 1 : 0
  name  = "${local.name_prefix}-cxr-config"

  production_variants {
    variant_name           = "primary"
    model_name             = aws_sagemaker_model.cxr[0].name
    instance_type          = "ml.m5.xlarge"
    initial_instance_count = 1
    initial_variant_weight = 1.0
  }

  tags = { Name = "${local.name_prefix}-cxr-config" }
}

resource "aws_sagemaker_endpoint" "cxr" {
  count                = var.deploy_cxr ? 1 : 0
  name                 = "${local.name_prefix}-cxr"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.cxr[0].name

  tags = { Name = "${local.name_prefix}-cxr" }
}

# ============================================================
# MedSigLIP — Medical Image Classification
# ============================================================

resource "aws_sagemaker_model" "medsiglip" {
  count              = var.deploy_medsiglip ? 1 : 0
  name               = "${local.name_prefix}-medsiglip"
  execution_role_arn = var.sagemaker_execution_role_arn

  primary_container {
    image = "763104351884.dkr.ecr.us-east-1.amazonaws.com/huggingface-pytorch-inference:2.4.0-transformers4.47.1-cpu-py311-ubuntu22.04"
    environment = {
      HF_MODEL_ID = "google/medsiglip-base-patch16-224"
      HF_TASK     = "zero-shot-image-classification"
    }
  }

  tags = { Name = "${local.name_prefix}-medsiglip" }
}

resource "aws_sagemaker_endpoint_configuration" "medsiglip" {
  count = var.deploy_medsiglip ? 1 : 0
  name  = "${local.name_prefix}-medsiglip-config"

  production_variants {
    variant_name           = "primary"
    model_name             = aws_sagemaker_model.medsiglip[0].name
    instance_type          = "ml.m5.xlarge"
    initial_instance_count = 1
    initial_variant_weight = 1.0
  }

  tags = { Name = "${local.name_prefix}-medsiglip-config" }
}

resource "aws_sagemaker_endpoint" "medsiglip" {
  count                = var.deploy_medsiglip ? 1 : 0
  name                 = "${local.name_prefix}-medsiglip"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.medsiglip[0].name

  tags = { Name = "${local.name_prefix}-medsiglip" }
}

# ============================================================
# HeAR — Respiratory Audio Analysis
# ============================================================

resource "aws_sagemaker_model" "hear" {
  count              = var.deploy_hear ? 1 : 0
  name               = "${local.name_prefix}-hear"
  execution_role_arn = var.sagemaker_execution_role_arn

  primary_container {
    image = "763104351884.dkr.ecr.us-east-1.amazonaws.com/huggingface-pytorch-inference:2.4.0-transformers4.47.1-cpu-py311-ubuntu22.04"
    environment = {
      HF_MODEL_ID = "google/hear"
      HF_TASK     = "feature-extraction"
    }
  }

  tags = { Name = "${local.name_prefix}-hear" }
}

resource "aws_sagemaker_endpoint_configuration" "hear" {
  count = var.deploy_hear ? 1 : 0
  name  = "${local.name_prefix}-hear-config"

  production_variants {
    variant_name           = "primary"
    model_name             = aws_sagemaker_model.hear[0].name
    instance_type          = "ml.m5.xlarge"
    initial_instance_count = 1
    initial_variant_weight = 1.0
  }

  tags = { Name = "${local.name_prefix}-hear-config" }
}

resource "aws_sagemaker_endpoint" "hear" {
  count                = var.deploy_hear ? 1 : 0
  name                 = "${local.name_prefix}-hear"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.hear[0].name

  tags = { Name = "${local.name_prefix}-hear" }
}

# ============================================================
# MedASR — Medical Speech Recognition
# ============================================================

resource "aws_sagemaker_model" "medasr" {
  count              = var.deploy_medasr ? 1 : 0
  name               = "${local.name_prefix}-medasr"
  execution_role_arn = var.sagemaker_execution_role_arn

  primary_container {
    image = "763104351884.dkr.ecr.us-east-1.amazonaws.com/huggingface-pytorch-inference:2.4.0-transformers4.47.1-cpu-py311-ubuntu22.04"
    environment = {
      HF_MODEL_ID = "google/medasr"
      HF_TASK     = "automatic-speech-recognition"
    }
  }

  tags = { Name = "${local.name_prefix}-medasr" }
}

resource "aws_sagemaker_endpoint_configuration" "medasr" {
  count = var.deploy_medasr ? 1 : 0
  name  = "${local.name_prefix}-medasr-config"

  production_variants {
    variant_name           = "primary"
    model_name             = aws_sagemaker_model.medasr[0].name
    instance_type          = "ml.m5.xlarge"
    initial_instance_count = 1
    initial_variant_weight = 1.0
  }

  tags = { Name = "${local.name_prefix}-medasr-config" }
}

resource "aws_sagemaker_endpoint" "medasr" {
  count                = var.deploy_medasr ? 1 : 0
  name                 = "${local.name_prefix}-medasr"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.medasr[0].name

  tags = { Name = "${local.name_prefix}-medasr" }
}

# ── Auto-Scaling (MedGemma only — high traffic) ──────────────

resource "aws_appautoscaling_target" "medgemma" {
  count              = var.deploy_medgemma ? 1 : 0
  max_capacity       = 3
  min_capacity       = 1
  resource_id        = "endpoint/${aws_sagemaker_endpoint.medgemma[0].name}/variant/primary"
  scalable_dimension = "sagemaker:variant:DesiredInstanceCount"
  service_namespace  = "sagemaker"
}

resource "aws_appautoscaling_policy" "medgemma" {
  count              = var.deploy_medgemma ? 1 : 0
  name               = "${local.name_prefix}-medgemma-scaling"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.medgemma[0].resource_id
  scalable_dimension = aws_appautoscaling_target.medgemma[0].scalable_dimension
  service_namespace  = aws_appautoscaling_target.medgemma[0].service_namespace

  target_tracking_scaling_policy_configuration {
    predefined_metric_specification {
      predefined_metric_type = "SageMakerVariantInvocationsPerInstance"
    }
    target_value       = 100.0
    scale_in_cooldown  = 300
    scale_out_cooldown = 60
  }
}

# ── Outputs ──────────────────────────────────────────────────

output "medgemma_endpoint_name" {
  value = var.deploy_medgemma ? aws_sagemaker_endpoint.medgemma[0].name : ""
}

output "cxr_endpoint_name" {
  value = var.deploy_cxr ? aws_sagemaker_endpoint.cxr[0].name : ""
}

output "medsiglip_endpoint_name" {
  value = var.deploy_medsiglip ? aws_sagemaker_endpoint.medsiglip[0].name : ""
}

output "hear_endpoint_name" {
  value = var.deploy_hear ? aws_sagemaker_endpoint.hear[0].name : ""
}

output "medasr_endpoint_name" {
  value = var.deploy_medasr ? aws_sagemaker_endpoint.medasr[0].name : ""
}

output "endpoint_arns" {
  value = concat(
    var.deploy_medgemma ? [aws_sagemaker_endpoint.medgemma[0].arn] : [],
    var.deploy_cxr ? [aws_sagemaker_endpoint.cxr[0].arn] : [],
    var.deploy_medsiglip ? [aws_sagemaker_endpoint.medsiglip[0].arn] : [],
    var.deploy_hear ? [aws_sagemaker_endpoint.hear[0].arn] : [],
    var.deploy_medasr ? [aws_sagemaker_endpoint.medasr[0].arn] : [],
  )
}

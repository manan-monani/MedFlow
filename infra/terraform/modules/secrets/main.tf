# ============================================================
# MedFlow — Secrets Manager Module
# ============================================================

variable "project_name" { type = string }
variable "environment" { type = string }
variable "hf_token" {
  type      = string
  sensitive = true
}

locals {
  name_prefix = "${var.project_name}-${var.environment}"
}

resource "aws_secretsmanager_secret" "hf_token" {
  name                    = "${local.name_prefix}/hf-token"
  description             = "HuggingFace API token for MedFlow"
  recovery_window_in_days = 7

  tags = { Name = "${local.name_prefix}-hf-token" }
}

resource "aws_secretsmanager_secret_version" "hf_token" {
  secret_id     = aws_secretsmanager_secret.hf_token.id
  secret_string = var.hf_token
}

# ── Outputs ──────────────────────────────────────────────────

output "hf_token_secret_arn" {
  value = aws_secretsmanager_secret.hf_token.arn
}

output "secrets_arn_prefix" {
  value = "arn:aws:secretsmanager:*:*:secret:${local.name_prefix}/*"
}

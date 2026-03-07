# ============================================================
# MedFlow — Terraform Outputs
# ============================================================

output "alb_dns_name" {
  description = "ALB DNS name — point your domain CNAME here"
  value       = module.alb.alb_dns_name
}

output "backend_ecr_url" {
  description = "ECR repository URL for backend image"
  value       = module.ecr.backend_repository_url
}

output "frontend_ecr_url" {
  description = "ECR repository URL for frontend image"
  value       = module.ecr.frontend_repository_url
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = module.ecs.cluster_name
}

output "backend_service_name" {
  description = "ECS backend service name"
  value       = module.ecs.backend_service_name
}

output "frontend_service_name" {
  description = "ECS frontend service name"
  value       = module.ecs.frontend_service_name
}

output "rds_endpoint" {
  description = "RDS PostgreSQL endpoint"
  value       = module.rds.endpoint
  sensitive   = true
}

output "sagemaker_endpoints" {
  description = "SageMaker model endpoint names"
  value = {
    medgemma  = module.sagemaker.medgemma_endpoint_name
    cxr       = module.sagemaker.cxr_endpoint_name
    medsiglip = module.sagemaker.medsiglip_endpoint_name
    hear      = module.sagemaker.hear_endpoint_name
    medasr    = module.sagemaker.medasr_endpoint_name
  }
}

output "cloudwatch_log_groups" {
  description = "CloudWatch log group names"
  value = {
    backend  = module.ecs.backend_log_group
    frontend = module.ecs.frontend_log_group
  }
}

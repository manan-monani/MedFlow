# ============================================================
# MedFlow — Terraform Root Configuration
# Complete AWS Infrastructure as Code
# ============================================================
# Deploys: VPC, ECS Fargate, ALB, RDS, ECR, SageMaker,
#          Secrets Manager, CloudWatch, IAM
# ============================================================

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # Remote state in S3 — uncomment after initial bootstrap
  # backend "s3" {
  #   bucket         = "medflow-terraform-state"
  #   key            = "prod/terraform.tfstate"
  #   region         = "us-east-1"
  #   dynamodb_table = "medflow-terraform-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "MedFlow"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

# ── Data Sources ─────────────────────────────────────────────

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

# ── Modules ──────────────────────────────────────────────────

module "networking" {
  source = "./modules/networking"

  project_name = var.project_name
  environment  = var.environment
  aws_region   = var.aws_region
  vpc_cidr     = var.vpc_cidr
}

module "ecr" {
  source = "./modules/ecr"

  project_name = var.project_name
  environment  = var.environment
}

module "secrets" {
  source = "./modules/secrets"

  project_name = var.project_name
  environment  = var.environment
  hf_token     = var.hf_token
}

module "iam" {
  source = "./modules/iam"

  project_name       = var.project_name
  environment        = var.environment
  aws_region         = var.aws_region
  account_id         = data.aws_caller_identity.current.account_id
  ecr_backend_arn    = module.ecr.backend_repository_arn
  ecr_frontend_arn   = module.ecr.frontend_repository_arn
  secrets_arn_prefix = module.secrets.secrets_arn_prefix
  sagemaker_endpoint_arns = module.sagemaker.endpoint_arns
}

module "alb" {
  source = "./modules/alb"

  project_name      = var.project_name
  environment       = var.environment
  vpc_id            = module.networking.vpc_id
  public_subnet_ids = module.networking.public_subnet_ids
  certificate_arn   = var.certificate_arn
}

module "rds" {
  source = "./modules/rds"

  project_name       = var.project_name
  environment        = var.environment
  vpc_id             = module.networking.vpc_id
  private_subnet_ids = module.networking.private_subnet_ids
  ecs_security_group_id = module.ecs.ecs_security_group_id
  db_instance_class  = var.db_instance_class
}

module "sagemaker" {
  source = "./modules/sagemaker"

  project_name          = var.project_name
  environment           = var.environment
  sagemaker_execution_role_arn = module.iam.sagemaker_execution_role_arn
  deploy_medgemma       = var.deploy_medgemma
  deploy_cxr            = var.deploy_cxr
  deploy_medsiglip      = var.deploy_medsiglip
  deploy_hear           = var.deploy_hear
  deploy_medasr         = var.deploy_medasr
  medgemma_instance_type = var.medgemma_instance_type
}

module "ecs" {
  source = "./modules/ecs"

  project_name       = var.project_name
  environment        = var.environment
  aws_region         = var.aws_region
  vpc_id             = module.networking.vpc_id
  private_subnet_ids = module.networking.private_subnet_ids
  public_subnet_ids  = module.networking.public_subnet_ids

  # Container images
  backend_image  = "${module.ecr.backend_repository_url}:latest"
  frontend_image = "${module.ecr.frontend_repository_url}:latest"

  # Load balancer
  backend_target_group_arn  = module.alb.backend_target_group_arn
  frontend_target_group_arn = module.alb.frontend_target_group_arn
  alb_security_group_id     = module.alb.alb_security_group_id

  # IAM
  execution_role_arn = module.iam.ecs_execution_role_arn
  task_role_arn      = module.iam.ecs_task_role_arn

  # Database
  database_url = module.rds.database_url

  # Secrets
  hf_token_secret_arn = module.secrets.hf_token_secret_arn

  # SageMaker endpoints
  sagemaker_medgemma_endpoint  = module.sagemaker.medgemma_endpoint_name
  sagemaker_cxr_endpoint       = module.sagemaker.cxr_endpoint_name
  sagemaker_medsiglip_endpoint = module.sagemaker.medsiglip_endpoint_name
  sagemaker_hear_endpoint      = module.sagemaker.hear_endpoint_name
  sagemaker_medasr_endpoint    = module.sagemaker.medasr_endpoint_name

  # Config
  api_url          = "https://${var.domain_name}"
  enable_medasr    = var.deploy_medasr
  enable_imaging   = var.deploy_cxr || var.deploy_medsiglip
  enable_hear      = var.deploy_hear

  # Scaling
  backend_desired_count  = var.backend_desired_count
  frontend_desired_count = var.frontend_desired_count
  backend_cpu            = var.backend_cpu
  backend_memory         = var.backend_memory
  frontend_cpu           = var.frontend_cpu
  frontend_memory        = var.frontend_memory
}

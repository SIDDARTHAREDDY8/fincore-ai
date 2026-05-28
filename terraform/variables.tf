variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "fincore-ai"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "production"
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "db_username" {
  description = "PostgreSQL master username"
  type        = string
  default     = "fincore"
}

variable "db_password" {
  description = "PostgreSQL master password"
  type        = string
  sensitive   = true
}

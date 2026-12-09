variable "project_name" {
  type        = string
  default     = "marketflow"
  description = "Project prefix for all AWS resources"
}

variable "env" {
  type        = string
  description = "Target environment: dev | qa | prod"
  validation {
    condition     = contains(["dev", "qa", "prod"], var.env)
    error_message = "env must be one of dev, qa, or prod."
  }
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_allocated_storage" {
  type    = number
  default = 20
}

variable "redis_node_type" {
  type    = string
  default = "cache.t4g.micro"
}

variable "api_desired_count" {
  type    = number
  default = 1
}

variable "worker_desired_count" {
  type    = number
  default = 1
}

variable "frontend_desired_count" {
  type    = number
  default = 1
}

variable "data_retention_days" {
  type    = number
  default = 90
}

variable "ses_sender_email" {
  type        = string
  default     = "marketflow@lbg.com"
  description = "Verified Amazon SES sender address (Free Tier eligible)"
}

variable "dbm_team_email" {
  type        = string
  default     = "dbm-team@lbg.com"
  description = "DBM team recipient email for filtering & AI propensity reports"
}

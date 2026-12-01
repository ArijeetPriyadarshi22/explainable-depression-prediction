variable "aws_account_id" {
  type        = string
  description = "Explicitly approved AWS account."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Use a twelve-digit AWS account ID."
  }
}

variable "aws_region" {
  type        = string
  description = "AWS region of the existing staging EKS cluster."
}

variable "cluster_name" {
  type        = string
  description = "Existing approved staging EKS cluster using API access entries."
  validation {
    condition     = can(regex("^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$", var.cluster_name))
    error_message = "Use the existing EKS cluster name."
  }
}

variable "ecr_repository" {
  type        = string
  default     = "depression-xai-staging"
  description = "Immutable repository for both image targets."
}

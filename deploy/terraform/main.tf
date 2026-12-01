locals {
  oidc_host       = "token.actions.githubusercontent.com"
  oidc_arn        = "arn:aws:iam::${var.aws_account_id}:oidc-provider/${local.oidc_host}"
  staging_subject = "repo:ArijeetPriyadarshi22/explainable-depression-prediction:environment:staging"
  deploy_group    = "xai-staging-deployer"
  cluster_arn     = "arn:aws:eks:${var.aws_region}:${var.aws_account_id}:cluster/${var.cluster_name}"
}

resource "aws_ecr_repository" "staging" {
  name                 = var.ecr_repository
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }
}

resource "aws_iam_role" "staging" {
  name                 = "depression-xai-staging-oidc"
  max_session_duration = 3600
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.oidc_arn }
      Condition = {
        StringEquals = {
          "${local.oidc_host}:aud" = "sts.amazonaws.com"
          "${local.oidc_host}:sub" = local.staging_subject
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "staging" {
  name = "release-images-and-describe-staging"
  role = aws_iam_role.staging.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:BatchGetImage",
          "ecr:CompleteLayerUpload",
          "ecr:DescribeImages",
          "ecr:GetDownloadUrlForLayer",
          "ecr:InitiateLayerUpload",
          "ecr:PutImage",
          "ecr:UploadLayerPart"
        ]
        Resource = aws_ecr_repository.staging.arn
      },
      {
        Effect   = "Allow"
        Action   = ["eks:DescribeCluster"]
        Resource = local.cluster_arn
      }
    ]
  })
}

resource "aws_eks_access_entry" "staging" {
  cluster_name      = var.cluster_name
  principal_arn     = aws_iam_role.staging.arn
  type              = "STANDARD"
  kubernetes_groups = [local.deploy_group]
}

output "image_repository_url" {
  value = aws_ecr_repository.staging.repository_url
}

output "staging_role_arn" {
  value = aws_iam_role.staging.arn
}

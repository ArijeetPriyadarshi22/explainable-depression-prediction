mock_provider "aws" {}

variables {
  aws_account_id = "111111111111"
  aws_region     = "eu-central-1"
  cluster_name   = "synthetic-staging"
}

run "restricted_staging_access" {
  command = plan

  assert {
    condition     = aws_ecr_repository.staging.image_tag_mutability == "IMMUTABLE"
    error_message = "Image tags must be immutable."
  }

  assert {
    condition     = jsondecode(aws_iam_role.staging.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:ArijeetPriyadarshi22/explainable-depression-prediction:environment:staging"
    error_message = "The OIDC subject must name the exact staging environment."
  }

  assert {
    condition     = jsondecode(aws_iam_role.staging.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:aud"] == "sts.amazonaws.com"
    error_message = "The OIDC audience must be the AWS token service."
  }

  assert {
    condition     = toset(aws_eks_access_entry.staging.kubernetes_groups) == toset(["xai-staging-deployer"])
    error_message = "Use one namespace-bound staging deploy group."
  }
}

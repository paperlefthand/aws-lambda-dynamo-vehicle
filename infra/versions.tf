terraform {
  required_version = "~> 1.17"

  required_providers {
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.8"
    }
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
  }

  # デモなので state はローカルに置く（.gitignore 済み）。エミュレーターの停止時に破棄する
}

provider "aws" {
  region = var.region

  # AWS Emulator 専用。誤って本物の AWS アカウントへ適用するのを防ぐ
  allowed_account_ids = ["000000000000"]

  default_tags {
    tags = {
      Project   = var.name
      ManagedBy = "terraform"
    }
  }
}

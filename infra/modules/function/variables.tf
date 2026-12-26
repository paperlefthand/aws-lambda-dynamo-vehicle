variable "name" {
  description = "関数名"
  type        = string
}

variable "handler" {
  description = "ハンドラーのパス"
  type        = string
}

variable "package" {
  description = "デプロイする zip"
  type = object({
    output_path         = string
    output_base64sha256 = string
  })
}

variable "layers" {
  description = "レイヤーの ARN"
  type        = list(string)
}

variable "environment" {
  description = "環境変数"
  type        = map(string)
}

variable "policy_json" {
  description = "関数固有の IAM ポリシー"
  type        = string
}

variable "log_retention_days" {
  description = "ログ保持日数"
  type        = number
}

variable "timeout" {
  description = "タイムアウト（秒）"
  type        = number
  default     = 10
}

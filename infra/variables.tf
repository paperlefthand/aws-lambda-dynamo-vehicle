variable "name" {
  description = "リソース名の接頭辞"
  type        = string
  default     = "vehicle-rental-demo"
}

variable "region" {
  description = "デプロイ先のリージョン"
  type        = string
  default     = "ap-northeast-1"
}

variable "powertools_layer_version" {
  description = "Powertools レイヤーの版。47 は aws-lambda-powertools 3.42.2 に対応する"
  type        = number
  default     = 47
}

variable "log_retention_days" {
  description = "Lambda のログ保持日数"
  type        = number
  default     = 14
}

variable "throttle_rate" {
  description = "API 全体で許可する1秒あたりのリクエスト数"
  type        = number
  default     = 10
}

variable "throttle_burst" {
  description = "API 全体で許可する瞬間的なリクエスト数"
  type        = number
  default     = 20
}

variable "budget_alert_email" {
  description = "予算アラートの送信先。null なら予算を作らない"
  type        = string
  default     = null
}

variable "monthly_budget_usd" {
  description = "月額予算（米ドル）。AWS アカウント全体の費用が対象"
  type        = number
  default     = 5
}

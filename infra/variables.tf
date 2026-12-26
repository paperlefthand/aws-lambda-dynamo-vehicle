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

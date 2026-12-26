output "url" {
  description = "デモ画面の URL"
  # エミュレーターは同じポートで HTTP も受け付ける。自己署名証明書の警告を避けるため HTTP を使う
  value = replace(aws_apigatewayv2_api.this.api_endpoint, "https://", "http://")
}

output "reset_function" {
  description = "デモデータを初期状態に戻す関数の名前"
  value       = module.reset.function_name
}

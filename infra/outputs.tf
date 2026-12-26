output "url" {
  description = "デモ画面の URL"
  value       = aws_apigatewayv2_stage.default.invoke_url
}

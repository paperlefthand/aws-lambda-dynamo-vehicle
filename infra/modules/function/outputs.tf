output "arn" {
  description = "関数の ARN"
  value       = aws_lambda_function.this.arn
}

output "function_name" {
  description = "関数名"
  value       = aws_lambda_function.this.function_name
}

output "invoke_arn" {
  description = "API Gateway から呼び出すための ARN"
  value       = aws_lambda_function.this.invoke_arn
}

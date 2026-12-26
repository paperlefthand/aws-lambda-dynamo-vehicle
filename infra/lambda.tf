data "archive_file" "app" {
  type        = "zip"
  source_dir  = "${path.module}/../src"
  output_path = "${path.module}/build/app.zip"
  excludes    = ["**/__pycache__/**"]
}

locals {
  function = {
    package = data.archive_file.app
    layers = [
      "arn:aws:lambda:${var.region}:017000801446:layer:AWSLambdaPowertoolsPythonV3-python315-arm64:${var.powertools_layer_version}"
    ]
    environment = {
      TABLE_NAME                   = aws_dynamodb_table.this.name
      POWERTOOLS_SERVICE_NAME      = var.name
      POWERTOOLS_METRICS_NAMESPACE = "VehicleRental"
      POWERTOOLS_LOG_LEVEL         = "INFO"
    }
  }
}

module "api" {
  source = "./modules/function"

  name               = "${var.name}-api"
  handler            = "vehicle_rental.handlers.api.lambda_handler"
  package            = local.function.package
  layers             = local.function.layers
  environment        = local.function.environment
  log_retention_days = var.log_retention_days
  policy_json        = data.aws_iam_policy_document.api.json
}

data "aws_iam_policy_document" "api" {
  statement {
    actions = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Query", "dynamodb:UpdateItem"]
    resources = [
      aws_dynamodb_table.this.arn,
      "${aws_dynamodb_table.this.arn}/index/*",
    ]
  }
}

module "reset" {
  source = "./modules/function"

  name               = "${var.name}-reset"
  handler            = "vehicle_rental.handlers.reset_demo.lambda_handler"
  package            = local.function.package
  layers             = local.function.layers
  environment        = local.function.environment
  log_retention_days = var.log_retention_days
  timeout            = 60
  policy_json        = data.aws_iam_policy_document.reset.json
}

data "aws_iam_policy_document" "reset" {
  statement {
    actions   = ["dynamodb:BatchWriteItem", "dynamodb:Scan"]
    resources = [aws_dynamodb_table.this.arn]
  }
}

# デプロイ直後から使えるよう、初期データが変わったときにも投入する
resource "aws_lambda_invocation" "seed" {
  function_name = module.reset.function_name
  input         = jsonencode({})

  triggers = {
    seed  = filesha256("${path.module}/../src/vehicle_rental/seed.json")
    table = aws_dynamodb_table.this.arn
  }
}

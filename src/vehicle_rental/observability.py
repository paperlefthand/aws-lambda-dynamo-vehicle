"""Powertools の共有インスタンス。サービス名などは環境変数で設定する。"""

from aws_lambda_powertools import Logger, Metrics, Tracer

logger = Logger()
tracer = Tracer()
metrics = Metrics()

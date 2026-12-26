"""Powertools の共有インスタンス。サービス名などは環境変数で設定する。

Tracer は、依存する X-Ray SDK が AWS Emulator で読み込めないため使っていない。
"""

from aws_lambda_powertools import Logger, Metrics

logger = Logger()
metrics = Metrics()

"""AWS なしで画面と API を試すローカルサーバー。データはメモリ上にだけ置く。

実行: uv run python -m tools.local_server
"""

import base64
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qsl, urlsplit

os.environ.update(
    AWS_ACCESS_KEY_ID="local",
    AWS_SECRET_ACCESS_KEY="local",  # noqa: S106
    AWS_DEFAULT_REGION="ap-northeast-1",
    TABLE_NAME="local",
    POWERTOOLS_SERVICE_NAME="local",
    POWERTOOLS_METRICS_NAMESPACE="local",
    POWERTOOLS_METRICS_DISABLED="true",
    POWERTOOLS_TRACE_DISABLED="true",
)

import boto3
from moto import mock_aws

from vehicle_rental.handlers import api, reset_demo

PORT = 8000
CONTEXT: Any = SimpleNamespace(
    function_name="local",
    memory_limit_in_mb=512,
    invoked_function_arn="arn:aws:lambda:ap-northeast-1:123456789012:function:local",
    aws_request_id="local",
)
# Lambda は1環境で1リクエストずつ処理するので、それに合わせる
LOCK = Lock()


class Handler(BaseHTTPRequestHandler):
    def _handle(self) -> None:
        url = urlsplit(self.path)
        length = int(self.headers.get("Content-Length", 0))
        event = {
            "version": "2.0",
            "rawPath": url.path,
            "rawQueryString": url.query,
            "queryStringParameters": dict(parse_qsl(url.query)),
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "requestContext": {
                "http": {"method": self.command, "path": url.path},
                "requestId": "local",
                "stage": "$default",
            },
            "body": self.rfile.read(length).decode() or None,
            "isBase64Encoded": False,
        }
        with LOCK:
            response = api.lambda_handler(event, CONTEXT)
        body = response["body"]
        data = base64.b64decode(body) if response["isBase64Encoded"] else body.encode()
        self.send_response(response["statusCode"])
        for name, value in response["headers"].items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _handle  # noqa: N815


def main() -> None:
    with mock_aws():
        boto3.resource("dynamodb").create_table(
            TableName="local",
            BillingMode="PAY_PER_REQUEST",
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": n, "AttributeType": "S"} for n in ("pk", "sk", "gsi1pk", "gsi1sk")
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "gsi1",
                    "KeySchema": [
                        {"AttributeName": "gsi1pk", "KeyType": "HASH"},
                        {"AttributeName": "gsi1sk", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )
        reset_demo.lambda_handler({}, CONTEXT)
        print(f"http://127.0.0.1:{PORT} （Ctrl+C で終了）", flush=True)  # noqa: T201
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()

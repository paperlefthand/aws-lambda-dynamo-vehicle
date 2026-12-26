import base64
import gzip
import json
from dataclasses import dataclass
from typing import Any

import pytest

from vehicle_rental.handlers import api, reset_demo

pytestmark = pytest.mark.usefixtures("_wired")


@dataclass
class Context:
    function_name: str = "test"
    memory_limit_in_mb: int = 512
    invoked_function_arn: str = "arn:aws:lambda:ap-northeast-1:123456789012:function:test"
    aws_request_id: str = "request-id"


def call(
    method: str,
    path: str,
    body: object = None,
    query: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    event = {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "queryStringParameters": query or {},
        "headers": {"content-type": "application/json"} | (headers or {}),
        "requestContext": {
            "http": {"method": method, "path": path},
            "requestId": "request-id",
            "stage": "$default",
        },
        "body": None if body is None else json.dumps(body),
        "isBase64Encoded": False,
    }
    return api.lambda_handler(event, Context())


def test_rent_and_return_flow() -> None:
    rented = call("POST", "/vehicles/v003/rent", {"member_id": "m001", "days": 3})
    assert rented["statusCode"] == 200
    assert json.loads(rented["body"])["due_on"] == "2026-12-29"

    conflict = call("POST", "/vehicles/v003/rent", {"member_id": "m002"})
    assert conflict["statusCode"] == 409
    assert json.loads(conflict["body"]) == {"message": "この車両は貸出中です"}

    history = call("GET", "/members/m001/rentals")
    assert len(json.loads(history["body"])) == 1

    returned = call("POST", "/vehicles/v003/return", {})
    assert returned["statusCode"] == 200
    assert json.loads(returned["body"])["status"] == "AVAILABLE"
    assert call("POST", "/vehicles/v003/return")["statusCode"] == 409


def test_list_vehicles_with_filter() -> None:
    response = call("GET", "/vehicles", query={"status": "RENTED"})
    vehicles = {v["vehicle_id"]: v for v in json.loads(response["body"])}
    assert set(vehicles) == {"v002", "v005"}
    assert vehicles["v005"]["is_overdue"] is True
    assert vehicles["v002"]["is_overdue"] is False


@pytest.mark.parametrize(
    ("method", "path", "body", "status"),
    [
        ("GET", "/vehicles/v001", None, 200),
        ("GET", "/vehicles/v001/rentals", None, 200),
        ("GET", "/members", None, 200),
        ("GET", "/vehicles/v999", None, 404),
        ("GET", "/vehicles/v999/rentals", None, 404),
        ("GET", "/members/m999/rentals", None, 404),
        ("GET", "/unknown", None, 404),
        ("GET", "/vehicles/invalid", None, 422),
        ("POST", "/vehicles/v003/rent", {"member_id": "m999"}, 404),
        ("POST", "/vehicles/v003/rent", {"member_id": "m001", "days": 15}, 422),
        ("POST", "/vehicles/v003/rent", {}, 422),
    ],
)
def test_status_codes(method: str, path: str, body: object, status: int) -> None:
    assert call(method, path, body)["statusCode"] == status


def test_index_page_is_html() -> None:
    response = call("GET", "/")
    assert response["statusCode"] == 200
    assert response["body"].startswith("<!doctype html>")
    assert response["headers"]["Content-Type"] == "text/html"
    assert "default-src 'none'" in response["headers"]["Content-Security-Policy"]


# Powertools が Swagger UI の同梱ファイルを閉じずに読むため、その警告だけ無視する
@pytest.mark.filterwarnings(r"ignore:(?s).*swagger_ui:pytest.PytestUnraisableExceptionWarning")
def test_docs_page_is_compressed() -> None:
    response = call("GET", "/docs", headers={"accept-encoding": "gzip"})
    assert response["statusCode"] == 200
    assert response["isBase64Encoded"] is True
    html = gzip.decompress(base64.b64decode(response["body"])).decode()
    assert "/vehicles/{vehicle_id}/rent" in html


def test_reset_handler() -> None:
    call("POST", "/vehicles/v003/rent", {"member_id": "m001"})
    result = reset_demo.lambda_handler({}, Context())
    assert result == {"vehicles": 8, "members": 3, "rentals": 3}
    vehicle = json.loads(call("GET", "/vehicles/v003")["body"])
    assert vehicle["status"] == "AVAILABLE"

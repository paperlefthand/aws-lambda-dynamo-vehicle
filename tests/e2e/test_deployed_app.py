"""AWS Emulator にデプロイしたアプリを HTTP で確認する。

実行: tools/emulator.sh up && tools/emulator.sh test
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import boto3
import pytest

URL = os.environ["DEMO_URL"]


def call(method: str, path: str, body: object = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = Request(  # noqa: S310
        URL + path, data, {"Content-Type": "application/json"}, method=method
    )
    try:
        with urlopen(request, timeout=30) as response:  # noqa: S310
            return response.status, json.load(response)
    except HTTPError as e:
        with e:
            return e.code, json.load(e)


@pytest.fixture(autouse=True)
def _reset() -> None:
    response = boto3.client("lambda").invoke(FunctionName=os.environ["RESET_FUNCTION"])
    assert "FunctionError" not in response, response["Payload"].read()


def test_page() -> None:
    with urlopen(URL + "/", timeout=30) as response:  # noqa: S310
        assert response.headers["Content-Type"] == "text/html"
        assert "車両貸出デモ" in response.read().decode()


def test_rent_and_return() -> None:
    status, rental = call("POST", "/vehicles/v003/rent", {"member_id": "m001", "days": 3})
    assert (status, rental["member_name"]) == (200, "会員A")
    assert call("GET", "/vehicles/v003")[1]["status"] == "RENTED"
    assert len(call("GET", "/members/m001/rentals")[1]) == 1

    assert call("POST", "/vehicles/v003/return")[1]["status"] == "AVAILABLE"
    assert call("POST", "/vehicles/v003/return")[0] == 409
    assert call("GET", "/vehicles/v003/rentals")[1][0]["returned_at"] is not None


def test_search_with_japanese_name() -> None:
    status, vehicles = call("GET", f"/vehicles?name={quote('トヨタ')}")
    assert (status, {v["vehicle_id"] for v in vehicles}) == (200, {"v001", "v003"})


def test_errors() -> None:
    assert call("GET", "/vehicles/v999")[0] == 404
    assert call("POST", "/vehicles/v003/rent", {})[0] == 400


def test_only_one_of_concurrent_requests_succeeds() -> None:
    def rent(member: int) -> int:
        return call("POST", "/vehicles/v004/rent", {"member_id": f"m00{member}"})[0]

    with ThreadPoolExecutor(3) as executor:
        assert sorted(executor.map(rent, [1, 2, 3])) == [200, 409, 409]
    assert len(call("GET", "/vehicles/v004/rentals")[1]) == 1

import json

import pytest
from aws_lambda_powertools.utilities.data_classes import APIGatewayProxyEventV2

from vehicle_rental.errors import InvalidInputError
from vehicle_rental.models import VehicleStatus
from vehicle_rental.routes.requests import RentRequest, parse_rent, parse_search


def with_body(body: str | None) -> APIGatewayProxyEventV2:
    return APIGatewayProxyEventV2({"body": body, "isBase64Encoded": False})


def with_query(**query: str) -> APIGatewayProxyEventV2:
    return APIGatewayProxyEventV2({"queryStringParameters": query})


@pytest.mark.parametrize(
    ("body", "days"),
    [
        ({"member_id": "m001"}, 7),
        ({"member_id": "m001", "days": 1}, 1),
        ({"member_id": "m001", "days": 14}, 14),
    ],
)
def test_valid_rent(body: dict[str, object], days: int) -> None:
    assert parse_rent(with_body(json.dumps(body))) == RentRequest(member_id="m001", days=days)


@pytest.mark.parametrize(
    "body",
    [
        None,
        "",
        "{",
        "[]",
        "{}",
        '{"member_id": 1}',
        '{"member_id": ""}',
        '{"member_id": "m001", "days": 0}',
        '{"member_id": "m001", "days": 15}',
        '{"member_id": "m001", "days": 1.5}',
        '{"member_id": "m001", "days": "7"}',
        '{"member_id": "m001", "days": true}',
        '{"member_id": "m001", "days": null}',
    ],
)
def test_invalid_rent(body: str | None) -> None:
    with pytest.raises(InvalidInputError):
        parse_rent(with_body(body))


def test_search() -> None:
    assert parse_search(APIGatewayProxyEventV2({})) == (None, None)
    assert parse_search(with_query(name="a", status="RENTED")) == ("a", VehicleStatus.RENTED)
    assert parse_search(with_query(status="")) == (None, None)


@pytest.mark.parametrize("query", [{"name": "a" * 51}, {"status": "rented"}])
def test_invalid_search(query: dict[str, str]) -> None:
    with pytest.raises(InvalidInputError):
        parse_search(with_query(**query))

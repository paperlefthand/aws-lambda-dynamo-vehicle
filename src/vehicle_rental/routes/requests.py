"""リクエストの検証。問題があれば InvalidInputError を送出する。"""

from dataclasses import dataclass

from aws_lambda_powertools.utilities.data_classes import APIGatewayProxyEventV2

from vehicle_rental.errors import InvalidInputError
from vehicle_rental.models import DEFAULT_RENTAL_DAYS, MAX_RENTAL_DAYS, VehicleStatus

MAX_NAME_LENGTH = 50


@dataclass(frozen=True, kw_only=True)
class RentRequest:
    member_id: str
    days: int


def parse_rent(event: APIGatewayProxyEventV2) -> RentRequest:
    try:
        body = event.json_body
    except ValueError as e:
        message = "リクエストボディは JSON で指定してください"
        raise InvalidInputError(message) from e
    if not isinstance(body, dict):
        message = "リクエストボディは JSON オブジェクトで指定してください"
        raise InvalidInputError(message)

    member_id = body.get("member_id")
    if not isinstance(member_id, str) or not member_id:
        message = "member_id を指定してください"
        raise InvalidInputError(message)

    days = body.get("days", DEFAULT_RENTAL_DAYS)
    # bool は int の一種なので、type で比べて除外する
    if type(days) is not int or not 1 <= days <= MAX_RENTAL_DAYS:
        message = f"貸出日数は1〜{MAX_RENTAL_DAYS}の整数で指定してください"
        raise InvalidInputError(message)
    return RentRequest(member_id=member_id, days=days)


def parse_search(event: APIGatewayProxyEventV2) -> tuple[str | None, VehicleStatus | None]:
    query = event.query_string_parameters
    name = query.get("name")
    if name and len(name) > MAX_NAME_LENGTH:
        message = f"name は{MAX_NAME_LENGTH}文字以内で指定してください"
        raise InvalidInputError(message)

    status = query.get("status")
    if not status:
        return name, None
    if status not in VehicleStatus:
        message = f"status は {' / '.join(VehicleStatus)} のどちらかを指定してください"
        raise InvalidInputError(message)
    return name, VehicleStatus(status)

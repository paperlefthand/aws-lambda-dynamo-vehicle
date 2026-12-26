"""DynamoDB へのアクセス。キー設計はこのファイルだけが知っている。

| 種類 | pk            | sk               | gsi1pk        | gsi1sk           |
| ---- | ------------- | ---------------- | ------------- | ---------------- |
| 車両 | VEHICLE       | VEHICLE#<id>     | -             | -                |
| 会員 | MEMBER        | MEMBER#<id>      | -             | -                |
| 貸出 | VEHICLE#<id>  | RENTAL#<uuid7>   | MEMBER#<id>   | RENTAL#<uuid7>   |

貸出 ID は UUIDv7 なので、sk の順序がそのまま貸出順になる。
"""

from typing import TYPE_CHECKING, Any

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from vehicle_rental.errors import ConflictError
from vehicle_rental.models import CurrentRental, Member, Rental, Vehicle

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from mypy_boto3_dynamodb.service_resource import Table

GSI1 = "gsi1"
HISTORY_LIMIT = 50
_KEYS = {"pk", "sk", "gsi1pk", "gsi1sk"}
_RACE_REASONS = {"ConditionalCheckFailed", "TransactionConflict"}


class DynamoDBRepository:
    def __init__(self, table: Table) -> None:
        self._table = table

    def list_vehicles(self) -> list[Vehicle]:
        return [Vehicle.model_validate(i) for i in self._query_all("VEHICLE")]

    def get_vehicle(self, vehicle_id: str) -> Vehicle | None:
        item = self._get(_vehicle_key(vehicle_id))
        return Vehicle.model_validate(item) if item else None

    def list_members(self) -> list[Member]:
        return [Member.model_validate(i) for i in self._query_all("MEMBER")]

    def get_member(self, member_id: str) -> Member | None:
        item = self._get(_member_key(member_id))
        return Member.model_validate(item) if item else None

    def list_rentals_by_vehicle(self, vehicle_id: str) -> list[Rental]:
        """車両の貸出履歴を新しい順に返す。"""
        response = self._table.query(
            KeyConditionExpression=Key("pk").eq(f"VEHICLE#{vehicle_id}"),
            ScanIndexForward=False,
            Limit=HISTORY_LIMIT,
            ConsistentRead=True,
        )
        return [Rental.model_validate(i) for i in response["Items"]]

    def list_rentals_by_member(self, member_id: str) -> list[Rental]:
        """会員の貸出履歴を新しい順に返す。GSI なので反映がわずかに遅れることがある。"""
        response = self._table.query(
            IndexName=GSI1,
            KeyConditionExpression=Key("gsi1pk").eq(f"MEMBER#{member_id}"),
            ScanIndexForward=False,
            Limit=HISTORY_LIMIT,
        )
        return [Rental.model_validate(i) for i in response["Items"]]

    def rent(self, rental: Rental) -> None:
        """車両を貸出中にし、履歴を追加する。貸出中なら ConflictError。"""
        current = CurrentRental.model_validate(rental.model_dump())
        self._transact(
            [
                {
                    "Update": {
                        "TableName": self._table.name,
                        "Key": _vehicle_key(rental.vehicle_id),
                        "UpdateExpression": "SET current_rental = :current",
                        "ConditionExpression": (
                            "attribute_exists(pk) AND attribute_not_exists(current_rental)"
                        ),
                        "ExpressionAttributeValues": {":current": current.model_dump(mode="json")},
                    }
                },
                {"Put": {"TableName": self._table.name, "Item": _rental_item(rental)}},
            ],
            conflict_message="この車両は貸出中です",
        )

    def give_back(self, vehicle_id: str, rental_id: str, returned_at: datetime) -> None:
        """車両を貸出可能にし、履歴に返却日時を記録する。返却済みなら ConflictError。"""
        self._transact(
            [
                {
                    "Update": {
                        "TableName": self._table.name,
                        "Key": _vehicle_key(vehicle_id),
                        "UpdateExpression": "REMOVE current_rental",
                        "ConditionExpression": "current_rental.rental_id = :rental_id",
                        "ExpressionAttributeValues": {":rental_id": rental_id},
                    }
                },
                {
                    "Update": {
                        "TableName": self._table.name,
                        "Key": _rental_key(vehicle_id, rental_id),
                        "UpdateExpression": "SET returned_at = :returned_at",
                        "ConditionExpression": (
                            "attribute_exists(pk) AND attribute_not_exists(returned_at)"
                        ),
                        "ExpressionAttributeValues": {":returned_at": returned_at.isoformat()},
                    }
                },
            ],
            conflict_message="この車両はすでに返却されています",
        )

    def replace_all(
        self, vehicles: Iterable[Vehicle], members: Iterable[Member], rentals: Iterable[Rental]
    ) -> None:
        """全データを消して入れ直す。デモのリセット専用。"""
        with self._table.batch_writer() as batch:
            for key in self._scan_keys():
                batch.delete_item(Key=key)
        with self._table.batch_writer() as batch:
            for vehicle in vehicles:
                batch.put_item(Item=_vehicle_key(vehicle.vehicle_id) | _dump(vehicle))
            for member in members:
                batch.put_item(Item=_member_key(member.member_id) | _dump(member))
            for rental in rentals:
                batch.put_item(Item=_rental_item(rental))

    def _get(self, key: dict[str, str]) -> dict[str, Any] | None:
        item = self._table.get_item(Key=key, ConsistentRead=True).get("Item")
        return _strip_keys(item) if item else None

    def _query_all(self, pk: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        params: dict[str, Any] = {
            "KeyConditionExpression": Key("pk").eq(pk),
            "ConsistentRead": True,
        }
        while True:
            response = self._table.query(**params)
            items.extend(_strip_keys(i) for i in response["Items"])
            if "LastEvaluatedKey" not in response:
                return items
            params["ExclusiveStartKey"] = response["LastEvaluatedKey"]

    def _scan_keys(self) -> list[dict[str, Any]]:
        keys: list[dict[str, Any]] = []
        params: dict[str, Any] = {"ProjectionExpression": "pk, sk", "ConsistentRead": True}
        while True:
            response = self._table.scan(**params)
            keys.extend(response["Items"])
            if "LastEvaluatedKey" not in response:
                return keys
            params["ExclusiveStartKey"] = response["LastEvaluatedKey"]

    def _transact(self, items: list[Any], conflict_message: str) -> None:
        # resource 由来の client なので、Python の値がそのまま DynamoDB の型に変換される
        client = self._table.meta.client
        try:
            client.transact_write_items(TransactItems=items)
        except client.exceptions.TransactionCanceledException as e:
            if _is_race(e):
                raise ConflictError(conflict_message) from e
            raise


def _is_race(error: ClientError) -> bool:
    reasons: list[dict[str, Any]] = error.response.get("CancellationReasons", [])  # ty: ignore[invalid-assignment]
    return any(r.get("Code") in _RACE_REASONS for r in reasons)


def _vehicle_key(vehicle_id: str) -> dict[str, str]:
    return {"pk": "VEHICLE", "sk": f"VEHICLE#{vehicle_id}"}


def _member_key(member_id: str) -> dict[str, str]:
    return {"pk": "MEMBER", "sk": f"MEMBER#{member_id}"}


def _rental_key(vehicle_id: str, rental_id: str) -> dict[str, str]:
    return {"pk": f"VEHICLE#{vehicle_id}", "sk": f"RENTAL#{rental_id}"}


def _rental_item(rental: Rental) -> dict[str, Any]:
    return {
        **_rental_key(rental.vehicle_id, rental.rental_id),
        "gsi1pk": f"MEMBER#{rental.member_id}",
        "gsi1sk": f"RENTAL#{rental.rental_id}",
        **_dump(rental),
    }


def _dump(model: Vehicle | Member | Rental) -> dict[str, Any]:
    # 条件式の attribute_not_exists を使うため、None の属性は保存しない
    return model.model_dump(mode="json", exclude_none=True)


def _strip_keys(item: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in item.items() if k not in _KEYS}

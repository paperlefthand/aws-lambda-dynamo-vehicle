"""業務データの型と、DynamoDB・JSON との相互変換。

AWS Emulator の Lambda はコンパイル済みの拡張モジュールを読み込めない。
そのため Pydantic は使わず、標準ライブラリだけで書いている。
"""

from dataclasses import asdict, dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

MAX_RENTAL_DAYS = 14
DEFAULT_RENTAL_DAYS = 7


class VehicleStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    RENTED = "RENTED"


@dataclass(frozen=True, kw_only=True)
class Member:
    member_id: str
    name: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Member:
        return cls(member_id=data["member_id"], name=data["name"])


@dataclass(frozen=True, kw_only=True)
class CurrentRental:
    """貸出中の車両に持たせる、いまの貸出の情報。"""

    rental_id: str
    member_id: str
    member_name: str
    due_on: date

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CurrentRental:
        return cls(
            rental_id=data["rental_id"],
            member_id=data["member_id"],
            member_name=data["member_name"],
            due_on=date.fromisoformat(data["due_on"]),
        )


@dataclass(frozen=True, kw_only=True)
class Vehicle:
    vehicle_id: str
    name: str
    maker: str
    current_rental: CurrentRental | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Vehicle:
        rental = data.get("current_rental")
        return cls(
            vehicle_id=data["vehicle_id"],
            name=data["name"],
            maker=data["maker"],
            current_rental=CurrentRental.from_dict(rental) if rental else None,
        )

    @property
    def status(self) -> VehicleStatus:
        return VehicleStatus.RENTED if self.current_rental else VehicleStatus.AVAILABLE

    def is_overdue(self, today: date) -> bool:
        return self.current_rental is not None and self.current_rental.due_on < today


@dataclass(frozen=True, kw_only=True)
class Rental:
    """貸出履歴の1件。"""

    rental_id: str
    vehicle_id: str
    vehicle_name: str
    member_id: str
    member_name: str
    rented_at: datetime
    due_on: date
    returned_at: datetime | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rental:
        returned_at = data.get("returned_at")
        return cls(
            rental_id=data["rental_id"],
            vehicle_id=data["vehicle_id"],
            vehicle_name=data["vehicle_name"],
            member_id=data["member_id"],
            member_name=data["member_name"],
            rented_at=datetime.fromisoformat(data["rented_at"]),
            due_on=date.fromisoformat(data["due_on"]),
            returned_at=datetime.fromisoformat(returned_at) if returned_at else None,
        )

    def as_current(self) -> CurrentRental:
        return CurrentRental(
            rental_id=self.rental_id,
            member_id=self.member_id,
            member_name=self.member_name,
            due_on=self.due_on,
        )


def to_dict(model: Member | CurrentRental | Vehicle | Rental) -> dict[str, Any]:
    """JSON と DynamoDB の両方に渡せる dict にする。日付は ISO 8601 の文字列になる。"""
    return _plain(asdict(model))


def _plain(value: Any) -> Any:  # noqa: ANN401
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, date):  # datetime も date の一種
        return value.isoformat()
    return value

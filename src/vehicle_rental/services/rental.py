"""貸出・返却の業務ルール。"""

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta, timezone

from vehicle_rental.errors import ConflictError, NotFoundError
from vehicle_rental.models import Member, Rental, Vehicle, VehicleStatus
from vehicle_rental.repositories.dynamodb import DynamoDBRepository

# 返却期限は日本の日付で数える。夏時間がないので固定オフセットで足りる
JST = timezone(timedelta(hours=9), "JST")
_VEHICLE_ID = re.compile(r"v\d{3}", re.ASCII)
_MEMBER_ID = re.compile(r"m\d{3}", re.ASCII)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class RentalService:
    repository: DynamoDBRepository
    now: Callable[[], datetime] = _utc_now

    def today(self) -> date:
        return self.now().astimezone(JST).date()

    def search_vehicles(
        self, name: str | None = None, status: VehicleStatus | None = None
    ) -> list[Vehicle]:
        # 車両は数件しかないので、全件取得して絞り込む
        return [
            v
            for v in self.repository.list_vehicles()
            if (not name or name.casefold() in f"{v.maker} {v.name}".casefold())
            and (status is None or v.status == status)
        ]

    def get_vehicle(self, vehicle_id: str) -> Vehicle:
        known = _VEHICLE_ID.fullmatch(vehicle_id)
        vehicle = self.repository.get_vehicle(vehicle_id) if known else None
        if vehicle is None:
            message = f"車両 {vehicle_id} は存在しません"
            raise NotFoundError(message)
        return vehicle

    def list_members(self) -> list[Member]:
        return self.repository.list_members()

    def get_member(self, member_id: str) -> Member:
        known = _MEMBER_ID.fullmatch(member_id)
        member = self.repository.get_member(member_id) if known else None
        if member is None:
            message = f"会員 {member_id} は存在しません"
            raise NotFoundError(message)
        return member

    def vehicle_history(self, vehicle_id: str) -> list[Rental]:
        self.get_vehicle(vehicle_id)
        return self.repository.list_rentals_by_vehicle(vehicle_id)

    def member_history(self, member_id: str) -> list[Rental]:
        self.get_member(member_id)
        return self.repository.list_rentals_by_member(member_id)

    def rent(self, vehicle_id: str, member_id: str, days: int) -> Rental:
        vehicle = self.get_vehicle(vehicle_id)
        member = self.get_member(member_id)
        rental = Rental(
            rental_id=str(uuid.uuid7()),
            vehicle_id=vehicle.vehicle_id,
            vehicle_name=vehicle.name,
            member_id=member.member_id,
            member_name=member.name,
            rented_at=self.now(),
            due_on=self.today() + timedelta(days=days),
        )
        # 空き状況は書き込み時の条件で判定する。先に読んで判定すると同時貸出を防げない
        self.repository.rent(rental)
        return rental

    def give_back(self, vehicle_id: str) -> Vehicle:
        vehicle = self.get_vehicle(vehicle_id)
        if vehicle.current_rental is None:
            message = "この車両は貸出中ではありません"
            raise ConflictError(message)
        self.repository.give_back(vehicle_id, vehicle.current_rental.rental_id, self.now())
        return replace(vehicle, current_rental=None)

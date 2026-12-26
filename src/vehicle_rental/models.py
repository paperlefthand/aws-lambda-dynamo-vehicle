"""業務データと API の入出力の型。"""

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

MAX_RENTAL_DAYS = 14


class VehicleStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    RENTED = "RENTED"


class Member(BaseModel):
    member_id: str
    name: str


class CurrentRental(BaseModel):
    """貸出中の車両に持たせる、いまの貸出の情報。"""

    rental_id: str
    member_id: str
    member_name: str
    due_on: date


class Vehicle(BaseModel):
    vehicle_id: str
    name: str
    maker: str
    current_rental: CurrentRental | None = None

    @property
    def status(self) -> VehicleStatus:
        return VehicleStatus.RENTED if self.current_rental else VehicleStatus.AVAILABLE


class Rental(BaseModel):
    """貸出履歴の1件。"""

    rental_id: str
    vehicle_id: str
    vehicle_name: str
    member_id: str
    member_name: str
    rented_at: datetime
    due_on: date
    returned_at: datetime | None = None


class VehicleResponse(BaseModel):
    vehicle_id: str
    name: str
    maker: str
    status: VehicleStatus
    is_overdue: bool = Field(description="返却期限を過ぎているか")
    current_rental: CurrentRental | None

    @classmethod
    def of(cls, vehicle: Vehicle, today: date) -> VehicleResponse:
        rental = vehicle.current_rental
        return cls(
            vehicle_id=vehicle.vehicle_id,
            name=vehicle.name,
            maker=vehicle.maker,
            status=vehicle.status,
            is_overdue=rental is not None and rental.due_on < today,
            current_rental=rental,
        )


class RentRequest(BaseModel):
    member_id: str = Field(pattern=r"^m\d{3}$", examples=["m001"])
    days: int = Field(default=7, ge=1, le=MAX_RENTAL_DAYS, description="貸出日数")


class ErrorResponse(BaseModel):
    message: str

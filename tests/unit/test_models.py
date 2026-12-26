from datetime import date

import pytest
from pydantic import ValidationError

from vehicle_rental.models import CurrentRental, RentRequest, Vehicle, VehicleResponse

DUE = date(2026, 12, 26)
RENTED = Vehicle(
    vehicle_id="v001",
    name="カローラ",
    maker="トヨタ",
    current_rental=CurrentRental(rental_id="r", member_id="m001", member_name="会員A", due_on=DUE),
)


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2026, 12, 25), False), (DUE, False), (date(2026, 12, 27), True)],
)
def test_overdue_only_after_due_date(today: date, *, expected: bool) -> None:
    assert VehicleResponse.of(RENTED, today).is_overdue is expected


def test_available_vehicle_is_never_overdue() -> None:
    vehicle = RENTED.model_copy(update={"current_rental": None})
    response = VehicleResponse.of(vehicle, date(2099, 1, 1))
    assert response.status == "AVAILABLE"
    assert response.is_overdue is False


@pytest.mark.parametrize("days", [0, 15])
def test_rental_days_out_of_range(days: int) -> None:
    with pytest.raises(ValidationError):
        RentRequest(member_id="m001", days=days)

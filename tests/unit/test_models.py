from datetime import UTC, date, datetime

import pytest

from vehicle_rental.models import CurrentRental, Rental, Vehicle, to_dict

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
    assert RENTED.is_overdue(today) is expected


def test_available_vehicle_is_never_overdue() -> None:
    vehicle = Vehicle(vehicle_id="v001", name="カローラ", maker="トヨタ")
    assert vehicle.status == "AVAILABLE"
    assert vehicle.is_overdue(date(2099, 1, 1)) is False


def test_vehicle_round_trip() -> None:
    data = to_dict(RENTED)
    assert data["current_rental"]["due_on"] == "2026-12-26"
    assert Vehicle.from_dict(data) == RENTED


@pytest.mark.parametrize("returned_at", [None, datetime(2026, 12, 26, 1, 2, 3, 4, tzinfo=UTC)])
def test_rental_round_trip(returned_at: datetime | None) -> None:
    rental = Rental(
        rental_id="r",
        vehicle_id="v001",
        vehicle_name="カローラ",
        member_id="m001",
        member_name="会員A",
        rented_at=datetime(2026, 12, 20, tzinfo=UTC),
        due_on=DUE,
        returned_at=returned_at,
    )
    assert Rental.from_dict(to_dict(rental)) == rental

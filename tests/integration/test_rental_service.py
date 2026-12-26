from datetime import UTC, date, datetime, timedelta

import pytest
from botocore.exceptions import ClientError

from tests.integration.conftest import NOW
from vehicle_rental.errors import ConflictError, NotFoundError
from vehicle_rental.models import Rental, VehicleStatus
from vehicle_rental.repositories.dynamodb import DynamoDBRepository
from vehicle_rental.services import demo
from vehicle_rental.services.rental import RentalService


def test_rent_updates_vehicle_and_history(service: RentalService) -> None:
    rental = service.rent("v003", "m001", days=3)

    vehicle = service.get_vehicle("v003")
    assert vehicle.status is VehicleStatus.RENTED
    assert vehicle.current_rental is not None
    assert vehicle.current_rental.rental_id == rental.rental_id
    assert rental.due_on == date(2026, 12, 29)
    assert service.vehicle_history("v003") == [rental]
    assert service.member_history("m001") == [rental]


def test_due_date_is_counted_in_japan_time(repository: DynamoDBRepository) -> None:
    # UTC ではまだ26日だが、日本では27日
    service = RentalService(repository, now=lambda: datetime(2026, 12, 26, 15, 0, tzinfo=UTC))
    demo.reset(service)
    assert service.rent("v003", "m001", days=1).due_on == date(2026, 12, 28)


def test_double_rent_is_rejected_without_side_effects(service: RentalService) -> None:
    first = service.rent("v003", "m001", days=3)
    with pytest.raises(ConflictError):
        service.rent("v003", "m002", days=3)

    current = service.get_vehicle("v003").current_rental
    assert current is not None
    assert current.member_id == "m001"
    assert service.vehicle_history("v003") == [first]


def test_return_makes_vehicle_available_again(service: RentalService) -> None:
    service.rent("v003", "m001", days=3)
    service.give_back("v003")

    assert service.get_vehicle("v003").status is VehicleStatus.AVAILABLE
    assert service.vehicle_history("v003")[0].returned_at == NOW
    service.rent("v003", "m002", days=1)
    assert len(service.vehicle_history("v003")) == 2


def test_double_return_is_rejected(service: RentalService) -> None:
    service.rent("v003", "m001", days=3)
    service.give_back("v003")
    with pytest.raises(ConflictError):
        service.give_back("v003")


def test_stale_return_does_not_end_the_next_rental(service: RentalService) -> None:
    """古い画面からの返却が、次の人の貸出を終わらせないこと。"""
    old = service.rent("v003", "m001", days=3)
    service.give_back("v003")
    service.rent("v003", "m002", days=3)

    with pytest.raises(ConflictError):
        service.repository.give_back("v003", old.rental_id, NOW)
    assert service.get_vehicle("v003").status is VehicleStatus.RENTED


def test_unknown_ids(service: RentalService) -> None:
    with pytest.raises(NotFoundError):
        service.rent("v999", "m001", days=1)
    with pytest.raises(NotFoundError):
        service.rent("v003", "m999", days=1)
    with pytest.raises(NotFoundError):
        service.give_back("v999")
    assert service.get_vehicle("v003").status is VehicleStatus.AVAILABLE


def test_rent_does_not_create_missing_vehicle(service: RentalService) -> None:
    rental = Rental(
        rental_id="r",
        vehicle_id="v999",
        vehicle_name="x",
        member_id="m001",
        member_name="会員A",
        rented_at=NOW,
        due_on=NOW.date(),
    )
    with pytest.raises(ConflictError):
        service.repository.rent(rental)
    assert service.repository.get_vehicle("v999") is None


def test_unexpected_transaction_error_is_not_hidden(
    service: RentalService, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = service.repository._table.meta.client  # noqa: SLF001

    def fail(**_: object) -> None:
        raise client.exceptions.TransactionCanceledException(
            {
                "Error": {"Code": "TransactionCanceledException", "Message": ""},
                "CancellationReasons": [{"Code": "ThrottlingError"}],
            },
            "TransactWriteItems",
        )

    monkeypatch.setattr(client, "transact_write_items", fail)
    with pytest.raises(ClientError):
        service.rent("v003", "m001", days=1)


@pytest.mark.parametrize(
    ("name", "status", "expected"),
    [
        (None, None, 8),
        ("トヨタ", None, 2),
        ("rav", None, 1),
        (None, VehicleStatus.RENTED, 2),
        ("ホンダ", VehicleStatus.AVAILABLE, 1),
        ("存在しない", None, 0),
    ],
)
def test_search(
    service: RentalService, name: str | None, status: VehicleStatus | None, expected: int
) -> None:
    assert len(service.search_vehicles(name, status)) == expected


def test_history_is_newest_first(service: RentalService) -> None:
    ids = []
    for _ in range(3):
        ids.append(service.rent("v003", "m001", days=1).rental_id)
        service.give_back("v003")
    assert [r.rental_id for r in service.vehicle_history("v003")] == ids[::-1]


def test_reset_restores_seed(service: RentalService) -> None:
    service.rent("v003", "m001", days=1)
    demo.reset(service)

    assert service.get_vehicle("v003").status is VehicleStatus.AVAILABLE
    assert service.vehicle_history("v003") == []
    overdue = service.get_vehicle("v005").current_rental
    assert overdue is not None
    assert overdue.due_on == service.today() - timedelta(days=3)

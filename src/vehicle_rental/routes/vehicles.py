from datetime import date
from typing import Any

from aws_lambda_powertools.event_handler.router import APIGatewayHttpRouter
from aws_lambda_powertools.metrics import MetricUnit

from vehicle_rental.container import rental_service
from vehicle_rental.models import Vehicle, to_dict
from vehicle_rental.observability import logger, metrics
from vehicle_rental.routes.requests import parse_rent, parse_search

router = APIGatewayHttpRouter()


def _response(vehicle: Vehicle, today: date) -> dict[str, Any]:
    return to_dict(vehicle) | {
        "status": vehicle.status,
        "is_overdue": vehicle.is_overdue(today),
    }


@router.get("/")
def list_vehicles() -> list[dict[str, Any]]:
    name, status = parse_search(router.current_event)
    service = rental_service()
    today = service.today()
    return [_response(v, today) for v in service.search_vehicles(name, status)]


@router.get("/<vehicle_id>")
def get_vehicle(vehicle_id: str) -> dict[str, Any]:
    service = rental_service()
    return _response(service.get_vehicle(vehicle_id), service.today())


@router.get("/<vehicle_id>/rentals")
def list_vehicle_rentals(vehicle_id: str) -> list[dict[str, Any]]:
    return [to_dict(r) for r in rental_service().vehicle_history(vehicle_id)]


@router.post("/<vehicle_id>/rent")
def rent_vehicle(vehicle_id: str) -> dict[str, Any]:
    request = parse_rent(router.current_event)
    rental = rental_service().rent(vehicle_id, request.member_id, request.days)
    metrics.add_metric(name="VehicleRented", unit=MetricUnit.Count, value=1)
    logger.info("車両を貸し出した", vehicle_id=vehicle_id, rental_id=rental.rental_id)
    return to_dict(rental)


@router.post("/<vehicle_id>/return")
def return_vehicle(vehicle_id: str) -> dict[str, Any]:
    service = rental_service()
    vehicle = service.give_back(vehicle_id)
    metrics.add_metric(name="VehicleReturned", unit=MetricUnit.Count, value=1)
    logger.info("車両が返却された", vehicle_id=vehicle_id)
    return _response(vehicle, service.today())

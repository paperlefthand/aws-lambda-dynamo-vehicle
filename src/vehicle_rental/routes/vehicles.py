from http import HTTPStatus
from typing import Annotated

from aws_lambda_powertools.event_handler.openapi.params import Path, Query
from aws_lambda_powertools.event_handler.openapi.types import OpenAPIResponse
from aws_lambda_powertools.event_handler.router import APIGatewayHttpRouter
from aws_lambda_powertools.metrics import MetricUnit

from vehicle_rental.container import rental_service
from vehicle_rental.models import (
    ErrorResponse,
    Rental,
    RentRequest,
    VehicleResponse,
    VehicleStatus,
)
from vehicle_rental.observability import logger, metrics, tracer

router = APIGatewayHttpRouter()

VehicleId = Annotated[str, Path(pattern=r"^v\d{3}$", description="車両 ID（例: v001）")]

_OK: OpenAPIResponse = {"description": "成功"}
_NOT_FOUND: OpenAPIResponse = {
    "description": "車両または会員が存在しない",
    "content": {"application/json": {"model": ErrorResponse}},
}
_CONFLICT: OpenAPIResponse = {
    "description": "車両の状態が操作に合わない",
    "content": {"application/json": {"model": ErrorResponse}},
}


@router.get("/", summary="車両の一覧・検索", tags=["車両"])
@tracer.capture_method(capture_response=False)
def list_vehicles(
    name: Annotated[str | None, Query(max_length=50, description="名前・メーカーの一部")] = None,
    status: Annotated[VehicleStatus | None, Query(description="貸出状態")] = None,
) -> list[VehicleResponse]:
    service = rental_service()
    today = service.today()
    return [VehicleResponse.of(v, today) for v in service.search_vehicles(name, status)]


@router.get(
    "/<vehicle_id>",
    summary="車両の詳細",
    tags=["車両"],
    responses={HTTPStatus.OK: _OK, HTTPStatus.NOT_FOUND: _NOT_FOUND},
)
@tracer.capture_method(capture_response=False)
def get_vehicle(vehicle_id: VehicleId) -> VehicleResponse:
    service = rental_service()
    return VehicleResponse.of(service.get_vehicle(vehicle_id), service.today())


@router.get(
    "/<vehicle_id>/rentals",
    summary="車両の貸出履歴（新しい順に50件まで）",
    tags=["車両"],
    responses={HTTPStatus.OK: _OK, HTTPStatus.NOT_FOUND: _NOT_FOUND},
)
@tracer.capture_method(capture_response=False)
def list_vehicle_rentals(vehicle_id: VehicleId) -> list[Rental]:
    return rental_service().vehicle_history(vehicle_id)


@router.post(
    "/<vehicle_id>/rent",
    summary="車両を借りる",
    tags=["貸出・返却"],
    responses={
        HTTPStatus.OK: _OK,
        HTTPStatus.NOT_FOUND: _NOT_FOUND,
        HTTPStatus.CONFLICT: _CONFLICT,
    },
)
@tracer.capture_method(capture_response=False)
def rent_vehicle(vehicle_id: VehicleId, request: RentRequest) -> Rental:
    rental = rental_service().rent(vehicle_id, request.member_id, request.days)
    metrics.add_metric(name="VehicleRented", unit=MetricUnit.Count, value=1)
    logger.info("車両を貸し出した", vehicle_id=vehicle_id, rental_id=rental.rental_id)
    return rental


@router.post(
    "/<vehicle_id>/return",
    summary="車両を返す",
    tags=["貸出・返却"],
    responses={
        HTTPStatus.OK: _OK,
        HTTPStatus.NOT_FOUND: _NOT_FOUND,
        HTTPStatus.CONFLICT: _CONFLICT,
    },
)
@tracer.capture_method(capture_response=False)
def return_vehicle(vehicle_id: VehicleId) -> VehicleResponse:
    service = rental_service()
    vehicle = service.give_back(vehicle_id)
    metrics.add_metric(name="VehicleReturned", unit=MetricUnit.Count, value=1)
    logger.info("車両が返却された", vehicle_id=vehicle_id)
    return VehicleResponse.of(vehicle, service.today())

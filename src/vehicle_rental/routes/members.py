from http import HTTPStatus
from typing import Annotated

from aws_lambda_powertools.event_handler.openapi.params import Path
from aws_lambda_powertools.event_handler.router import APIGatewayHttpRouter

from vehicle_rental.container import rental_service
from vehicle_rental.models import ErrorResponse, Member, Rental
from vehicle_rental.observability import tracer

router = APIGatewayHttpRouter()


@router.get("/", summary="会員の一覧", tags=["会員"])
@tracer.capture_method(capture_response=False)
def list_members() -> list[Member]:
    return rental_service().list_members()


@router.get(
    "/<member_id>/rentals",
    summary="会員の貸出履歴（新しい順に50件まで）",
    tags=["会員"],
    responses={
        HTTPStatus.OK: {"description": "成功"},
        HTTPStatus.NOT_FOUND: {
            "description": "会員が存在しない",
            "content": {"application/json": {"model": ErrorResponse}},
        },
    },
)
@tracer.capture_method(capture_response=False)
def list_member_rentals(
    member_id: Annotated[str, Path(pattern=r"^m\d{3}$", description="会員 ID（例: m001）")],
) -> list[Rental]:
    return rental_service().member_history(member_id)

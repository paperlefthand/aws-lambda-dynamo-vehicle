from typing import Any

from aws_lambda_powertools.event_handler.router import APIGatewayHttpRouter

from vehicle_rental.container import rental_service
from vehicle_rental.models import to_dict

router = APIGatewayHttpRouter()


@router.get("/")
def list_members() -> list[dict[str, Any]]:
    return [to_dict(m) for m in rental_service().list_members()]


@router.get("/<member_id>/rentals")
def list_member_rentals(member_id: str) -> list[dict[str, Any]]:
    return [to_dict(r) for r in rental_service().member_history(member_id)]

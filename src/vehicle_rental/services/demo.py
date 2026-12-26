"""デモ用の初期データ。期限が常に「今日」を基準になるよう、日付は相対日数で持つ。"""

import json
import uuid
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from vehicle_rental.models import Member, Rental, Vehicle
from vehicle_rental.services.rental import JST, RentalService

SEED_PATH = Path(__file__).parent.parent / "seed.json"


def reset(service: RentalService) -> dict[str, int]:
    """全データを初期状態に戻し、投入件数を返す。"""
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    vehicles = {v["vehicle_id"]: Vehicle.from_dict(v) for v in seed["vehicles"]}
    members = {m["member_id"]: Member.from_dict(m) for m in seed["members"]}

    rentals: list[Rental] = []
    for entry in seed["rentals"]:
        vehicle = vehicles[entry["vehicle_id"]]
        member = members[entry["member_id"]]
        rented_at = service.now() - timedelta(days=entry["rented_days_ago"])
        returned_days_ago = entry.get("returned_days_ago")
        rental = Rental(
            rental_id=str(uuid.uuid7()),
            vehicle_id=vehicle.vehicle_id,
            vehicle_name=vehicle.name,
            member_id=member.member_id,
            member_name=member.name,
            rented_at=rented_at,
            due_on=rented_at.astimezone(JST).date() + timedelta(days=entry["days"]),
            returned_at=(
                None
                if returned_days_ago is None
                else service.now() - timedelta(days=returned_days_ago)
            ),
        )
        rentals.append(rental)
        if rental.returned_at is None:
            vehicles[vehicle.vehicle_id] = replace(vehicle, current_rental=rental.as_current())

    service.repository.replace_all(vehicles.values(), members.values(), rentals)
    return {"vehicles": len(vehicles), "members": len(members), "rentals": len(rentals)}

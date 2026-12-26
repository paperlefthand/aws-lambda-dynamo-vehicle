"""実行環境ごとに1度だけ作る依存オブジェクト。"""

import os
from functools import cache

import boto3

from vehicle_rental.repositories.dynamodb import DynamoDBRepository
from vehicle_rental.services.rental import RentalService


@cache
def rental_service() -> RentalService:
    table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return RentalService(DynamoDBRepository(table))

import os
from collections.abc import Iterator
from datetime import UTC, datetime

# Powertools と boto3 は import 時に環境変数を読むため、アプリの import より先に設定する
os.environ.update(
    AWS_ACCESS_KEY_ID="testing",
    AWS_SECRET_ACCESS_KEY="testing",  # noqa: S106
    AWS_SESSION_TOKEN="testing",  # noqa: S106
    AWS_DEFAULT_REGION="ap-northeast-1",
    TABLE_NAME="vehicle-rental-test",
    POWERTOOLS_SERVICE_NAME="vehicle-rental",
    POWERTOOLS_METRICS_NAMESPACE="VehicleRental",
    POWERTOOLS_TRACE_DISABLED="true",
)
os.environ.pop("AWS_PROFILE", None)

import boto3
import pytest
from moto import mock_aws

from vehicle_rental import container
from vehicle_rental.repositories.dynamodb import GSI1, DynamoDBRepository
from vehicle_rental.services import demo
from vehicle_rental.services.rental import RentalService

NOW = datetime(2026, 12, 26, 3, 0, tzinfo=UTC)


@pytest.fixture
def repository() -> Iterator[DynamoDBRepository]:
    """infra/dynamodb.tf と同じキー構成のテーブル。"""
    with mock_aws():
        table = boto3.resource("dynamodb").create_table(
            TableName=os.environ["TABLE_NAME"],
            BillingMode="PAY_PER_REQUEST",
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": name, "AttributeType": "S"}
                for name in ("pk", "sk", "gsi1pk", "gsi1sk")
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": GSI1,
                    "KeySchema": [
                        {"AttributeName": "gsi1pk", "KeyType": "HASH"},
                        {"AttributeName": "gsi1sk", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )
        yield DynamoDBRepository(table)


@pytest.fixture
def service(repository: DynamoDBRepository) -> RentalService:
    """初期データ入りで、時刻を NOW に固定したサービス。"""
    service = RentalService(repository, now=lambda: NOW)
    demo.reset(service)
    return service


@pytest.fixture
def _wired(service: RentalService, monkeypatch: pytest.MonkeyPatch) -> None:
    """Lambda の入口から、テスト用のサービスが使われるようにする。"""
    for module in ("routes.vehicles", "routes.members", "handlers.reset_demo"):
        monkeypatch.setattr(f"vehicle_rental.{module}.rental_service", lambda: service)
    container.rental_service.cache_clear()

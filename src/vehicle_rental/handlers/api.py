"""API Gateway (HTTP API) から呼ばれる Lambda の入口。"""

import json
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any

from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response, content_types
from aws_lambda_powertools.logging import correlation_paths
from aws_lambda_powertools.metrics import MetricUnit

from vehicle_rental.errors import ConflictError, InvalidInputError, NotFoundError
from vehicle_rental.observability import logger, metrics
from vehicle_rental.routes import members, vehicles

if TYPE_CHECKING:
    from aws_lambda_powertools.utilities.typing import LambdaContext

INDEX_HTML = (Path(__file__).parent.parent / "static" / "index.html").read_text(encoding="utf-8")
CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)

app = APIGatewayHttpResolver()
app.include_router(vehicles.router, prefix="/vehicles")
app.include_router(members.router, prefix="/members")


@app.get("/")
def index() -> Response[str]:
    return Response(
        status_code=HTTPStatus.OK,
        content_type=content_types.TEXT_HTML,
        body=INDEX_HTML,
        headers={"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff"},
    )


@app.exception_handler(InvalidInputError)
def handle_invalid_input(error: InvalidInputError) -> Response[str]:
    return _error(HTTPStatus.BAD_REQUEST, error)


@app.exception_handler(NotFoundError)
def handle_not_found(error: NotFoundError) -> Response[str]:
    return _error(HTTPStatus.NOT_FOUND, error)


@app.exception_handler(ConflictError)
def handle_conflict(error: ConflictError) -> Response[str]:
    metrics.add_metric(name="RentalConflict", unit=MetricUnit.Count, value=1)
    return _error(HTTPStatus.CONFLICT, error)


def _error(status: HTTPStatus, error: Exception) -> Response[str]:
    logger.info("リクエストを拒否した", status=status.value, reason=str(error))
    return Response(
        status_code=status,
        content_type=content_types.APPLICATION_JSON,
        body=json.dumps({"message": str(error)}, ensure_ascii=False),
    )


@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_HTTP)
@metrics.log_metrics(capture_cold_start_metric=True)
def lambda_handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    return app.resolve(event, context)

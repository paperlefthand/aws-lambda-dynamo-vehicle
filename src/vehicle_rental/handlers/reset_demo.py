"""デモデータを初期状態に戻す Lambda の入口。デプロイ時と毎日の定期実行で呼ばれる。"""

from typing import TYPE_CHECKING, Any

from vehicle_rental.container import rental_service
from vehicle_rental.observability import logger, tracer
from vehicle_rental.services import demo

if TYPE_CHECKING:
    from aws_lambda_powertools.utilities.typing import LambdaContext


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def lambda_handler(_event: dict[str, Any], _context: LambdaContext) -> dict[str, int]:
    counts = demo.reset(rental_service())
    logger.info("デモデータを初期化した", extra={**counts})
    return counts

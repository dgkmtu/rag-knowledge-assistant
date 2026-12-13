import random
import time
from typing import Callable, TypeVar

from backend.common.config import get_settings
from backend.common.logging import get_logger


T = TypeVar("T")

logger = get_logger(__name__)


def retry_operation(
    operation: Callable[[], T],
    is_retryable: Callable[[Exception], bool],
    operation_name: str,
) -> T:

    settings = get_settings()

    max_retries = settings.worker_max_retries
    base_seconds = settings.worker_retry_base_seconds
    max_seconds = settings.worker_retry_max_seconds

    if max_retries < 0 or base_seconds <= 0 or max_seconds <= 0:
        raise ValueError("Invalid retry settings")

    for attempt in range(max_retries + 1):

        try:
            return operation()

        except Exception as error:

            # リトライ対象外、または上限到達
            if (
                not is_retryable(error)
                or attempt >= max_retries
            ):
                raise

            # 指数バックオフ
            delay = min(
                base_seconds * (2 ** attempt),
                max_seconds,
            )

            # ジッターを追加
            delay = random.uniform(
                delay * 0.5,
                delay,
            )

            logger.warning(
                "Retrying operation: %s, "
                "retry=%s/%s, delay=%.2fs, "
                "error_type=%s",
                operation_name,
                attempt + 1,
                max_retries,
                delay,
                type(error).__name__,
            )

            time.sleep(delay)

    raise RuntimeError("Unexpected retry state")

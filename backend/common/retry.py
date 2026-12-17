import random
import time
from typing import Callable, TypeVar

from botocore.exceptions import (
    ClientError,
    ConnectionError as S3ConnectionError,
    ReadTimeoutError,
    IncompleteReadError,
    ResponseStreamingError,
)

from openai import (
    APIConnectionError,
    APIStatusError,
)

from opensearchpy.exceptions import (
    ConnectionError as SearchConnectionError,
    TransportError,
    SSLError as SearchSSLError,
)

from backend.common.config import get_settings
from backend.common.logging import get_logger
from backend.common.deadline import (
    Deadline,
    DeadlineExceededError,
)


T = TypeVar("T")

logger = get_logger(__name__)

RETRYABLE_SEARCH_STATUS_CODES = {
    408, 429, 500, 502, 503, 504
}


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

# S3のエラー判定
def is_retryable_s3_error(error: Exception) -> bool:
    if isinstance(
        error,
        (
            S3ConnectionError,
            ReadTimeoutError,
            IncompleteReadError,
            ResponseStreamingError,
        ),
    ):
        return True

    if isinstance(error, ClientError):
        status_code = error.response.get(
            "ResponseMetadata", {}
        ).get("HTTPStatusCode")

        error_code = error.response.get(
            "Error", {}
        ).get("Code")

        return (
            status_code in (408, 429, 500, 502, 503, 504)
            or error_code in (
                "SlowDown",
                "Throttling",
                "ThrottlingException",
                "RequestTimeout",
                "RequestTimeoutException",
                "InternalError",
                "ServiceUnavailable",
            )
        )

    return False

# OpenAI接続のエラー判定
def is_retryable_openai_error(
    error: Exception,
) -> bool:
    if isinstance(error, APIConnectionError):
        return True

    if isinstance(error, APIStatusError):
        if error.code == "insufficient_quota":
            return False

        return (
            error.status_code in (408, 409, 429)
            or 500 <= error.status_code < 600
        )

    return False

# Embeddingのエラー判定
def is_retryable_embedding_error(
    error: Exception,
) -> bool:
    return is_retryable_openai_error(error)

# OpenSearchのエラー判定
class BulkIndexingError(RuntimeError):
    def __init__(
        self,
        message: str,
        retryable: bool,
    ):
        super().__init__(message)
        self.retryable = retryable

def is_retryable_search_error(
    error: Exception,
) -> bool:
    if isinstance(error, BulkIndexingError):
        return error.retryable

    if isinstance(error, SearchSSLError):
        return False

    if isinstance(error, SearchConnectionError):
        return True

    if isinstance(error, TransportError):
        return (
            error.status_code
            in RETRYABLE_SEARCH_STATUS_CODES
        )

    return False

# 同期処理用の共通リトライ関数
def retry_sync_operation(
    operation: Callable,
    is_retryable: Callable,
    operation_name: str,
    deadline: Deadline | None = None,
):
    if deadline is not None:
        deadline.check()

    try: 
        result =operation()

    except Exception as error:
        if deadline is not None:
            deadline.check()

        if not is_retryable(error):
            raise

        delay = 0.2
        if deadline is not None:
            if deadline.remaining() <= delay:
                raise DeadlineExceededError("Insufficient time for retry") from error

        logger.warning(
            "Retryable sync operation: %s, error_type=%s",
            operation_name,
            type(error).__name__,
        )

        time.sleep(delay)

        if deadline is not None:
            deadline.check()

        try:
            result = operation()
        except Exception as error:
            if deadline is not None:
                deadline.check()
            raise

    if deadline is not None:
        deadline.check()

    return result

from uuid import UUID

from backend.common.logging import get_logger
from backend.common.storage import get_file
from backend.common.search_client import (
    index_document_chunks,
    delete_version_chunks,
)
from backend.common.retry import (
    retry_operation,
    is_retryable_s3_error,
    is_retryable_search_error,
)
from backend.worker.chunking import split_chunks
from backend.worker.embedding_service import embed_chunks
from backend.worker.job_service import (
    complete_job,
    fail_job,
)

logger = get_logger(__name__)

def cleanup_version_chunks(
    version_id: UUID,
) -> None:
    try:
        deleted = retry_operation(
            operation=lambda: delete_version_chunks(
                version_id
            ),
            is_retryable=is_retryable_search_error,
            operation_name="cleanup_version_chunks",
        )

        logger.info(
            "Version chunks cleaned up: "
            "version_id=%s, deleted=%s",
            version_id,
            deleted,
        )

    except Exception as error:

        logger.error(
            "Version cleanup failed: "
            "version_id=%s, error_type=%s",
            version_id,
            type(error).__name__,
        )

def process_job(job: dict) -> None:
    job_id = job["job_id"]
    version_id = job["version_id"]
    document_id = job["document_id"]

    logger.info(
        "Indexing started: "
        "job_id=%s, version_id=%s, attempt=%s",
        job_id,
        version_id,
        job["attempt_count"],
    )

    stage = "DELETE_EXISTING_CHUNKS"

    try:
        # 1. 対象バージョンの既存チャンク削除
        retry_operation(
            operation=lambda: delete_version_chunks(
                version_id
            ),
            is_retryable=is_retryable_search_error,
            operation_name="delete_existing_chunks",
        )

        # 2. S3からファイル取得
        stage = "GET_FILE"

        raw_content = retry_operation(
            operation=lambda: get_file(job["s3_key"]),
            is_retryable=is_retryable_s3_error,
            operation_name="get_source_file",
        )

        # 3. UTF-8デコード
        stage = "DECODE_FILE"

        content = raw_content.decode("utf-8")

        # 4. チャンク分割
        stage = "SPLIT_CHUNKS"

        chunks = split_chunks(
            content,
            job["file_type"],
        )

        if not chunks:
            raise ValueError("No chunks generated")

        # 5. Embedding生成
        stage = "GENERATE_EMBEDDINGS"

        embedded_chunks = embed_chunks(chunks)

        # 6. OpenSearchへの登録
        stage = "INDEX_CHUNKS"

        indexed_count = retry_operation(
            operation=lambda: index_document_chunks(
                document_id,
                version_id,
                embedded_chunks,
            ),
            is_retryable=is_retryable_search_error,
            operation_name="index_document_chunks",
        )

    except Exception as error:

        logger.error(
            "Indexing failed: "
            "job_id=%s, stage=%s, error_type=%s",
            job_id,
            stage,
            type(error).__name__,
        )

        # 7-A. 失敗時のDB状態更新
        fail_job(
            job_id=job_id,
            version_id=version_id,
            error_code=stage,
            error_message=(
                f"{stage} failed: "
                f"{type(error).__name__}"
            ),
        )

        # 8-A. 失敗したバージョンのチャンク削除
        cleanup_version_chunks(version_id)

        return

    # 7-B. 成功時のDB状態更新
    old_version_id = complete_job(
        job_id=job_id,
        version_id=version_id,
        document_id=document_id,
    )

    logger.info(
        "Indexing succeeded: "
        "job_id=%s, version_id=%s, chunks=%s",
        job_id,
        version_id,
        indexed_count,
    )

    # 8-B. 旧バージョンのチャンク削除
    if (
        old_version_id is not None
        and old_version_id != version_id
    ):
        cleanup_version_chunks(old_version_id)

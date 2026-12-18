import json

from time import perf_counter
from uuid import UUID, uuid4
from pydantic import ValidationError
from psycopg.types.json import Jsonb

from backend.common.config import get_settings
from backend.common.db import get_connection
from backend.common.deadline import Deadline
from backend.common.storage import get_file
from backend.common.retry import (
    retry_sync_operation,
    is_retryable_s3_error,
    is_retryable_openai_error,
)
from backend.generation_api.schemas import LLMGenerationOutput, GenerationReference
from backend.common.logging import get_logger
from backend.common.llm import generate_text

from backend.generation_api.prompts import GENERATION_INSTRUCTIONS, build_generation_prompt
from backend.generation_api.schemas import (
    GenerationRequest,
    GenerationResponse,
    FeedbackRequest,
    FeedbackResponse,
)

logger = get_logger(__name__)

class GenerationServiceError(Exception):

    def __init__(
        self,
        status_code: int,
        message: str,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.message = message

def get_search_history(
    user_id: UUID,
    search_id: UUID,
    deadline: Deadline | None = None,
) -> dict:

    with get_connection(deadline=deadline) as conn:
        user = conn.execute(
            """
            SELECT role
            FROM users
            WHERE user_id = %s
            """,
            (user_id,),
        ).fetchone()

        if user is None or user["role"] not in (
            "OPERATOR",
            "ADMIN",
        ):
            raise GenerationServiceError(
                status_code=403,
                message="Generation permission denied",
            )

        history = conn.execute(
            """
            SELECT 
                search_id,
                user_id,
                query,
                search_type,
                results
            FROM search_histories
            WHERE search_id = %s 
                AND user_id = %s
            """,
            (search_id, user_id),
        ).fetchone()

        if history is None:
            raise GenerationServiceError(
                status_code=404,
                message="Search history not found",
            )

    return history

def get_selected_documents(
    version_ids: list[UUID],
    search_history: dict,
    deadline: Deadline | None = None,
) -> list[dict]:
    # 検索結果に含まれるバージョンID
    search_result_version_ids = {
        UUID(str(result["version_id"]))
        for result in search_history["results"]
    }

    # 選択された文書が検索結果に含まれるか確認
    if not set(version_ids).issubset(
        search_result_version_ids
    ):
        raise GenerationServiceError(
            status_code=400,
            message="Selected documents are not in search results",
        )

    # 現在も有効なバージョンのみ取得
    with get_connection(deadline=deadline) as conn:
        documents = conn.execute(
            """
            SELECT
                d.document_id,
                d.name,
                v.version_id,
                v.version_no,
                v.file_name,
                v.file_type,
                v.s3_key
            FROM documents d
            INNER JOIN document_versions v
                ON d.document_id = v.document_id
                AND d.active_version_id = v.version_id
            WHERE d.deleted_at IS NULL
                AND v.status = 'READY'
                AND v.version_id = ANY(%s)
            """,
            (version_ids,),
        ).fetchall()
        
    # 1件でも無効な文書があれば処理を中止
    if len(documents) != len(version_ids):
        raise GenerationServiceError(
            status_code=409,
            message="Selected documents are no longer active",
        )

    # リクエスト時の選択順序を維持
    documents_by_version = {
        document["version_id"]: document
        for document in documents
    }

    return [
        documents_by_version[version_id]
        for version_id in version_ids
    ]

# S3からの文書全文取得
def load_document_contents(
    documents: list[dict],
    deadline: Deadline | None = None,
) -> list[dict]:

    loaded_documents = []

    for document in documents:

        content_bytes = retry_sync_operation(
            operation=lambda: get_file(
                key=document["s3_key"],
                deadline=deadline,
            ),
            is_retryable=is_retryable_s3_error,
            operation_name="load_document_contents",
            deadline=deadline,
        )

        content = content_bytes.decode("utf-8")

        loaded_documents.append({
            **document,
            "content": content,
        })

    if deadline is not None:
        deadline.check()

    return loaded_documents

def parse_generation_output(
    raw_output: str,
) -> LLMGenerationOutput:
    try:
        payload = json.loads(raw_output)

    except json.JSONDecodeError as error:
        raise GenerationServiceError(
            status_code=502,
            message="Invalid JSON in LLM output",
        ) from error

    try:
        return LLMGenerationOutput.model_validate(
            payload,
            strict=True
        )

    except ValidationError as error:
        raise GenerationServiceError(
            status_code=502,
            message="Invalid LLM output structure",
        ) from error

def validate_references(
    raw_references: list,
    source_map: dict[str, dict],
) -> tuple[list[GenerationReference], list[str]]:
    references = []
    warnings = []

    for index, reference in enumerate(raw_references, start=1):
        if not isinstance(reference, dict):
            reason = "Invalid reference structure"

        else:
            source_id = reference.get("source_id")
            excerpt = reference.get("excerpt")

            if (
                not isinstance(source_id, str)
                or source_id not in source_map
            ):
                reason = "Invalid source ID"

            elif (
                not isinstance(excerpt, str)
                or not excerpt.strip()
            ):
                reason = "Invalid excerpt"

            elif excerpt not in source_map[source_id]["content"]:
                reason = "Excerpt not found in source content"

            else:
                document = source_map[source_id]

                references.append(
                    GenerationReference(
                        document_id=document["document_id"],
                        version_id=document["version_id"],
                        name=document["name"],
                        excerpt=excerpt,
                    )
                )

                continue
        
        logger.warning(
            "Reference excluded: index=%d reason=%s", 
            index, 
            reason,
        )

    excluded_count = len(raw_references) - len(references)

    if excluded_count > 0:
        warnings.append(
            f"原文との照合ができない参照情報を"
            f"{excluded_count}件除外しました。"
        )

    if not references:
        warnings.append(
            "回答の根拠となる原文の抜粋を確認できませんでした。"
        )

    return references, warnings

def save_generation_history(
    search_id: UUID,
    documents: list[dict],
    answer: str,
    references: list[GenerationReference],
    missing_information: list[str],
    warnings: list[str],
    elapsed_ms: int,
    deadline: Deadline | None = None,
) -> UUID:
    settings = get_settings()

    generation_id = uuid4()

    selected_versions = [
        {
            "document_id": str(document["document_id"]),
            "version_id": str(document["version_id"]),
            "version_no": document["version_no"],
            "name": document["name"],
        }
        for document in documents
    ]

    reference_data = [
        reference.model_dump(mode="json")
        for reference in references
    ]

    with get_connection(deadline=deadline) as conn:
        conn.execute(
            """
            INSERT INTO generation_histories (
                generation_id,
                search_id,
                selected_versions,
                answer,
                "references",
                missing_information,
                warnings,
                model,
                elapsed_ms
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s
            )
            """,
            (
                generation_id,
                search_id,
                Jsonb(selected_versions),
                answer,
                Jsonb(reference_data),
                Jsonb(missing_information),
                Jsonb(warnings),
                settings.openai_generation_model,
                elapsed_ms,
            ),
        )

    return generation_id

# 回答生成サービス
def generate_answer(
    prompt: str,
    deadline: Deadline | None = None,
) -> str:

    return retry_sync_operation(
        operation=lambda: generate_text(
            instructions=GENERATION_INSTRUCTIONS,
            prompt=prompt,
            timeout=(
                deadline.remaining()
                if deadline is not None
                else None
            ),
        ),
        is_retryable=is_retryable_openai_error,
        operation_name="generate_answer",
        deadline=deadline,
    )

def execute_generation(
    request: GenerationRequest,
) -> GenerationResponse:
    settings = get_settings()
    started_at = perf_counter()

    deadline = Deadline(
        settings.generation_timeout_seconds
    )

    # 1. ユーザー・検索履歴の確認
    history = get_search_history(
        user_id=request.user_id,
        search_id=request.search_id,
        deadline=deadline,
    )

    # 2. 選択文書の妥当性確認
    documents = get_selected_documents(
        version_ids=request.version_ids,
        search_history=history,
        deadline=deadline,
    )

    # 3. S3からの文書全文取得
    loaded_documents = load_document_contents(
        documents=documents,
        deadline=deadline,
    )
    # 4. プロンプト構築
    deadline.check()

    prompt, source_map = build_generation_prompt(
        query=history["query"],
        documents=loaded_documents,
    )

    # 5. LLMによる回答生成
    raw_output = generate_answer(
        prompt=prompt,
        deadline=deadline,
    )

    # 6. JSON解析・出力形式の検証
    deadline.check()

    output = parse_generation_output(
        raw_output=raw_output,
    )

    # 7. 参照情報の検証・復元
    references, warnings = validate_references(
        raw_references=output.references,
        source_map=source_map,
    )

    deadline.check()

    # 8. 処理時間の計測
    elapsed_ms = int(
        (perf_counter() - started_at) * 1000
    )

    # 9. 回答生成履歴の保存
    generation_id = save_generation_history(
        search_id=request.search_id,
        documents=documents,
        answer=output.answer,
        references=references,
        missing_information=output.missing_information,
        warnings=warnings,
        elapsed_ms=elapsed_ms,
        deadline=deadline,
    )

    # 10. レスポンスの構築
    response = GenerationResponse(
        generation_id=generation_id,
        search_id=request.search_id,
        answer=output.answer,
        references=references,
        missing_information=output.missing_information,
        warnings=warnings,
        elapsed_ms=elapsed_ms,
    )

    deadline.check()

    return response

def update_feedback(
    generation_id: UUID,
    request: FeedbackRequest,
) -> FeedbackResponse:

    settings = get_settings()
    deadline = Deadline(
        settings.feedback_timeout_seconds
    )

    with get_connection(deadline=deadline) as conn:

        # ユーザーの存在・権限確認
        user = conn.execute(
            """
            SELECT role
            FROM users
            WHERE user_id = %s
            """,
            (request.user_id,),
        ).fetchone()

        if user is None or user["role"] not in (
            "OPERATOR",
            "ADMIN",
        ):
            raise GenerationServiceError(
                status_code=403,
                message="Feedback permission denied",
            )

        # 所有者を確認しながらフィードバックを更新
        record = conn.execute(
            """
            UPDATE generation_histories AS g
            SET
                feedback = %s,
                feedback_updated_at = NOW()
            FROM search_histories AS s
            WHERE g.search_id = s.search_id
              AND g.generation_id = %s
              AND s.user_id = %s
            RETURNING
                g.generation_id,
                g.feedback
            """,
            (
                request.feedback,
                generation_id,
                request.user_id,
            ),
        ).fetchone()

        if record is None:
            raise GenerationServiceError(
                status_code=404,
                message="Generation history not found",
            )

    response = FeedbackResponse(
        generation_id=record["generation_id"],
        feedback=record["feedback"],
    )

    deadline.check()

    return response
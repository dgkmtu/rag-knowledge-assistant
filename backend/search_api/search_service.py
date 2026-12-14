from uuid import UUID, uuid4
from time import perf_counter
from psycopg.types.json import Jsonb

from backend.common.config import get_settings
from backend.common.db import get_connection
from backend.common.embedding import embed_text
from backend.common.search_client import keyword_search, vector_search
from backend.search_api.schemas import SearchType, SearchRequest, SearchResponse
from backend.common.retry import (
    retry_sync_operation,
    is_retryable_embedding_error,
    is_retryable_search_error,
)
from backend.common.deadline import Deadline

def get_active_documents() -> list[dict]:
    with get_connection() as conn:
        documents = conn.execute(
            """
            SELECT
                document_id,
                name,
                active_version_id AS version_id
            FROM documents 
            WHERE deleted_at IS NULL
                AND active_version_id IS NOT NULL
            """
        ).fetchall()
        
    return documents

# RRFの統合処理
def fuse_results_by_rrf(
    keyword_results: list[dict],
    vector_results: list[dict],
) -> list[dict]:
    settings = get_settings() 
    k = settings.rrf_k
    
    fused_results = {}

    for results in [keyword_results, vector_results]:
        for rank, result in enumerate(results, start=1):
            chunk_id = result["chunk_id"]
            if chunk_id not in fused_results:
                fused_results[chunk_id] = {
                    **result,
                    "score": 0.0,
                }
            fused_results[chunk_id]["score"] += 1.0 / (k + rank)


    return sorted(
        fused_results.values(),
        key=lambda result: result["score"],
        reverse=True,
    )

def search_by_hybrid(
    query: str,
    version_ids: list[UUID],
    deadline: Deadline | None = None,
) -> list[dict]:

    if not version_ids:
        return []

    keyword_results = search_by_keyword(
        query=query, 
        version_ids=version_ids, 
        deadline=deadline
    )
    vector_results = search_by_vector(
        query=query, 
        version_ids=version_ids, 
        deadline=deadline
    )

    return fuse_results_by_rrf(
        keyword_results=keyword_results,
        vector_results=vector_results
    )

# 文書単位の集約
def aggregate_documents(
    chunk_results: list[dict],
    active_documents: list[dict],
) -> list[dict]:
    settings = get_settings()

    document_names = {
        str(document["document_id"]): document["name"]
        for document in active_documents
    }

    seen_document_ids = set()
    results = []

    for chunk in chunk_results:
        document_id = chunk["document_id"]

        if document_id in seen_document_ids:
            continue

        seen_document_ids.add(document_id)

        results.append({
            **chunk,
            "name": document_names[document_id],
            "rank": len(results) + 1
        })

        if len(results) >= settings.search_result_size:
            break

    return results

# 検索履歴の保存
def save_search_history(
    user_id: UUID,
    query: str,
    search_type: SearchType,
    results: list[dict],
    elapsed_ms: int,
) -> UUID:
    settings = get_settings()

    search_id = uuid4()

    embedding_model = (
        settings.openai_embedding_model
        if search_type in ("vector", "hybrid")
        else None
    )

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO search_histories (search_id, user_id, query, search_type, results, elapsed_ms, embedding_model)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (search_id, user_id, query, search_type, Jsonb(results), elapsed_ms, embedding_model)
        )
    return search_id

# ユーザーの存在確認
class SearchServiceError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message

def require_search_user(user_id: UUID) -> None:
    with get_connection() as conn:
        user = conn.execute(
            "SELECT role FROM users WHERE user_id = %s",
            (user_id,),
        ).fetchone()
    
    if user is None or user["role"] not in (
        "OPERATOR",
        "ADMIN",
    ):
        raise SearchServiceError(
            status_code=403,
            message="Search permission denied"
        )

# 検索処理
def execute_search(
    request: SearchRequest,
) -> SearchResponse:
    started_at = perf_counter()

    require_search_user(request.user_id)

    documents = get_active_documents()

    version_ids = [
        document["version_id"]
        for document in documents
    ]

    if request.search_type == "keyword":
        chunks = search_by_keyword(
            query=request.query,
            version_ids=version_ids,
        )

    elif request.search_type == "vector":
        chunks = search_by_vector(
            query=request.query,
            version_ids=version_ids,
        )

    else:
        chunks = search_by_hybrid(
            query=request.query,
            version_ids=version_ids,
        )

    results = aggregate_documents(
        chunk_results=chunks,
        active_documents=documents
    )

    elapsed_ms = int((perf_counter() - started_at) * 1000)

    search_id = save_search_history(
        user_id=request.user_id,
        query=request.query,
        search_type=request.search_type,
        results=results,
        elapsed_ms=elapsed_ms,
    )

    return SearchResponse(
        search_id=search_id,
        query=request.query,
        search_type=request.search_type,
        elapsed_ms=elapsed_ms,
        results=results,
    )

# BM25検索
def search_by_keyword(
    query: str,
    version_ids: list[UUID],
    deadline: Deadline | None = None,
) -> list[dict]:
    if not version_ids:
        return []

    return retry_sync_operation(
        operation=lambda: keyword_search(
            query=query, 
            version_ids=version_ids,
            timeout=(
                deadline.remaining()
                if deadline is not None
                else None
            ),
        ),
        is_retryable=is_retryable_search_error,
        operation_name="keyword_search",
        deadline=deadline,
    )

# ベクトル検索
def search_by_vector(
    query: str,
    version_ids: list[UUID],
    deadline: Deadline | None = None,
) -> list[dict]:
    if not version_ids:
        return []

    query_vector = retry_sync_operation(
        operation=lambda: embed_text(
            query,
            timeout=(
                deadline.remaining()
                if deadline is not None
                else None
            ),
        ),
        is_retryable=is_retryable_embedding_error,
        operation_name="query_embedding",
        deadline=deadline,
    )
    return retry_sync_operation(
        operation=lambda: vector_search(
            query_vector=query_vector, 
            version_ids=version_ids,
            timeout=(
                deadline.remaining()
                if deadline is not None
                else None
            ),
        ),
        is_retryable=is_retryable_search_error,
        operation_name="vector_search",
        deadline=deadline,
    )
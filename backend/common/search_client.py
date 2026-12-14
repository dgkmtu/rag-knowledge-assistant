from uuid import UUID

from opensearchpy.helpers import bulk
from functools import lru_cache

from opensearchpy import OpenSearch

from backend.common.config import get_settings
from backend.common.retry import (
	BulkIndexingError,
	RETRYABLE_SEARCH_STATUS_CODES,
)

@lru_cache
def get_search_client() -> OpenSearch:
	settings = get_settings()

	return OpenSearch(
		hosts=[settings.opensearch_url],
		timeout=5,
		max_retries=0,
		retry_on_timeout=False,
	)

def delete_document_chunks(document_id: str) -> None:
	settings = get_settings()

	response = get_search_client().delete_by_query(
		index = settings.opensearch_index,
		body = {
			"query": {
				"term": {
					"document_id": document_id
				}
			}
		},
		refresh = True,
	)

	if (
		response.get("timed_out")
		or response.get("failures")
		or response.get("version_conflicts", 0) > 0
	):
		raise RuntimeError("Chunk deletion incomplete")

def index_document_chunks(
	document_id: UUID,
	version_id: UUID,
	chunks: list[dict],
) -> int:
	if not chunks:
		raise ValueError("No chunks to index")

	settings = get_settings()
	client = get_search_client()

	actions = []

	for chunk in chunks:
		chunk_id = f"{version_id}:{chunk['chunk_index']}"

		actions.append({
			"_op_type": "index",
			"_index": settings.opensearch_index,
			"_id": chunk_id,
			"_source": {
				"chunk_id": chunk_id,
				"document_id": str(document_id),
				"version_id": str(version_id),
				"chunk_index": chunk["chunk_index"],
				"heading": chunk["heading"],
				"content": chunk["content"],
				"embedding": chunk["embedding"],
			},
		})

	success_count, errors = bulk(
		client,
		actions,
		refresh=True,
		raise_on_error=False,
		raise_on_exception=True,
		max_retries=0,
	)

	if errors or success_count != len(chunks):
		retryable = (
			success_count + len(errors) == len(chunks)
			and is_retryable_bulk_failure(errors)
		)

		raise BulkIndexingError(
			message=(
				f"Chunk indexing failed: "
				f"{success_count}/{len(chunks)} succeeded"
			),
			retryable=retryable,
		)

	return success_count

def delete_version_chunks(
	version_id: UUID | str,
) -> int:

	settings = get_settings()
	client = get_search_client()

	result = client.delete_by_query(
		index=settings.opensearch_index,
		body={
			"query": {
				"term": {
					"version_id": str(version_id)
				}
			}
		},
		refresh=True,
	)

	if (
		result.get("timed_out")
		or result.get("failures")
		or result.get("version_conflicts", 0) > 0
	):
		raise RuntimeError(
			"Failed to delete version chunks"
		)

	return result["deleted"]

# Bulk APIのエラー判定関数
def is_retryable_bulk_failure(
	errors: list[dict],
) -> bool:
	if not errors:
		return False

	for error in errors:
		item = error.get("index", {})
		status = item.get("status")

		if status not in RETRYABLE_SEARCH_STATUS_CODES:
			return False

	return True

# キーワード検索(BM25)
def keyword_search(
	query: str,
	version_ids: list[UUID],
	timeout: float | None = None,
) -> list[dict]:
	if not version_ids:
		return []
	
	settings = get_settings()
	client = get_search_client()
	
	request_options = {}
	if timeout is not None:
		request_options["timeout"] = timeout


	response = client.search(
		index=settings.opensearch_index,
		body={
			"size": settings.search_candidate_size,
			"_source": ["chunk_id", "document_id", "version_id", "heading", "content"],
			"query": {
				"bool": {
					"must": [
						{
							"multi_match": {
								"query": query,
								"fields": [
									"heading",
									"content",
								],
							}
						}
					],
					"filter": [
						{
							"terms": {
								"version_id": [
									str(version_id)
									for version_id in version_ids
								]
							}
						}
					],
				}
			}
		},
		**request_options
	)

	return [
		{
			**hit["_source"],
			"score": hit["_score"],
		}
		for hit in response["hits"]["hits"]
	]

# OpenSearchのベクトル検索処理
def vector_search(
	query_vector: list[float],
	version_ids: list[UUID],
	timeout: float | None = None,
) -> list[dict]:
	if not version_ids:
		return []

	settings = get_settings()
	client = get_search_client()

	if len(query_vector) != settings.embedding_dimensions:
		raise ValueError(
			"Invalid embedding dimensions"
		)

	request_options = {}
	if timeout is not None:
		request_options["timeout"] = timeout

	response = client.search(
		index=settings.opensearch_index,
		body={
			"size": settings.search_candidate_size,
			"_source": ["chunk_id", "document_id", "version_id", "heading", "content"],
			"query": {
				"knn": {
					"embedding": {
						"vector": query_vector,
						"k": settings.search_candidate_size,
						"filter": {
							"terms": {
								"version_id": [
									str(version_id)
									for version_id in version_ids
								]
							}
						},
					}
				}
			},
		},
		**request_options
	)

	return [
		{
			**hit["_source"],
			"score": hit["_score"],
		}
		for hit in response["hits"]["hits"]
	]
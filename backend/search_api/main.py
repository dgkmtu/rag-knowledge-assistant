import psycopg
from fastapi import FastAPI, HTTPException
from uuid import UUID
from backend.common.logging import (
    setup_logging,
    get_logger,
)
from backend.common.deadline import DeadlineExceededError
from backend.common.retry import (
    is_retryable_embedding_error,
    is_retryable_search_error,
	is_retryable_s3_error,
)
from backend.search_api.schemas import (
    SearchRequest,
    SearchResponse,
	DocumentContentResponse,
)
from backend.search_api.search_service import (
    execute_search,
    SearchServiceError,
	get_document_content,
)

setup_logging()
logger = get_logger(__name__)

app = FastAPI(title="Search API")

@app.get("/health")
def health():
	return {"status": "ok", "service": "search-api"}

@app.post(
	"/search",
	response_model=SearchResponse,
)
def search(request: SearchRequest) -> SearchResponse:
	try:
		return execute_search(request)

	except SearchServiceError as error:
		raise HTTPException(
			status_code=error.status_code, 
			detail=error.message,
		) from error

	except DeadlineExceededError as error:
		logger.warning("Search deadline exceeded")

		raise HTTPException(
			status_code=504, 
			detail="Search deadline exceeded",
		) from error

	except Exception as error:
		if (
			is_retryable_embedding_error(error)
			or is_retryable_search_error(error)
			or isinstance(error, psycopg.OperationalError)
		):
			logger.error(
				"Search service unavailable: error_type=%s",
				type(error).__name__,
			)

			raise HTTPException(
				status_code=503,
				detail="Search service temporarily unavailable",
			) from error

		logger.error(
			"Unexpected search error: error_type=%s", 
			type(error).__name__,
		)
		
		raise HTTPException(
			status_code=500, 
			detail="Internal server error",
		) from error

# 文書本文取得API
@app.get(
	"/documents/{document_id}/versions/{version_id}/content",
	response_model=DocumentContentResponse,
)
def get_document_content_api(
	user_id: UUID,
	document_id: UUID,
	version_id: UUID,
) -> DocumentContentResponse:
	try:
		return get_document_content(
			user_id=user_id,
			document_id=document_id,
			version_id=version_id,
		)

	except SearchServiceError as error:
		raise HTTPException(
			status_code=error.status_code, 
			detail=error.message,
		) from error

	except DeadlineExceededError as error:
		logger.warning("Document content deadline exceeded")

		raise HTTPException(
			status_code=504, 
			detail="Document content deadline exceeded",
		) from error

	except Exception as error:
		if (
			is_retryable_s3_error(error)
			or isinstance(error, psycopg.OperationalError)
		):
			logger.error(
				"Document content service unavailable: error_type=%s",
				type(error).__name__,
			)

			raise HTTPException(
				status_code=503,
				detail="Document content service temporarily unavailable",
			) from error

		logger.error(
			"Unexpected document content error: error_type=%s", 
			type(error).__name__,
		)
		
		raise HTTPException(
			status_code=500, 
			detail="Internal server error",
		) from error

import psycopg
from uuid import UUID
from fastapi import FastAPI, HTTPException

from backend.common.deadline import DeadlineExceededError
from backend.common.logging import setup_logging, get_logger
from backend.common.retry import (
    is_retryable_s3_error,
    is_retryable_openai_error,
)
from backend.generation_api.schemas import (
    GenerationRequest,
    GenerationResponse,
	FeedbackRequest,
    FeedbackResponse,
)
from backend.generation_api.generation_service import (
    execute_generation,
    GenerationServiceError,
    update_feedback,
)

from backend.common.llm import LLMResponseError

setup_logging()
logger = get_logger(__name__)

app = FastAPI(title="Generation API")

@app.get("/health")
def health():
	return {"status": "ok", "service": "generation-api"}

@app.post(
	"/generations",
	response_model=GenerationResponse,
)
def generate(
	request: GenerationRequest,
) -> GenerationResponse:
	try:
		return execute_generation(request)

	except GenerationServiceError as error:
		raise HTTPException(
			status_code=error.status_code,
			detail=error.message,
		) from error

	except DeadlineExceededError as error:
		logger.warning("Generation deadline exceeded")

		raise HTTPException(
			status_code=504,
			detail="Generation deadline exceeded",
		) from error
	
	except LLMResponseError as error:
	    logger.warning(
    	    "Invalid LLM response: error_type=%s",
        	type(error).__name__,
    	)

	    raise HTTPException(
    	    status_code=502,
        	detail="Invalid LLM response",
    	) from error

	except Exception as error:
		if (
			is_retryable_s3_error(error)
			or is_retryable_openai_error(error)
			or isinstance(error, psycopg.OperationalError)
		):
			logger.error(
				"Generation service unavailable: error_type=%s",
				type(error).__name__,
			)

			raise HTTPException(
				status_code=503,
				detail="Generation service temporarily unavailable",
			) from error

		logger.error(
			"Unexpected generation error: error_type=%s",
			type(error).__name__,
		)

		raise HTTPException(
			status_code=500,
			detail="Internal server error",
		) from error

@app.put(
	"/generations/{generation_id}/feedback",
	response_model=FeedbackResponse,
)
def feedback(
	generation_id: UUID,
	request: FeedbackRequest,
) -> FeedbackResponse:
	try:
		return update_feedback(
			generation_id=generation_id,
			request=request,
		)

	except GenerationServiceError as error:
		raise HTTPException(
			status_code=error.status_code,
			detail=error.message,
		) from error

	except DeadlineExceededError as error:
		logger.warning("Feedback deadline exceeded")

		raise HTTPException(
			status_code=504,
			detail="Feedback deadline exceeded",
		) from error

	except psycopg.OperationalError as error:
		logger.error(
			"Feedback service unavailable: error_type=%s",
			type(error).__name__,
		)

		raise HTTPException(
			status_code=503,
			detail="Feedback service temporarily unavailable",
		) from error

	except Exception as error:
		logger.error(
			"Unexpected feedback error: error_type=%s",
			type(error).__name__,
		)

		raise HTTPException(
			status_code=500,
			detail="Internal server error",
		) from error

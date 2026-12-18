from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
	model_config = SettingsConfigDict(
		extra = "ignore",
		case_sensitive = False,
	)

	# PostgreSQL
	postgres_host: str = "postgres"
	postgres_port: int = 5432
	postgres_db: str
	postgres_user: str
	postgres_password: SecretStr

	# OpenSearch
	opensearch_url: str
	opensearch_index: str = "document_chunks"

	# S3
	s3_endpoint_url: str | None = None
	s3_bucket_name: str
	aws_default_region: str = "ap-northeast-1"

	# OpenAI
	openai_api_key: SecretStr
	openai_generation_model: str = "gpt-6-luna"
	openai_embedding_model: str = "text-embedding-3-small"
	embedding_dimensions: int = 1024
	embedding_batch_size: int = 32
	generation_timeout_seconds: float = 30.0

	# Worker
	worker_poll_interval_seconds: int = 10
	worker_max_retries: int = 3
	worker_retry_base_seconds: float = 1.0
	worker_retry_max_seconds: float = 10.0

	# Chunking
	chunk_max_chars: int = 500

	# Search
	search_timeout_seconds: float = 5.0
	search_candidate_size: int = 30
	search_result_size: int = 3
	rrf_k: int = 60

	# Document
	max_document_bytes: int = 102400
	document_content_timeout_seconds: float = 5.0

	# Feedback
	feedback_timeout_seconds: float = 5.0

@lru_cache
def get_settings() -> Settings:
	return Settings()

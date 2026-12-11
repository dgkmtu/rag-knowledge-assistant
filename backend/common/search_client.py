from functools import lru_cache

from opensearchpy import OpenSearch

from backend.common.config import get_settings

@lru_cache
def get_search_client() -> OpenSearch:
	settings = get_settings()

	return OpenSearch(
		hosts=[settings.opensearch_url],
		timeout=5,
		max_retries=0,
		retry_on_timeout=False,
	)

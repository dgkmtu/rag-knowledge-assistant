from functools import lru_cache

from openai import OpenAI

from backend.common.config import get_settings

@lru_cache
def get_embedding_client() -> OpenAI:
	settings = get_settings()

	return OpenAI(
		api_key=settings.openai_api_key.get_secret_value(),
		timeout=30.0,
		max_retries=0,
	)

def embed_texts(
	texts: list[str],
	timeout: float | None = None,
) -> list[list[float]]:
	if not texts:
		return []

	settings = get_settings()
	client = get_embedding_client()

	if timeout is not None:
		client = client.with_options(timeout=timeout)

	response = client.embeddings.create(
		model=settings.openai_embedding_model,
		input=texts,
		dimensions=settings.embedding_dimensions,
	)

	return [
		item.embedding
		for item in sorted(
			response.data,
			key=lambda item: item.index,
		)
	]

def embed_text(
	text: str,
	timeout: float | None = None,
) -> list[float]:
	return embed_texts(
		[text], 
		timeout=timeout
	)[0]

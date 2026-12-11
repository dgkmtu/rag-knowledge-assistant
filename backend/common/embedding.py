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

def embed_texts(texts: list[str]) -> list[list[float]]:
	if not texts:
		return []

	settings = get_settings()

	response = get_embedding_client().embeddings.create(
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

def embed_text(text: str) -> list[float]:
	return embed_texts([text])[0]

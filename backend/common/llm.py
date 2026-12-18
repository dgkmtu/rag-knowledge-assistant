from functools import lru_cache

from openai import OpenAI

from backend.common.config import get_settings

class LLMResponseError(RuntimeError):
    pass

@lru_cache
def get_llm_client() -> OpenAI:
	settings = get_settings()

	return OpenAI(
		api_key=settings.openai_api_key.get_secret_value(),
		timeout=30.0,
		max_retries=0,
	)

def generate_text(
	instructions: str,
	prompt: str,
	timeout: float | None = None,
) -> str:
	settings = get_settings()
	client = get_llm_client()
	if timeout is not None:
		client = client.with_options(
			timeout=timeout,
		)

	response = client.responses.create(
		model=settings.openai_generation_model,
		instructions=instructions,
		input=prompt,
		reasoning={"effort": "none"},
		store=False,
	)

	if response.status != "completed":
		raise LLMResponseError(
			f"LLM response status: {response.status}"
		)

	if not response.output_text.strip():
		raise LLMResponseError("LLM returned empty text")

	return response.output_text

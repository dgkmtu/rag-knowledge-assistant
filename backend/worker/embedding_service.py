from backend.common.config import get_settings
from backend.common.embedding import embed_texts
from backend.common.retry import (
	retry_operation,
	is_retryable_embedding_error,
)

def embed_chunks(chunks: list[dict]) -> list[dict]:
	settings = get_settings()
	batch_size = settings.embedding_batch_size

	if batch_size <= 0:
		raise ValueError("batch_size must be positive")

	if not chunks:
		return []

	embedded_chunks = []

	for start in range(0, len(chunks), batch_size):

		# 1. バッチ単位でチャンクを取得
		batch = chunks[start:start + batch_size]

		# 2. Embedding用のテキストを生成
		texts = []

		for chunk in batch:
			if chunk["heading"]:
				text = (
					chunk["heading"]
					+ "\n\n"
					+ chunk["content"]
				)
			else:
				text = chunk["content"]

			texts.append(text)

		# 3. Embeddingを一括生成
		vectors = retry_operation(
			operation=lambda: embed_texts(texts),
			is_retryable=is_retryable_embedding_error,
			operation_name=f"embed_chunks_batch_{start // batch_size + 1}",
		)

		# 4. 生成結果の検証
		if len(vectors) != len(batch):
			raise RuntimeError(
				"Embedding count mismatch"
			)

		# 5. チャンクとベクトルを対応付ける
		for chunk, vector in zip(batch, vectors):
			if len(vector) != settings.embedding_dimensions:
				raise RuntimeError(
					"Embedding dimensions mismatch"
				)

			embedded_chunks.append({
				**chunk,
				"embedding": vector
			})
	return embedded_chunks

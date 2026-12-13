import re

from backend.common.config import get_settings

HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+)$")

def split_long_paragraph(
	text: str,
	max_chars: int,
) -> list[str]:
	if max_chars <= 0:
		raise ValueError("max_chars must be positive")

	if len(text) <= max_chars:
		return [text]

	chunks = []
	remaining = text

	while len(remaining) > max_chars:

		# 最大文字数以内で最後の文末を探す
		window = remaining[:max_chars]

		split_at = max(
			window.rfind("。"),
			window.rfind("！"),
			window.rfind("?"),
		) + 1

		# 文末が存在しない場合は最大文字数で分割
		if split_at == 0:
			split_at = max_chars

		chunks.append(remaining[:split_at].strip())

		remaining = remaining[split_at:].strip()

	if remaining:
		chunks.append(remaining)

	return chunks

def split_chunks(
	content: str,
	file_type: str,
) -> list[dict]:
	if file_type not in ("txt", "md"):
		raise ValueError("Unsupported file type")

	max_chars = get_settings().chunk_max_chars

	chunks = []
	headings = {}
	paragraph_lines = []

	def flush_paragraph() -> None:

		paragraph = "\n".join(paragraph_lines).strip()
		paragraph_lines.clear()

		if not paragraph:
			return

		heading = " / ".join(
			headings[level]
			for level in sorted(headings)
		)

		for part in split_long_paragraph(
			paragraph,
			max_chars,
		):
			chunks.append({
				"chunk_index": len(chunks),
				"heading": heading,
				"content": part,
			})

	for line in content.splitlines():
		line = line.strip()

		# Markdownの見出しを判定
		if file_type == "md":
			match = HEADING_PATTERN.match(line)

			if match:
				flush_paragraph()

				level = len(match.group(1))
				title = match.group(2).strip()

				# 同階層および回の見出しを削除
				for key in list(headings):
					if key >= level:
						del headings[key]

				headings[level] = title

				continue

		# 空行で段落を確定
		if not line:
			flush_paragraph()
			continue

		paragraph_lines.append(line)

	# 文書末尾の段落を確定
	flush_paragraph()

	return chunks
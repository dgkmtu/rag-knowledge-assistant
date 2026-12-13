from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from psycopg import sql

from backend.common.config import get_settings
from backend.common.db import get_connection
from backend.common.logging import get_logger
from backend.common.storage import put_file, delete_file
from opensearchpy.exceptions import (
	ConnectionError as OpenSearchConnectionError,
	TransportError,
)

from backend.common.search_client import (
	delete_document_chunks,
)

logger = get_logger(__name__)

DOCUMENT_SELECT_SQL = """
    SELECT
        d.document_id,
        d.name,
        d.category,
        d.document_type,
        d.active_version_id,
        av.version_no AS active_version_no,
        lv.version_id AS latest_version_id,
        lv.version_no AS latest_version_no,
        lv.status AS latest_version_status,
        d.created_by,
        d.created_at,
        d.updated_at
    FROM documents d
    LEFT JOIN document_versions av
        ON d.active_version_id = av.version_id
    LEFT JOIN LATERAL (
        SELECT
            version_id,
            version_no,
            status
        FROM document_versions
        WHERE document_id = d.document_id
        ORDER BY version_no DESC
        LIMIT 1
    ) lv ON TRUE
"""

class DocumentRegistrationError(Exception):
	def __init__(self, status_code: int, message: str):
		super().__init__(message)
		self.status_code = status_code

def is_retryable_db_error(error: Exception) -> bool:
	sqlstate = getattr(error, "sqlstate", None)

	if sqlstate in {"40001", "40P01", "57P01", "57P03"}:
		return True

	if sqlstate and sqlstate.startswith("08"):
		return True

	return (
		isinstance(error, psycopg.OperationalError)
		and sqlstate is None
	)

def register_document(
	user_id: UUID,
	name: str,
	category: str | None,
	document_type: str | None,
	file_name: str,
	content: bytes,
) -> dict:
	settings = get_settings()

	# 1. 入力値の検証
	name = name.strip()

	if not name:
		raise DocumentRegistrationError(
			400, "Document name is required"
		)

	file_type = validate_document_file(file_name, content)

	# 2. ユーザー・権限確認
	with get_connection() as conn:
		require_admin(conn, user_id)

		user = conn.execute(
			"""
			SELECT role
			FROM users
			WHERE user_id = %s
			""",
			(user_id,),
		).fetchone()

	if not user or user["role"] != "ADMIN":
		raise DocumentRegistrationError(
			403, "Administrator permission required"
		)

	# 3. ID採番
	document_id = uuid4()
	version_id = uuid4()
	job_id = uuid4()

	s3_key = (
		f"documents/{document_id}/"
		f"versions/{version_id}/source.{file_type}"
	)

	result = {
		"document_id": document_id,
		"version_id": version_id,
		"job_id": job_id,
		"status": "PENDING"
	}

	# 4. S3への保存
	try:
		put_file(
			key = s3_key,
			content = content,
			content_type = "text/plain; charset=utf-8"
		)
	except Exception as error:
		logger.error(
			"S3 upload failed: key=%s error=%s",
			s3_key,
			type(error).__name__,
		)
		raise DocumentRegistrationError(
			503, "File upload failed"
		) from error

	# 5. DBへの登録 (最大2回)
	for attempt in range(1, 3):
		commit_started = False

		try:
			with get_connection() as conn:
				conn.execute(
					"""
					INSERT INTO documents (
						document_id, name, category,
						document_type, created_by
					)
					VALUES (%s, %s, %s, %s, %s)
					""",
					(
						document_id, name, category,
						document_type, user_id,
					),
				)

				conn.execute(
					"""
					INSERT INTO document_versions (
						version_id, document_id, version_no,
						file_name, file_type, s3_key,
						file_size, status, created_by
					)
					VALUES (
						%s, %s, 1, %s, %s, %s,
						%s, 'PENDING', %s
					)
					""",
					(
						version_id, document_id,
						file_name, file_type, s3_key,
						len(content), user_id,
					),
				)

				conn.execute(
					"""
					INSERT INTO indexing_jobs (
						job_id, version_id,
						status, attempt_count
					)
					VALUES (%s, %s, 'PENDING', 0)
					""",
					(job_id, version_id),
				)

				commit_started = True

			logger.info(
				"Document registered: document_id=%s "
				"version_id=%s job_id=%s",
				document_id, version_id, job_id,
			)

			return result

		except Exception as error:
			sqlstate = getattr(error, "sqlstate", None)

			# コミット結果が不明な場合の確認
			if (
				commit_started
				and sqlstate not in {"40001", "40P01"}
				and not isinstance(
					error, psycopg.IntegrityError
				)
			):
				try:
					with get_connection() as conn:
						registered = conn.execute(
							"""
							SELECT job_id
							FROM indexing_jobs
							WHERE job_id = %s
								AND version_id = %s
							""",
							(job_id, version_id),
						).fetchone()

					if registered:
						return result

				except Exception:
					pass

				# 登録結果が確定できないため、
				# S3ファイルは削除しない
				logger.error(
					"DB commit outcome unknown: "
					"document_id=%s job_id=%s key=%s",
					document_id, job_id, s3_key,
				)

				raise DocumentRegistrationError(
					503, "Registration outcome unknown"
				) from error

			if attempt == 1 and is_retryable_db_error(error):
				logger.warning(
					"Retrying DB registration: "
					"document_id=%s sqlstate=%s",
					document_id, sqlstate,
				)
				continue

			logger.error(
				"DB registration failed: "
				"document_id=%s sqlstate=%s",
				document_id, sqlstate,
			)

			# DB登録失敗が確定した場合の補償処理
			try:
				delete_file(s3_key)
			except Exception:
				logger.error(
					"S3 cleanup failed: key=%s",
					s3_key,
				)

			raise DocumentRegistrationError(
				503, "Document registration failed"
			) from error

	raise RuntimeError("Unexpected registration state")

def require_admin(conn, user_id: UUID) -> None:
	user = conn.execute(
		"""
		SELECT role
		FROM users
		WHERE user_id = %s
		""",
		(user_id,),
	).fetchone()

	if not user or user["role"] != "ADMIN":
		raise DocumentRegistrationError(
			403, "Administrator permission required"
		)

def list_documents(user_id: UUID) -> list[dict]:
	with get_connection() as conn:
		require_admin(conn, user_id)

		return conn.execute(
			DOCUMENT_SELECT_SQL + """
			WHERE d.deleted_at IS NULL
			ORDER BY d.updated_at DESC, d.document_id
			"""
		).fetchall()

def get_document(
	user_id: UUID,
	document_id: UUID,
) -> dict:
	with get_connection() as conn:
		require_admin(conn, user_id)

		document = conn.execute(
			DOCUMENT_SELECT_SQL + """
			WHERE d.document_id = %s
				AND d.deleted_at IS NULL
			""",
			(document_id,),
		).fetchone()

		if not document:
			raise DocumentRegistrationError(
				404, "Document not found"
			)

		return document

def list_document_versions(
	user_id: UUID,
	document_id: UUID,
) -> list[dict]:
	with get_connection() as conn:
		require_admin(conn, user_id)

		document = conn.execute(
			"""
			SELECT document_id
			FROM documents
			WHERE document_id = %s
				AND deleted_at IS NULL
			""",
			(document_id,),
		).fetchone()

		if not document:
			raise DocumentRegistrationError(
				404, "Document not found"
			)

		return conn.execute(
			"""
			SELECT
				v.version_id,
				v.document_id,
				v.version_no,
				v.file_name,
				v.file_type,
				v.file_size,
				v.status,
				COALESCE(
					v.version_id = d.active_version_id,
					FALSE
				) AS is_active,
				v.created_by,
				v.created_at,
				v.updated_at
			FROM document_versions v
			JOIN documents d
				ON v.document_id = d.document_id
			WHERE v.document_id = %s
				AND d.deleted_at IS NULL
			ORDER BY v.version_no DESC
			""",
			(document_id,),
		).fetchall()

def get_indexing_job(
	user_id: UUID,
	job_id: UUID,
) -> dict:
	with get_connection() as conn:
		require_admin(conn, user_id)

		job = conn.execute(
			"""
			SELECT
				j.job_id,
				j.version_id,
				j.status,
				j.attempt_count,
				j.error_code,
				j.error_message,
				j.created_at,
				j.started_at,
				j.finished_at,
				j.updated_at
			FROM indexing_jobs j
			JOIN document_versions v
				ON j.version_id = v.version_id
			JOIN documents d
				ON v.document_id = d.document_id
			WHERE j.job_id = %s
				AND d.deleted_at IS NULL
			""",
			(job_id,),
		).fetchone()

		if not job:
			raise DocumentRegistrationError(
				404, "Indexing job not found"
			)

		return job

def update_document(
	user_id: UUID,
	document_id: UUID,
	updates: dict
) -> dict:

	if not updates:
		raise DocumentRegistrationError(
			400, "No fields to update"
		)

	# 文書名の検証
	if "name" in updates:
		name = updates["name"]

		if name is None or not name.strip():
			raise DocumentRegistrationError(
				400, "Document name is required"
			)

		updates["name"] = name.strip()

	# 更新可能な項目の制限
	allowed_fields = {
		"name",
		"category",
		"document_type"
	}

	if not set(updates).issubset(allowed_fields):
		raise DocumentRegistrationError(
			400, "Invalid update fields"
		)

	with get_connection() as conn:
		require_admin(conn, user_id)

		# 指定された項目のみUPDATE対象とする
		assignments = [
			sql.SQL("{} = %s").format(
				sql.Identifier(field)
			)
			for field in updates
		]

		assignments.append(
			sql.SQL("updated_at = NOW()")
		)

		query = sql.SQL("""
			UPDATE documents
			SET {}
			WHERE document_id = %s
				AND deleted_at IS NULL
			RETURNING document_id
		""").format(
			sql.SQL(", ").join(assignments)
		)

		updated = conn.execute(
			query,
			(*updates.values(), document_id),
		).fetchone()

		if not updated:
			raise DocumentRegistrationError(
				404, "Document not found"
			)

		# 更新後の文書情報を取得
		document = conn.execute(
			DOCUMENT_SELECT_SQL + """
			WHERE d.document_id = %s
				AND d.deleted_at IS NULL
			""",
			(document_id,),
		).fetchone()

	logger.info(
		"Document attributes updated: document_id=%s",
		document_id,
	)

	return document

def validate_document_file(
	file_name: str,
	content: bytes,
) -> str:
	settings = get_settings()

	file_type = Path(file_name).suffix.lower().lstrip(".")

	if file_type not in {"txt", "md"}:
		raise DocumentRegistrationError(
			400, "Unsupported file type"
		)

	if not content:
		raise DocumentRegistrationError(
			400, "File is empty"
		)

	if len(content) > settings.max_document_bytes:
		raise DocumentRegistrationError(
			413, "File size exceeds limit"
		)

	try:
		text = content.decode("utf-8")
	except UnicodeDecodeError:
		raise DocumentRegistrationError(
			400, "File must be UTF-8"
		)

	if not text.strip():
		raise DocumentRegistrationError(
			400, "File contains no text"
		)

	return file_type

def require_document_available(
	conn,
	document_id: UUID,
	lock: bool = False
) -> None:
	query = """
		SELECT document_id
		FROM documents
		WHERE document_id = %s
			AND deleted_at IS NULL
	"""

	if lock:
		query += " FOR UPDATE"

	document = conn.execute(
		query,
		(document_id,),
	).fetchone()

	if not document:
		raise DocumentRegistrationError(
			404, "Document not found"
		)

	job = conn.execute(
		"""
		SELECT j.job_id
		FROM indexing_jobs j
		JOIN document_versions v
			ON j.version_id = v.version_id
		WHERE v.document_id = %s
			AND j.status IN ('PENDING', 'RUNNING')
		LIMIT 1
		""",
		(document_id,),
	).fetchone()

	if job:
		raise DocumentRegistrationError(
			409, "Indexing job already in progress"
		)

def register_document_version(
	user_id: UUID,
	document_id: UUID,
	file_name: str,
	content: bytes,
) -> dict:
	# 1. 入力値検証
	file_type = validate_document_file(
		file_name, content
	)

	# 2. 権限・文書・既存ジョブの事前確認
	with get_connection() as conn:
		require_admin(conn, user_id)

		require_document_available(
			conn,
			document_id,
			lock = False
		)

	# ID採番
	version_id = uuid4()
	job_id = uuid4()

	s3_key = (
		f"documents/{document_id}/"
		f"versions/{version_id}/source.{file_type}"
	)

	result = {
		"document_id": document_id,
		"version_id": version_id,
		"job_id": job_id,
		"status": "PENDING",
	}

	# 4. S3への保存
	try:
		put_file(
			key = s3_key,
			content = content,
			content_type = "text/plain; charset=utf-8",
		)

	except Exception as error:
		logger.error(
			"S3 upload failed: key=%s error=%s",
			s3_key,
			type(error).__name__,
		)

		raise DocumentRegistrationError(
			503, "File upload failed"
		) from error

	# 5. DB登録 (最大2回)
	for attempt in range(1, 3):
		commit_started = False

		try:
			with get_connection() as conn:
				# 行ロック取得・既存ジョブの再確認
				require_document_available(
					conn,
					document_id,
					lock = True
				)

				# 次のバージョン番号を取得
				row = conn.execute(
					"""
					SELECT
						COALESCE(MAX(version_no), 0) + 1
							AS next_version_no
					FROM document_versions
					WHERE document_id = %s
					""",
					(document_id,),
				).fetchone()

				version_no = row["next_version_no"]

				# バージョン登録
				conn.execute(
					"""
					INSERT INTO document_versions (
						version_id,
						document_id,
						version_no,
						file_name,
						file_type,
						s3_key,
						file_size,
						status,
						created_by
					)
					VALUES (
						%s, %s, %s, %s, %s,
						%s, %s, 'PENDING', %s
					)
					""",
					(
						version_id,
						document_id,
						version_no,
						file_name,
						file_type,
						s3_key,
						len(content),
						user_id,
					),
				)

				# ジョブ登録
				conn.execute(
					"""
					INSERT INTO indexing_jobs (
						job_id,
						version_id,
						status,
						attempt_count
					)
					VALUES (%s, %s, 'PENDING', 0)
					""",
					(job_id, version_id),
				)

				# 文書の更新日時を変更
				conn.execute(
					"""
					UPDATE documents
					SET updated_at = NOW()
					WHERE document_id = %s
					""",
					(document_id,),
				)

				commit_started = True

			logger.info(
				"Document version registered: "
				"document_id=%s version_id=%s "
				"version_no=%s job_id=%s",
				document_id,
				version_id,
				version_no,
				job_id,
			)

			return result

		except Exception as error:
			sqlstate = getattr(error, "sqlstate", None)

			# コミット結果が不明な場合の確認
			if (
				commit_started
				and sqlstate not in {"40001", "40P01"}
				and not isinstance(
					error, psycopg.IntegrityError
				)
			):
				try:
					with get_connection() as conn:
						registered = conn.execute(
							"""
							SELECT job_id
							FROM indexing_jobs
							WHERE job_id = %s
								AND version_id = %s
							""",
							(job_id, version_id),
						).fetchone()

					if registered:
						pass

				except Exception:
					pass

				logger.error(
					"DB commit outcome unknown: "
					"document_id=%s job_id=%s key=%s",
					document_id,
					job_id,
					s3_key,
				)

				raise DocumentRegistrationError(
					503, "Registration outcome unknown"
				) from error

			# 一時的なDBエラーの場合はリトライ
			if attempt == 1 and is_retryable_db_error(error):
				logger.warning(
					"Retrying version registration: "
					"document_id=%s sqlstate=%s",
					document_id,
					sqlstate,
				)
				continue

			# DB登録失敗が確定した場合の補償処理
			try:
				delete_file(s3_key)

			except Exception:
				logger.error(
					"S3 cleanup failed: key=%s",
					s3_key,
				)

			# 404・409などの業務エラーはそのまま返却
			if isinstance(error, DocumentRegistrationError):
				raise

			logger.error(
				"Version registration failed: "
				"document_id=%s sqlstate=%s",
				document_id,
				sqlstate,
			)

			raise DocumentRegistrationError(
				503, "Version registration failed"
			) from error

	raise RuntimeError("Unexpected registration state")

def delete_document(
	user_id: UUID,
	document_id: UUID,
) -> None:
	# 1. DBトランザクション
	with get_connection() as conn:
		require_admin(conn, user_id)

		# 行ロック取得・既存ジョブ確認
		require_document_available(
			conn,
			document_id,
			lock=True
		)

		# 文書の論理削除
		conn.execute(
			"""
			UPDATE documents
			SET
				deleted_at = NOW(),
				updated_at = NOW()
			WHERE document_id = %s
			""",
			(document_id,),
		)

	# この時点でCOMMIT・行ロック解除
	logger.info(
		"Document logically deleted: document_id=%s",
		document_id
	)

	# 2. OpenSearchのチャンク削除
	for attempt in range(1, 3):
		try:
			delete_document_chunks(str(document_id))

			logger.info(
				"Document chunks deleted: document_id=%s",
				document_id,
			)

			return

		except Exception as error:
			retryable = (
				isinstance(
					error,
					(OpenSearchConnectionError, RuntimeError),
				)
				or (
					isinstance(error, TransportError)
					and error.status_code in {
						429, 502, 503, 504
					}
				)
			)

			if attempt == 1 and retryable:
				logger.warning(
					"Retrying chunk deletion: document_id=%s",
					document_id,
				)
				continue

			logger.error(
				"Chunk cleanup failed:"
				"document_id=%s error=%s",
				document_id,
				type(error).__name__,
			)

			# 論理削除は完了しているため、APIとしては成功扱いとする
			return
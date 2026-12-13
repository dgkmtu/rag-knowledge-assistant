from uuid import UUID

from backend.common.db import get_connection

def claim_next_job() -> dict | None:
	with get_connection() as conn:

		# 1. 最も古いPENDINGジョブを取得
		job = conn.execute(
			"""
			SELECT
				j.job_id,
				j.version_id,
				j.attempt_count,
				v.document_id,
				v.s3_key,
				v.file_type
			FROM indexing_jobs j
			JOIN document_versions v
				ON j.version_id = v.version_id
			WHERE j.status = 'PENDING'
				AND v.status = 'PENDING'
			ORDER BY j.created_at ASC, j.job_id
			LIMIT 1
			"""
		).fetchone()

		if not job:
			return None

		# 2. ジョブをRUNNINGに変更
		updated = conn.execute(
			"""
			UPDATE indexing_jobs
			SET
				status = 'RUNNING',
				attempt_count = attempt_count + 1,
				started_at = NOW(),
				updated_at = NOW()
			WHERE job_id = %s
				AND status = 'PENDING'
			RETURNING attempt_count
			""",
			(job["job_id"],),
		).fetchone()

		if not updated:
			return None

		# 3. バージョンをINDEXINGに変更
		version = conn.execute(
			"""
			UPDATE document_versions
			SET
				status = 'INDEXING',
				updated_at = NOW()
			WHERE version_id = %s
				AND status = 'PENDING'
			RETURNING version_id
			""",
			(job["version_id"],),
		).fetchone()

		if not version:
			raise RuntimeError(
				"Failed to update version status"
			)

		job["attempt_count"] = updated["attempt_count"]

	return job

def recover_interrupted_jobs() -> int:
	with get_connection() as conn:
		# 1. RUNNING状態のジョブを取得
		jobs = conn.execute(
			"""
			SELECT job_id, version_id
			FROM indexing_jobs
			WHERE status = 'RUNNING'
			"""
		).fetchall()

		# 2. 中断されたジョブを復旧
		for job in jobs:
			# バージョンをPENDINGに戻す
			version = conn.execute(
				"""
				UPDATE document_versions
				SET
					status = 'PENDING',
					updated_at = NOW()
				WHERE version_id = %s
					AND status = 'INDEXING'
				RETURNING version_id
				""",
				(job["version_id"],),
			).fetchone()

			if not version:
				raise RuntimeError(
					"Failed to recover version status"
				)

			# ジョブをPENDINGに戻す
			conn.execute(
				"""
				UPDATE indexing_jobs
				SET
					status = 'PENDING',
					started_at = NULL,
					updated_at = NOW()
				WHERE job_id = %s
					AND status = 'RUNNING'
				""",
				(job["job_id"],),
			)

	return len(jobs)

def complete_job(
	job_id: UUID,
	version_id: UUID,
	document_id: UUID,
) -> UUID | None:

	with get_connection() as conn:
		# 1. 文書の行ロック・旧有効バージョン取得
		document = conn.execute(
			"""
			SELECT active_version_id
			FROM documents
			WHERE document_id = %s
				AND deleted_at IS NULL
			FOR UPDATE
			""",
			(document_id,),
		).fetchone()

		if not document:
			raise RuntimeError("Document not found")

		old_version_id = document["active_version_id"]

		# 2. 新バージョンをREADYに変更
		version = conn.execute(
			"""
			UPDATE document_versions
			SET
				status = 'READY',
				updated_at = NOW()
			WHERE version_id = %s
				AND document_id = %s
				AND status = 'INDEXING'
			RETURNING version_id
			""",
			(version_id, document_id),
		).fetchone()

		if not version:
			raise RuntimeError(
				"Failed to complete version"
			)

		# 3. 有効バージョンの切り替え
		conn.execute(
			"""
			UPDATE documents
			SET
				active_version_id = %s,
				updated_at = NOW()
			WHERE document_id = %s
			""",
			(version_id, document_id),
		)

		# 4. ジョブをSUCCEEDEDに変更
		job = conn.execute(
			"""
			UPDATE indexing_jobs
			SET
				status = 'SUCCEEDED',
				finished_at = NOW(),
				updated_at = NOW()
			WHERE job_id = %s
				AND version_id = %s
				AND status = 'RUNNING'
			RETURNING job_id
			""",
			(job_id, version_id),
		).fetchone()

		if not job:
			raise RuntimeError(
				"Failed to complete job"
			)

	return old_version_id

def fail_job(
	job_id: UUID,
	version_id: UUID,
	error_code: str,
	error_message: str,
) -> None:
	with get_connection() as conn:
		# 1. バージョンをFAILEDに変更
		version = conn.execute(
			"""
			UPDATE document_versions
			SET
				status = 'FAILED',
				updated_at = NOW()
			WHERE version_id = %s
				AND status = 'INDEXING'
			RETURNING version_id
			""",
			(version_id,),
		).fetchone()

		if not version:
			raise RuntimeError(
				"Failed to update version status"
			)

		# 2. ジョブをFAILEDに変更
		job = conn.execute(
			"""
			UPDATE indexing_jobs
			SET
				status = 'FAILED',
				error_code = %s,
				error_message = %s,
				finished_at = NOW(),
				updated_at = NOW()
			WHERE job_id = %s
				AND version_id = %s
				AND status = 'RUNNING'
			RETURNING job_id
			""",
			(
				error_code,
				error_message,
				job_id,
				version_id,
			),
		).fetchone()

		if not job:
			raise RuntimeError(
				"Failed to update job status"
			)
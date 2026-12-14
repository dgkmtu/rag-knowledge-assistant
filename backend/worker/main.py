import time

from backend.common.config import get_settings
from backend.common.logging import (
	setup_logging,
	get_logger,
)
from backend.worker.job_service import (
	recover_interrupted_jobs,
	claim_next_job,
)
from backend.worker.indexing_service import process_job

logger = get_logger(__name__)

def main() -> None:
	setup_logging()

	settings = get_settings()

	logger.info("Worker started")

	# 1. 起動時の障害復旧
	recovered_count = recover_interrupted_jobs()

	logger.info(
		"Interrupted jobs recovered: %s",
		recovered_count,
	)

	# 2. ポーリング開始
	while True:
		job = claim_next_job()

		# ジョブが存在しない場合は待機
		if job is None:
			time.sleep(
				settings.worker_poll_interval_seconds
			)

			continue

		# 3. ジョブ実行
		process_job(job)

if __name__ == "__main__":
	try:
		main()

	except KeyboardInterrupt:
		logger.info("Worker stopped")

	except Exception as error:
		logger.critical(
			"Worker terminated: error_type=%s",
			type(error).__name__,
		)

		raise SystemExit(1) from None

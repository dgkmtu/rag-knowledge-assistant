from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg.errors import QueryCanceled

from backend.common.config import get_settings
from backend.common.deadline import (
	Deadline,
	DeadlineExceededError,
)

@contextmanager
def get_connection(
	deadline: Deadline | None = None,
):
	settings = get_settings()

	connect_timeout = 5

	if deadline is not None:
		connect_timeout = min(
			5,
			max(2, int(deadline.remaining())),
		)

	try:
		with psycopg.connect(
			host=settings.postgres_host,
			port=settings.postgres_port,
			dbname=settings.postgres_db,
			user=settings.postgres_user,
			password=settings.postgres_password.get_secret_value(),
			row_factory=dict_row,
			connect_timeout=connect_timeout,
		) as conn:
			if deadline is not None:
				timeout_ms = max(
					1,
					int(deadline.remaining() * 1000),
				)

				conn.execute(
					"SELECT set_config('statement_timeout', %s, true)",
					(f"{timeout_ms}ms",),
				)

			yield conn

			if deadline is not None:
				deadline.check()
	except QueryCanceled as error:
		if deadline is not None:
			raise DeadlineExceededError(
				"Database query deadline exceeded"
			) from error
		raise

	except psycopg.OperationalError:
		if deadline is not None:
			deadline.check()
		raise

	if deadline is not None:
		deadline.check()


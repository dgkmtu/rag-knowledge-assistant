from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from backend.common.config import get_settings

@contextmanager
def get_connection():
	settings = get_settings()

	with psycopg.connect(
		host=settings.postgres_host,
		port=settings.postgres_port,
		dbname=settings.postgres_db,
		user=settings.postgres_user,
		password=settings.postgres_password.get_secret_value(),
		row_factory=dict_row,
		connect_timeout=5,
	) as conn:
		yield conn

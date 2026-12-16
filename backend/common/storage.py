from functools import lru_cache
from contextlib import closing
import boto3
from botocore.config import Config

from backend.common.config import get_settings
from backend.common.deadline import Deadline

@lru_cache
def get_s3_client():
	settings = get_settings()

	return boto3.client(
		"s3",
		endpoint_url=settings.s3_endpoint_url,
		region_name=settings.aws_default_region,
		config=Config(
			connect_timeout=5,
			read_timeout=10,
			s3={"addressing_style": "path"},
			retries={"total_max_attempts": 1,}
		),
	)

def put_file(
	key: str,
	content: bytes,
	content_type: str = "application/octet-stream",
) -> None:
	settings = get_settings()

	get_s3_client().put_object(
		Bucket=settings.s3_bucket_name,
		Key=key,
		Body=content,
		ContentType=content_type,
	)

def get_file(
	key: str,
	deadline: Deadline | None = None,
) -> bytes:
	settings = get_settings()

	if deadline is not None:
		client = get_s3_client()

		response = client.get_object(
			Bucket=settings.s3_bucket_name,
			Key=key,
		)

		with closing(response["Body"]) as body:
			return body.read()

	timeout = deadline.remaining()

	with closing(
		boto3.client(
			"s3",
			endpoint_url=settings.s3_endpoint_url,
			region_name=settings.aws_default_region,
			aws_access_key_id=(
				settings.aws_access_key_id.get_secret_value(),
			),
			aws_secret_access_key=(
				settings.aws_secret_access_key.get_secret_value(),
			),
			config=Config(
				connect_timeout=min(5.0, timeout),
				read_timeout=min(10.0, timeout),
				retries={"total_max_attempts": 1},
				s3={"addressing_style": "path"},
			),
		)
	) as client:
		deadline.check()

		response = client.get_object(
			Bucket=settings.s3_bucket_name,
			Key=key,
		)

		with closing(response["Body"]) as body:
			deadline.check()
			return body.read()

		deadline.check()
		
		return content

def delete_file(key: str) -> None:
	settings = get_settings()

	get_s3_client().delete_object(
		Bucket = settings.s3_bucket_name,
		Key = key,
	)

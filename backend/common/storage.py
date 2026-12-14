from functools import lru_cache

import boto3
from botocore.config import Config

from backend.common.config import get_settings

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

def get_file(key: str) -> bytes:
	settings = get_settings()

	response = get_s3_client().get_object(
		Bucket = settings.s3_bucket_name,
		Key = key,
	)

	body = response["Body"]

	try:
		return body.read()
	finally:
		body.close()

def delete_file(key: str) -> None:
	settings = get_settings()

	get_s3_client().delete_object(
		Bucket = settings.s3_bucket_name,
		Key = key,
	)

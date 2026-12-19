"""Raw postings as they arrived, kept for 90 days in an S3 bucket so that a parsing mistake can be traced.

The bucket is optional. Without ``S3_ENDPOINT_URL`` no snapshot is made and postings carry no snapshot key.
"""

import json
import logging
import os
from datetime import timedelta
from functools import lru_cache
from typing import Any

import anyio
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from jaryan_common.clock import iso, utcnow
from pydantic import BaseModel

logger = logging.getLogger(__name__)
RETENTION_DAYS = 90
RULE = "90-day-snapshot-retention"


class StorageConfig(BaseModel):
    endpoint_url: str
    access_key_id: str
    secret_access_key: str
    bucket_name: str
    region: str = "us-east-1"
    path_prefix: str = "raw-postings/"


class StoredContent(BaseModel):
    key: str
    size: int
    metadata: dict[str, str]


class StorageError(Exception):
    pass


class S3StorageConnector:
    def __init__(self, config: StorageConfig, client: Any = None) -> None:
        self.config = config
        self.client = client or boto3.client(
            "s3",
            endpoint_url=config.endpoint_url,
            region_name=config.region,
            aws_access_key_id=config.access_key_id,
            aws_secret_access_key=config.secret_access_key,
            config=Config(connect_timeout=5, read_timeout=20, retries={"max_attempts": 2}),
        )

    async def _call(self, name: str, **arguments: Any) -> Any:
        try:
            return await anyio.to_thread.run_sync(lambda: getattr(self.client, name)(**arguments))
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"{name} failed: {type(exc).__name__}") from exc

    async def ensure_retention(self) -> None:
        """The bucket itself deletes snapshots after 90 days, whether or not this service runs."""
        rule = {
            "ID": RULE,
            "Status": "Enabled",
            "Filter": {"Prefix": self.config.path_prefix},
            "Expiration": {"Days": RETENTION_DAYS},
        }
        await self._call(
            "put_bucket_lifecycle_configuration",
            Bucket=self.config.bucket_name,
            LifecycleConfiguration={"Rules": [rule]},
        )

    async def store_snapshot(
        self, source_slug: str, source_url: str, raw_payload: dict[str, Any], content_hash: str
    ) -> StoredContent:
        now = utcnow()
        metadata = {
            "source-slug": source_slug,
            "content-hash": content_hash,
            "fetched-at": iso(now),
            "retention-days": str(RETENTION_DAYS),
            "lifecycle-policy": RULE,
            "expires-at": iso(now + timedelta(days=RETENTION_DAYS)),
        }
        # the address may hold letters that S3 metadata cannot carry, so it goes into the body
        payload = {"metadata": metadata | {"source-url": source_url}, "data": raw_payload}
        content = json.dumps(payload, ensure_ascii=False, default=str).encode()
        key = f"{self.config.path_prefix}{source_slug}/{now:%Y/%m/%d}/{content_hash}.json"
        await self._call(
            "put_object",
            Bucket=self.config.bucket_name,
            Key=key,
            Body=content,
            ContentType="application/json",
            Metadata=metadata,
        )
        return StoredContent(key=key, size=len(content), metadata=metadata)

    async def delete_source(self, source_slug: str) -> int:
        """Everything kept of one source, for an opt-out."""
        gone = 0
        while True:
            page = await self._call(
                "list_objects_v2", Bucket=self.config.bucket_name, Prefix=f"{self.config.path_prefix}{source_slug}/"
            )
            keys = [{"Key": item["Key"]} for item in page.get("Contents", [])]
            if not keys:
                return gone
            answer = await self._call(
                "delete_objects", Bucket=self.config.bucket_name, Delete={"Objects": keys, "Quiet": True}
            )
            if answer.get("Errors"):
                raise StorageError(f"{len(answer['Errors'])} snapshots could not be deleted")
            gone += len(keys)


@lru_cache(maxsize=1)
def get_storage() -> S3StorageConnector | None:
    if not (endpoint := os.environ.get("S3_ENDPOINT_URL")):
        logger.info("S3_ENDPOINT_URL is not set; raw postings are kept without a snapshot")
        return None
    return S3StorageConnector(
        StorageConfig(
            endpoint_url=endpoint,
            access_key_id=os.environ["S3_ACCESS_KEY_ID"],
            secret_access_key=os.environ["S3_SECRET_ACCESS_KEY"],
            bucket_name=os.environ.get("S3_BUCKET_NAME", "jaryan-snapshots"),
            region=os.environ.get("S3_REGION", "us-east-1"),
        )
    )

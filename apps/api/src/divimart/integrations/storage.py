"""Where pictures are kept: Amazon S3, or the S3-compatible server of the local stack."""

import asyncio
from functools import cached_property
from typing import TYPE_CHECKING, Literal, Protocol

import boto3
from botocore.config import Config

from divimart.core.config import Settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

type Area = Literal["public", "private"]

# The local server's built-in login. On AWS the task's own role is used and nothing is passed.
_LOCAL_LOGIN = "minioadmin"


class Storage(Protocol):
    async def put(self, area: Area, key: str, body: bytes, content_type: str) -> None: ...

    async def delete(self, area: Area, key: str) -> None: ...

    def private_link(self, key: str, *, seconds: int) -> str:
        """A link that opens a private file for a short time."""
        ...


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._buckets = {
            "public": settings.s3_bucket_public_media,
            "private": settings.s3_bucket_private_media,
        }

    def _connect(self, endpoint_url: str | None) -> "S3Client":
        login = _LOCAL_LOGIN if self._settings.app_env == "dev" else None
        return boto3.client(
            "s3",
            region_name=self._settings.s3_region,
            endpoint_url=endpoint_url,
            aws_access_key_id=login,
            aws_secret_access_key=login,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path" if endpoint_url else "virtual"},
                connect_timeout=5,
                read_timeout=20,
            ),
        )

    # Made on first use: loading the S3 description is slow, and many processes never need it.
    @cached_property
    def _client(self) -> "S3Client":
        return self._connect(self._settings.s3_endpoint_url)

    @cached_property
    def _link_client(self) -> "S3Client":
        # A signed link names its host, and a browser may know the server by another name.
        browser_url = self._settings.s3_browser_endpoint_url
        return self._connect(browser_url) if browser_url else self._client

    async def put(self, area: Area, key: str, body: bytes, content_type: str) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._buckets[area],
            Key=key,
            Body=body,
            ContentType=content_type,
        )

    async def delete(self, area: Area, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._buckets[area], Key=key)

    def private_link(self, key: str, *, seconds: int) -> str:
        link: str = self._link_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._buckets["private"], "Key": key},
            ExpiresIn=seconds,
        )
        return link


def create_storage(settings: Settings) -> Storage:
    return S3Storage(settings)

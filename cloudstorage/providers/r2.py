"""
Cloudflare R2 storage provider implementation.

Cloudflare R2 exposes an S3-compatible API, so this provider is backed by
the same boto3 s3 client — the only difference is the endpoint_url.

This provider is implemented independently (not as a subclass of S3Provider)
to keep providers fully decoupled and allow independent evolution.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from cloudstorage.config import R2Config
from cloudstorage.exceptions import (
    AuthenticationError,
    BucketNotFoundError,
    CloudStorageError,
    DownloadError,
    ObjectNotFoundError,
    UploadError,
)
from cloudstorage.exceptions import PermissionError as CloudPermissionError
from cloudstorage.models import StorageObject, UploadResult
from cloudstorage.providers.base import BaseStorageProvider


def _map_client_error(exc: Exception, default_message: str) -> CloudStorageError:
    """Map a botocore ClientError to the appropriate custom exception."""
    try:
        from botocore.exceptions import ClientError  # type: ignore[import-untyped]
    except ImportError:
        return CloudStorageError(default_message)

    if not isinstance(exc, ClientError):
        return CloudStorageError(default_message)

    code = exc.response.get("Error", {}).get("Code", "")
    message = exc.response.get("Error", {}).get("Message", str(exc))

    mapping: Dict[str, type] = {
        "NoSuchBucket": BucketNotFoundError,
        "NoSuchKey": ObjectNotFoundError,
        "AccessDenied": CloudPermissionError,
        "InvalidAccessKeyId": AuthenticationError,
        "SignatureDoesNotMatch": AuthenticationError,
    }

    exc_class = mapping.get(code)
    if exc_class is None:
        return CloudStorageError(f"{default_message}: [{code}] {message}")

    return exc_class(message)  # type: ignore[call-arg]


class R2Provider(BaseStorageProvider):
    """Cloudflare R2 storage provider backed by boto3 pointed at the R2 endpoint."""

    def __init__(self, config: R2Config) -> None:
        """
        Initialise the R2 provider with the given config.

        Raises:
            AuthenticationError: if boto3 cannot be imported or the
                                 client cannot be created.
        """
        try:
            import boto3  # type: ignore[import-untyped]
        except ImportError as exc:
            raise AuthenticationError(
                "boto3 is not installed. Run: pip install cloudstorage-py[r2]"
            ) from exc

        self.config = config
        try:
            self._client = boto3.client(
                "s3",
                endpoint_url=config.endpoint_url,
                aws_access_key_id=config.access_key_id,
                aws_secret_access_key=config.secret_access_key,
                region_name="auto",
            )
        except Exception as exc:
            raise AuthenticationError(
                f"Failed to create Cloudflare R2 client: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _head_to_storage_object(
        self, remote_path: str, head: Dict[str, Any]
    ) -> StorageObject:
        """Build a StorageObject from a HeadObject response dict."""
        last_modified = head.get("LastModified")
        if last_modified is None:
            last_modified = datetime.now(tz=timezone.utc)

        return StorageObject(
            key=remote_path,
            size=head.get("ContentLength", 0),
            last_modified=last_modified,
            content_type=head.get("ContentType", "application/octet-stream"),
            metadata=head.get("Metadata", {}),
            provider="r2",
            etag=head.get("ETag", "").strip('"'),
        )

    # ------------------------------------------------------------------
    # Abstract method implementations
    # ------------------------------------------------------------------

    def upload(
        self,
        local_path: str,
        remote_path: str,
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None,
    ) -> UploadResult:
        """Upload a local file to R2."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError as exc:
            raise UploadError("boto3/botocore not installed", exc) from exc

        resolved_content_type = content_type or self._guess_content_type(local_path)
        extra_args: Dict[str, Any] = {"ContentType": resolved_content_type}
        if metadata:
            extra_args["Metadata"] = metadata

        start_ms = self._time_operation()
        try:
            self._client.upload_file(
                local_path,
                self.config.bucket_name,
                remote_path,
                ExtraArgs=extra_args,
            )
        except ClientError as exc:
            mapped = _map_client_error(exc, f"Failed to upload '{remote_path}'")
            raise UploadError(str(mapped), exc) from exc
        except Exception as exc:
            raise UploadError(
                f"Unexpected error uploading '{remote_path}': {exc}", exc
            ) from exc

        duration_ms = self._time_operation() - start_ms
        obj = self.get_metadata(remote_path)

        return UploadResult(
            success=True,
            key=remote_path,
            provider="r2",
            duration_ms=duration_ms,
            object=obj,
        )

    def download(self, remote_path: str, local_path: str) -> bool:
        """Download an R2 object to a local path."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError as exc:
            raise DownloadError("boto3/botocore not installed") from exc

        local_dir = os.path.dirname(local_path)
        if local_dir:
            os.makedirs(local_dir, exist_ok=True)

        try:
            self._client.download_file(
                self.config.bucket_name, remote_path, local_path
            )
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404"):
                raise ObjectNotFoundError(
                    f"Object '{remote_path}' not found in bucket '{self.config.bucket_name}'"
                ) from exc
            raise DownloadError(
                f"Failed to download '{remote_path}': {exc}"
            ) from exc
        except Exception as exc:
            raise DownloadError(
                f"Unexpected error downloading '{remote_path}': {exc}"
            ) from exc

    def delete(self, remote_path: str) -> bool:
        """Delete an R2 object."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("boto3/botocore not installed") from exc

        if not self.object_exists(remote_path):
            raise ObjectNotFoundError(
                f"Object '{remote_path}' not found in bucket '{self.config.bucket_name}'"
            )

        try:
            self._client.delete_object(
                Bucket=self.config.bucket_name, Key=remote_path
            )
            return True
        except ClientError as exc:
            raise _map_client_error(exc, f"Failed to delete '{remote_path}'") from exc

    def list_objects(
        self,
        prefix: Optional[str] = None,
        max_results: int = 100,
    ) -> List[StorageObject]:
        """List objects in the R2 bucket, handling pagination automatically."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("boto3/botocore not installed") from exc

        objects: List[StorageObject] = []
        kwargs: Dict[str, Any] = {
            "Bucket": self.config.bucket_name,
            "MaxKeys": min(max_results, 1000),
        }
        if prefix:
            kwargs["Prefix"] = prefix

        try:
            while True:
                response = self._client.list_objects_v2(**kwargs)
                for item in response.get("Contents", []):
                    objects.append(
                        StorageObject(
                            key=item["Key"],
                            size=item.get("Size", 0),
                            last_modified=item.get(
                                "LastModified",
                                datetime.now(tz=timezone.utc),
                            ),
                            content_type="application/octet-stream",
                            metadata={},
                            provider="r2",
                            etag=item.get("ETag", "").strip('"'),
                        )
                    )
                    if len(objects) >= max_results:
                        return objects

                if response.get("IsTruncated"):
                    kwargs["ContinuationToken"] = response["NextContinuationToken"]
                else:
                    break
        except ClientError as exc:
            raise _map_client_error(exc, "Failed to list objects") from exc

        return objects

    def get_metadata(self, remote_path: str) -> StorageObject:
        """Fetch metadata for a single R2 object using HeadObject."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("boto3/botocore not installed") from exc

        try:
            head = self._client.head_object(
                Bucket=self.config.bucket_name, Key=remote_path
            )
            return self._head_to_storage_object(remote_path, head)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404"):
                raise ObjectNotFoundError(
                    f"Object '{remote_path}' not found in bucket '{self.config.bucket_name}'"
                ) from exc
            raise _map_client_error(
                exc, f"Failed to get metadata for '{remote_path}'"
            ) from exc

    def generate_presigned_url(
        self,
        remote_path: str,
        expiry_seconds: int = 3600,
    ) -> str:
        """
        Generate a pre-signed GET URL for the given R2 object.

        NOTE: For pre-signed URLs to work, the R2 bucket must have the
        "Allow Public Access" setting enabled in the Cloudflare dashboard,
        or the bucket must be configured with a custom domain.
        Refer to: https://developers.cloudflare.com/r2/buckets/public-buckets/
        """
        url: str = self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.config.bucket_name, "Key": remote_path},
            ExpiresIn=expiry_seconds,
        )
        return url

    def object_exists(self, remote_path: str) -> bool:
        """Return True if the object exists in R2, False otherwise."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError:
            return False

        try:
            self._client.head_object(
                Bucket=self.config.bucket_name, Key=remote_path
            )
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404"):
                return False
            raise _map_client_error(
                exc, f"Error checking existence of '{remote_path}'"
            ) from exc

    def copy(self, source_path: str, destination_path: str) -> StorageObject:
        """Copy an object within the same R2 bucket."""
        try:
            from botocore.exceptions import ClientError  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("boto3/botocore not installed") from exc

        copy_source = {"Bucket": self.config.bucket_name, "Key": source_path}
        try:
            self._client.copy_object(
                CopySource=copy_source,
                Bucket=self.config.bucket_name,
                Key=destination_path,
            )
        except ClientError as exc:
            raise _map_client_error(
                exc, f"Failed to copy '{source_path}' to '{destination_path}'"
            ) from exc

        return self.get_metadata(destination_path)

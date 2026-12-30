"""
Google Cloud Storage provider implementation.
"""
from __future__ import annotations

import datetime as dt
import os
from typing import Dict, List, Optional

from cloudstorage.config import GCSConfig
from cloudstorage.exceptions import (
    AuthenticationError,
    CloudStorageError,
    DownloadError,
    ObjectNotFoundError,
    UploadError,
)
from cloudstorage.exceptions import PermissionError as CloudPermissionError
from cloudstorage.models import StorageObject, UploadResult
from cloudstorage.providers.base import BaseStorageProvider


def _map_gcs_error(exc: Exception, default_message: str) -> CloudStorageError:
    """Map a google.api_core exception to the appropriate custom exception."""
    try:
        import google.api_core.exceptions as gac  # type: ignore[import-untyped]
    except ImportError:
        return CloudStorageError(default_message)

    if isinstance(exc, gac.NotFound):
        return ObjectNotFoundError(str(exc) or default_message)
    if isinstance(exc, gac.Forbidden):
        return CloudPermissionError(str(exc) or default_message)
    if isinstance(exc, gac.Unauthorized):
        return AuthenticationError(str(exc) or default_message)
    return CloudStorageError(f"{default_message}: {exc}")


class GCSProvider(BaseStorageProvider):
    """Google Cloud Storage provider backed by google-cloud-storage."""

    def __init__(self, config: GCSConfig) -> None:
        """
        Initialise the GCS provider.

        Raises:
            AuthenticationError: if the google-cloud-storage library is not
                                 installed, the credentials file is missing,
                                 or the credentials are invalid.
        """
        try:
            from google.cloud import storage  # type: ignore[import-untyped]
            from google.oauth2 import service_account  # type: ignore[import-untyped]
        except ImportError as exc:
            raise AuthenticationError(
                "google-cloud-storage is not installed. "
                "Run: pip install google-cloud-storage google-auth"
            ) from exc

        if not os.path.isfile(config.credentials_path):
            raise AuthenticationError(
                f"GCS credentials file not found at '{config.credentials_path}'. "
                "Set GOOGLE_APPLICATION_CREDENTIALS to the path of your service account JSON key."
            )

        try:
            credentials = service_account.Credentials.from_service_account_file(
                config.credentials_path
            )
            self._gcs_client = storage.Client(
                project=config.project_id, credentials=credentials
            )
            self._bucket = self._gcs_client.bucket(config.bucket_name)
        except Exception as exc:
            raise AuthenticationError(
                f"Failed to initialise GCS client: {exc}"
            ) from exc

        self.config = config

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _blob_to_storage_object(self, blob: object) -> StorageObject:  # type: ignore[type-arg]
        """Convert a GCS Blob object into a StorageObject."""
        last_modified = getattr(blob, "updated", None) or dt.datetime.now(
            tz=dt.timezone.utc
        )
        return StorageObject(
            key=getattr(blob, "name", ""),
            size=getattr(blob, "size", 0) or 0,
            last_modified=last_modified,
            content_type=getattr(blob, "content_type", None) or "application/octet-stream",
            metadata=getattr(blob, "metadata", None) or {},
            provider="gcs",
            etag=getattr(blob, "etag", None),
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
        """Upload a local file to GCS."""
        try:
            import google.api_core.exceptions as gac  # type: ignore[import-untyped]
        except ImportError as exc:
            raise UploadError("google-cloud-storage not installed", exc) from exc

        resolved_content_type = content_type or self._guess_content_type(local_path)
        start_ms = self._time_operation()

        try:
            blob = self._bucket.blob(remote_path)
            if metadata:
                blob.metadata = metadata
            blob.upload_from_filename(local_path, content_type=resolved_content_type)
        except gac.GoogleAPICallError as exc:
            raise UploadError(
                f"Failed to upload '{remote_path}': {exc}", exc
            ) from exc
        except Exception as exc:
            raise UploadError(
                f"Unexpected error uploading '{remote_path}': {exc}", exc
            ) from exc

        duration_ms = self._time_operation() - start_ms
        obj = self.get_metadata(remote_path)

        return UploadResult(
            success=True,
            key=remote_path,
            provider="gcs",
            duration_ms=duration_ms,
            object=obj,
        )

    def download(self, remote_path: str, local_path: str) -> bool:
        """Download a GCS object to a local path."""
        try:
            import google.api_core.exceptions as gac  # type: ignore[import-untyped]
        except ImportError as exc:
            raise DownloadError("google-cloud-storage not installed") from exc

        local_dir = os.path.dirname(local_path)
        if local_dir:
            os.makedirs(local_dir, exist_ok=True)

        try:
            blob = self._bucket.blob(remote_path)
            blob.download_to_filename(local_path)
            return True
        except gac.NotFound as exc:
            raise ObjectNotFoundError(
                f"Object '{remote_path}' not found in bucket '{self.config.bucket_name}'"
            ) from exc
        except Exception as exc:
            raise DownloadError(
                f"Failed to download '{remote_path}': {exc}"
            ) from exc

    def delete(self, remote_path: str) -> bool:
        """Delete a GCS object."""
        try:
            import google.api_core.exceptions as gac  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("google-cloud-storage not installed") from exc

        try:
            blob = self._bucket.blob(remote_path)
            blob.delete()
            return True
        except gac.NotFound as exc:
            raise ObjectNotFoundError(
                f"Object '{remote_path}' not found in bucket '{self.config.bucket_name}'"
            ) from exc
        except Exception as exc:
            raise _map_gcs_error(exc, f"Failed to delete '{remote_path}'") from exc

    def list_objects(
        self,
        prefix: Optional[str] = None,
        max_results: int = 100,
    ) -> List[StorageObject]:
        """List objects in the GCS bucket."""
        try:
            import google.api_core.exceptions as gac  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("google-cloud-storage not installed") from exc

        try:
            blobs = self._gcs_client.list_blobs(
                self.config.bucket_name,
                prefix=prefix,
                max_results=max_results,
            )
            return [self._blob_to_storage_object(blob) for blob in blobs]
        except Exception as exc:
            raise _map_gcs_error(exc, "Failed to list objects") from exc

    def get_metadata(self, remote_path: str) -> StorageObject:
        """Retrieve metadata for a single GCS object."""
        blob = self._bucket.get_blob(remote_path)
        if blob is None:
            raise ObjectNotFoundError(
                f"Object '{remote_path}' not found in bucket '{self.config.bucket_name}'"
            )
        return self._blob_to_storage_object(blob)

    def generate_presigned_url(
        self,
        remote_path: str,
        expiry_seconds: int = 3600,
    ) -> str:
        """Generate a v4 signed URL for direct HTTP GET access."""
        blob = self._bucket.blob(remote_path)
        url: str = blob.generate_signed_url(
            expiration=dt.timedelta(seconds=expiry_seconds),
            method="GET",
            version="v4",
        )
        return url

    def object_exists(self, remote_path: str) -> bool:
        """Return True if the object exists in GCS."""
        blob = self._bucket.blob(remote_path)
        exists: bool = blob.exists()
        return exists

    def copy(self, source_path: str, destination_path: str) -> StorageObject:
        """Copy an object within the same GCS bucket."""
        try:
            import google.api_core.exceptions as gac  # type: ignore[import-untyped]
        except ImportError as exc:
            raise CloudStorageError("google-cloud-storage not installed") from exc

        try:
            source_blob = self._bucket.blob(source_path)
            new_blob = self._bucket.copy_blob(
                source_blob, self._bucket, destination_path
            )
            return self._blob_to_storage_object(new_blob)
        except gac.NotFound as exc:
            raise ObjectNotFoundError(
                f"Source object '{source_path}' not found in bucket '{self.config.bucket_name}'"
            ) from exc
        except Exception as exc:
            raise _map_gcs_error(
                exc, f"Failed to copy '{source_path}' to '{destination_path}'"
            ) from exc

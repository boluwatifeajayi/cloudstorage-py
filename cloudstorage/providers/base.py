"""
Abstract base class that all storage providers must implement.
"""
from __future__ import annotations

import mimetypes
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from cloudstorage.models import StorageObject, UploadResult


class BaseStorageProvider(ABC):
    """
    Defines the interface every concrete provider must satisfy.
    All public methods map 1-to-1 with StorageClient methods so that
    switching providers requires no application-code changes.
    """

    # ------------------------------------------------------------------
    # Abstract methods — must be implemented by every concrete provider
    # ------------------------------------------------------------------

    @abstractmethod
    def upload(
        self,
        local_path: str,
        remote_path: str,
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None,
    ) -> UploadResult:
        """
        Upload a local file to the remote bucket.

        Args:
            local_path:   Absolute or relative path to the local file.
            remote_path:  Key / object name inside the bucket.
            metadata:     Optional key-value pairs stored alongside the object.
            content_type: MIME type; detected automatically if omitted.

        Returns:
            UploadResult with success=True on success.

        Raises:
            UploadError: on any upload failure.
        """
        ...

    @abstractmethod
    def download(self, remote_path: str, local_path: str) -> bool:
        """
        Download an object from the bucket to a local path.

        Args:
            remote_path: Key of the object in the bucket.
            local_path:  Destination file path on the local filesystem.

        Returns:
            True on success.

        Raises:
            ObjectNotFoundError: if the key does not exist.
            DownloadError: on any other download failure.
        """
        ...

    @abstractmethod
    def delete(self, remote_path: str) -> bool:
        """
        Delete an object from the bucket.

        Args:
            remote_path: Key of the object to delete.

        Returns:
            True on success.

        Raises:
            ObjectNotFoundError: if the key does not exist.
        """
        ...

    @abstractmethod
    def list_objects(
        self,
        prefix: Optional[str] = None,
        max_results: int = 100,
    ) -> List[StorageObject]:
        """
        List objects in the bucket, optionally filtered by prefix.

        Args:
            prefix:      Only return objects whose key starts with this string.
            max_results: Maximum number of objects to return.

        Returns:
            List of StorageObject instances.
        """
        ...

    @abstractmethod
    def get_metadata(self, remote_path: str) -> StorageObject:
        """
        Retrieve metadata for a single object without downloading its body.

        Args:
            remote_path: Key of the object.

        Returns:
            StorageObject populated with the object's metadata.

        Raises:
            ObjectNotFoundError: if the key does not exist.
        """
        ...

    @abstractmethod
    def generate_presigned_url(
        self,
        remote_path: str,
        expiry_seconds: int = 3600,
    ) -> str:
        """
        Generate a time-limited pre-signed URL for direct HTTP access.

        Args:
            remote_path:    Key of the object.
            expiry_seconds: How long (in seconds) the URL remains valid.

        Returns:
            Pre-signed URL string.
        """
        ...

    @abstractmethod
    def object_exists(self, remote_path: str) -> bool:
        """
        Check whether an object exists without raising an exception.

        Args:
            remote_path: Key to check.

        Returns:
            True if the object exists, False otherwise.
        """
        ...

    @abstractmethod
    def copy(self, source_path: str, destination_path: str) -> StorageObject:
        """
        Copy an object within the same bucket.

        Args:
            source_path:      Key of the source object.
            destination_path: Key for the copied object.

        Returns:
            StorageObject representing the new destination object.

        Raises:
            ObjectNotFoundError: if the source key does not exist.
        """
        ...

    # ------------------------------------------------------------------
    # Shared helpers available to all concrete implementations
    # ------------------------------------------------------------------

    def _guess_content_type(self, file_path: str) -> str:
        """
        Infer the MIME content type from the file extension.

        Returns 'application/octet-stream' when the type cannot be determined.
        """
        content_type, _ = mimetypes.guess_type(file_path)
        return content_type or "application/octet-stream"

    def _time_operation(self) -> float:
        """Return current time in milliseconds using the high-resolution clock."""
        return time.perf_counter() * 1000

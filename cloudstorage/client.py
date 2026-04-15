"""
StorageClient — the single entry point for all cloud storage operations.

Developers import and use only this class. Switching cloud providers
requires changing a single string; no other application code changes.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

from cloudstorage.config import (
    GCSConfig,
    R2Config,
    S3Config,
    load_gcs_config,
    load_r2_config,
    load_s3_config,
)
from cloudstorage.exceptions import ProviderNotSupportedError
from cloudstorage.models import BatchResult, StorageObject, UploadResult
from cloudstorage.providers.base import BaseStorageProvider


class StorageClient:
    """
    Unified cloud storage client.

    Supports AWS S3, Google Cloud Storage, and Cloudflare R2.
    All provider-specific details are hidden behind a single,
    consistent interface.

    Example::

        client = StorageClient(provider="s3")
        client.upload("photo.jpg", "images/photo.jpg")

        # Swap to R2 — zero application-code changes
        client.switch_provider("r2")
        client.upload("photo.jpg", "images/photo.jpg")
    """

    SUPPORTED_PROVIDERS = ["s3", "gcs", "r2"]

    def __init__(
        self,
        provider: str,
        config: Optional[S3Config | GCSConfig | R2Config] = None,
        **kwargs: Any,
    ) -> None:
        """
        Create a StorageClient for the given provider.

        Args:
            provider: One of "s3", "gcs", or "r2".
            config:   Optional pre-built config dataclass.  When omitted,
                      configuration is loaded from environment variables.
            **kwargs: Reserved for future use.

        Raises:
            ProviderNotSupportedError: if ``provider`` is not in SUPPORTED_PROVIDERS.
            AuthenticationError:       if required environment variables are missing.
        """
        self._validate_provider(provider)
        self._provider: BaseStorageProvider
        self.provider_name: str
        self._init_provider(provider, config=config)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _validate_provider(self, provider: str) -> None:
        if provider not in self.SUPPORTED_PROVIDERS:
            raise ProviderNotSupportedError(provider)

    def _init_provider(
        self,
        provider: str,
        config: Optional[S3Config | GCSConfig | R2Config] = None,
    ) -> None:
        """Instantiate the correct provider class and store it."""
        if provider == "s3":
            from cloudstorage.providers.s3 import S3Provider

            s3_config: S3Config = config if isinstance(config, S3Config) else load_s3_config()  # type: ignore[assignment]
            self._provider = S3Provider(s3_config)

        elif provider == "gcs":
            from cloudstorage.providers.gcs import GCSProvider

            gcs_config: GCSConfig = config if isinstance(config, GCSConfig) else load_gcs_config()  # type: ignore[assignment]
            self._provider = GCSProvider(gcs_config)

        elif provider == "r2":
            from cloudstorage.providers.r2 import R2Provider

            r2_config: R2Config = config if isinstance(config, R2Config) else load_r2_config()  # type: ignore[assignment]
            self._provider = R2Provider(r2_config)

        self.provider_name = provider

    # ------------------------------------------------------------------
    # Provider switching
    # ------------------------------------------------------------------

    def switch_provider(
        self,
        new_provider: str,
        config: Optional[S3Config | GCSConfig | R2Config] = None,
    ) -> None:
        """
        Switch the underlying provider at runtime.

        Args:
            new_provider: One of "s3", "gcs", or "r2".
            config:       Optional pre-built config.  Reads from environment
                          variables when omitted.

        Raises:
            ProviderNotSupportedError: if ``new_provider`` is invalid.
        """
        self._validate_provider(new_provider)
        self._init_provider(new_provider, config=config)
        print(f"Switched to provider: {new_provider}")

    # ------------------------------------------------------------------
    # Core storage operations — delegated to the active provider
    # ------------------------------------------------------------------

    def upload(
        self,
        local_path: str,
        remote_path: str,
        metadata: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None,
    ) -> UploadResult:
        """Upload a local file to the active provider's bucket."""
        return self._provider.upload(
            local_path=local_path,
            remote_path=remote_path,
            metadata=metadata,
            content_type=content_type,
        )

    def download(self, remote_path: str, local_path: str) -> bool:
        """Download an object from the active provider's bucket."""
        return self._provider.download(remote_path=remote_path, local_path=local_path)

    def delete(self, remote_path: str) -> bool:
        """Delete an object from the active provider's bucket."""
        return self._provider.delete(remote_path=remote_path)

    def list_objects(
        self,
        prefix: Optional[str] = None,
        max_results: int = 100,
    ) -> List[StorageObject]:
        """List objects in the active provider's bucket."""
        return self._provider.list_objects(prefix=prefix, max_results=max_results)

    def get_metadata(self, remote_path: str) -> StorageObject:
        """Retrieve metadata for a single object."""
        return self._provider.get_metadata(remote_path=remote_path)

    def generate_presigned_url(
        self,
        remote_path: str,
        expiry_seconds: int = 3600,
    ) -> str:
        """Generate a time-limited pre-signed URL for direct HTTP access."""
        return self._provider.generate_presigned_url(
            remote_path=remote_path, expiry_seconds=expiry_seconds
        )

    def object_exists(self, remote_path: str) -> bool:
        """Return True if the object exists, False otherwise."""
        return self._provider.object_exists(remote_path=remote_path)

    def copy(self, source_path: str, destination_path: str) -> StorageObject:
        """Copy an object within the same bucket."""
        return self._provider.copy(
            source_path=source_path, destination_path=destination_path
        )

    # ------------------------------------------------------------------
    # Batch operations
    # ------------------------------------------------------------------

    def batch_upload(
        self,
        file_paths: List[str],
        prefix: str = "",
        metadata: Optional[Dict[str, str]] = None,
    ) -> BatchResult:
        """
        Upload multiple local files to the bucket.

        Args:
            file_paths: List of local file paths to upload.
            prefix:     Optional key prefix for all uploaded objects.
            metadata:   Optional metadata applied to every uploaded object.

        Returns:
            BatchResult summarising the outcome of every upload.
        """
        start = time.perf_counter()
        results: List[UploadResult] = []

        for file_path in file_paths:
            remote_path = prefix + os.path.basename(file_path)
            try:
                result = self.upload(
                    local_path=file_path,
                    remote_path=remote_path,
                    metadata=metadata,
                )
                results.append(result)
            except Exception as exc:
                # Build a minimal placeholder StorageObject for the failure case.
                from cloudstorage.models import StorageObject
                from datetime import datetime, timezone

                placeholder_obj = StorageObject(
                    key=remote_path,
                    size=0,
                    last_modified=datetime.now(tz=timezone.utc),
                    content_type="application/octet-stream",
                    metadata={},
                    provider=self.provider_name,
                )
                results.append(
                    UploadResult(
                        success=False,
                        key=remote_path,
                        provider=self.provider_name,
                        duration_ms=0.0,
                        object=placeholder_obj,
                        error=str(exc),
                    )
                )

        duration_ms = (time.perf_counter() - start) * 1000
        succeeded = sum(1 for r in results if r.success)
        failed = len(results) - succeeded

        return BatchResult(
            total=len(results),
            succeeded=succeeded,
            failed=failed,
            results=results,
            duration_ms=duration_ms,
        )

    def batch_delete(self, remote_paths: List[str]) -> Dict[str, bool]:
        """
        Delete multiple objects from the bucket.

        Args:
            remote_paths: List of object keys to delete.

        Returns:
            Dictionary mapping each remote path to True (deleted) or
            False (deletion failed).
        """
        outcomes: Dict[str, bool] = {}
        for path in remote_paths:
            try:
                self.delete(path)
                outcomes[path] = True
            except Exception:
                outcomes[path] = False
        return outcomes

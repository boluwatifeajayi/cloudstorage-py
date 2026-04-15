"""
cloudstorage-py — Unified Python SDK for AWS S3, Google Cloud Storage, and Cloudflare R2.

Swap cloud providers by changing a single string; no other code changes required.

Quick start::

    from cloudstorage import StorageClient

    client = StorageClient(provider="s3")
    result = client.upload("photo.jpg", "images/photo.jpg")
    url    = client.generate_presigned_url("images/photo.jpg")

    # Switch to R2 — same API, no code changes
    client.switch_provider("r2")
    result = client.upload("photo.jpg", "images/photo.jpg")
"""
from __future__ import annotations

from cloudstorage.client import StorageClient
from cloudstorage.config import GCSConfig, R2Config, S3Config
from cloudstorage.exceptions import (
    AuthenticationError,
    BucketNotFoundError,
    CloudStorageError,
    DownloadError,
    ObjectNotFoundError,
    ProviderNotSupportedError,
    UploadError,
)
from cloudstorage.models import BatchResult, StorageObject, UploadResult

__version__ = "1.0.0"
__author__ = "boluwatifeajayi"
__license__ = "MIT"

__all__ = [
    # Client
    "StorageClient",
    # Models
    "StorageObject",
    "UploadResult",
    "BatchResult",
    # Exceptions
    "CloudStorageError",
    "ProviderNotSupportedError",
    "ObjectNotFoundError",
    "UploadError",
    "DownloadError",
    "AuthenticationError",
    "BucketNotFoundError",
    # Config
    "S3Config",
    "GCSConfig",
    "R2Config",
    # Metadata
    "__version__",
]

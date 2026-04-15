"""
Shared pytest fixtures for the cloudstorage-py test suite.

All AWS / GCS calls are mocked — no real cloud credentials are needed.
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone
from typing import Generator
from unittest.mock import MagicMock, patch

import pytest

from cloudstorage.config import GCSConfig, R2Config, S3Config
from cloudstorage.models import StorageObject, UploadResult


# ---------------------------------------------------------------------------
# Config fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def s3_config() -> S3Config:
    return S3Config(
        access_key_id="AKIAIOSFODNN7EXAMPLE",
        secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        region="us-east-1",
        bucket_name="test-bucket",
    )


@pytest.fixture()
def gcs_config(tmp_path: "pytest.fixture") -> GCSConfig:  # type: ignore[type-arg]
    # Write a minimal fake service-account JSON so the path exists.
    creds_file = tmp_path / "service_account.json"
    creds_file.write_text(
        '{"type": "service_account", "project_id": "test-project"}'
    )
    return GCSConfig(
        credentials_path=str(creds_file),
        bucket_name="test-gcs-bucket",
        project_id="test-project",
    )


@pytest.fixture()
def r2_config() -> R2Config:
    return R2Config(
        access_key_id="r2-access-key",
        secret_access_key="r2-secret-key",
        account_id="abcdef1234567890abcdef1234567890",
        bucket_name="test-r2-bucket",
    )


# ---------------------------------------------------------------------------
# Sample model fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_storage_object() -> StorageObject:
    return StorageObject(
        key="images/photo.jpg",
        size=204_800,
        last_modified=datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc),
        content_type="image/jpeg",
        metadata={"author": "test"},
        provider="s3",
        etag="abc123def456",
    )


@pytest.fixture()
def sample_upload_result(sample_storage_object: StorageObject) -> UploadResult:
    return UploadResult(
        success=True,
        key="images/photo.jpg",
        provider="s3",
        duration_ms=45.2,
        object=sample_storage_object,
    )


# ---------------------------------------------------------------------------
# Temporary file fixture
# ---------------------------------------------------------------------------


@pytest.fixture()
def tmp_file() -> Generator[str, None, None]:
    """Create a temporary file with some content and yield its path."""
    with tempfile.NamedTemporaryFile(
        suffix=".txt", delete=False, mode="w"
    ) as fh:
        fh.write("Hello, cloud storage! This is test content.\n")
        path = fh.name
    yield path
    if os.path.exists(path):
        os.unlink(path)


# ---------------------------------------------------------------------------
# Mock client fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_boto3_client() -> Generator[MagicMock, None, None]:
    """Patch boto3.client and return the mock s3 client instance."""
    mock_s3 = MagicMock()
    with patch("boto3.client", return_value=mock_s3):
        yield mock_s3


@pytest.fixture()
def mock_gcs_storage_client() -> Generator[MagicMock, None, None]:
    """Patch google.cloud.storage.Client and return the mock instance."""
    mock_client = MagicMock()
    with patch("google.cloud.storage.Client", return_value=mock_client):
        yield mock_client

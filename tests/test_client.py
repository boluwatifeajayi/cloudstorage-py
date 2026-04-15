"""
Unit tests for StorageClient.

Provider-level behaviour is tested in test_s3/gcs/r2.py.
These tests focus on the client layer: provider switching,
batch operations, delegation, and error propagation.
"""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from cloudstorage.client import StorageClient
from cloudstorage.config import R2Config, S3Config
from cloudstorage.exceptions import (
    ObjectNotFoundError,
    ProviderNotSupportedError,
    UploadError,
)
from cloudstorage.models import BatchResult, StorageObject, UploadResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fake_storage_object(key: str = "file.txt", provider: str = "s3") -> StorageObject:
    return StorageObject(
        key=key,
        size=512,
        last_modified=datetime(2024, 1, 1, tzinfo=timezone.utc),
        content_type="text/plain",
        metadata={},
        provider=provider,
    )


def _fake_upload_result(key: str = "file.txt", provider: str = "s3") -> UploadResult:
    return UploadResult(
        success=True,
        key=key,
        provider=provider,
        duration_ms=10.0,
        object=_fake_storage_object(key, provider),
    )


def _make_s3_config() -> S3Config:
    return S3Config(
        access_key_id="AK",
        secret_access_key="SK",
        region="us-east-1",
        bucket_name="test-bucket",
    )


def _make_r2_config() -> R2Config:
    return R2Config(
        access_key_id="r2ak",
        secret_access_key="r2sk",
        account_id="acct123",
        bucket_name="r2-bucket",
    )


# ---------------------------------------------------------------------------
# Provider validation
# ---------------------------------------------------------------------------


class TestProviderValidation:
    def test_invalid_provider_raises_error(self):
        with pytest.raises(ProviderNotSupportedError) as exc_info:
            StorageClient(provider="azure", config=_make_s3_config())

        assert "azure" in str(exc_info.value)
        assert "s3" in str(exc_info.value)

    def test_valid_s3_provider_initialises(self):
        mock_provider = MagicMock()
        with patch("cloudstorage.client.StorageClient._init_provider") as mock_init:
            mock_init.side_effect = lambda p, config=None: setattr(
                mock_init, "_provider", MagicMock()
            )
            # Just verify no ProviderNotSupportedError is raised
            try:
                client = StorageClient.__new__(StorageClient)
                client._validate_provider("s3")
            except ProviderNotSupportedError:
                pytest.fail("Valid provider 's3' should not raise ProviderNotSupportedError")


# ---------------------------------------------------------------------------
# Provider switching
# ---------------------------------------------------------------------------


class TestSwitchProvider:
    def test_switch_provider_changes_provider_name(self):
        """After switch_provider() the client's provider_name must update."""
        mock_s3_provider = MagicMock()
        mock_r2_provider = MagicMock()

        with (
            patch("cloudstorage.providers.s3.S3Provider", return_value=mock_s3_provider),
            patch("boto3.client", return_value=MagicMock()),
        ):
            client = StorageClient(provider="s3", config=_make_s3_config())
            assert client.provider_name == "s3"

        with patch("cloudstorage.providers.r2.R2Provider", return_value=mock_r2_provider), \
             patch("boto3.client", return_value=MagicMock()):
            client.switch_provider("r2", config=_make_r2_config())

        assert client.provider_name == "r2"

    def test_switch_provider_invalid_name_raises_error(self):
        mock_provider = MagicMock()
        with patch("boto3.client", return_value=MagicMock()), \
             patch("cloudstorage.providers.s3.S3Provider", return_value=mock_provider):
            client = StorageClient(provider="s3", config=_make_s3_config())

        with pytest.raises(ProviderNotSupportedError):
            client.switch_provider("dropbox")


# ---------------------------------------------------------------------------
# Batch upload
# ---------------------------------------------------------------------------


class TestBatchUpload:
    def _make_client_with_mock_provider(self) -> tuple[StorageClient, MagicMock]:
        mock_provider = MagicMock()
        with patch("boto3.client", return_value=MagicMock()), \
             patch("cloudstorage.providers.s3.S3Provider", return_value=mock_provider):
            client = StorageClient(provider="s3", config=_make_s3_config())
        return client, mock_provider

    def test_batch_upload_returns_batch_result(self, tmp_path):
        client, mock_provider = self._make_client_with_mock_provider()

        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("hello")
        f2.write_text("world")

        mock_provider.upload.side_effect = [
            _fake_upload_result("a.txt"),
            _fake_upload_result("b.txt"),
        ]

        result: BatchResult = client.batch_upload(
            [str(f1), str(f2)], prefix="uploads/"
        )

        assert isinstance(result, BatchResult)
        assert result.total == 2
        assert result.succeeded == 2
        assert result.failed == 0
        assert len(result.results) == 2

    def test_batch_upload_handles_partial_failure(self, tmp_path):
        client, mock_provider = self._make_client_with_mock_provider()

        f1 = tmp_path / "good.txt"
        f2 = tmp_path / "bad.txt"
        f1.write_text("ok")
        f2.write_text("fail")

        mock_provider.upload.side_effect = [
            _fake_upload_result("good.txt"),
            UploadError("upload failed", Exception("network error")),
        ]

        result: BatchResult = client.batch_upload([str(f1), str(f2)])

        assert result.total == 2
        assert result.succeeded == 1
        assert result.failed == 1
        # The failed result should carry an error message
        failed = [r for r in result.results if not r.success]
        assert len(failed) == 1
        assert failed[0].error is not None


# ---------------------------------------------------------------------------
# Batch delete
# ---------------------------------------------------------------------------


class TestBatchDelete:
    def test_batch_delete_returns_dict(self):
        mock_provider = MagicMock()
        mock_provider.delete.side_effect = [True, True, ObjectNotFoundError("not found")]

        with patch("boto3.client", return_value=MagicMock()), \
             patch("cloudstorage.providers.s3.S3Provider", return_value=mock_provider):
            client = StorageClient(provider="s3", config=_make_s3_config())

        result = client.batch_delete(["a.txt", "b.txt", "missing.txt"])

        assert isinstance(result, dict)
        assert result["a.txt"] is True
        assert result["b.txt"] is True
        assert result["missing.txt"] is False


# ---------------------------------------------------------------------------
# Delegation
# ---------------------------------------------------------------------------


class TestDelegation:
    def test_all_provider_methods_delegated(self, tmp_path):
        """StorageClient methods must delegate to the underlying provider."""
        mock_provider = MagicMock()
        mock_provider.upload.return_value = _fake_upload_result()
        mock_provider.download.return_value = True
        mock_provider.delete.return_value = True
        mock_provider.list_objects.return_value = [_fake_storage_object()]
        mock_provider.get_metadata.return_value = _fake_storage_object()
        mock_provider.generate_presigned_url.return_value = "https://example.com/url"
        mock_provider.object_exists.return_value = True
        mock_provider.copy.return_value = _fake_storage_object()

        with patch("boto3.client", return_value=MagicMock()), \
             patch("cloudstorage.providers.s3.S3Provider", return_value=mock_provider):
            client = StorageClient(provider="s3", config=_make_s3_config())

        tmp_file = tmp_path / "file.txt"
        tmp_file.write_text("content")

        client.upload(str(tmp_file), "file.txt")
        client.download("file.txt", str(tmp_path / "out.txt"))
        client.delete("file.txt")
        client.list_objects(prefix="")
        client.get_metadata("file.txt")
        client.generate_presigned_url("file.txt")
        client.object_exists("file.txt")
        client.copy("file.txt", "copy.txt")

        mock_provider.upload.assert_called_once()
        mock_provider.download.assert_called_once()
        mock_provider.delete.assert_called_once()
        mock_provider.list_objects.assert_called_once()
        mock_provider.get_metadata.assert_called_once()
        mock_provider.generate_presigned_url.assert_called_once()
        mock_provider.object_exists.assert_called_once()
        mock_provider.copy.assert_called_once()

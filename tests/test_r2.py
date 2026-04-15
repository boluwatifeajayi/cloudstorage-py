"""
Unit tests for the R2Provider.

All tests mock boto3 with the R2 endpoint — no real Cloudflare credentials
or network calls are made.
"""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, call, patch

import pytest

from cloudstorage.config import R2Config
from cloudstorage.exceptions import ObjectNotFoundError, UploadError
from cloudstorage.models import StorageObject, UploadResult


def _make_client_error(code: str, message: str = "error") -> Exception:
    from botocore.exceptions import ClientError  # type: ignore[import-untyped]

    return ClientError(
        {"Error": {"Code": code, "Message": message}},
        "test_operation",
    )


@pytest.fixture()
def r2_config() -> R2Config:
    return R2Config(
        access_key_id="r2-access-key",
        secret_access_key="r2-secret-key",
        account_id="abcdef1234567890abcdef1234567890",
        bucket_name="test-r2-bucket",
    )


@pytest.fixture()
def head_response() -> dict:
    return {
        "ContentLength": 2048,
        "ContentType": "application/pdf",
        "ETag": '"r2etag"',
        "Metadata": {},
        "LastModified": datetime(2024, 7, 1, tzinfo=timezone.utc),
    }


def _make_r2_provider(config: R2Config, mock_client: MagicMock):
    """Instantiate R2Provider with a pre-patched boto3 client."""
    with patch("boto3.client", return_value=mock_client):
        from cloudstorage.providers.r2 import R2Provider

        provider = R2Provider(config)
    return provider


class TestR2EndpointUrl:
    def test_endpoint_url_set_correctly(self, r2_config: R2Config):
        """boto3.client must be called with the correct R2 endpoint URL."""
        with patch("boto3.client") as mock_boto3:
            mock_boto3.return_value = MagicMock()
            from cloudstorage.providers.r2 import R2Provider

            R2Provider(r2_config)

            mock_boto3.assert_called_once_with(
                "s3",
                endpoint_url="https://abcdef1234567890abcdef1234567890.r2.cloudflarestorage.com",
                aws_access_key_id="r2-access-key",
                aws_secret_access_key="r2-secret-key",
                region_name="auto",
            )


class TestR2Upload:
    def test_upload_success(self, r2_config: R2Config, head_response: dict, tmp_path):
        mock_client = MagicMock()
        mock_client.head_object.return_value = head_response
        provider = _make_r2_provider(r2_config, mock_client)

        tmp_file = tmp_path / "doc.pdf"
        tmp_file.write_bytes(b"%PDF fake content")

        result: UploadResult = provider.upload(str(tmp_file), "docs/doc.pdf")

        assert result.success is True
        assert result.provider == "r2"
        assert result.key == "docs/doc.pdf"
        mock_client.upload_file.assert_called_once()

    def test_upload_raises_upload_error_on_failure(
        self, r2_config: R2Config, tmp_path
    ):
        mock_client = MagicMock()
        mock_client.upload_file.side_effect = _make_client_error(
            "InternalError", "internal R2 error"
        )
        provider = _make_r2_provider(r2_config, mock_client)

        tmp_file = tmp_path / "file.bin"
        tmp_file.write_bytes(b"data")

        with pytest.raises(UploadError):
            provider.upload(str(tmp_file), "file.bin")


class TestR2Download:
    def test_download_success(self, r2_config: R2Config, tmp_path):
        mock_client = MagicMock()
        provider = _make_r2_provider(r2_config, mock_client)

        dest = str(tmp_path / "downloaded.pdf")
        result = provider.download("docs/doc.pdf", dest)

        assert result is True
        mock_client.download_file.assert_called_once_with(
            "test-r2-bucket", "docs/doc.pdf", dest
        )

    def test_download_not_found_raises_error(self, r2_config: R2Config, tmp_path):
        mock_client = MagicMock()
        mock_client.download_file.side_effect = _make_client_error(
            "NoSuchKey", "key does not exist"
        )
        provider = _make_r2_provider(r2_config, mock_client)

        with pytest.raises(ObjectNotFoundError):
            provider.download("missing.pdf", str(tmp_path / "out.pdf"))


class TestR2PresignedUrl:
    def test_presigned_url_returns_string(self, r2_config: R2Config):
        mock_client = MagicMock()
        mock_client.generate_presigned_url.return_value = (
            "https://abcdef1234567890abcdef1234567890.r2.cloudflarestorage.com/"
            "test-r2-bucket/docs/doc.pdf?X-Amz-Signature=xyz"
        )
        provider = _make_r2_provider(r2_config, mock_client)

        url = provider.generate_presigned_url("docs/doc.pdf", expiry_seconds=1800)

        assert isinstance(url, str)
        assert "r2.cloudflarestorage.com" in url


class TestR2ObjectExists:
    def test_object_exists_true(self, r2_config: R2Config):
        mock_client = MagicMock()
        mock_client.head_object.return_value = {"ContentLength": 100}
        provider = _make_r2_provider(r2_config, mock_client)

        assert provider.object_exists("docs/doc.pdf") is True

    def test_object_exists_false(self, r2_config: R2Config):
        mock_client = MagicMock()
        mock_client.head_object.side_effect = _make_client_error("NoSuchKey")
        provider = _make_r2_provider(r2_config, mock_client)

        assert provider.object_exists("nonexistent.pdf") is False

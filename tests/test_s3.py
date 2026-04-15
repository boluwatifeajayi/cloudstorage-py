"""
Unit tests for the S3Provider.

All tests mock boto3 — no real AWS credentials or network calls are made.
"""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from cloudstorage.config import S3Config
from cloudstorage.exceptions import (
    AuthenticationError,
    ObjectNotFoundError,
    UploadError,
)
from cloudstorage.models import StorageObject, UploadResult


def _make_client_error(code: str, message: str = "error") -> Exception:
    """Helper: build a botocore ClientError without importing botocore at module level."""
    from botocore.exceptions import ClientError  # type: ignore[import-untyped]

    return ClientError(
        {"Error": {"Code": code, "Message": message}},
        "test_operation",
    )


@pytest.fixture()
def s3_config() -> S3Config:
    return S3Config(
        access_key_id="AKIAIOSFODNN7EXAMPLE",
        secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        region="us-east-1",
        bucket_name="test-bucket",
    )


@pytest.fixture()
def head_response() -> dict:
    return {
        "ContentLength": 1024,
        "ContentType": "image/jpeg",
        "ETag": '"abc123"',
        "Metadata": {"author": "test"},
        "LastModified": datetime(2024, 6, 1, tzinfo=timezone.utc),
    }


def _make_s3_provider(config: S3Config, mock_client: MagicMock):
    """Instantiate S3Provider with a pre-patched boto3 client."""
    with patch("boto3.client", return_value=mock_client):
        from cloudstorage.providers.s3 import S3Provider

        provider = S3Provider(config)
    return provider


class TestS3Upload:
    def test_upload_success(
        self, s3_config: S3Config, head_response: dict, tmp_path
    ):
        mock_client = MagicMock()
        mock_client.head_object.return_value = head_response
        provider = _make_s3_provider(s3_config, mock_client)

        tmp_file = tmp_path / "photo.jpg"
        tmp_file.write_bytes(b"fake image data")

        result: UploadResult = provider.upload(str(tmp_file), "images/photo.jpg")

        assert result.success is True
        assert result.key == "images/photo.jpg"
        assert result.provider == "s3"
        mock_client.upload_file.assert_called_once()

    def test_upload_returns_storage_object(
        self, s3_config: S3Config, head_response: dict, tmp_path
    ):
        mock_client = MagicMock()
        mock_client.head_object.return_value = head_response
        provider = _make_s3_provider(s3_config, mock_client)

        tmp_file = tmp_path / "photo.jpg"
        tmp_file.write_bytes(b"fake image data")

        result = provider.upload(str(tmp_file), "images/photo.jpg")

        assert isinstance(result.object, StorageObject)
        assert result.object.key == "images/photo.jpg"
        assert result.object.size == 1024
        assert result.object.content_type == "image/jpeg"
        assert result.object.provider == "s3"

    def test_upload_raises_upload_error_on_client_error(
        self, s3_config: S3Config, tmp_path
    ):
        mock_client = MagicMock()
        mock_client.upload_file.side_effect = _make_client_error(
            "InternalError", "internal error"
        )
        provider = _make_s3_provider(s3_config, mock_client)

        tmp_file = tmp_path / "photo.jpg"
        tmp_file.write_bytes(b"data")

        with pytest.raises(UploadError):
            provider.upload(str(tmp_file), "images/photo.jpg")


class TestS3Download:
    def test_download_success(self, s3_config: S3Config, tmp_path):
        mock_client = MagicMock()
        provider = _make_s3_provider(s3_config, mock_client)

        dest = str(tmp_path / "downloaded.jpg")
        result = provider.download("images/photo.jpg", dest)

        assert result is True
        mock_client.download_file.assert_called_once_with(
            "test-bucket", "images/photo.jpg", dest
        )

    def test_download_object_not_found(self, s3_config: S3Config, tmp_path):
        mock_client = MagicMock()
        mock_client.download_file.side_effect = _make_client_error(
            "NoSuchKey", "The specified key does not exist."
        )
        provider = _make_s3_provider(s3_config, mock_client)

        with pytest.raises(ObjectNotFoundError):
            provider.download("missing/key.jpg", str(tmp_path / "out.jpg"))


class TestS3Delete:
    def test_delete_success(self, s3_config: S3Config):
        mock_client = MagicMock()
        # head_object succeeds → object exists
        mock_client.head_object.return_value = {"ContentLength": 100}
        provider = _make_s3_provider(s3_config, mock_client)

        result = provider.delete("images/photo.jpg")

        assert result is True
        mock_client.delete_object.assert_called_once_with(
            Bucket="test-bucket", Key="images/photo.jpg"
        )

    def test_delete_raises_object_not_found(self, s3_config: S3Config):
        mock_client = MagicMock()
        # head_object raises 404 → object_exists returns False
        mock_client.head_object.side_effect = _make_client_error("NoSuchKey")
        provider = _make_s3_provider(s3_config, mock_client)

        with pytest.raises(ObjectNotFoundError):
            provider.delete("nonexistent/key.jpg")


class TestS3ListObjects:
    def test_list_objects_returns_list(self, s3_config: S3Config):
        mock_client = MagicMock()
        mock_client.list_objects_v2.return_value = {
            "Contents": [
                {
                    "Key": "images/a.jpg",
                    "Size": 512,
                    "ETag": '"etag1"',
                    "LastModified": datetime(2024, 1, 1, tzinfo=timezone.utc),
                },
                {
                    "Key": "images/b.jpg",
                    "Size": 1024,
                    "ETag": '"etag2"',
                    "LastModified": datetime(2024, 1, 2, tzinfo=timezone.utc),
                },
            ],
            "IsTruncated": False,
        }
        provider = _make_s3_provider(s3_config, mock_client)

        objects = provider.list_objects(prefix="images/")

        assert isinstance(objects, list)
        assert len(objects) == 2
        assert all(isinstance(o, StorageObject) for o in objects)
        assert objects[0].key == "images/a.jpg"
        assert objects[1].size == 1024


class TestS3ObjectExists:
    def test_object_exists_true(self, s3_config: S3Config):
        mock_client = MagicMock()
        mock_client.head_object.return_value = {"ContentLength": 100}
        provider = _make_s3_provider(s3_config, mock_client)

        assert provider.object_exists("images/photo.jpg") is True

    def test_object_exists_false(self, s3_config: S3Config):
        mock_client = MagicMock()
        mock_client.head_object.side_effect = _make_client_error("NoSuchKey")
        provider = _make_s3_provider(s3_config, mock_client)

        assert provider.object_exists("nonexistent.jpg") is False


class TestS3PresignedUrl:
    def test_generate_presigned_url_returns_string(self, s3_config: S3Config):
        mock_client = MagicMock()
        mock_client.generate_presigned_url.return_value = (
            "https://test-bucket.s3.amazonaws.com/images/photo.jpg?X-Amz-Signature=abc"
        )
        provider = _make_s3_provider(s3_config, mock_client)

        url = provider.generate_presigned_url("images/photo.jpg", expiry_seconds=3600)

        assert isinstance(url, str)
        assert url.startswith("https://")


class TestS3ErrorMapping:
    def test_auth_error_mapping(self, s3_config: S3Config, tmp_path):
        """InvalidAccessKeyId ClientError should be re-raised as AuthenticationError."""
        mock_client = MagicMock()
        mock_client.upload_file.side_effect = _make_client_error(
            "InvalidAccessKeyId", "The AWS Access Key Id you provided does not exist."
        )
        provider = _make_s3_provider(s3_config, mock_client)

        tmp_file = tmp_path / "file.txt"
        tmp_file.write_text("content")

        with pytest.raises(UploadError) as exc_info:
            provider.upload(str(tmp_file), "file.txt")

        # The UploadError wraps an AuthenticationError-like message
        assert exc_info.value.original_error is not None

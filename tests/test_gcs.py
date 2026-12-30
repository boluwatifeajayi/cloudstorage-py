"""
Unit tests for the GCSProvider.

All tests mock google.cloud.storage — no real GCP credentials or network
calls are made.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from cloudstorage.config import GCSConfig
from cloudstorage.exceptions import ObjectNotFoundError, UploadError
from cloudstorage.models import StorageObject, UploadResult
from cloudstorage.providers.gcs import GCSProvider


@pytest.fixture()
def gcs_config(tmp_path) -> GCSConfig:
    creds_file = tmp_path / "sa.json"
    creds_file.write_text(
        '{"type": "service_account", "project_id": "test-project"}'
    )
    return GCSConfig(
        credentials_path=str(creds_file),
        bucket_name="test-gcs-bucket",
        project_id="test-project",
    )


def _make_blob(
    name: str = "images/photo.jpg",
    size: int = 1024,
    content_type: str = "image/jpeg",
    etag: str = "etag-abc",
    metadata: dict | None = None,
) -> MagicMock:
    blob = MagicMock()
    blob.name = name
    blob.size = size
    blob.content_type = content_type
    blob.etag = etag
    blob.updated = datetime(2024, 6, 1, tzinfo=timezone.utc)
    blob.metadata = metadata or {}
    return blob


def _make_gcs_provider(config: GCSConfig, mock_bucket: MagicMock) -> GCSProvider:
    """
    Build a GCSProvider with google.cloud.storage entirely mocked out.
    We patch both the Client and the service_account.Credentials so no
    real credentials are read.
    """
    mock_gcs_client = MagicMock()
    mock_gcs_client.bucket.return_value = mock_bucket

    with (
        patch("google.cloud.storage.Client", return_value=mock_gcs_client),
        patch(
            "google.oauth2.service_account.Credentials.from_service_account_file",
            return_value=MagicMock(),
        ),
    ):
        from cloudstorage.providers.gcs import GCSProvider

        provider = GCSProvider(config)
        # Overwrite the internal GCS client with our mock so list_blobs also works.
        provider._gcs_client = mock_gcs_client
        provider._bucket = mock_bucket

    return provider


class TestGCSUpload:
    def test_upload_success(self, gcs_config: GCSConfig, tmp_path):
        mock_blob = _make_blob()
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        mock_bucket.get_blob.return_value = mock_blob

        provider = _make_gcs_provider(gcs_config, mock_bucket)

        tmp_file = tmp_path / "photo.jpg"
        tmp_file.write_bytes(b"fake image")

        result: UploadResult = provider.upload(str(tmp_file), "images/photo.jpg")

        assert result.success is True
        assert result.provider == "gcs"
        mock_blob.upload_from_filename.assert_called_once()

    def test_upload_raises_upload_error(self, gcs_config: GCSConfig, tmp_path):
        import google.api_core.exceptions as gac  # type: ignore[import-untyped]

        mock_blob = MagicMock()
        mock_blob.upload_from_filename.side_effect = gac.GoogleAPICallError("boom")
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob

        provider = _make_gcs_provider(gcs_config, mock_bucket)

        tmp_file = tmp_path / "fail.jpg"
        tmp_file.write_bytes(b"data")

        with pytest.raises(UploadError):
            provider.upload(str(tmp_file), "images/fail.jpg")


class TestGCSDownload:
    def test_download_success(self, gcs_config: GCSConfig, tmp_path):
        mock_blob = _make_blob()
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        dest = str(tmp_path / "out.jpg")
        result = provider.download("images/photo.jpg", dest)

        assert result is True
        mock_blob.download_to_filename.assert_called_once_with(dest)

    def test_download_not_found_raises_object_not_found_error(
        self, gcs_config: GCSConfig, tmp_path
    ):
        import google.api_core.exceptions as gac  # type: ignore[import-untyped]

        mock_blob = MagicMock()
        mock_blob.download_to_filename.side_effect = gac.NotFound("not found")
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        with pytest.raises(ObjectNotFoundError):
            provider.download("missing.jpg", str(tmp_path / "out.jpg"))


class TestGCSDelete:
    def test_delete_success(self, gcs_config: GCSConfig):
        mock_blob = _make_blob()
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        result = provider.delete("images/photo.jpg")

        assert result is True
        mock_blob.delete.assert_called_once()

    def test_delete_not_found_raises_error(self, gcs_config: GCSConfig):
        import google.api_core.exceptions as gac  # type: ignore[import-untyped]

        mock_blob = MagicMock()
        mock_blob.delete.side_effect = gac.NotFound("not found")
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        with pytest.raises(ObjectNotFoundError):
            provider.delete("missing.jpg")


class TestGCSListObjects:
    def test_list_objects(self, gcs_config: GCSConfig):
        blobs = [_make_blob("a.jpg"), _make_blob("b.jpg")]
        mock_bucket = MagicMock()
        mock_gcs_client = MagicMock()
        mock_gcs_client.list_blobs.return_value = iter(blobs)
        mock_gcs_client.bucket.return_value = mock_bucket

        provider = _make_gcs_provider(gcs_config, mock_bucket)
        provider._gcs_client = mock_gcs_client

        objects = provider.list_objects(prefix="images/")

        assert isinstance(objects, list)
        assert len(objects) == 2
        assert all(isinstance(o, StorageObject) for o in objects)


class TestGCSObjectExists:
    def test_object_exists_true(self, gcs_config: GCSConfig):
        mock_blob = MagicMock()
        mock_blob.exists.return_value = True
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        assert provider.object_exists("images/photo.jpg") is True

    def test_object_exists_false(self, gcs_config: GCSConfig):
        mock_blob = MagicMock()
        mock_blob.exists.return_value = False
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        assert provider.object_exists("missing.jpg") is False


class TestGCSPresignedUrl:
    def test_generate_signed_url_returns_string(self, gcs_config: GCSConfig):
        mock_blob = MagicMock()
        mock_blob.generate_signed_url.return_value = (
            "https://storage.googleapis.com/test-bucket/photo.jpg?X-Goog-Signature=xyz"
        )
        mock_bucket = MagicMock()
        mock_bucket.blob.return_value = mock_blob
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        url = provider.generate_presigned_url("images/photo.jpg", expiry_seconds=3600)

        assert isinstance(url, str)
        assert url.startswith("https://")


class TestGCSErrorMapping:
    def test_not_found_mapping_raises_object_not_found_error(
        self, gcs_config: GCSConfig
    ):
        mock_bucket = MagicMock()
        # get_blob returns None → ObjectNotFoundError
        mock_bucket.get_blob.return_value = None
        provider = _make_gcs_provider(gcs_config, mock_bucket)

        with pytest.raises(ObjectNotFoundError):
            provider.get_metadata("nonexistent.jpg")

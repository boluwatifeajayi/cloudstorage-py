# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2025-01-01

### Added

- Initial release of `cloudstorage-py`
- **AWS S3 provider** (`provider="s3"`) backed by `boto3`
  - Full CRUD: upload, download, delete, list, copy
  - Pre-signed URL generation with configurable expiry
  - `object_exists()` without raising exceptions
  - Automatic content-type detection via `mimetypes`
  - Structured error mapping (ClientError → custom exceptions)
- **Google Cloud Storage provider** (`provider="gcs"`) backed by `google-cloud-storage`
  - Full CRUD: upload, download, delete, list, copy
  - v4 signed URL generation
  - Service-account JSON key authentication
  - GCS-specific error mapping
- **Cloudflare R2 provider** (`provider="r2"`) using S3-compatible API
  - Full CRUD: upload, download, delete, list, copy
  - Pre-signed URL generation pointed at R2 endpoint
  - Independent implementation (not a subclass of S3Provider)
- **`StorageClient`** — unified entry point
  - `switch_provider()` for zero-downtime provider switching at runtime
  - `batch_upload()` with per-file error handling and `BatchResult`
  - `batch_delete()` returning `Dict[str, bool]`
- **Data models** with full type hints
  - `StorageObject` with `to_dict()` (datetime → ISO string)
  - `UploadResult`
  - `BatchResult`
- **Custom exceptions** with actionable messages and HTTP-style status codes
  - `CloudStorageError`, `ProviderNotSupportedError`, `ObjectNotFoundError`
  - `UploadError`, `DownloadError`, `AuthenticationError`
  - `BucketNotFoundError`, `PermissionError`
- **Config loaders** reading from environment variables with clear error messages
  - `load_s3_config()`, `load_gcs_config()`, `load_r2_config()`
  - Pre-built config dataclasses: `S3Config`, `GCSConfig`, `R2Config`
- **Lazy imports**: provider-specific SDKs imported only when the provider is used,
  so the package works with only the optional dependencies you install
- **Comprehensive test suite** (pytest, all mocked — no cloud credentials required)
  - `test_s3.py`, `test_gcs.py`, `test_r2.py`, `test_client.py`
  - Covers upload, download, delete, list, metadata, presigned URL, error mapping,
    batch operations, provider switching, and delegation
- **Example scripts**
  - `basic_usage.py` — full object lifecycle
  - `switch_provider.py` — headline provider-switching demo
  - `batch_operations.py` — batch upload and delete
- PyPI-publishable packaging (`pyproject.toml`, `setup.cfg`)
- Optional dependency groups: `[s3]`, `[gcs]`, `[r2]`, `[all]`, `[dev]`
- MIT License

"""
Custom exceptions for the cloudstorage-py SDK.
"""
from __future__ import annotations


class CloudStorageError(Exception):
    """Base exception for all cloudstorage-py errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        self.message = message
        self.status_code = status_code
        self.name = self.__class__.__name__
        super().__init__(message)

    def __str__(self) -> str:
        return self.message


class ProviderNotSupportedError(CloudStorageError):
    """Raised when an unsupported provider string is passed."""

    def __init__(self, name: str) -> None:
        message = (
            f"Provider '{name}' is not supported. "
            "Choose from: s3, gcs, r2"
        )
        super().__init__(message, status_code=400)


class ObjectNotFoundError(CloudStorageError):
    """Raised when a requested object does not exist in the bucket."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404)


class UploadError(CloudStorageError):
    """Raised when an upload operation fails."""

    def __init__(self, message: str, original_error: Exception) -> None:
        self.original_error = original_error
        super().__init__(message, status_code=500)


class DownloadError(CloudStorageError):
    """Raised when a download operation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


class AuthenticationError(CloudStorageError):
    """
    Raised when credentials are missing, invalid, or insufficient.
    The message should tell the user exactly which credential is missing.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=401)


class BucketNotFoundError(CloudStorageError):
    """Raised when the specified bucket does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404)


class PermissionError(CloudStorageError):
    """Raised when the authenticated user lacks permission for the operation."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=403)

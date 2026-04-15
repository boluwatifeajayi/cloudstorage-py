"""
Configuration dataclasses and environment-variable loaders for each provider.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from cloudstorage.exceptions import AuthenticationError


@dataclass
class S3Config:
    """Configuration for the AWS S3 provider."""

    access_key_id: str
    secret_access_key: str
    region: str
    bucket_name: str


@dataclass
class GCSConfig:
    """Configuration for the Google Cloud Storage provider."""

    credentials_path: str
    bucket_name: str
    project_id: str


@dataclass
class R2Config:
    """Configuration for the Cloudflare R2 provider."""

    access_key_id: str
    secret_access_key: str
    account_id: str
    bucket_name: str

    @property
    def endpoint_url(self) -> str:
        """Return the R2-compatible S3 endpoint URL for this account."""
        return f"https://{self.account_id}.r2.cloudflarestorage.com"


def load_s3_config() -> S3Config:
    """
    Build an S3Config from environment variables.

    Required variables:
        AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, AWS_BUCKET_NAME

    Raises:
        AuthenticationError: if any required variable is absent.
    """
    required = {
        "AWS_ACCESS_KEY_ID": os.environ.get("AWS_ACCESS_KEY_ID"),
        "AWS_SECRET_ACCESS_KEY": os.environ.get("AWS_SECRET_ACCESS_KEY"),
        "AWS_REGION": os.environ.get("AWS_REGION"),
        "AWS_BUCKET_NAME": os.environ.get("AWS_BUCKET_NAME"),
    }
    for var, value in required.items():
        if not value:
            raise AuthenticationError(
                f"Missing required environment variable '{var}'. "
                "Set it before creating an S3 client."
            )

    return S3Config(
        access_key_id=required["AWS_ACCESS_KEY_ID"],  # type: ignore[arg-type]
        secret_access_key=required["AWS_SECRET_ACCESS_KEY"],  # type: ignore[arg-type]
        region=required["AWS_REGION"],  # type: ignore[arg-type]
        bucket_name=required["AWS_BUCKET_NAME"],  # type: ignore[arg-type]
    )


def load_gcs_config() -> GCSConfig:
    """
    Build a GCSConfig from environment variables.

    Required variables:
        GOOGLE_APPLICATION_CREDENTIALS, GCS_BUCKET_NAME, GCS_PROJECT_ID

    Raises:
        AuthenticationError: if any required variable is absent.
    """
    required = {
        "GOOGLE_APPLICATION_CREDENTIALS": os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"),
        "GCS_BUCKET_NAME": os.environ.get("GCS_BUCKET_NAME"),
        "GCS_PROJECT_ID": os.environ.get("GCS_PROJECT_ID"),
    }
    for var, value in required.items():
        if not value:
            raise AuthenticationError(
                f"Missing required environment variable '{var}'. "
                "Set it before creating a GCS client."
            )

    return GCSConfig(
        credentials_path=required["GOOGLE_APPLICATION_CREDENTIALS"],  # type: ignore[arg-type]
        bucket_name=required["GCS_BUCKET_NAME"],  # type: ignore[arg-type]
        project_id=required["GCS_PROJECT_ID"],  # type: ignore[arg-type]
    )


def load_r2_config() -> R2Config:
    """
    Build an R2Config from environment variables.

    Required variables:
        R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET_NAME

    Raises:
        AuthenticationError: if any required variable is absent.
    """
    required = {
        "R2_ACCESS_KEY_ID": os.environ.get("R2_ACCESS_KEY_ID"),
        "R2_SECRET_ACCESS_KEY": os.environ.get("R2_SECRET_ACCESS_KEY"),
        "R2_ACCOUNT_ID": os.environ.get("R2_ACCOUNT_ID"),
        "R2_BUCKET_NAME": os.environ.get("R2_BUCKET_NAME"),
    }
    for var, value in required.items():
        if not value:
            raise AuthenticationError(
                f"Missing required environment variable '{var}'. "
                "Set it before creating an R2 client."
            )

    return R2Config(
        access_key_id=required["R2_ACCESS_KEY_ID"],  # type: ignore[arg-type]
        secret_access_key=required["R2_SECRET_ACCESS_KEY"],  # type: ignore[arg-type]
        account_id=required["R2_ACCOUNT_ID"],  # type: ignore[arg-type]
        bucket_name=required["R2_BUCKET_NAME"],  # type: ignore[arg-type]
    )

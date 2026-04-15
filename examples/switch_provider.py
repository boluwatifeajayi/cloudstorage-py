"""
Provider-switching example — the headline feature of cloudstorage-py.

This example shows that identical application code runs against all three
providers by changing a single string.  Your business logic never needs to
know which cloud is underneath.

Before running, set the environment variables for whichever providers you
want to test:

    AWS S3:
        AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, AWS_BUCKET_NAME

    Google Cloud Storage:
        GOOGLE_APPLICATION_CREDENTIALS, GCS_BUCKET_NAME, GCS_PROJECT_ID

    Cloudflare R2:
        R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET_NAME

Run:
    python examples/switch_provider.py
"""
from __future__ import annotations

import os
import tempfile
from typing import Optional

from cloudstorage import StorageClient, CloudStorageError


# ---------------------------------------------------------------------------
# Your application code — this function never changes regardless of provider
# ---------------------------------------------------------------------------

def upload_user_avatar(
    client: StorageClient,
    file_path: str,
    user_id: str,
) -> Optional[str]:
    """
    Upload a user avatar and return a pre-signed URL.

    This function is completely provider-agnostic.  It works identically
    whether the client points to S3, GCS, or R2.
    """
    remote_key = f"avatars/{user_id}.jpg"

    try:
        result = client.upload(
            local_path=file_path,
            remote_path=remote_key,
            metadata={"user_id": user_id, "resource_type": "avatar"},
            content_type="image/jpeg",
        )
        print(
            f"  [{client.provider_name.upper()}] Uploaded '{result.key}' "
            f"in {result.duration_ms:.1f} ms  (size: {result.object.size} bytes)"
        )

        url = client.generate_presigned_url(remote_key, expiry_seconds=3600)
        print(f"  [{client.provider_name.upper()}] Pre-signed URL: {url[:70]}...")
        return url

    except CloudStorageError as exc:
        print(f"  [{client.provider_name.upper()}] Error: {exc}")
        return None


# ---------------------------------------------------------------------------
# Provider setup — only these lines change between providers
# ---------------------------------------------------------------------------

def _try_make_client(provider: str) -> Optional[StorageClient]:
    """Return a configured StorageClient, or None if credentials are not set."""
    try:
        return StorageClient(provider=provider)
    except CloudStorageError as exc:
        print(f"  Skipping {provider}: {exc}")
        return None


def main() -> None:
    # Create a small fake JPEG so the example can run without a real image.
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as fh:
        # Minimal valid JPEG header bytes
        fh.write(bytes([0xFF, 0xD8, 0xFF, 0xD9]))
        avatar_path = fh.name

    try:
        # ----------------------------------------------------------------
        # Three providers — one string changes, zero application-code changes
        # ----------------------------------------------------------------
        print("\n=== Running the same upload function across all three providers ===\n")

        s3_client  = _try_make_client("s3")
        gcs_client = _try_make_client("gcs")
        r2_client  = _try_make_client("r2")

        for client in [s3_client, gcs_client, r2_client]:
            if client is not None:
                upload_user_avatar(client, avatar_path, user_id="user_123")

        # ----------------------------------------------------------------
        # Runtime provider switching — no new client object needed
        # ----------------------------------------------------------------
        print("\n=== Runtime provider switching ===\n")

        client = _try_make_client("s3")
        if client is None:
            print("  S3 credentials not set — skipping runtime switch demo.")
        else:
            print(f"  Current provider : {client.provider_name}")
            upload_user_avatar(client, avatar_path, user_id="switch_demo")

            # Switch to R2 — same client object, new provider underneath
            try:
                client.switch_provider("r2")
                print(f"  Current provider : {client.provider_name}")
                upload_user_avatar(client, avatar_path, user_id="switch_demo")
            except CloudStorageError as exc:
                print(f"  Could not switch to R2: {exc}")

        print("\nDone.")

    finally:
        if os.path.exists(avatar_path):
            os.unlink(avatar_path)


if __name__ == "__main__":
    main()

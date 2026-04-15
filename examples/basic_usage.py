"""
Basic usage example for cloudstorage-py.

This script demonstrates the full lifecycle of a storage object:
upload → list → get metadata → presigned URL → download → delete.

Before running, set these environment variables:
    AWS_ACCESS_KEY_ID=<your-key>
    AWS_SECRET_ACCESS_KEY=<your-secret>
    AWS_REGION=us-east-1
    AWS_BUCKET_NAME=<your-bucket>

Then run:
    python examples/basic_usage.py
"""
from __future__ import annotations

import os
import tempfile

from cloudstorage import (
    StorageClient,
    CloudStorageError,
    ObjectNotFoundError,
)


def main() -> None:
    # ----------------------------------------------------------------
    # 1. Create a client — credentials come from environment variables
    # ----------------------------------------------------------------
    print("Creating StorageClient for S3 ...")
    client = StorageClient(provider="s3")
    print(f"Provider: {client.provider_name}\n")

    # ----------------------------------------------------------------
    # 2. Create a temporary local file to upload
    # ----------------------------------------------------------------
    with tempfile.NamedTemporaryFile(
        suffix=".txt", delete=False, mode="w"
    ) as fh:
        fh.write("Hello from cloudstorage-py!\n")
        local_path = fh.name

    remote_key = "examples/hello.txt"

    try:
        # ------------------------------------------------------------
        # 3. Upload
        # ------------------------------------------------------------
        print(f"Uploading '{local_path}' → '{remote_key}' ...")
        result = client.upload(
            local_path=local_path,
            remote_path=remote_key,
            metadata={"source": "basic_usage_example"},
            content_type="text/plain",
        )
        print(f"  success      : {result.success}")
        print(f"  key          : {result.key}")
        print(f"  provider     : {result.provider}")
        print(f"  duration_ms  : {result.duration_ms:.1f} ms")
        print(f"  size (bytes) : {result.object.size}")
        print(f"  etag         : {result.object.etag}\n")

        # ------------------------------------------------------------
        # 4. List objects
        # ------------------------------------------------------------
        print("Listing objects with prefix 'examples/' ...")
        objects = client.list_objects(prefix="examples/", max_results=10)
        for obj in objects:
            print(f"  {obj.key}  ({obj.size} bytes)")
        print()

        # ------------------------------------------------------------
        # 5. Get metadata
        # ------------------------------------------------------------
        print(f"Getting metadata for '{remote_key}' ...")
        meta = client.get_metadata(remote_key)
        print(f"  content_type : {meta.content_type}")
        print(f"  metadata     : {meta.metadata}")
        print(f"  last_modified: {meta.last_modified.isoformat()}\n")

        # ------------------------------------------------------------
        # 6. Generate a pre-signed URL
        # ------------------------------------------------------------
        print("Generating pre-signed URL (valid for 1 hour) ...")
        url = client.generate_presigned_url(remote_key, expiry_seconds=3600)
        print(f"  URL: {url[:80]}...\n")

        # ------------------------------------------------------------
        # 7. Download the file back
        # ------------------------------------------------------------
        download_path = local_path + ".downloaded"
        print(f"Downloading '{remote_key}' → '{download_path}' ...")
        client.download(remote_key, download_path)
        with open(download_path) as fh:
            print(f"  Content: {fh.read().strip()}\n")

        # ------------------------------------------------------------
        # 8. Delete the object
        # ------------------------------------------------------------
        print(f"Deleting '{remote_key}' ...")
        client.delete(remote_key)
        print("  Deleted successfully.\n")

        exists = client.object_exists(remote_key)
        print(f"  Object exists after deletion: {exists}\n")

    except ObjectNotFoundError as exc:
        print(f"[ObjectNotFoundError] {exc}")
    except CloudStorageError as exc:
        print(f"[CloudStorageError] {exc}")
    finally:
        # Clean up local temp files
        for path in [local_path, local_path + ".downloaded"]:
            if os.path.exists(path):
                os.unlink(path)

    print("Done.")


if __name__ == "__main__":
    main()

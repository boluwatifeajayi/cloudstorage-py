"""
Batch operations example for cloudstorage-py.

Demonstrates batch_upload (a folder of files) and batch_delete.

Before running, set your provider's environment variables:
    AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, AWS_BUCKET_NAME

Run:
    python examples/batch_operations.py
"""
from __future__ import annotations

import os
import tempfile

from cloudstorage import StorageClient, BatchResult, CloudStorageError


def print_batch_summary(result: BatchResult) -> None:
    print(f"\n  Total    : {result.total}")
    print(f"  Succeeded: {result.succeeded}")
    print(f"  Failed   : {result.failed}")
    print(f"  Duration : {result.duration_ms:.1f} ms")

    for r in result.results:
        status = "OK" if r.success else "FAIL"
        detail = f"  [{status}] {r.key}"
        if not r.success:
            detail += f"  — {r.error}"
        else:
            detail += f"  ({r.object.size} bytes, {r.duration_ms:.1f} ms)"
        print(detail)


def main() -> None:
    # ----------------------------------------------------------------
    # Prepare a temporary folder with several small files
    # ----------------------------------------------------------------
    tmp_dir = tempfile.mkdtemp()
    file_paths: list[str] = []

    try:
        for name, content in [
            ("report_q1.csv", "date,revenue\n2024-01-01,1000\n"),
            ("report_q2.csv", "date,revenue\n2024-04-01,1200\n"),
            ("report_q3.csv", "date,revenue\n2024-07-01,1100\n"),
            ("readme.txt", "Quarterly revenue reports.\n"),
        ]:
            path = os.path.join(tmp_dir, name)
            with open(path, "w") as fh:
                fh.write(content)
            file_paths.append(path)

        # ----------------------------------------------------------------
        # Create client
        # ----------------------------------------------------------------
        print("Creating StorageClient for S3 ...")
        try:
            client = StorageClient(provider="s3")
        except CloudStorageError as exc:
            print(f"Could not initialise client: {exc}")
            return

        # ----------------------------------------------------------------
        # Batch upload
        # ----------------------------------------------------------------
        print(f"\nBatch uploading {len(file_paths)} files with prefix 'reports/2024/' ...")
        upload_result: BatchResult = client.batch_upload(
            file_paths=file_paths,
            prefix="reports/2024/",
            metadata={"source": "batch_example", "year": "2024"},
        )
        print_batch_summary(upload_result)

        # ----------------------------------------------------------------
        # List what was uploaded
        # ----------------------------------------------------------------
        print("\nObjects now in bucket under 'reports/2024/':")
        objects = client.list_objects(prefix="reports/2024/", max_results=20)
        for obj in objects:
            print(f"  {obj.key}  ({obj.size} bytes)")

        # ----------------------------------------------------------------
        # Batch delete
        # ----------------------------------------------------------------
        remote_keys = [r.key for r in upload_result.results if r.success]
        print(f"\nBatch deleting {len(remote_keys)} objects ...")
        delete_results = client.batch_delete(remote_keys)

        for key, success in delete_results.items():
            status = "deleted" if success else "FAILED"
            print(f"  {key}: {status}")

        # Verify
        remaining = client.list_objects(prefix="reports/2024/", max_results=20)
        print(f"\nObjects remaining after deletion: {len(remaining)}")

    except CloudStorageError as exc:
        print(f"\n[CloudStorageError] {exc}")
    finally:
        # Clean up temp files
        for path in file_paths:
            if os.path.exists(path):
                os.unlink(path)
        if os.path.exists(tmp_dir):
            os.rmdir(tmp_dir)

    print("\nDone.")


if __name__ == "__main__":
    main()

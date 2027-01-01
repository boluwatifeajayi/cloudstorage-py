# cloudstorage-py

**Unified Python SDK for AWS S3, Google Cloud Storage, and Cloudflare R2**

[![Tests](https://github.com/boluwatifeajayi/cloudstorage-py/actions/workflows/tests.yml/badge.svg)](https://github.com/boluwatifeajayi/cloudstorage-py/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Providers](https://img.shields.io/badge/providers-S3%20%7C%20GCS%20%7C%20R2-blue.svg)](#supported-providers)

---

## The problem

Every cloud provider ships a different SDK, uses different method names, throws different exceptions, and requires different configuration. Switching providers means rewriting storage code throughout your entire application — sometimes hundreds of call sites.

**cloudstorage-py gives you one consistent interface. Swap providers by changing a single string.**

```python
from cloudstorage import StorageClient

# Works identically across all three providers
client = StorageClient(provider="s3")
result = client.upload("photo.jpg", "images/photo.jpg")
url    = client.generate_presigned_url("images/photo.jpg")
objs   = client.list_objects(prefix="images/")

# Switch provider — zero application-code changes
client.switch_provider("r2")
result = client.upload("photo.jpg", "images/photo.jpg")   # same line, new provider
```

---

## Installation

Not on PyPI yet, so install it from GitHub:

```bash
# All providers
pip install "cloudstorage-py[all] @ git+https://github.com/boluwatifeajayi/cloudstorage-py"

# Just AWS S3
pip install "cloudstorage-py[s3] @ git+https://github.com/boluwatifeajayi/cloudstorage-py"

# Just Google Cloud Storage
pip install "cloudstorage-py[gcs] @ git+https://github.com/boluwatifeajayi/cloudstorage-py"

# Just Cloudflare R2
pip install "cloudstorage-py[r2] @ git+https://github.com/boluwatifeajayi/cloudstorage-py"
```

---

## Supported providers

| Provider | Install extra | Environment variables |
|---|---|---|
| AWS S3 | `[s3]` | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `AWS_BUCKET_NAME` |
| Google Cloud Storage | `[gcs]` | `GOOGLE_APPLICATION_CREDENTIALS`, `GCS_BUCKET_NAME`, `GCS_PROJECT_ID` |
| Cloudflare R2 | `[r2]` | `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID`, `R2_BUCKET_NAME` |

---

## Environment variables

### AWS S3

| Variable | Description | Where to find it |
|---|---|---|
| `AWS_ACCESS_KEY_ID` | IAM user access key ID | AWS Console → IAM → Users → Security credentials |
| `AWS_SECRET_ACCESS_KEY` | IAM user secret access key | Shown once when you create the access key |
| `AWS_REGION` | Bucket region (e.g. `us-east-1`) | S3 → Bucket → Properties |
| `AWS_BUCKET_NAME` | Name of your S3 bucket | S3 bucket list |

### Google Cloud Storage

| Variable | Description | Where to find it |
|---|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS` | Absolute path to service account JSON key | GCP Console → IAM → Service Accounts → Keys |
| `GCS_BUCKET_NAME` | Name of your GCS bucket | Cloud Storage → Buckets |
| `GCS_PROJECT_ID` | GCP project ID | GCP Console → Project selector |

### Cloudflare R2

| Variable | Description | Where to find it |
|---|---|---|
| `R2_ACCESS_KEY_ID` | R2 API token access key | Cloudflare Dashboard → R2 → Manage API tokens |
| `R2_SECRET_ACCESS_KEY` | R2 API token secret | Shown once when you create the token |
| `R2_ACCOUNT_ID` | Cloudflare account ID | Cloudflare Dashboard → right sidebar |
| `R2_BUCKET_NAME` | Name of your R2 bucket | Cloudflare Dashboard → R2 → Buckets |

---

## Quick start

### Upload, list, download, delete

```python
from cloudstorage import StorageClient

client = StorageClient(provider="s3")   # reads from environment variables

# Upload
result = client.upload(
    local_path="report.pdf",
    remote_path="reports/2024/report.pdf",
    metadata={"author": "alice", "year": "2024"},
)
print(f"Uploaded in {result.duration_ms:.0f} ms  etag={result.object.etag}")

# List
for obj in client.list_objects(prefix="reports/2024/"):
    print(obj.key, obj.size)

# Presigned URL
url = client.generate_presigned_url("reports/2024/report.pdf", expiry_seconds=3600)
print(url)

# Download
client.download("reports/2024/report.pdf", "/tmp/report.pdf")

# Delete
client.delete("reports/2024/report.pdf")
```

### Switch provider with one line

```python
from cloudstorage import StorageClient

def upload_user_avatar(client: StorageClient, file_path: str, user_id: str) -> str:
    result = client.upload(
        local_path=file_path,
        remote_path=f"avatars/{user_id}.jpg",
        metadata={"user_id": user_id},
    )
    return client.generate_presigned_url(f"avatars/{user_id}.jpg")

# Only this line changes between providers
s3_client  = StorageClient(provider="s3")
gcs_client = StorageClient(provider="gcs")
r2_client  = StorageClient(provider="r2")

# Same function — three providers
upload_user_avatar(s3_client,  "avatar.jpg", "user_123")
upload_user_avatar(gcs_client, "avatar.jpg", "user_123")
upload_user_avatar(r2_client,  "avatar.jpg", "user_123")

# Runtime switching — no new object needed
client = StorageClient(provider="s3")
client.switch_provider("r2")
client.upload("file.pdf", "docs/file.pdf")   # now on R2
```

---

## API reference

### `StorageClient`

```python
StorageClient(provider: str, config=None)
```

`provider` must be one of `"s3"`, `"gcs"`, or `"r2"`.  
`config` accepts a pre-built `S3Config`, `GCSConfig`, or `R2Config`; omit it to read from environment variables.

| Method | Signature | Returns | Description |
|---|---|---|---|
| `upload` | `(local_path, remote_path, metadata=None, content_type=None)` | `UploadResult` | Upload a local file to the bucket |
| `download` | `(remote_path, local_path)` | `bool` | Download an object to a local path |
| `delete` | `(remote_path)` | `bool` | Delete an object |
| `list_objects` | `(prefix=None, max_results=100)` | `List[StorageObject]` | List objects, optionally filtered by prefix |
| `get_metadata` | `(remote_path)` | `StorageObject` | Fetch metadata without downloading the body |
| `generate_presigned_url` | `(remote_path, expiry_seconds=3600)` | `str` | Generate a time-limited direct-access URL |
| `object_exists` | `(remote_path)` | `bool` | Check existence without raising |
| `copy` | `(source_path, destination_path)` | `StorageObject` | Copy an object within the same bucket |
| `switch_provider` | `(new_provider, config=None)` | `None` | Switch provider at runtime |
| `batch_upload` | `(file_paths, prefix="", metadata=None)` | `BatchResult` | Upload multiple files |
| `batch_delete` | `(remote_paths)` | `Dict[str, bool]` | Delete multiple objects |

---

## Data models

### `StorageObject`

```python
@dataclass
class StorageObject:
    key:           str
    size:          int               # bytes
    last_modified: datetime
    content_type:  str
    metadata:      Dict[str, str]
    provider:      str               # "s3" | "gcs" | "r2"
    etag:          Optional[str]
    presigned_url: Optional[str]

    def to_dict(self) -> Dict[str, Any]: ...   # datetime → ISO string
```

### `UploadResult`

```python
@dataclass
class UploadResult:
    success:     bool
    key:         str
    provider:    str
    duration_ms: float
    object:      StorageObject
    error:       Optional[str]
```

### `BatchResult`

```python
@dataclass
class BatchResult:
    total:       int
    succeeded:   int
    failed:      int
    results:     List[UploadResult]
    duration_ms: float
```

---

## Provider configuration

### AWS S3

1. Sign in to the [AWS Console](https://console.aws.amazon.com/).
2. Go to **IAM → Users → Add user**.
3. Attach the `AmazonS3FullAccess` policy (or a scoped policy for your bucket).
4. Go to **Security credentials → Access keys → Create access key**.
5. Copy the **Access key ID** and **Secret access key**.
6. Create or find your bucket in **S3** and note the **region** (e.g. `us-east-1`).

```bash
export AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
export AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
export AWS_REGION=us-east-1
export AWS_BUCKET_NAME=my-bucket
```

### Google Cloud Storage

1. Go to the [GCP Console](https://console.cloud.google.com/).
2. Navigate to **IAM & Admin → Service Accounts → Create Service Account**.
3. Grant the **Storage Object Admin** role.
4. Click the service account → **Keys → Add Key → JSON**.
5. Download the JSON file — store it securely on your filesystem.

```bash
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service_account.json
export GCS_BUCKET_NAME=my-gcs-bucket
export GCS_PROJECT_ID=my-gcp-project
```

### Cloudflare R2

1. Log in to the [Cloudflare Dashboard](https://dash.cloudflare.com/).
2. Your **Account ID** is shown in the right sidebar on the home page.
3. Navigate to **R2 → Manage R2 API tokens → Create API token**.
4. Choose **Edit** permissions, scope it to your bucket, and click **Create API token**.
5. Copy the **Access Key ID** and **Secret Access Key** (shown only once).
6. Create your bucket under **R2 → Create bucket**.

```bash
export R2_ACCESS_KEY_ID=your-r2-access-key-id
export R2_SECRET_ACCESS_KEY=your-r2-secret-access-key
export R2_ACCOUNT_ID=abcdef1234567890abcdef1234567890
export R2_BUCKET_NAME=my-r2-bucket
```

> **Note on presigned URLs for R2:** For presigned URLs to be publicly accessible, your R2 bucket must have public access enabled or use a custom domain. See the [Cloudflare R2 public buckets documentation](https://developers.cloudflare.com/r2/buckets/public-buckets/).

---

## Error handling

```python
from cloudstorage import (
    StorageClient,
    CloudStorageError,
    ProviderNotSupportedError,
    ObjectNotFoundError,
    UploadError,
    DownloadError,
    AuthenticationError,
    BucketNotFoundError,
)
from cloudstorage.exceptions import PermissionError as CloudPermissionError

client = StorageClient(provider="s3")

try:
    client.upload("photo.jpg", "images/photo.jpg")
except AuthenticationError as exc:
    # Missing or invalid credentials — exc.message names the missing variable
    print(f"Auth failed: {exc}")
except BucketNotFoundError as exc:
    # Bucket doesn't exist (status_code=404)
    print(f"Bucket not found: {exc}")
except CloudPermissionError as exc:
    # IAM/ACL denied the operation (status_code=403)
    print(f"Permission denied: {exc}")
except UploadError as exc:
    # Upload failed — original boto3/GCS error attached as exc.original_error
    print(f"Upload failed: {exc}  (caused by: {exc.original_error})")
except ObjectNotFoundError as exc:
    # Key does not exist (status_code=404)
    print(f"Not found: {exc}")
except ProviderNotSupportedError as exc:
    # Invalid provider string (status_code=400)
    print(f"Bad provider: {exc}")
except CloudStorageError as exc:
    # Catch-all for any other SDK error
    print(f"Storage error [{exc.status_code}]: {exc}")
```

---

## Batch operations

```python
from cloudstorage import StorageClient, BatchResult

client = StorageClient(provider="r2")

# Batch upload a folder of files
result: BatchResult = client.batch_upload(
    file_paths=["q1.csv", "q2.csv", "q3.csv"],
    prefix="reports/2024/",
    metadata={"year": "2024"},
)

print(f"Uploaded {result.succeeded}/{result.total} files in {result.duration_ms:.0f} ms")
for r in result.results:
    if r.success:
        print(f"  OK   {r.key}  ({r.object.size} bytes)")
    else:
        print(f"  FAIL {r.key}  — {r.error}")

# Batch delete
outcomes = client.batch_delete(["reports/2024/q1.csv", "reports/2024/q2.csv"])
for key, ok in outcomes.items():
    print(f"  {'deleted' if ok else 'FAILED'}: {key}")
```

---

## Publishing to PyPI

```bash
# Install build tools
pip install build twine

# Build the distribution
python -m build
# Produces: dist/cloudstorage_py-1.0.0-py3-none-any.whl
#           dist/cloudstorage-py-1.0.0.tar.gz

# Upload to TestPyPI first (recommended)
twine upload --repository testpypi dist/*

# Upload to PyPI
twine upload dist/*
```

You will be prompted for your PyPI API token.  
Generate one at [pypi.org/manage/account/token](https://pypi.org/manage/account/token/).

---

## Running tests

```bash
pip install -e ".[dev]"
pytest
```

All tests mock cloud provider SDKs — no real credentials are required.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Make changes and add tests
4. Run `pytest` and ensure all tests pass
5. Open a pull request

---

## License

[MIT](LICENSE) — Copyright © 2025 boluwatifeajayi

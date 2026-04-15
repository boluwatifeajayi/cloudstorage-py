"""
Data models for the cloudstorage-py SDK.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class StorageObject:
    """Represents a single object (file) stored in a cloud bucket."""

    key: str
    size: int
    last_modified: datetime
    content_type: str
    metadata: Dict[str, str]
    provider: str
    etag: Optional[str] = None
    presigned_url: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return all fields as a dictionary with datetime serialised to ISO format string."""
        return {
            "key": self.key,
            "size": self.size,
            "last_modified": self.last_modified.isoformat() if self.last_modified else None,
            "content_type": self.content_type,
            "metadata": self.metadata,
            "provider": self.provider,
            "etag": self.etag,
            "presigned_url": self.presigned_url,
        }


@dataclass
class UploadResult:
    """Result of a single upload operation."""

    success: bool
    key: str
    provider: str
    duration_ms: float
    object: StorageObject
    error: Optional[str] = None


@dataclass
class BatchResult:
    """Aggregated result of a batch upload or delete operation."""

    total: int
    succeeded: int
    failed: int
    results: List[UploadResult]
    duration_ms: float

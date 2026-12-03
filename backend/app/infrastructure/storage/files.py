"""Archiviazione file su filesystem con indirizzamento per hash (immutabile)."""
from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class FileStorage(Protocol):
    def save(self, data: bytes, filename: str) -> tuple[str, str]: ...
    def read(self, key: str) -> bytes: ...
    def path(self, key: str) -> Path: ...


class LocalFileStorage:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or get_settings().storage_path
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, filename: str) -> tuple[str, str]:
        """Restituisce (storage_key, sha256). I file non vengono mai sovrascritti."""
        sha = hashlib.sha256(data).hexdigest()
        suffix = Path(filename).suffix.lower()[:10]
        key = f"{sha[:2]}/{sha[2:4]}/{uuid.uuid4().hex}{suffix}"
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key, sha

    def read(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("Percorso non valido")
        return p

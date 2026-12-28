"""Where cloud-engine runs live: the local runs/ folder, or a private Vercel Blob store when deployed.

Keys look like  runs/<id>/meta.json  and  runs/<id>/steps/<step>.json.
Vercel Blob is used when BLOB_READ_WRITE_TOKEN is set (Vercel adds it when you connect a Blob store).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LocalStore:
    kind = "local"

    def __init__(self, root: Path):
        self.root = root

    def _p(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("bad key")
        return p

    def put(self, key: str, data: bytes):
        p = self._p(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, p)

    def get(self, key: str) -> bytes | None:
        p = self._p(key)
        try:
            return p.read_bytes() if p.is_file() else None
        except PermissionError:
            return None

    def list(self, prefix: str) -> list[str]:
        base = self._p(prefix.rstrip("/"))
        if not base.exists():
            return []
        return sorted(str(f.relative_to(self.root)).replace("\\", "/") for f in base.rglob("*")
                      if f.is_file() and not f.name.endswith(".tmp"))


class BlobStore:
    kind = "blob"

    def __init__(self, token: str):
        from vercel.blob import sync as blob   # only needed when deployed
        self.blob = blob
        self.token = token

    def put(self, key: str, data: bytes):
        self.blob.put_blob(key, data, access="private", allow_overwrite=True, content_type="application/json")

    def get(self, key: str) -> bytes | None:
        try:
            return self.blob.get_blob(key, access="private").body
        except self.blob.BlobNotFoundError:
            return None

    def list(self, prefix: str) -> list[str]:
        return sorted(item.pathname for item in self.blob.query_blobs(prefix=prefix))


def get_json(store, key: str):
    raw = store.get(key)
    return json.loads(raw) if raw else None


def put_json(store, key: str, value):
    store.put(key, json.dumps(value, ensure_ascii=False).encode("utf-8"))


def get_store():
    token = os.environ.get("BLOB_READ_WRITE_TOKEN")
    return BlobStore(token) if token else LocalStore(ROOT)

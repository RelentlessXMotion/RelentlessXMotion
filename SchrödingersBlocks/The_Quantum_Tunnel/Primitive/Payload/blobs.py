from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

from .types import BlobReference


class BlobStore:
    """Content-addressed in-memory storage for immutable binary content."""

    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}

    def put(self, data: bytes) -> BlobReference:
        if not isinstance(data, bytes):
            raise TypeError("blob content must be bytes")
        digest = hashlib.sha256(data).hexdigest()
        stored = self._blobs.setdefault(digest, data)
        if stored != data:
            raise RuntimeError("SHA-256 collision detected in BlobStore")
        return BlobReference(digest, len(data))

    def get(self, reference: BlobReference) -> bytes:
        if not isinstance(reference, BlobReference):
            raise TypeError("BlobStore.get requires a BlobReference")
        try:
            data = self._blobs[reference.digest]
        except KeyError as error:
            raise LookupError(
                f"blob {reference.digest!r} is not present in this BlobStore"
            ) from error
        if (
            len(data) != reference.byte_length
            or hashlib.sha256(data).hexdigest() != reference.digest
        ):
            raise ValueError("stored blob does not match its reference")
        return data

    def __len__(self) -> int:
        return len(self._blobs)


class DiskBlobStore(BlobStore):
    """Durable content-addressed blob storage in a host-controlled directory."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        if not isinstance(root, (str, os.PathLike)):
            raise TypeError("disk blob store root must be a path")
        self.root = Path(root).expanduser().resolve()
        if self.root.exists() and not self.root.is_dir():
            raise NotADirectoryError(
                f"disk blob store root is not a directory: {self.root}"
            )
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_dir():
            raise NotADirectoryError(
                f"disk blob store root is not a directory: {self.root}"
            )

    def put(self, data: bytes) -> BlobReference:
        if not isinstance(data, bytes):
            raise TypeError("blob content must be bytes")
        digest = hashlib.sha256(data).hexdigest()
        path = self._path_for_digest(digest)
        if path.exists():
            existing = path.read_bytes()
            if (
                len(existing) != len(data)
                or hashlib.sha256(existing).hexdigest() != digest
                or existing != data
            ):
                raise RuntimeError("SHA-256 collision or corrupt blob detected")
            return BlobReference(digest, len(data))

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".blob-",
            dir=self.root,
        )
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            if path.exists():
                os.unlink(temporary_name)
                existing = path.read_bytes()
                if (
                    len(existing) != len(data)
                    or hashlib.sha256(existing).hexdigest() != digest
                    or existing != data
                ):
                    raise RuntimeError("SHA-256 collision or corrupt blob detected")
            else:
                try:
                    os.link(temporary_name, path)
                    os.chmod(path, 0o600)
                    os.unlink(temporary_name)
                except FileExistsError:
                    os.unlink(temporary_name)
                    existing = path.read_bytes()
                    if (
                        len(existing) != len(data)
                        or hashlib.sha256(existing).hexdigest() != digest
                        or existing != data
                    ):
                        raise RuntimeError(
                            "SHA-256 collision or corrupt blob detected"
                        )
        except Exception:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
            raise
        return BlobReference(digest, len(data))

    def get(self, reference: BlobReference) -> bytes:
        if not isinstance(reference, BlobReference):
            raise TypeError("BlobStore.get requires a BlobReference")
        path = self._path_for_digest(reference.digest)
        try:
            data = path.read_bytes()
        except FileNotFoundError as error:
            raise LookupError(
                f"blob {reference.digest!r} is not present in this BlobStore"
            ) from error
        if (
            len(data) != reference.byte_length
            or hashlib.sha256(data).hexdigest() != reference.digest
        ):
            raise ValueError("stored blob does not match its reference")
        return data

    def __len__(self) -> int:
        return sum(
            1
            for path in self.root.iterdir()
            if path.is_file()
            and re.fullmatch(r"[0-9a-f]{64}", path.name) is not None
        )

    def verify_all(self) -> tuple[str, ...]:
        """Verify all stored filenames and return corrupt/missing digests."""
        failures = []
        for path in self.root.iterdir():
            if not path.is_file():
                continue
            if re.fullmatch(r"[0-9a-f]{64}", path.name) is None:
                continue
            try:
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() != path.name:
                    failures.append(path.name)
            except OSError:
                failures.append(path.name)
        return tuple(sorted(failures))

    def _path_for_digest(self, digest: str) -> Path:
        if not isinstance(digest, str) or re.fullmatch(
            r"[0-9a-f]{64}",
            digest,
        ) is None:
            raise ValueError("blob digest must be a lowercase SHA-256 hex string")
        return self.root / digest

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping


class PayloadKind(str, Enum):
    SCALAR = "scalar"
    STRUCTURED = "structured"
    BINARY_MEDIA = "binary_media"
    BLOCK_REFERENCE = "block_reference"
    WIRE_REFERENCE = "wire_reference"
    CODE = "code"
    OPERATION = "operation"
    PYTHON_OBJECT = "python_object"


@dataclass(frozen=True)
class BlobReference:
    digest: str
    byte_length: int

    def __post_init__(self) -> None:
        if not isinstance(self.digest, str) or not re.fullmatch(
            r"[0-9a-f]{64}", self.digest
        ):
            raise ValueError("blob digest must be a lowercase SHA-256 hex string")
        if type(self.byte_length) is not int or self.byte_length < 0:
            raise ValueError("blob byte_length must be a non-negative integer")


@dataclass(frozen=True)
class BinaryPayload:
    data: bytes | BlobReference
    media_type: str
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.data, (bytes, BlobReference)):
            raise TypeError("binary payload data must be bytes or a BlobReference")
        _require_nonempty_string("media_type", self.media_type)
        if not isinstance(self.metadata, Mapping):
            raise TypeError("binary payload metadata must be a mapping")
        from .values import _snapshot_payload, _validate_value

        metadata = dict(self.metadata)
        _validate_value(metadata, allow_python_objects=False, active=set())
        object.__setattr__(self, "metadata", _snapshot_payload(metadata, {}))

    @classmethod
    def from_bytes(
        cls,
        data: bytes,
        media_type: str,
        *,
        blob_store: BlobStore | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> BinaryPayload:
        from .blobs import BlobStore

        if not isinstance(data, bytes):
            raise TypeError("binary payload data must be bytes")
        if blob_store is not None and not isinstance(blob_store, BlobStore):
            raise TypeError("blob_store must be a BlobStore")
        inline_payload = cls(
            data,
            media_type,
            {} if metadata is None else metadata,
        )
        if blob_store is None:
            return inline_payload
        reference = blob_store.put(data)
        return cls(reference, media_type, inline_payload.metadata)

    @property
    def byte_length(self) -> int:
        if isinstance(self.data, BlobReference):
            return self.data.byte_length
        return len(self.data)

    def read(self, blob_store: BlobStore | None = None) -> bytes:
        from .blobs import BlobStore

        if isinstance(self.data, bytes):
            return self.data
        if blob_store is None:
            raise ValueError("reading a blob-backed payload requires its BlobStore")
        if not isinstance(blob_store, BlobStore):
            raise TypeError("blob_store must be a BlobStore")
        return blob_store.get(self.data)


@dataclass(frozen=True)
class BlockReference:
    block_id: str

    def __post_init__(self) -> None:
        _require_nonempty_string("block_id", self.block_id)


@dataclass(frozen=True)
class WireReference:
    wire_id: str

    def __post_init__(self) -> None:
        _require_nonempty_string("wire_id", self.wire_id)


@dataclass(frozen=True)
class CodeArtifact:
    source: str | None = None
    code_id: str | None = None
    language: str = "python"
    runtime: str | None = None
    entry_point: str | None = None
    dependencies: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if (self.source is None) == (self.code_id is None):
            raise ValueError("provide exactly one of source or code_id")
        if self.source is not None and not isinstance(self.source, str):
            raise TypeError("code source must be a string")
        if self.code_id is not None:
            _require_nonempty_string("code_id", self.code_id)
        _require_nonempty_string("language", self.language)
        for field_name in ("runtime", "entry_point"):
            field_value = getattr(self, field_name)
            if field_value is not None:
                _require_nonempty_string(field_name, field_value)
        if isinstance(self.dependencies, str):
            raise TypeError("dependencies must be a sequence of strings")
        dependencies = tuple(self.dependencies)
        for dependency in dependencies:
            _require_nonempty_string("dependency", dependency)
        object.__setattr__(self, "dependencies", dependencies)


@dataclass(frozen=True)
class OperationDescriptor:
    operation_id: str
    arguments: Mapping[str, Any] = field(default_factory=dict)
    inputs: Mapping[str, BlockReference | WireReference] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        _require_nonempty_string("operation_id", self.operation_id)
        if not isinstance(self.arguments, Mapping):
            raise TypeError("operation arguments must be a mapping")
        from .values import _snapshot_payload, _validate_value

        arguments = dict(self.arguments)
        _validate_value(arguments, allow_python_objects=False, active=set())
        object.__setattr__(self, "arguments", _snapshot_payload(arguments, {}))
        if not isinstance(self.inputs, Mapping):
            raise TypeError("operation inputs must be a mapping")
        inputs = dict(self.inputs)
        if any(
            not isinstance(name, str)
            or not isinstance(reference, (BlockReference, WireReference))
            for name, reference in inputs.items()
        ):
            raise TypeError(
                "operation inputs must map string names to Block or Wire references"
            )
        object.__setattr__(self, "inputs", inputs)


def _require_nonempty_string(field_name: str, value: Any) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")

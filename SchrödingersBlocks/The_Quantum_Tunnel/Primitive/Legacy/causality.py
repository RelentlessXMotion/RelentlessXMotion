from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from The_Quantum_Tunnel.Primitive.Legacy.influence import Influence
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobReference,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadKind,
    WireReference,
    payload_kind,
)


@dataclass
class Cause:
    """An emergent explanation produced by interaction."""

    explanation: str
    lineage: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str | None = None
    influence: Influence | None = None

    def __post_init__(self) -> None:
        if self.influence is None:
            self.influence = Influence(
                name=f"{self.id or 'cause'}.influence",
                lineage=self.lineage,
            )

    def record(self) -> dict[str, Any]:
        return {
            "kind": "cause",
            "id": self.id,
            "explanation": self.explanation,
            "lineage": list(self.lineage),
            "metadata": _record_value(self.metadata),
            "influence": self.influence.as_dict() if self.influence else None,
        }


@dataclass
class Effect:
    """An observable state change with before/after values."""

    before: Any
    after: Any
    lineage: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str | None = None
    influence: Influence | None = None

    def __post_init__(self) -> None:
        if self.influence is None:
            self.influence = Influence(
                name=f"{self.id or 'effect'}.influence",
                lineage=self.lineage,
            )

    def record(self) -> dict[str, Any]:
        return {
            "kind": "effect",
            "id": self.id,
            "before": _record_payload_value(self.before),
            "after": _record_payload_value(self.after),
            "lineage": list(self.lineage),
            "metadata": _record_value(self.metadata),
            "influence": self.influence.as_dict() if self.influence else None,
        }


@dataclass
class Causality:
    """Binds a cause and an effect into one historical unit."""

    cause: Cause | None = None
    effect: Effect | None = None
    explanation: str | None = None
    lineage: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.cause is None and self.explanation is not None:
            self.cause = Cause(explanation=self.explanation, lineage=self.lineage, metadata=self.metadata)

    def record(self) -> dict[str, Any]:
        return {
            "cause": self.cause.record() if self.cause else None,
            "effect": self.effect.record() if self.effect else None,
            "lineage": list(self.lineage),
            "metadata": _record_value(self.metadata),
        }

    def __str__(self) -> str:
        return f"Causality({self.record()})"


def _record_value(value: Any) -> Any:
    if hasattr(value, "as_dict"):
        return value.as_dict()
    if hasattr(value, "id"):
        return value.id
    if isinstance(value, dict):
        return {key: _record_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_record_value(item) for item in value]
    return value


def _record_payload_value(value: Any) -> Any:
    kind = payload_kind(value)
    if kind is PayloadKind.SCALAR:
        return value
    if kind is PayloadKind.STRUCTURED:
        if type(value) is list:
            return [_record_payload_value(item) for item in value]
        return {key: _record_payload_value(item) for key, item in value.items()}
    if isinstance(value, BinaryPayload):
        record = {
            "kind": kind.value,
            "media_type": value.media_type,
            "byte_length": value.byte_length,
            "metadata": _record_payload_value(value.metadata),
        }
        if isinstance(value.data, BlobReference):
            record["content_reference"] = {
                "digest": value.data.digest,
                "byte_length": value.data.byte_length,
            }
        return record
    if isinstance(value, BlockReference):
        return {"kind": kind.value, "block_id": value.block_id}
    if isinstance(value, WireReference):
        return {"kind": kind.value, "wire_id": value.wire_id}
    if isinstance(value, CodeArtifact):
        return {
            "kind": kind.value,
            "code_id": value.code_id,
            "language": value.language,
            "source_length": len(value.source) if value.source is not None else None,
            "runtime": value.runtime,
            "entry_point": value.entry_point,
            "dependencies": list(value.dependencies),
        }
    if isinstance(value, OperationDescriptor):
        return {
            "kind": kind.value,
            "operation_id": value.operation_id,
            "arguments": _record_payload_value(value.arguments),
            "inputs": _record_payload_value(dict(value.inputs)),
        }
    return {
        "kind": kind.value,
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
    }

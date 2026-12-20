from __future__ import annotations

from math import isfinite
from typing import Any, Callable

from .adapters import PayloadAdapterRegistry, payload_adapter_registry
from .types import (
    BinaryPayload,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadKind,
    WireReference,
)


def validate_payload(value: Any, *, allow_python_objects: bool = False) -> None:
    """Validate a built-in payload, optionally allowing opaque trusted objects."""
    _validate_value(
        value,
        allow_python_objects=allow_python_objects,
        active=set(),
    )


def payload_kind(value: Any) -> PayloadKind:
    """Return the top-level payload kind after validating trusted-local values."""
    validate_payload(value, allow_python_objects=True)
    if value is None or type(value) in (bool, int, float, str):
        return PayloadKind.SCALAR
    if type(value) in (list, dict):
        return PayloadKind.STRUCTURED
    if isinstance(value, BinaryPayload):
        return PayloadKind.BINARY_MEDIA
    if isinstance(value, BlockReference):
        return PayloadKind.BLOCK_REFERENCE
    if isinstance(value, WireReference):
        return PayloadKind.WIRE_REFERENCE
    if isinstance(value, CodeArtifact):
        return PayloadKind.CODE
    if isinstance(value, OperationDescriptor):
        return PayloadKind.OPERATION
    return PayloadKind.PYTHON_OBJECT


def snapshot_payload(
    value: Any,
    *,
    adapter_registry: PayloadAdapterRegistry | None = None,
) -> Any:
    """Copy built-in mutable payload containers without cloning opaque objects."""
    validate_payload(value, allow_python_objects=True)
    registry = (
        payload_adapter_registry
        if adapter_registry is None
        else adapter_registry
    )
    if not isinstance(registry, PayloadAdapterRegistry):
        raise TypeError("adapter_registry must be a PayloadAdapterRegistry")
    return _snapshot_payload(value, {}, registry)


def payload_values_equal(left: Any, right: Any) -> bool:
    """Compare supported values structurally without invoking opaque equality."""
    return _payload_values_equal(left, right, set())


def summarize_payload(value: Any) -> str:
    """Return a concise display string without exposing arbitrary object reprs."""
    kind = payload_kind(value)
    if kind is PayloadKind.SCALAR:
        return str(value)
    if kind is PayloadKind.STRUCTURED:
        if type(value) is list:
            return f"list[{len(value)}]"
        return f"mapping[{len(value)}]"
    if isinstance(value, BinaryPayload):
        from .types import BlobReference

        if isinstance(value.data, BlobReference):
            return (
                f"{value.media_type} ({value.byte_length} bytes, "
                f"blob {value.data.digest[:12]})"
            )
        return f"{value.media_type} ({value.byte_length} bytes)"
    if isinstance(value, BlockReference):
        return f"BlockReference({value.block_id})"
    if isinstance(value, WireReference):
        return f"WireReference({value.wire_id})"
    if isinstance(value, CodeArtifact):
        identity = value.code_id or "inline source"
        return f"CodeArtifact({value.language}, {identity})"
    if isinstance(value, OperationDescriptor):
        return f"Operation({value.operation_id})"
    adapter = payload_adapter_registry.get_for_value(value)
    if adapter is not None and adapter.summarize is not None:
        summary = adapter.summarize(value)
        if not isinstance(summary, str):
            raise TypeError("adapter summarize must return a string")
        return summary
    return f"PythonObject({type(value).__module__}.{type(value).__qualname__})"


def _validate_value(
    value: Any,
    *,
    allow_python_objects: bool,
    active: set[int],
) -> None:
    if value is None or type(value) in (bool, int, str):
        return
    if type(value) is float:
        if not isfinite(value):
            raise ValueError("float payloads must be finite")
        return
    if isinstance(value, bytes):
        raise TypeError("bytes payloads must be wrapped in BinaryPayload")
    if isinstance(value, BinaryPayload):
        _validate_container(
            value,
            active,
            lambda: _validate_value(
                value.metadata,
                allow_python_objects=False,
                active=active,
            ),
        )
        return
    if isinstance(value, (BlockReference, WireReference)):
        return
    if isinstance(value, CodeArtifact):
        return
    if isinstance(value, OperationDescriptor):
        def validate_operation() -> None:
            _validate_value(
                value.arguments,
                allow_python_objects=False,
                active=active,
            )
            for name, reference in value.inputs.items():
                if not isinstance(name, str) or not isinstance(
                    reference, (BlockReference, WireReference)
                ):
                    raise TypeError(
                        "operation inputs must map string names to Block or Wire references"
                    )

        _validate_container(value, active, validate_operation)
        return
    if type(value) is list:
        def validate_list() -> None:
            for item in value:
                _validate_value(
                    item,
                    allow_python_objects=allow_python_objects,
                    active=active,
                )

        _validate_container(value, active, validate_list)
        return
    if type(value) is dict:
        def validate_mapping() -> None:
            for key, item in value.items():
                if not isinstance(key, str):
                    raise TypeError("structured payload mapping keys must be strings")
                _validate_value(
                    item,
                    allow_python_objects=allow_python_objects,
                    active=active,
                )

        _validate_container(value, active, validate_mapping)
        return
    if allow_python_objects:
        return
    type_name = f"{type(value).__module__}.{type(value).__qualname__}"
    raise TypeError(f"unsupported portable payload type: {type_name}")


def _snapshot_payload(
    value: Any,
    memo: dict[int, Any],
    adapter_registry: PayloadAdapterRegistry | None = None,
) -> Any:
    registry = (
        payload_adapter_registry
        if adapter_registry is None
        else adapter_registry
    )
    if type(value) is list:
        identity = id(value)
        if identity not in memo:
            memo[identity] = [
                _snapshot_payload(item, memo, registry)
                for item in value
            ]
        return memo[identity]
    if type(value) is dict:
        identity = id(value)
        if identity not in memo:
            memo[identity] = {
                key: _snapshot_payload(item, memo, registry)
                for key, item in value.items()
            }
        return memo[identity]
    if isinstance(value, BinaryPayload):
        return BinaryPayload(
            data=value.data,
            media_type=value.media_type,
            metadata=_snapshot_payload(value.metadata, memo, registry),
        )
    if isinstance(value, OperationDescriptor):
        return OperationDescriptor(
            operation_id=value.operation_id,
            arguments=_snapshot_payload(value.arguments, memo, registry),
            inputs=dict(value.inputs),
        )
    adapter = registry.get_for_value(value)
    if adapter is not None:
        if adapter.snapshot is not None:
            return adapter.snapshot(value)
        identity = id(value)
        if identity not in memo:
            memo[identity] = value
        return memo[identity]
    return value


def _payload_values_equal(
    left: Any,
    right: Any,
    seen: set[tuple[int, int]],
) -> bool:
    if left is right:
        return True
    scalar_types = (bool, int, float, str)
    if type(left) in scalar_types and type(right) in scalar_types:
        return left == right
    if type(left) is not type(right):
        return False
    pair = (id(left), id(right))
    if pair in seen:
        return True
    seen.add(pair)
    if type(left) is list:
        return len(left) == len(right) and all(
            _payload_values_equal(a, b, seen)
            for a, b in zip(left, right)
        )
    if type(left) is dict:
        return left.keys() == right.keys() and all(
            _payload_values_equal(left[key], right[key], seen)
            for key in left
        )
    if isinstance(left, BinaryPayload):
        return (
            left.data == right.data
            and left.media_type == right.media_type
            and _payload_values_equal(left.metadata, right.metadata, seen)
        )
    if isinstance(left, BlockReference):
        return left.block_id == right.block_id
    if isinstance(left, WireReference):
        return left.wire_id == right.wire_id
    if isinstance(left, CodeArtifact):
        return (
            left.source,
            left.code_id,
            left.language,
            left.runtime,
            left.entry_point,
            left.dependencies,
        ) == (
            right.source,
            right.code_id,
            right.language,
            right.runtime,
            right.entry_point,
            right.dependencies,
        )
    if isinstance(left, OperationDescriptor):
        return (
            left.operation_id == right.operation_id
            and _payload_values_equal(left.arguments, right.arguments, seen)
            and _payload_values_equal(left.inputs, right.inputs, seen)
        )
    adapter = payload_adapter_registry.get_for_value(left)
    if adapter is not None:
        left_state = adapter.encode(left)
        right_state = adapter.encode(right)
        validate_payload(left_state)
        validate_payload(right_state)
        return _payload_values_equal(left_state, right_state, seen)
    return False


def _validate_container(
    value: Any,
    active: set[int],
    validate_contents: Callable[[], None],
) -> None:
    identity = id(value)
    if identity in active:
        raise ValueError("cyclic payload structures are not supported")
    active.add(identity)
    try:
        validate_contents()
    finally:
        active.remove(identity)

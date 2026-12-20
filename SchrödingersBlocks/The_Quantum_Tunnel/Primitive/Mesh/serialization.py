from __future__ import annotations

import base64
import binascii
import json
from typing import Any, Mapping

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Legacy.influence import Influence
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobReference,
    BlobStore,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadAdapterRegistry,
    WireReference,
    payload_adapter_registry,
    validate_payload,
)


_FORMAT = "pi.graph"
_VERSION = 1
_PAYLOAD_VERSION = 1


def serialize_mesh(
    mesh: Mesh,
    *,
    blob_store: BlobStore | None = None,
    adapter_registry: PayloadAdapterRegistry = payload_adapter_registry,
) -> str:
    """Serialize a Mesh's current Block/Wire state as a versioned JSON graph."""
    if not isinstance(mesh, Mesh):
        raise TypeError("mesh must be a Mesh instance")
    if blob_store is not None and not isinstance(blob_store, BlobStore):
        raise TypeError("blob_store must be a BlobStore")
    if not isinstance(adapter_registry, PayloadAdapterRegistry):
        raise TypeError("adapter_registry must be a PayloadAdapterRegistry")

    entities = mesh.entities
    if any(not isinstance(entity, (Block, Wire)) for entity in entities):
        raise TypeError("portable graph serialization supports only Blocks and Wires")
    blocks = mesh.blocks
    wires = mesh.wires
    block_ids = {block.id for block in blocks}
    wire_ids = {wire.id for wire in wires}
    if len(block_ids) != len(blocks) or len(wire_ids) != len(wires):
        raise ValueError("entity IDs must be unique within their entity types")
    if block_ids & wire_ids:
        raise ValueError("Block and Wire IDs must be unique within a Mesh")

    for entity in entities:
        if entity.mesh is not mesh:
            raise ValueError(f"{entity.id} does not belong to this Mesh")
        influence = getattr(entity, "influence", None)
        if not isinstance(influence, Influence):
            raise TypeError(f"{entity.id} must provide an Influence instance")
        if not influence.can_observe:
            raise PermissionError(f"{entity.id} is not permitted to be observed")

    block_records = [
        {
            "id": block.id,
            "value": _encode_payload(
                block.value,
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
        }
        for block in blocks
    ]
    wire_records = []
    for wire in wires:
        wire_records.append({
            "id": wire.id,
            "source": _encode_endpoint(wire.source, block_ids, wire_ids),
            "destination": _encode_endpoint(
                wire.destination,
                block_ids,
                wire_ids,
            ),
            "value": _encode_payload(
                wire.value,
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
            "relationship_kind": wire.relationship_kind,
            "relationship_metadata": _encode_payload(
                wire.relationship_metadata,
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
        })

    envelope = {
        "format": _FORMAT,
        "version": _VERSION,
        "blocks": block_records,
        "wires": wire_records,
    }
    return json.dumps(
        envelope,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def deserialize_mesh(
    serialized: str,
    *,
    blob_store: BlobStore | None = None,
    adapter_registry: PayloadAdapterRegistry = payload_adapter_registry,
) -> Mesh:
    """Load a versioned graph without executing code or restoring permissions."""
    if not isinstance(serialized, str):
        raise TypeError("serialized graph must be a string")
    if blob_store is not None and not isinstance(blob_store, BlobStore):
        raise TypeError("blob_store must be a BlobStore")
    if not isinstance(adapter_registry, PayloadAdapterRegistry):
        raise TypeError("adapter_registry must be a PayloadAdapterRegistry")
    try:
        envelope = json.loads(serialized, parse_constant=_reject_json_constant)
    except json.JSONDecodeError as error:
        raise ValueError("serialized graph is not valid JSON") from error
    if not isinstance(envelope, dict):
        raise ValueError("serialized graph envelope must be an object")
    _require_keys(envelope, {"format", "version", "blocks", "wires"})
    if envelope["format"] != _FORMAT:
        raise ValueError(f"unsupported graph format {envelope['format']!r}")
    if type(envelope["version"]) is not int or envelope["version"] != _VERSION:
        raise ValueError(f"unsupported graph version {envelope['version']!r}")
    if not isinstance(envelope["blocks"], list):
        raise TypeError("graph blocks must be a list")
    if not isinstance(envelope["wires"], list):
        raise TypeError("graph wires must be a list")

    block_records = envelope["blocks"]
    wire_records = envelope["wires"]
    for record in block_records:
        if not isinstance(record, dict):
            raise TypeError("Block records must be objects")
        _require_keys(record, {"id", "value"})
    for record in wire_records:
        if not isinstance(record, dict):
            raise TypeError("Wire records must be objects")
        _require_keys(
            record,
            {
                "id",
                "source",
                "destination",
                "value",
                "relationship_kind",
                "relationship_metadata",
            },
        )

    block_ids = _collect_ids(block_records, "Block")
    wire_ids = _collect_ids(wire_records, "Wire")
    if block_ids & wire_ids:
        raise ValueError("Block and Wire IDs must be unique within a Mesh")

    mesh = Mesh()
    blocks: dict[str, Block] = {}
    wires: dict[str, Wire] = {}
    for record in block_records:
        entity_id = record["id"]
        block = Block(
            _decode_payload(
                record["value"],
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
            mesh=mesh,
            id=entity_id,
        )
        blocks[entity_id] = block

    for record in wire_records:
        entity_id = record["id"]
        relationship_kind = record["relationship_kind"]
        if relationship_kind is not None and not isinstance(
            relationship_kind,
            str,
        ):
            raise TypeError("relationship_kind must be a string or null")
        relationship_metadata = _decode_payload(
            record["relationship_metadata"],
            block_ids,
            wire_ids,
            blob_store,
            adapter_registry,
        )
        if not isinstance(relationship_metadata, dict):
            raise TypeError("relationship_metadata must decode to a mapping")
        wire = Wire._allocate_graph_shell(
            mesh=mesh,
            entity_id=entity_id,
            value=_decode_payload(
                record["value"],
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
            relationship_kind=relationship_kind,
            relationship_metadata=relationship_metadata,
        )
        mesh._register_wire_shell(wire)
        wires[entity_id] = wire

    for record in wire_records:
        wire = wires[record["id"]]
        source = _decode_endpoint(record["source"], blocks, wires)
        destination = _decode_endpoint(record["destination"], blocks, wires)
        wire._connect_graph_endpoints(source, destination)

    _refresh_wire_influences(tuple(wires.values()))
    return mesh


def _encode_payload(
    value: Any,
    block_ids: set[str],
    wire_ids: set[str],
    blob_store: BlobStore | None,
    adapter_registry: PayloadAdapterRegistry,
) -> dict[str, Any]:
    validate_payload(value, allow_python_objects=True)
    if value is None or type(value) in (bool, int, float, str):
        return _payload_record("scalar", value=value)
    if type(value) is list:
        return _payload_record(
            "structured",
            container="list",
            items=[
                _encode_payload(
                    item,
                    block_ids,
                    wire_ids,
                    blob_store,
                    adapter_registry,
                )
                for item in value
            ],
        )
    if type(value) is dict:
        return _payload_record(
            "structured",
            container="mapping",
            items={
                key: _encode_payload(
                    item,
                    block_ids,
                    wire_ids,
                    blob_store,
                    adapter_registry,
                )
                for key, item in value.items()
            },
        )
    if isinstance(value, BinaryPayload):
        if isinstance(value.data, bytes):
            storage = {
                "type": "inline",
                "data_base64": base64.b64encode(value.data).decode("ascii"),
            }
        else:
            if blob_store is None:
                raise ValueError(
                    "serializing blob-backed media requires its BlobStore"
                )
            blob_store.get(value.data)
            storage = {
                "type": "blob_reference",
                "digest": value.data.digest,
                "byte_length": value.data.byte_length,
            }
        return _payload_record(
            "binary_media",
            media_type=value.media_type,
            metadata=_encode_payload(
                dict(value.metadata),
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
            storage=storage,
        )
    if isinstance(value, BlockReference):
        if value.block_id not in block_ids:
            raise LookupError(
                f"Block reference {value.block_id!r} is not in this Mesh"
            )
        return _payload_record("block_reference", id=value.block_id)
    if isinstance(value, WireReference):
        if value.wire_id not in wire_ids:
            raise LookupError(f"Wire reference {value.wire_id!r} is not in this Mesh")
        return _payload_record("wire_reference", id=value.wire_id)
    if isinstance(value, CodeArtifact):
        return _payload_record(
            "code",
            source=value.source,
            code_id=value.code_id,
            language=value.language,
            runtime=value.runtime,
            entry_point=value.entry_point,
            dependencies=list(value.dependencies),
        )
    if isinstance(value, OperationDescriptor):
        inputs = {}
        for name, reference in value.inputs.items():
            if isinstance(reference, BlockReference):
                if reference.block_id not in block_ids:
                    raise LookupError(
                        f"Block reference {reference.block_id!r} is not in this Mesh"
                    )
                inputs[name] = {"kind": "block", "id": reference.block_id}
            else:
                if reference.wire_id not in wire_ids:
                    raise LookupError(
                        f"Wire reference {reference.wire_id!r} is not in this Mesh"
                    )
                inputs[name] = {"kind": "wire", "id": reference.wire_id}
        return _payload_record(
            "operation",
            operation_id=value.operation_id,
            arguments=_encode_payload(
                dict(value.arguments),
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
            inputs=inputs,
        )
    adapter = adapter_registry.get_for_value(value)
    if adapter is not None:
        state = adapter.encode(value)
        validate_payload(state, allow_python_objects=True)
        return _payload_record(
            "python_object",
            type_id=adapter.type_id,
            adapter_version=adapter.version,
            state=_encode_payload(
                state,
                block_ids,
                wire_ids,
                blob_store,
                adapter_registry,
            ),
        )
    raise TypeError(f"unsupported portable payload type: {type(value).__name__}")


def _decode_payload(
    record: Any,
    block_ids: set[str],
    wire_ids: set[str],
    blob_store: BlobStore | None,
    adapter_registry: PayloadAdapterRegistry,
) -> Any:
    if not isinstance(record, dict):
        raise TypeError("payload records must be objects")
    kind = record.get("kind")
    if type(record.get("version")) is not int:
        raise TypeError("payload version must be an integer")
    if record["version"] != _PAYLOAD_VERSION:
        raise ValueError(f"unsupported payload version {record['version']!r}")

    if kind == "scalar":
        _require_keys(record, {"kind", "version", "value"})
        value = record["value"]
        validate_payload(value)
        if value is not None and type(value) not in (bool, int, float, str):
            raise TypeError("scalar payload must contain a supported scalar")
        return value
    if kind == "structured":
        _require_keys(record, {"kind", "version", "container", "items"})
        container = record["container"]
        items = record["items"]
        if container == "list":
            if not isinstance(items, list):
                raise TypeError("list payload items must be a list")
            return [
                _decode_payload(
                    item,
                    block_ids,
                    wire_ids,
                    blob_store,
                    adapter_registry,
                )
                for item in items
            ]
        if container == "mapping":
            if not isinstance(items, dict):
                raise TypeError("mapping payload items must be an object")
            return {
                key: _decode_payload(
                    item,
                    block_ids,
                    wire_ids,
                    blob_store,
                    adapter_registry,
                )
                for key, item in items.items()
            }
        raise ValueError(f"unsupported structured payload container {container!r}")
    if kind == "binary_media":
        _require_keys(
            record,
            {"kind", "version", "media_type", "metadata", "storage"},
        )
        media_type = record["media_type"]
        if not isinstance(media_type, str):
            raise TypeError("media_type must be a string")
        metadata = _decode_payload(
            record["metadata"],
            block_ids,
            wire_ids,
            blob_store,
            adapter_registry,
        )
        if not isinstance(metadata, dict):
            raise TypeError("binary payload metadata must decode to a mapping")
        storage = record["storage"]
        if not isinstance(storage, dict):
            raise TypeError("binary payload storage must be an object")
        storage_type = storage.get("type")
        if storage_type == "inline":
            _require_keys(storage, {"type", "data_base64"})
            encoded = storage["data_base64"]
            if not isinstance(encoded, str):
                raise TypeError("inline binary data must be base64 text")
            try:
                data = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError) as error:
                raise ValueError("inline binary data is not valid base64") from error
        elif storage_type == "blob_reference":
            _require_keys(storage, {"type", "digest", "byte_length"})
            reference = BlobReference(
                storage["digest"],
                storage["byte_length"],
            )
            if blob_store is None:
                raise ValueError(
                    "deserializing blob-backed media requires its BlobStore"
                )
            blob_store.get(reference)
            data = reference
        else:
            raise ValueError(f"unsupported binary storage type {storage_type!r}")
        return BinaryPayload(data, media_type, metadata)
    if kind == "block_reference":
        _require_keys(record, {"kind", "version", "id"})
        entity_id = _require_known_id(record["id"], block_ids, "Block")
        return BlockReference(entity_id)
    if kind == "wire_reference":
        _require_keys(record, {"kind", "version", "id"})
        entity_id = _require_known_id(record["id"], wire_ids, "Wire")
        return WireReference(entity_id)
    if kind == "code":
        _require_keys(
            record,
            {
                "kind",
                "version",
                "source",
                "code_id",
                "language",
                "runtime",
                "entry_point",
                "dependencies",
            },
        )
        dependencies = record["dependencies"]
        if not isinstance(dependencies, list):
            raise TypeError("code dependencies must be a list")
        return CodeArtifact(
            source=record["source"],
            code_id=record["code_id"],
            language=record["language"],
            runtime=record["runtime"],
            entry_point=record["entry_point"],
            dependencies=tuple(dependencies),
        )
    if kind == "operation":
        _require_keys(
            record,
            {"kind", "version", "operation_id", "arguments", "inputs"},
        )
        arguments = _decode_payload(
            record["arguments"],
            block_ids,
            wire_ids,
            blob_store,
            adapter_registry,
        )
        if not isinstance(arguments, dict):
            raise TypeError("operation arguments must decode to a mapping")
        inputs = record["inputs"]
        if not isinstance(inputs, dict):
            raise TypeError("operation inputs must be an object")
        decoded_inputs = {}
        for name, reference in inputs.items():
            if not isinstance(reference, dict):
                raise TypeError("operation input references must be objects")
            _require_keys(reference, {"kind", "id"})
            if reference["kind"] == "block":
                entity_id = _require_known_id(reference["id"], block_ids, "Block")
                decoded_inputs[name] = BlockReference(entity_id)
            elif reference["kind"] == "wire":
                entity_id = _require_known_id(reference["id"], wire_ids, "Wire")
                decoded_inputs[name] = WireReference(entity_id)
            else:
                raise ValueError(
                    f"unsupported operation input kind {reference['kind']!r}"
                )
        return OperationDescriptor(
            operation_id=record["operation_id"],
            arguments=arguments,
            inputs=decoded_inputs,
        )
    if kind == "python_object":
        _require_keys(
            record,
            {"kind", "version", "type_id", "adapter_version", "state"},
        )
        type_id = record["type_id"]
        adapter_version = record["adapter_version"]
        if not isinstance(type_id, str) or type(type_id) is not str:
            raise TypeError("adapter type_id must be a string")
        if type(adapter_version) is not int:
            raise TypeError("adapter version must be an integer")
        adapter = adapter_registry.get(type_id, adapter_version)
        state = _decode_payload(
            record["state"],
            block_ids,
            wire_ids,
            blob_store,
            adapter_registry,
        )
        value = adapter.decode(state)
        if not isinstance(value, adapter.python_type):
            raise TypeError(
                f"adapter {type_id}@{adapter_version} returned "
                f"{type(value).__module__}.{type(value).__qualname__}"
            )
        validate_payload(value, allow_python_objects=True)
        return value
    raise ValueError(f"unsupported payload kind {kind!r}")


def _encode_endpoint(
    endpoint: Any,
    block_ids: set[str],
    wire_ids: set[str],
) -> dict[str, str]:
    if isinstance(endpoint, Block) and endpoint.id in block_ids:
        return {"kind": "block", "id": endpoint.id}
    if isinstance(endpoint, Wire) and endpoint.id in wire_ids:
        return {"kind": "wire", "id": endpoint.id}
    raise LookupError("Wire endpoints must be Blocks or Wires in the same Mesh")


def _decode_endpoint(
    record: Any,
    blocks: Mapping[str, Block],
    wires: Mapping[str, Wire],
) -> Block | Wire:
    if not isinstance(record, dict):
        raise TypeError("Wire endpoints must be objects")
    _require_keys(record, {"kind", "id"})
    if record["kind"] == "block":
        entity_id = _require_known_id(record["id"], set(blocks), "Block")
        return blocks[entity_id]
    if record["kind"] == "wire":
        entity_id = _require_known_id(record["id"], set(wires), "Wire")
        return wires[entity_id]
    raise ValueError(f"unsupported Wire endpoint kind {record['kind']!r}")


def _refresh_wire_influences(wires: tuple[Wire, ...]) -> None:
    for _ in range(len(wires) + 1):
        changed = False
        for wire in wires:
            previous = wire.influence.as_dict()
            wire._refresh_inherited_influence()
            if wire.influence.as_dict() != previous:
                changed = True
        if not changed:
            return
    raise RuntimeError("Wire influence inheritance did not converge")


def _payload_record(kind: str, **fields: Any) -> dict[str, Any]:
    return {"kind": kind, "version": _PAYLOAD_VERSION, **fields}


def _collect_ids(records: list[dict[str, Any]], entity_type: str) -> set[str]:
    entity_ids = []
    for record in records:
        entity_id = record["id"]
        if not isinstance(entity_id, str) or not entity_id:
            raise ValueError(f"{entity_type} ID must be a non-empty string")
        entity_ids.append(entity_id)
    if len(set(entity_ids)) != len(entity_ids):
        raise ValueError(f"{entity_type} IDs must be unique")
    return set(entity_ids)


def _require_known_id(
    entity_id: Any,
    known_ids: set[str],
    entity_type: str,
) -> str:
    if not isinstance(entity_id, str) or entity_id not in known_ids:
        raise LookupError(f"{entity_type} reference {entity_id!r} is not in this graph")
    return entity_id


def _require_keys(record: dict[str, Any], expected: set[str]) -> None:
    if set(record) != expected:
        missing = expected - set(record)
        extra = set(record) - expected
        raise ValueError(
            f"invalid record keys (missing={sorted(missing)}, extra={sorted(extra)})"
        )


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value!r} is not supported")

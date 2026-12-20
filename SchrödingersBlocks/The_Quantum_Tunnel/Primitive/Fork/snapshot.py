from __future__ import annotations

from typing import Any

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Mesh.serialization import serialize_mesh
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobStore,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadAdapterRegistry,
    PayloadKind,
    WireReference,
    payload_adapter_registry,
    payload_kind,
    snapshot_payload,
)
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from .models import MeshForkSnapshot


def create_contained_fork(
    mesh: Mesh,
    root: Any,
    *,
    include_history: bool = True,
    blob_store: BlobStore | None = None,
    adapter_registry: PayloadAdapterRegistry = payload_adapter_registry,
) -> MeshForkSnapshot:
    if not isinstance(mesh, Mesh):
        raise TypeError("mesh must be a Mesh instance")
    mesh._require_member(root)
    entities, wires = mesh.contained_subgraph(root)
    return _create_fork(
        mesh,
        entities,
        wires,
        scope="contained",
        root_origin_id=getattr(root, "id", None),
        include_history=include_history,
        blob_store=blob_store,
        adapter_registry=adapter_registry,
    )

def create_whole_mesh_fork(
    mesh: Mesh,
    *,
    include_history: bool = True,
    blob_store: BlobStore | None = None,
    adapter_registry: PayloadAdapterRegistry = payload_adapter_registry,
) -> MeshForkSnapshot:
    if not isinstance(mesh, Mesh):
        raise TypeError("mesh must be a Mesh instance")
    return _create_fork(
        mesh,
        tuple(mesh.entities),
        tuple(mesh.wires),
        scope="whole_mesh",
        root_origin_id=None,
        include_history=include_history,
        blob_store=blob_store,
        adapter_registry=adapter_registry,
    )

def _create_fork(
    source_mesh: Mesh,
    entities: tuple[Any, ...],
    source_wires: tuple[Any, ...],
    *,
    scope: str,
    root_origin_id: str | None,
    include_history: bool,
    blob_store: BlobStore | None,
    adapter_registry: PayloadAdapterRegistry,
) -> MeshForkSnapshot:
    if not isinstance(blob_store, (BlobStore, type(None))):
        raise TypeError("blob_store must be a BlobStore")
    if not isinstance(adapter_registry, PayloadAdapterRegistry):
        raise TypeError("adapter_registry must be a PayloadAdapterRegistry")

    origin_to_fork: dict[str, str] = {}
    fork_to_origin: dict[str, str] = {}
    selected_blocks: list[Block] = []
    selected_wires: list[Wire] = []

    block_number = 0
    wire_number = 0
    for entity in entities:
        origin_id = getattr(entity, "id", None)
        if not isinstance(origin_id, str):
            raise TypeError("fork entities must provide string IDs")
        if isinstance(entity, Block):
            while f"FB{block_number}" in origin_to_fork.values():
                block_number += 1
            fork_id = f"FB{block_number}"
            block_number += 1
            selected_blocks.append(entity)
        elif isinstance(entity, Wire):
            while f"FW{wire_number}" in origin_to_fork.values():
                wire_number += 1
            fork_id = f"FW{wire_number}"
            wire_number += 1
            selected_wires.append(entity)
        else:
            raise TypeError("fork entities support only Blocks and Wires")
        if origin_id in origin_to_fork:
            raise ValueError("origin entity IDs must be unique")
        origin_to_fork[origin_id] = fork_id
        fork_to_origin[fork_id] = origin_id

    for wire in source_wires:
        origin_id = getattr(wire, "id", None)
        if origin_id not in origin_to_fork:
            if not isinstance(origin_id, str):
                raise TypeError("fork Wires must provide string IDs")
            while f"FW{wire_number}" in origin_to_fork.values():
                wire_number += 1
            fork_id = f"FW{wire_number}"
            wire_number += 1
            origin_to_fork[origin_id] = fork_id
            fork_to_origin[fork_id] = origin_id
        if wire not in selected_wires:
            selected_wires.append(wire)

    fork_mesh = Mesh()
    fork_blocks: dict[str, Block] = {}
    for block in selected_blocks:
        fork_id = origin_to_fork[block.id]
        value = _remap_payload(
            block.value,
            origin_to_fork,
            adapter_registry,
            block.id,
        )
        fork_blocks[block.id] = Block(
            value,
            mesh=fork_mesh,
            id=fork_id,
        )

    fork_wires: dict[str, Wire] = {}
    shells: list[tuple[Wire, str, str]] = []
    for wire in selected_wires:
        source_origin_id = getattr(wire.source, "id", None)
        destination_origin_id = getattr(wire.destination, "id", None)
        if source_origin_id not in origin_to_fork:
            raise LookupError(
                f"Wire source {source_origin_id!r} is outside the fork scope"
            )
        if destination_origin_id not in origin_to_fork:
            raise LookupError(
                f"Wire destination {destination_origin_id!r} is outside the fork scope"
            )
        fork_id = origin_to_fork[wire.id]
        relationship_metadata = _remap_payload(
            wire.relationship_metadata,
            origin_to_fork,
            adapter_registry,
            wire.id,
        )
        if not isinstance(relationship_metadata, dict):
            raise TypeError("forked relationship_metadata must decode to a mapping")
        shell = Wire._allocate_graph_shell(
            mesh=fork_mesh,
            entity_id=fork_id,
            value=_remap_payload(
                wire.value,
                origin_to_fork,
                adapter_registry,
                wire.id,
            ),
            relationship_kind=wire.relationship_kind,
            relationship_metadata=relationship_metadata,
        )
        fork_mesh._register_wire_shell(shell)
        fork_wires[wire.id] = shell
        shells.append((wire, source_origin_id, destination_origin_id))

    for original_wire, source_origin_id, destination_origin_id in shells:
        shell = fork_wires[original_wire.id]
        source = _resolve_fork_entity(
            source_origin_id,
            fork_mesh,
            origin_to_fork,
            fork_blocks,
            fork_wires,
        )
        destination = _resolve_fork_entity(
            destination_origin_id,
            fork_mesh,
            origin_to_fork,
            fork_blocks,
            fork_wires,
        )
        shell._connect_graph_endpoints(source, destination)

    histories: dict[str, Any] = {}
    if include_history:
        for original_entity in entities:
            origin_id = getattr(original_entity, "id", None)
            history = getattr(original_entity, "history", None)
            if isinstance(origin_id, str) and history is not None:
                histories[origin_id] = [
                    _json_safe_history(snapshot)
                    for snapshot in history.record
                ]

    manifest = {
        "format": "pi.fork",
        "version": 1,
        "scope": scope,
        "root_origin_id": root_origin_id,
        "origin_to_fork": origin_to_fork,
        "fork_to_origin": fork_to_origin,
        "histories": histories,
    }
    graph_json = serialize_mesh(
        fork_mesh,
        blob_store=blob_store,
        adapter_registry=adapter_registry,
    )
    return MeshForkSnapshot(
        fork_mesh=fork_mesh,
        graph_json=graph_json,
        host_manifest=manifest,
        source_mesh=source_mesh,
        adapter_registry=adapter_registry,
    )

def _resolve_fork_entity(
    origin_id: str,
    fork_mesh: Mesh,
    origin_to_fork: dict[str, str],
    fork_blocks: dict[str, Block],
    fork_wires: dict[str, Wire],
) -> Block | Wire:
    fork_id = origin_to_fork[origin_id]
    if fork_id in {block.id for block in fork_blocks.values()}:
        for block in fork_blocks.values():
            if block.id == fork_id:
                return block
    if origin_id in fork_wires:
        return fork_wires[origin_id]
    raise LookupError(f"origin entity {origin_id!r} is not in the fork")

def _remap_payload(
    value: Any,
    origin_to_fork: dict[str, str],
    adapter_registry: PayloadAdapterRegistry,
    owner_id: str,
) -> Any:
    kind = payload_kind(value)
    if kind is PayloadKind.PYTHON_OBJECT:
        adapter = adapter_registry.get_for_value(value)
        if adapter is None:
            raise TypeError(
                f"{owner_id} contains an unadapted Python object "
                f"{type(value).__module__}.{type(value).__qualname__}"
            )
        return snapshot_payload(value, adapter_registry=adapter_registry)
    if kind is PayloadKind.STRUCTURED:
        if type(value) is list:
            return [
                _remap_payload(item, origin_to_fork, adapter_registry, owner_id)
                for item in value
            ]
        return {
            key: _remap_payload(item, origin_to_fork, adapter_registry, owner_id)
            for key, item in value.items()
        }
    if isinstance(value, BlockReference):
        if value.block_id not in origin_to_fork:
            raise LookupError(
                f"Block reference {value.block_id!r} is outside fork scope "
                f"for {owner_id}"
            )
        return BlockReference(origin_to_fork[value.block_id])
    if isinstance(value, WireReference):
        if value.wire_id not in origin_to_fork:
            raise LookupError(
                f"Wire reference {value.wire_id!r} is outside fork scope "
                f"for {owner_id}"
            )
        return WireReference(origin_to_fork[value.wire_id])
    if isinstance(value, OperationDescriptor):
        inputs = {}
        for name, reference in value.inputs.items():
            inputs[name] = _remap_payload(
                reference,
                origin_to_fork,
                adapter_registry,
                owner_id,
            )
        arguments = _remap_payload(
            dict(value.arguments),
            origin_to_fork,
            adapter_registry,
            owner_id,
        )
        return OperationDescriptor(
            operation_id=value.operation_id,
            arguments=arguments,
            inputs=inputs,
        )
    if isinstance(value, BinaryPayload):
        return snapshot_payload(value, adapter_registry=adapter_registry)
    if isinstance(value, CodeArtifact):
        return snapshot_payload(value, adapter_registry=adapter_registry)
    if kind is PayloadKind.SCALAR:
        return value
    raise TypeError(f"unsupported fork payload type: {type(value).__name__}")

def _json_safe_history(value: Any) -> Any:
    if value is None or type(value) in (bool, int, float, str):
        return value
    if type(value) is list:
        return [_json_safe_history(item) for item in value]
    if type(value) is dict:
        return {
            key: _json_safe_history(item)
            for key, item in value.items()
            if isinstance(key, str)
        }
    if hasattr(value, "record") and callable(value.record):
        record = value.record()
        return _json_safe_history(record)
    if hasattr(value, "id"):
        return {"kind": "historical_entity_id", "id": value.id}
    kind = payload_kind(value)
    if kind is PayloadKind.BINARY_MEDIA:
        if isinstance(value, BinaryPayload):
            return {
                "kind": "binary_media",
                "media_type": value.media_type,
                "byte_length": value.byte_length,
                "content_reference": (
                    {"digest": value.data.digest, "byte_length": value.data.byte_length}
                    if hasattr(value.data, "digest")
                    else None
                ),
            }
    return {
        "kind": "unadapted_python_object",
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
    }

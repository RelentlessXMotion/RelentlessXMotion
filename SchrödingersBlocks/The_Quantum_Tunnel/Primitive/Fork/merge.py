from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping

from The_Quantum_Tunnel.Primitive.Flux.delta import DeltaRuntime
from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadAdapterRegistry,
    PayloadKind,
    WireReference,
    payload_kind,
    snapshot_payload,
)
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from .models import ForkApprovalCallback, ForkWireChange, MeshForkSnapshot


def apply_fork_block_results(
    snapshot: MeshForkSnapshot,
    changes: Mapping[str, Any],
    *,
    source_mesh: Mesh | None = None,
    approve: ForkApprovalCallback,
) -> tuple[dict[str, Any], ...]:
    """Explicitly merge changed fork Block payloads back through Flux."""
    if not isinstance(snapshot, MeshForkSnapshot):
        raise TypeError("snapshot must be a MeshForkSnapshot")
    if not isinstance(changes, Mapping):
        raise TypeError("changes must map fork Block IDs to payload values")
    if not callable(approve):
        raise TypeError("an explicit fork result approval callback is required")

    target_mesh = snapshot.source_mesh if source_mesh is None else source_mesh
    if not isinstance(target_mesh, Mesh):
        raise TypeError("source_mesh must be a Mesh instance")
    if target_mesh is not snapshot.source_mesh:
        raise ValueError("source_mesh does not match the fork snapshot")

    manifest = snapshot.host_manifest
    if manifest.get("format") != "pi.fork" or manifest.get("version") != 1:
        raise ValueError("unsupported fork snapshot manifest")
    origin_to_fork = manifest.get("origin_to_fork")
    fork_to_origin = manifest.get("fork_to_origin")
    if not isinstance(origin_to_fork, dict) or not isinstance(fork_to_origin, dict):
        raise ValueError("fork manifest ID maps are invalid")
    if set(origin_to_fork.values()) != set(fork_to_origin):
        raise ValueError("fork manifest ID maps are inconsistent")
    if any(fork_to_origin[fork_id] != origin_id
           for origin_id, fork_id in origin_to_fork.items()):
        raise ValueError("fork manifest reverse map is inconsistent")

    applied: list[dict[str, Any]] = []
    for fork_id, fork_value in changes.items():
        if not isinstance(fork_id, str) or fork_id not in fork_to_origin:
            raise LookupError(f"fork ID {fork_id!r} is not in the snapshot manifest")
        origin_id = fork_to_origin[fork_id]
        fork_entity = next(
            (block for block in snapshot.fork_mesh.blocks if block.id == fork_id),
            None,
        )
        if fork_entity is None:
            raise LookupError(f"fork ID {fork_id!r} is not a fork Block")
        origin_entity = next(
            (block for block in target_mesh.blocks if block.id == origin_id),
            None,
        )
        if origin_entity is None:
            raise LookupError(
                f"origin Block {origin_id!r} is not in the source Mesh"
            )

        origin_value = _reverse_remap_payload(
            fork_value,
            fork_to_origin,
            snapshot.adapter_registry,
            fork_id,
        )
        if approve(snapshot, fork_id, origin_value) is not True:
            raise PermissionError(
                f"fork result for Block {fork_id!r} was not approved"
            )
        event = DeltaRuntime.interact(
            origin_entity,
            origin_entity,
            lambda current, value=origin_value: value,
            explanation=f"applied fork result for {origin_id}",
        )
        applied.append(event)
    return tuple(applied)

def apply_fork_wire_results(
    snapshot: MeshForkSnapshot,
    *,
    changes: Mapping[str, ForkWireChange] | None = None,
    removals: Iterable[str] = (),
    additions: Iterable[ForkWireChange] = (),
    source_mesh: Mesh | None = None,
    approve: ForkApprovalCallback,
) -> tuple[dict[str, Any], ...]:
    """Explicitly merge fork Wire structure changes back into the source Mesh."""
    if not isinstance(snapshot, MeshForkSnapshot):
        raise TypeError("snapshot must be a MeshForkSnapshot")
    if changes is None:
        changes = {}
    if not isinstance(changes, Mapping):
        raise TypeError("changes must map fork Wire IDs to ForkWireChange values")
    if isinstance(removals, str):
        raise TypeError("removals must be an iterable of fork Wire IDs")
    if isinstance(additions, (str, Mapping)):
        raise TypeError("additions must be an iterable of ForkWireChange values")
    if not callable(approve):
        raise TypeError("an explicit fork result approval callback is required")

    target_mesh = snapshot.source_mesh if source_mesh is None else source_mesh
    if not isinstance(target_mesh, Mesh):
        raise TypeError("source_mesh must be a Mesh instance")
    if target_mesh is not snapshot.source_mesh:
        raise ValueError("source_mesh does not match the fork snapshot")

    manifest = snapshot.host_manifest
    origin_to_fork = manifest.get("origin_to_fork")
    fork_to_origin = manifest.get("fork_to_origin")
    if not isinstance(origin_to_fork, dict) or not isinstance(fork_to_origin, dict):
        raise ValueError("fork manifest ID maps are invalid")
    if set(origin_to_fork.values()) != set(fork_to_origin):
        raise ValueError("fork manifest ID maps are inconsistent")

    removal_ids = tuple(removals)
    addition_changes = tuple(additions)
    prepared_changes: list[
        tuple[Wire, str, Wire, Block | Wire, Block | Wire, ForkWireChange]
    ] = []
    prepared_removals: list[tuple[Any, str, Any]] = []
    prepared_additions: list[
        tuple[ForkWireChange, Wire, Block | Wire, Block | Wire]
    ] = []

    for fork_id, change in changes.items():
        if not isinstance(fork_id, str) or fork_id not in fork_to_origin:
            raise LookupError(f"fork Wire ID {fork_id!r} is not in the snapshot manifest")
        if not isinstance(change, ForkWireChange):
            raise TypeError("Wire changes must contain ForkWireChange values")
        fork_wire = next(
            (wire for wire in snapshot.fork_mesh.wires if wire.id == fork_id),
            None,
        )
        if fork_wire is None:
            raise LookupError(f"fork Wire ID {fork_id!r} is not a fork Wire")
        origin_id = fork_to_origin[fork_id]
        origin_wire = next(
            (wire for wire in target_mesh.wires if wire.id == origin_id),
            None,
        )
        if origin_wire is None:
            raise LookupError(f"origin Wire {origin_id!r} is not in the source Mesh")
        source = _resolve_origin_endpoint(change.source, fork_to_origin, target_mesh)
        destination = _resolve_origin_endpoint(
            change.destination,
            fork_to_origin,
            target_mesh,
        )
        prepared_changes.append(
            (fork_wire, origin_id, origin_wire, source, destination, change)
        )

    for fork_id in removal_ids:
        if not isinstance(fork_id, str) or fork_id not in fork_to_origin:
            raise LookupError(f"fork Wire ID {fork_id!r} is not in the snapshot manifest")
        origin_id = fork_to_origin[fork_id]
        origin_wire = next(
            (wire for wire in target_mesh.wires if wire.id == origin_id),
            None,
        )
        if origin_wire is None:
            raise LookupError(f"origin Wire {origin_id!r} is not in the source Mesh")
        prepared_removals.append((fork_id, origin_id, origin_wire))

    for change in addition_changes:
        if not isinstance(change, ForkWireChange):
            raise TypeError("Wire additions must contain ForkWireChange values")
        if not isinstance(change.fork_id, str) or not change.fork_id:
            raise ValueError("Wire additions require a fork_id")
        fork_wire = next(
            (
                wire
                for wire in snapshot.fork_mesh.wires
                if wire.id == change.fork_id
            ),
            None,
        )
        if fork_wire is None:
            raise LookupError(
                f"fork Wire addition ID {change.fork_id!r} is not in the fork Mesh"
            )
        if change.fork_id in fork_to_origin:
            raise ValueError(
                f"fork Wire addition ID {change.fork_id!r} is already in the manifest"
            )
        source = _resolve_origin_endpoint(change.source, fork_to_origin, target_mesh)
        destination = _resolve_origin_endpoint(
            change.destination,
            fork_to_origin,
            target_mesh,
        )
        prepared_additions.append((change, fork_wire, source, destination))

    summary = {
        "changes": tuple(sorted(changes)),
        "removals": tuple(sorted(removal_ids)),
        "additions": len(prepared_additions),
    }
    if approve(snapshot, "wire_graph", summary) is not True:
        raise PermissionError("fork Wire graph changes were not approved")

    applied: list[dict[str, Any]] = []
    for fork_wire, origin_id, origin_wire, source, destination, change in prepared_changes:
        origin_wire.source = source
        origin_wire.source_value = source.value
        origin_wire.destination = destination
        origin_wire.destination_value = destination.value
        origin_wire.relationship_kind = change.relationship_kind
        origin_wire.relationship_metadata = snapshot_payload(
            dict(change.relationship_metadata or {})
        )
        origin_wire._refresh_inherited_influence()
        if change.value is not None:
            origin_wire.value = change.value
        applied.append({
            "kind": "wire_change",
            "fork_id": fork_wire.id,
            "origin_id": origin_id,
        })

    for fork_id, origin_id, origin_wire in prepared_removals:
        target_mesh.remove_wire(origin_wire)
        applied.append({
            "kind": "wire_removal",
            "fork_id": fork_id,
            "origin_id": origin_id,
        })

    for change, fork_wire, source, destination in prepared_additions:
        origin_wire = Wire(
            source,
            destination,
            mesh=target_mesh,
            relationship_kind=change.relationship_kind,
            relationship_metadata=dict(change.relationship_metadata or {}),
        )
        if change.value is not None:
            origin_wire.value = change.value
        origin_to_fork[origin_wire.id] = fork_wire.id
        fork_to_origin[fork_wire.id] = origin_wire.id
        applied.append({
            "kind": "wire_addition",
            "fork_id": fork_wire.id,
            "origin_id": origin_wire.id,
        })

    return tuple(applied)

def _resolve_origin_endpoint(
    reference: BlockReference | WireReference,
    fork_to_origin: dict[str, str],
    target_mesh: Mesh,
) -> Block | Wire:
    if not isinstance(reference, (BlockReference, WireReference)):
        raise TypeError("Wire endpoints must be BlockReference or WireReference")
    fork_id = (
        reference.block_id
        if isinstance(reference, BlockReference)
        else reference.wire_id
    )
    if fork_id not in fork_to_origin:
        raise LookupError(
            f"fork endpoint reference {fork_id!r} is outside the snapshot manifest"
        )
    origin_id = fork_to_origin[fork_id]
    for entity in target_mesh.entities:
        if entity.id == origin_id:
            if isinstance(reference, BlockReference) and isinstance(entity, Block):
                return entity
            if isinstance(reference, WireReference) and isinstance(entity, Wire):
                return entity
    raise LookupError(
        f"origin endpoint {origin_id!r} is not in the source Mesh"
    )

def _reverse_remap_payload(
    value: Any,
    fork_to_origin: dict[str, str],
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
                _reverse_remap_payload(
                    item,
                    fork_to_origin,
                    adapter_registry,
                    owner_id,
                )
                for item in value
            ]
        return {
            key: _reverse_remap_payload(
                item,
                fork_to_origin,
                adapter_registry,
                owner_id,
            )
            for key, item in value.items()
        }
    if isinstance(value, BlockReference):
        if value.block_id not in fork_to_origin:
            raise LookupError(
                f"Block reference {value.block_id!r} is outside the fork manifest "
                f"for {owner_id}"
            )
        return BlockReference(fork_to_origin[value.block_id])
    if isinstance(value, WireReference):
        if value.wire_id not in fork_to_origin:
            raise LookupError(
                f"Wire reference {value.wire_id!r} is outside the fork manifest "
                f"for {owner_id}"
            )
        return WireReference(fork_to_origin[value.wire_id])
    if isinstance(value, OperationDescriptor):
        inputs = {
            name: _reverse_remap_payload(
                reference,
                fork_to_origin,
                adapter_registry,
                owner_id,
            )
            for name, reference in value.inputs.items()
        }
        arguments = _reverse_remap_payload(
            dict(value.arguments),
            fork_to_origin,
            adapter_registry,
            owner_id,
        )
        return OperationDescriptor(
            operation_id=value.operation_id,
            arguments=arguments,
            inputs=inputs,
        )
    if isinstance(value, (BinaryPayload, CodeArtifact)):
        return snapshot_payload(value, adapter_registry=adapter_registry)
    if kind is PayloadKind.SCALAR:
        return value
    raise TypeError(f"unsupported fork result payload type: {type(value).__name__}")

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Mesh.serialization import (
    deserialize_mesh,
    serialize_mesh,
)
from The_Quantum_Tunnel.Primitive.Payload import (
    DiskBlobStore,
    PayloadAdapterRegistry,
    payload_adapter_registry,
)
from .models import MeshForkSnapshot, _SNAPSHOT_FORMAT, _SNAPSHOT_VERSION


def save_fork_snapshot(
    snapshot: MeshForkSnapshot,
    path: str | os.PathLike[str],
    *,
    blob_store: DiskBlobStore | None = None,
) -> Path:
    """Save a resumable host-side fork bundle as an atomic JSON file."""
    if not isinstance(snapshot, MeshForkSnapshot):
        raise TypeError("snapshot must be a MeshForkSnapshot")
    if not isinstance(path, (str, os.PathLike)):
        raise TypeError("snapshot path must be a path")
    if blob_store is not None and not isinstance(blob_store, DiskBlobStore):
        raise TypeError("blob_store must be a DiskBlobStore")

    manifest = dict(snapshot.host_manifest)
    origin_to_fork = manifest.get("origin_to_fork")
    fork_to_origin = manifest.get("fork_to_origin")
    if not isinstance(origin_to_fork, dict) or not isinstance(fork_to_origin, dict):
        raise ValueError("fork snapshot manifest ID maps are invalid")

    envelope = {
        "format": _SNAPSHOT_FORMAT,
        "version": _SNAPSHOT_VERSION,
        "graph": json.loads(snapshot.graph_json),
        "manifest": manifest,
        "blob_store": str(blob_store.root) if blob_store is not None else None,
    }
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".pi-snapshot-",
        dir=target.parent,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(
                envelope,
                handle,
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, target)
    except Exception:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
        raise
    return target

def load_fork_snapshot(
    path: str | os.PathLike[str],
    *,
    source_mesh: Mesh,
    adapter_registry: PayloadAdapterRegistry = payload_adapter_registry,
) -> MeshForkSnapshot:
    """Load and validate a host-side fork snapshot bundle."""
    if not isinstance(path, (str, os.PathLike)):
        raise TypeError("snapshot path must be a path")
    if not isinstance(source_mesh, Mesh):
        raise TypeError("source_mesh must be a Mesh instance")
    if not isinstance(adapter_registry, PayloadAdapterRegistry):
        raise TypeError("adapter_registry must be a PayloadAdapterRegistry")

    snapshot_path = Path(path).expanduser()
    try:
        envelope = json.loads(snapshot_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError("fork snapshot is not valid JSON") from error
    except FileNotFoundError as error:
        raise LookupError(f"fork snapshot {snapshot_path} does not exist") from error
    if not isinstance(envelope, dict):
        raise ValueError("fork snapshot envelope must be an object")
    if set(envelope) != {"format", "version", "graph", "manifest", "blob_store"}:
        raise ValueError("fork snapshot envelope has invalid keys")
    if envelope["format"] != _SNAPSHOT_FORMAT:
        raise ValueError(f"unsupported snapshot format {envelope['format']!r}")
    if type(envelope["version"]) is not int or envelope["version"] != _SNAPSHOT_VERSION:
        raise ValueError(f"unsupported snapshot version {envelope['version']!r}")

    graph_envelope = envelope["graph"]
    if not isinstance(graph_envelope, dict):
        raise ValueError("saved fork graph must be an object")
    graph_json = json.dumps(
        graph_envelope,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    manifest = envelope["manifest"]
    if not isinstance(manifest, dict):
        raise ValueError("fork snapshot manifest must be an object")
    if manifest.get("format") != "pi.fork" or manifest.get("version") != 1:
        raise ValueError("unsupported fork snapshot manifest")

    origin_to_fork = manifest.get("origin_to_fork")
    fork_to_origin = manifest.get("fork_to_origin")
    if not isinstance(origin_to_fork, dict) or not isinstance(fork_to_origin, dict):
        raise ValueError("fork snapshot manifest ID maps are invalid")
    if set(origin_to_fork.values()) != set(fork_to_origin):
        raise ValueError("fork snapshot manifest ID maps are inconsistent")
    if any(
        fork_to_origin[fork_id] != origin_id
        for origin_id, fork_id in origin_to_fork.items()
    ):
        raise ValueError("fork snapshot manifest reverse map is inconsistent")

    blob_store_path = envelope["blob_store"]
    blob_store = (
        DiskBlobStore(blob_store_path)
        if blob_store_path is not None
        else None
    )
    fork_mesh = deserialize_mesh(
        graph_json,
        blob_store=blob_store,
        adapter_registry=adapter_registry,
    )
    fork_block_ids = {block.id for block in fork_mesh.blocks}
    fork_wire_ids = {wire.id for wire in fork_mesh.wires}
    manifest_fork_ids = set(origin_to_fork.values())
    if manifest_fork_ids != fork_block_ids | fork_wire_ids:
        raise ValueError("fork snapshot entities do not match its manifest")
    if fork_block_ids & fork_wire_ids:
        raise ValueError("fork snapshot has conflicting Block/Wire IDs")

    return MeshForkSnapshot(
        fork_mesh=fork_mesh,
        graph_json=graph_json,
        host_manifest=manifest,
        source_mesh=source_mesh,
        adapter_registry=adapter_registry,
    )

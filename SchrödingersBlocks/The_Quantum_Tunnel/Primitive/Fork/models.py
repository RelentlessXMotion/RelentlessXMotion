from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Payload import (
    BlockReference,
    PayloadAdapterRegistry,
    WireReference,
    payload_adapter_registry,
)


@dataclass(frozen=True)
class MeshForkSnapshot:
    fork_mesh: Mesh
    graph_json: str
    host_manifest: dict[str, Any]
    source_mesh: Mesh
    adapter_registry: PayloadAdapterRegistry = payload_adapter_registry

    @property
    def origin_to_fork_ids(self) -> dict[str, str]:
        return dict(self.host_manifest["origin_to_fork"])

    @property
    def fork_to_origin_ids(self) -> dict[str, str]:
        return dict(self.host_manifest["fork_to_origin"])

ForkApprovalCallback = Callable[[Any, str, Any], bool]


@dataclass(frozen=True)
class ForkWireChange:
    source: BlockReference | WireReference
    destination: BlockReference | WireReference
    relationship_kind: str | None = None
    relationship_metadata: Mapping[str, Any] | None = None
    value: Any = 0
    fork_id: str | None = None

_SNAPSHOT_FORMAT = "pi.fork_snapshot"

_SNAPSHOT_VERSION = 1

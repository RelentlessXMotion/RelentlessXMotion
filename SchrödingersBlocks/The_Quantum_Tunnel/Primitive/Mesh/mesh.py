from typing import Any

from The_Quantum_Tunnel.Primitive.Annals.identity import Ancestry
from The_Quantum_Tunnel.Primitive.Legacy.influence import Influence
from The_Quantum_Tunnel.Primitive.Mesh.tree_render_0 import TreeRenderer
from The_Quantum_Tunnel.Primitive.Payload import BlockReference, WireReference


class Mesh:
    """Organize Block/Wire membership, relationships, and graph references."""

    def __init__(self) -> None:
        self.ancestry = Ancestry()
        self._entities: dict[str, Any] = {}
        self._blocks: dict[str, Any] = {}
        self._wires: dict[str, Any] = {}

    @property
    def blocks(self) -> tuple[Any, ...]:
        return tuple(self._blocks.values())

    @property
    def wires(self) -> tuple[Any, ...]:
        return tuple(self._wires.values())

    @property
    def entities(self) -> tuple[Any, ...]:
        return tuple(self._entities.values())

    def add_block(self, block: Any) -> None:
        if getattr(block, "mesh", None) is not self:
            raise ValueError("Block must belong to this Mesh")
        entity_id = self._entity_id(block)
        self._ensure_id_available(entity_id, block)
        self._register_entity(entity_id, block)
        self._blocks[entity_id] = block

    def add_wire(self, wire: Any) -> None:
        if getattr(wire, "mesh", None) is not self:
            raise ValueError("Wire must belong to this Mesh")

        endpoints = (wire.source, wire.destination)
        endpoint_ids = tuple(self._entity_id(endpoint) for endpoint in endpoints)
        wire_id = self._entity_id(wire)
        self._ensure_id_available(wire_id, wire)
        for endpoint, endpoint_id in zip(endpoints, endpoint_ids):
            endpoint_mesh = getattr(endpoint, "mesh", None)
            if endpoint_mesh is not None and endpoint_mesh is not self:
                raise ValueError("Wire endpoints must belong to the same Mesh")
            self._ensure_id_available(endpoint_id, endpoint)

        for endpoint, endpoint_id in zip(endpoints, endpoint_ids):
            self._register_entity(endpoint_id, endpoint)
        self._register_entity(wire_id, wire)
        self._wires[wire_id] = wire

    def _register_wire_shell(self, wire: Any) -> None:
        if getattr(wire, "mesh", None) is not self:
            raise ValueError("Wire must belong to this Mesh")
        wire_id = self._entity_id(wire)
        self._ensure_id_available(wire_id, wire)
        self._register_entity(wire_id, wire)
        self._wires[wire_id] = wire

    def remove_wire(self, wire: Any) -> None:
        """Remove an existing Wire from this Mesh without removing endpoints."""
        if getattr(wire, "mesh", None) is not self:
            raise ValueError("Wire must belong to this Mesh")
        wire_id = self._entity_id(wire)
        if self._wires.get(wire_id) is not wire:
            raise LookupError(f"{wire_id} is not a member Wire of this Mesh")
        del self._wires[wire_id]
        del self._entities[wire_id]

    def outgoing_wires(
        self,
        entity: Any,
        *,
        relationship_kind: str | None = None,
    ) -> tuple[Any, ...]:
        self._require_member(entity)
        return tuple(
            wire
            for wire in self._wires.values()
            if wire.source is entity
            and (
                relationship_kind is None
                or wire.relationship_kind == relationship_kind
            )
        )

    def contained_subgraph(self, root: Any) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
        """Return the cycle-safe contains closure and all internal Wires."""
        self._require_member(root)
        entities: list[Any] = []
        pending = [root]
        visited: set[int] = set()
        while pending:
            current = pending.pop()
            if id(current) in visited:
                continue
            visited.add(id(current))
            entities.append(current)
            for wire in reversed(
                self.outgoing_wires(
                    current,
                    relationship_kind="contains",
                )
            ):
                pending.append(wire.destination)

        entity_identities = {id(entity) for entity in entities}
        internal_wires = tuple(
            wire
            for wire in self._wires.values()
            if id(wire.source) in entity_identities
            and id(wire.destination) in entity_identities
        )
        return tuple(entities), internal_wires

    def resolve_reference(
        self,
        reference: BlockReference | WireReference,
    ) -> Any:
        if isinstance(reference, BlockReference):
            entity = self._blocks.get(reference.block_id)
        elif isinstance(reference, WireReference):
            entity = self._wires.get(reference.wire_id)
        else:
            raise TypeError("reference must be a BlockReference or WireReference")
        if entity is None:
            raise LookupError(f"reference {reference!r} is not in this Mesh")
        influence = getattr(entity, "influence", None)
        if not isinstance(influence, Influence):
            raise TypeError("referenced entity must provide an Influence instance")
        if not influence.can_observe:
            raise PermissionError(f"{entity.id} is not permitted to be observed")
        return entity

    def render(self, root: Any, *, show_values: bool = True) -> None:
        TreeRenderer().render(root, show_values=show_values)

    def _require_member(self, entity: Any) -> None:
        entity_id = self._entity_id(entity)
        if self._entities.get(entity_id) is not entity:
            raise ValueError(f"{entity_id} is not a member of this Mesh")

    def _register_entity(self, entity_id: str, entity: Any) -> None:
        self._entities[entity_id] = entity

    def _ensure_id_available(self, entity_id: str, entity: Any) -> None:
        existing = self._entities.get(entity_id)
        if existing is not None and existing is not entity:
            raise ValueError(f"entity ID {entity_id!r} is already in this Mesh")

    @staticmethod
    def _entity_id(entity: Any) -> str:
        entity_id = getattr(entity, "id", None)
        if not isinstance(entity_id, str) or not entity_id:
            raise TypeError("Mesh entities must provide a non-empty string ID")
        return entity_id


_default_mesh: Mesh | None = None


def default_mesh() -> Mesh:
    global _default_mesh
    if _default_mesh is None:
        _default_mesh = Mesh()
    return _default_mesh

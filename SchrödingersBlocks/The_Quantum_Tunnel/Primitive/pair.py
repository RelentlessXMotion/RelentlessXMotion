import re
from typing import Any, Callable, Mapping

from The_Quantum_Tunnel.Primitive.Annals.history import History
from The_Quantum_Tunnel.Primitive.Annals.metadata import Metadata
from The_Quantum_Tunnel.Primitive.Flux.delta import DeltaRuntime
from The_Quantum_Tunnel.Primitive.Legacy import (
    Inheritance,
    Influence,
    Possibility,
    PossibilitySet,
)
from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh, default_mesh
from The_Quantum_Tunnel.Primitive.Mesh.tree_render_0 import render_tree
from The_Quantum_Tunnel.Primitive.Payload import (
    payload_values_equal,
    snapshot_payload,
    summarize_payload,
    validate_payload,
)

def _allocate_entity_id(
    mark: str,
    current_number: int,
    requested_id: str | None,
) -> tuple[str, int]:
    if requested_id is None:
        return f"{mark}{current_number}", current_number + 1
    if not isinstance(requested_id, str) or not requested_id:
        raise ValueError("entity ID must be a non-empty string")
    match = re.fullmatch(rf"{re.escape(mark)}(\d+)", requested_id)
    if match is not None:
        current_number = max(current_number, int(match.group(1)) + 1)
    return requested_id, current_number


class Block:
    id_mark = "B"
    id_number = 0

    def __init__(
        self,
        value: Any = 0,
        *,
        mesh: Mesh | None = None,
        id: str | None = None,
        influence: Influence | None = None,
        ancestor: Any | None = None,
    ) -> None:
        validate_payload(value, allow_python_objects=True)
        if mesh is not None and not isinstance(mesh, Mesh):
            raise TypeError("mesh must be a Mesh instance")
        self.mesh = mesh if mesh is not None else default_mesh()
        self.ancestry = self.mesh.ancestry
        self.id, Block.id_number = _allocate_entity_id(
            Block.id_mark,
            Block.id_number,
            id,
        )
        self._value = snapshot_payload(value)
        self.influence = influence or Influence(
            name=f"{self.id}.influence",
            can_modify=True,
            lineage=(self.id,),
        )
        self.inheritance: list[Inheritance] = []
        self.possibilities = PossibilitySet()
        self.history = History({
            "ID": self.id,
            "Value": self.value,
            "events": [],
        })
        self.metadata = Metadata(self, ancestry=self.ancestry)
        if ancestor is not None:
            self.inherit_from(ancestor)
        self.mesh.add_block(self)

    @property
    def value(self) -> Any:
        return snapshot_payload(self._value)

    @value.setter
    def value(self, new_value: Any) -> None:
        validate_payload(new_value, allow_python_objects=True)
        if not hasattr(self, "history"):
            self._value = snapshot_payload(new_value)
            return
        if payload_values_equal(new_value, self._value):
            return
        DeltaRuntime.interact(
            self,
            self,
            lambda current: (
                new_value if not payload_values_equal(current, new_value) else current
            ),
            explanation=f"{self.id} changed its value",
        )

    def _apply_flux_value(self, new_value: Any) -> None:
        validate_payload(new_value, allow_python_objects=True)
        self._value = snapshot_payload(new_value)

    def set_value(self, new_value: Any) -> None:
        self.value = new_value

    def inherit_from(self, ancestor: Any) -> Inheritance:
        ancestor_influence = getattr(ancestor, "influence", None)
        if not isinstance(ancestor_influence, Influence):
            raise TypeError("ancestor must provide an Influence instance")
        self.influence = self.influence.merge(ancestor_influence)
        inheritance = Inheritance(ancestor=ancestor, descendant=self)
        self.inheritance.append(inheritance)
        self.ancestry.add_ancestry(
            ancestor, self, {"relation": "inherited-influence"}
        )
        return inheritance

    def add_possibility(self, possibility: Possibility) -> None:
        self.possibilities.add(possibility)

    def link(self, ancestor: Any, descendant: Any, metadata: Any = None):
        return self.ancestry.add_ancestry(ancestor, descendant, metadata=metadata)

    def __repr__(self):
        return f"{self.id}"

    def __str__(self):
        return f":{self.id}:{summarize_payload(self.value)}:"


class Wire:
    id_mark = "W"
    id_number = 0

    def __init__(
        self,
        source: Any,
        destination: Any,
        *,
        mesh: Mesh | None = None,
        id: str | None = None,
        influence: Influence | None = None,
        relationship_kind: str | None = None,
        relationship_metadata: Mapping[str, Any] | None = None,
    ) -> None:
        source_mesh = getattr(source, "mesh", None)
        destination_mesh = getattr(destination, "mesh", None)
        if mesh is None:
            if (
                source_mesh is not None
                and destination_mesh is not None
                and source_mesh is not destination_mesh
            ):
                raise ValueError("wire endpoints must belong to the same Mesh")
            mesh = source_mesh if source_mesh is not None else destination_mesh
            if mesh is None:
                mesh = default_mesh()
        if not isinstance(mesh, Mesh):
            raise TypeError("mesh must be a Mesh instance")
        if source_mesh is not None and source_mesh is not mesh:
            raise ValueError("source belongs to a different Mesh")
        if destination_mesh is not None and destination_mesh is not mesh:
            raise ValueError("destination belongs to a different Mesh")
        if relationship_kind is not None:
            if not isinstance(relationship_kind, str):
                raise TypeError("relationship_kind must be a string")
            relationship_kind = relationship_kind.strip()
            if not relationship_kind:
                raise ValueError("relationship_kind must be a non-empty string")
        if relationship_metadata is None:
            relationship_metadata = {}
        if not isinstance(relationship_metadata, Mapping):
            raise TypeError("relationship_metadata must be a mapping")
        relationship_metadata = dict(relationship_metadata)
        validate_payload(relationship_metadata)

        self.mesh = mesh
        self.ancestry = self.mesh.ancestry
        self.id, Wire.id_number = _allocate_entity_id(
            Wire.id_mark,
            Wire.id_number,
            id,
        )
        self.relationship_kind = relationship_kind
        self.relationship_metadata = snapshot_payload(relationship_metadata)
        self._value: str | int | float = 0
        self.source = source
        self.source_value = source.value
        self.destination = destination
        self.destination_value = destination.value

        source_influence = getattr(source, "influence", None)
        destination_influence = getattr(destination, "influence", None)
        if not isinstance(source_influence, Influence) or not isinstance(
            destination_influence, Influence
        ):
            raise TypeError("wire endpoints must provide Influence instances")
        self.influence = influence or Influence(
            name=f"{self.id}.influence",
            lineage=(self.id,),
        ).merge(source_influence, destination_influence)
        self.inheritance = [
            Inheritance(ancestor=source, descendant=self),
            Inheritance(ancestor=destination, descendant=self),
        ]
        self.possibilities = PossibilitySet()
        self.history = History({
            "ID": self.id,
            "Source": self.source.id,
            "Destination": self.destination.id,
            "events": [],
        })
        self.metadata = Metadata(self, ancestry=self.ancestry)
        self.mesh.add_wire(self)
        self.ancestry.add_ancestry(source, self, {"relation": "source"})
        self.ancestry.add_ancestry(destination, self, {"relation": "destination"})

    @classmethod
    def _allocate_graph_shell(
        cls,
        *,
        mesh: Mesh,
        entity_id: str,
        value: Any,
        relationship_kind: str | None,
        relationship_metadata: Mapping[str, Any],
    ) -> "Wire":
        if relationship_kind is not None:
            if not isinstance(relationship_kind, str):
                raise TypeError("relationship_kind must be a string")
            relationship_kind = relationship_kind.strip()
            if not relationship_kind:
                raise ValueError("relationship_kind must be a non-empty string")
        if not isinstance(relationship_metadata, Mapping):
            raise TypeError("relationship_metadata must be a mapping")
        relationship_metadata = dict(relationship_metadata)
        validate_payload(relationship_metadata)
        validate_payload(value)

        wire = cls.__new__(cls)
        wire.mesh = mesh
        wire.ancestry = mesh.ancestry
        wire.id, cls.id_number = _allocate_entity_id(
            cls.id_mark,
            cls.id_number,
            entity_id,
        )
        wire.relationship_kind = relationship_kind
        wire.relationship_metadata = snapshot_payload(relationship_metadata)
        wire._value = value
        wire.source = None
        wire.source_value = None
        wire.destination = None
        wire.destination_value = None
        wire.influence = Influence(
            name=f"{wire.id}.influence",
            lineage=(wire.id,),
        )
        wire.inheritance = []
        wire.possibilities = PossibilitySet()
        wire.history = History({
            "ID": wire.id,
            "Source": None,
            "Destination": None,
            "events": [],
        })
        wire.metadata = Metadata(wire, ancestry=wire.ancestry)
        return wire

    def _connect_graph_endpoints(self, source: Any, destination: Any) -> None:
        self.mesh._require_member(source)
        self.mesh._require_member(destination)
        source_influence = getattr(source, "influence", None)
        destination_influence = getattr(destination, "influence", None)
        if not isinstance(source_influence, Influence) or not isinstance(
            destination_influence, Influence
        ):
            raise TypeError("wire endpoints must provide Influence instances")

        self.source = source
        self.source_value = source.value
        self.destination = destination
        self.destination_value = destination.value
        self.inheritance = [
            Inheritance(ancestor=source, descendant=self),
            Inheritance(ancestor=destination, descendant=self),
        ]
        self.history = History({
            "ID": self.id,
            "Source": source.id,
            "Destination": destination.id,
            "events": [],
        })
        self._refresh_inherited_influence()
        self.ancestry.add_ancestry(source, self, {"relation": "source"})
        self.ancestry.add_ancestry(
            destination,
            self,
            {"relation": "destination"},
        )

    def _refresh_inherited_influence(self) -> None:
        self.influence = Influence(
            name=f"{self.id}.influence",
            lineage=(self.id,),
        ).merge(self.source.influence, self.destination.influence)

    @property
    def value(self) -> str | int | float:
        return self._value

    @value.setter
    def value(self, new_value: str | int | float) -> None:
        if not hasattr(self, "history"):
            self._value = new_value
            return
        if new_value == self._value:
            return
        DeltaRuntime.interact(
            self,
            self,
            lambda current: new_value if current != new_value else current,
            explanation=f"{self.id} changed its value",
        )

    def _apply_flux_value(self, new_value: str | int | float) -> None:
        self._value = new_value

    def add_possibility(self, possibility: Possibility) -> None:
        self.possibilities.add(possibility)

    def transmit(
        self,
        transition: Callable[[Any], Any] | None = None,
        *,
        possibility: Possibility | None = None,
        explanation: str | None = None,
    ) -> dict[str, Any]:
        return DeltaRuntime.interact(
            self.source,
            self.destination,
            transition,
            wire=self,
            possibility=possibility,
            explanation=explanation,
        )

    def reverse_values(self):
        source_value = self.source.value
        destination_value = self.destination.value
        DeltaRuntime.interact(
            self.destination,
            self.source,
            lambda current: destination_value if current != destination_value else current,
            wire=self,
            explanation=f"{self.id} reversed endpoint values",
        )
        DeltaRuntime.interact(
            self.source,
            self.destination,
            lambda current: source_value if current != source_value else current,
            wire=self,
            explanation=f"{self.id} reversed endpoint values",
        )
        return self

    def __repr__(self):
        return f"{self.id}"

    def __str__(self):
        return f"{self.id}: {self.source}--[{self.id}]--{self.destination}"

if __name__ == "__main__":
    
    block_000 = Block(); block_000.value = 0
    block_001 = Block(); block_001.value = 0
    
    wire_0000 = Wire(block_000, block_001)
    
    block_000.link(block_000, block_001)
    block_000.link(block_001, wire_0000)
    
    print(f"START\n")
    print("Legend")
    print("Blocks = :B0:0: = Value | Wire = --(WO)--  = Connection  |")
    print("                                   [W0] = In-Graph Object|")
    print(f"Blocks")
    print(f"\n{block_000} : {block_000.metadata}\n")
    print(f"{block_001} : {block_001.metadata}\n")
    print(f"Wires\n")
    print(f"{wire_0000} : {wire_0000.metadata}")
    print(" |")
    print(f" +--Graph Structure-", f"-|Wire_000: Ancestry {wire_0000.ancestry.edges}")
    print(f"         |              {wire_0000.history}")
    render_tree(wire_0000)
    print("SchrodingersBlocks$")
    
    print()
    print("     ##DEBUG##")
    print()
    
    print(f"    State-History\n")
    print(f"Block_000 {block_000.history}")
    print(f"Block_001 {block_001.history}")
    print(f"Wire_0000 {wire_0000.history}")
    
    print(f"\n  Lineage-Ancestry\n")
    print(f"Block_000 {block_000.ancestry.edges}")
    print(f"Block_001 {block_001.ancestry.edges}")
    print(f"Wire_0000 {wire_0000.ancestry.edges}")

    print(f"\n   Object-Metadata\n")
    print(f"Block_000 {block_000.metadata}")
    print(f"Block_001 {block_001.metadata}")
    print(f"Wire_0000 {wire_0000.metadata}")
    
    print(f"\nReverse Values\n")
    print(wire_0000)
    print(wire_0000.reverse_values())
    
    print(f"\nEND")
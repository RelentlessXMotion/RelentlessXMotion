from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from The_Quantum_Tunnel.Primitive.Legacy.causality import Cause, Effect


@dataclass
class Influence:
    """Defines rules of engagement and inherited behavioral DNA."""

    name: str = "influence"
    visibility: str = "internal"
    mutability: str = "controlled"
    replication: str = "conditional"
    can_observe: bool = True
    can_modify: bool = False
    can_replicate: bool = False
    affinity: dict[str, float] = field(default_factory=dict)
    resistance: dict[str, float] = field(default_factory=dict)
    propagation_rules: tuple[str, ...] = ("lineage", "local")
    connection_rules: tuple[str, ...] = ("adjacent", "inherited")
    observation_rules: tuple[str, ...] = ("recorded",)
    lineage: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    can_execute: bool = False

    def merge(self, *others: "Influence") -> "Influence":
        merged = Influence(
            name=self.name,
            visibility=self.visibility,
            mutability=self.mutability,
            replication=self.replication,
            can_observe=self.can_observe,
            can_modify=self.can_modify,
            can_replicate=self.can_replicate,
            can_execute=self.can_execute,
            affinity=dict(self.affinity),
            resistance=dict(self.resistance),
            propagation_rules=self.propagation_rules,
            connection_rules=self.connection_rules,
            observation_rules=self.observation_rules,
            lineage=self.lineage,
            metadata=dict(self.metadata),
        )

        for other in others:
            merged.affinity.update(other.affinity)
            merged.resistance.update(other.resistance)
            merged.propagation_rules = tuple(dict.fromkeys(merged.propagation_rules + other.propagation_rules))
            merged.connection_rules = tuple(dict.fromkeys(merged.connection_rules + other.connection_rules))
            merged.observation_rules = tuple(dict.fromkeys(merged.observation_rules + other.observation_rules))
            merged.can_observe = merged.can_observe or other.can_observe
            merged.can_modify = merged.can_modify or other.can_modify
            merged.can_replicate = merged.can_replicate or other.can_replicate
            merged.can_execute = merged.can_execute or other.can_execute
            merged.lineage = tuple(dict.fromkeys(merged.lineage + other.lineage))
            merged.metadata.update(other.metadata)

        return merged

    def applies_to(self, entity: Any) -> bool:
        return entity is not None

    def create_cause(
        self,
        explanation: str,
        *,
        id: str | None = None,
        lineage: tuple[str, ...] = (),
        metadata: dict[str, Any] | None = None,
    ) -> Cause:
        from The_Quantum_Tunnel.Primitive.Legacy.causality import Cause

        artifact_influence = Influence(
            name=f"{id or 'cause'}.influence",
            lineage=(*lineage, *((id,) if id is not None else ())),
        ).merge(self)
        return Cause(
            explanation=explanation,
            lineage=lineage,
            metadata={} if metadata is None else dict(metadata),
            id=id,
            influence=artifact_influence,
        )

    def create_effect(
        self,
        before: Any,
        after: Any,
        *,
        cause: Cause | None = None,
        id: str | None = None,
        lineage: tuple[str, ...] = (),
        metadata: dict[str, Any] | None = None,
    ) -> Effect:
        from The_Quantum_Tunnel.Primitive.Legacy.causality import Effect

        inherited_influence = (
            cause.influence
            if cause is not None and cause.influence is not None
            else self
        )
        artifact_lineage = (
            *lineage,
            *((cause.id,) if cause is not None and cause.id is not None else ()),
            *((id,) if id is not None else ()),
        )
        artifact_influence = Influence(
            name=f"{id or 'effect'}.influence",
            lineage=artifact_lineage,
        ).merge(inherited_influence)
        return Effect(
            before=before,
            after=after,
            lineage=lineage,
            metadata={} if metadata is None else dict(metadata),
            id=id,
            influence=artifact_influence,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "visibility": self.visibility,
            "mutability": self.mutability,
            "replication": self.replication,
            "can_observe": self.can_observe,
            "can_modify": self.can_modify,
            "can_replicate": self.can_replicate,
            "can_execute": self.can_execute,
            "affinity": dict(self.affinity),
            "resistance": dict(self.resistance),
            "propagation_rules": list(self.propagation_rules),
            "connection_rules": list(self.connection_rules),
            "observation_rules": list(self.observation_rules),
            "lineage": list(self.lineage),
            "metadata": dict(self.metadata),
        }

    def __bool__(self) -> bool:
        return bool(self.as_dict())

    def __str__(self) -> str:
        return (
            f"Influence({self.name}, observe={self.can_observe}, "
            f"modify={self.can_modify}, replicate={self.can_replicate}, "
            f"execute={self.can_execute})"
        )

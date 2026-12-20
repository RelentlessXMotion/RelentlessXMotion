from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Inheritance:
    """Records Influence flow from an ancestor to a descendant."""

    ancestor: Any | None = None
    descendant: Any | None = None
    lineage: tuple[Any, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.lineage:
            self.lineage = tuple(
                item for item in (self.ancestor, self.descendant) if item is not None
            )

    @property
    def chain(self) -> tuple[Any, ...]:
        return self.lineage

    def record(self) -> dict[str, Any]:
        return {
            "ancestor": getattr(self.ancestor, "id", self.ancestor),
            "descendant": getattr(self.descendant, "id", self.descendant),
            "lineage": [getattr(item, "id", item) for item in self.lineage],
            "metadata": dict(self.metadata),
        }

    def __str__(self) -> str:
        return f"Inheritance({self.record()})"


Inheritence = Inheritance

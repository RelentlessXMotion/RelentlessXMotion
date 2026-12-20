from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Possibility:
    """Represents a possible action or outcome that is enabled by current influence."""

    name: str
    condition: Callable[[dict[str, Any]], bool] | None = None
    outcome: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def evaluate(self, context: dict[str, Any] | None = None) -> bool:
        context = context or {}
        if self.condition is None:
            return True
        return bool(self.condition(context))

    def apply(self, context: dict[str, Any] | None = None) -> Any:
        if not self.evaluate(context):
            raise ValueError(f"Possibility '{self.name}' is not valid in the supplied context.")
        return self.outcome

    def __bool__(self) -> bool:
        return True

    def __str__(self) -> str:
        return f"Possibility({self.name})"


@dataclass
class PossibilitySet:
    """A collection of possible states or actions available under a given influence."""

    possibilities: list[Possibility] = field(default_factory=list)

    def add(self, possibility: Possibility) -> None:
        self.possibilities.append(possibility)

    def __bool__(self) -> bool:
        return bool(self.possibilities)

    def valid(self, context: dict[str, Any] | None = None) -> list[Possibility]:
        return [item for item in self.possibilities if item.evaluate(context)]

    def choose(self, context: dict[str, Any] | None = None, *, index: int = 0) -> Possibility:
        candidates = self.valid(context)
        if not candidates:
            raise ValueError("No valid possibilities were found for this context.")
        return candidates[index % len(candidates)]

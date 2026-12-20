from typing import Any

from The_Quantum_Tunnel.Primitive.Annals.history import History
from The_Quantum_Tunnel.Primitive.Annals.lineage import Lineage


class Ancestry:

    def __init__(self) -> None:
        self.edges: list[Lineage] = []
        self.history = History(initial_state = {"Edge_IDs": [edge.id for edge in self.edges]})

    def add_ancestry(
        self,
        ancestor: Any,
        descendant: Any,
        metadata: Any = None,
    ) -> Lineage:
        edge = Lineage(ancestor, descendant,  metadata)
        self.edges.append(edge)
        self.history.transition(
            edge_ids=[current_edge.id for current_edge in self.edges]
        )
        return edge

    def ancestors_of(self, obj: Any) -> list[Any]:
        return self._traverse(obj, reverse=True)

    def descendants_of(self, obj: Any) -> list[Any]:
        return self._traverse(obj, reverse=False)

    def _traverse(
        self,
        obj: Any,
        *,
        reverse: bool,
    ) -> list[Any]:

        found: list[Any] = []

        visited = {id(obj)}

        pending = [
            edge.ancestor if reverse else edge.descendant
            for edge in self.edges
            if (
                edge.descendant if reverse
                else edge.ancestor
            ) is obj
        ]

        while pending:

            current = pending.pop()

            if id(current) in visited:
                continue

            visited.add(id(current))
            found.append(current)

            pending.extend(
                edge.ancestor if reverse else edge.descendant
                for edge in self.edges
                if (
                    edge.descendant if reverse
                    else edge.ancestor
                ) is current
            )

        return found

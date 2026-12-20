from typing import Any
from The_Quantum_Tunnel.Primitive.Annals.history import History

class Lineage:
    next_id = 0
    id_mark = "L"

    def __init__(
        self,
        ancestor: Any,
        descendant: Any,
        metadata: Any,
    ) -> None:

        self.ancestor = ancestor
        self.descendant = descendant
        self.metadata = metadata

        self.id = f"{Lineage.id_mark}{Lineage.next_id}"
        Lineage.next_id += 1

        self.link = (ancestor, descendant)

        self.history = History({
            "id": self.id,
            "ancestor": ancestor,
            "descendant": descendant,
            "metadata": metadata,
        })

    @property
    def record(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "ancestor_id": getattr(self.ancestor, "id", None),
            "descendant_id": getattr(self.descendant, "id", None),
            "metadata": self.metadata,
        }

    def __repr__(self) -> str:
        return (
            f"Lineage("
            f"ID = {self.id!r}, "
            f"Ancestor = {self.ancestor!r}, "
            f"Descendant = {self.descendant!r}"
            f")"
        )

    def __str__(self) -> str:
        return (
            f"{self.id} "
            f"{getattr(self.ancestor, 'id', None)} -> "
            f"{getattr(self.descendant, 'id', None)}"
        )

#from typing import Any
#from history import History

#class Lineage:
#    id_mark = "L"
#    id_number = 0
#    def __init__(self, ancestor: Any, descendant: Any, **metadata) -> None:
#        self.id = f"{Lineage.id_mark}{Lineage.id_number}"
#        Lineage.id_number += 1
#        self.graph = []
#
#        self.ancestor = ancestor
#        self.descendant = descendant
#        self.metadata = metadata
#        
#        self.link = (ancestor, descendant)
#        
#        self.history = History({
#            "id": self.id,
#            "ancestor": ancestor,
#            "descendant": descendant,
#            "metadata": metadata
#            })
#    def __repr__(self) -> str:
#        return (
#            f"Lineage("
#            f"id={self.id!r}, "
#            f"ancestor = {self.ancestor!r} "
#            f"descendant = {self.descendant!r}"
#            f")"
#            )
#    def __str__(self) -> str:
#        return (
#            f"{self.id} "
#            f"{self.ancestor} -> "
#            f"{self.descendant}"
#            )
#Lineage_history = History()
#ancestry = Ancestry()
#
#block_000 = Block()
#block_001 = Block()
#
#wire_000 = Wire(block_000, block_001)
#
#ancestry.link(block_000, block_001)
#block_000.link(block_000, wire_000)
#
#print(History)
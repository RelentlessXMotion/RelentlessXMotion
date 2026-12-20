from typing import Any

from The_Quantum_Tunnel.Primitive.Annals.identity import Ancestry


class Metadata:
    def __init__(self, obj: Any, ancestry: Ancestry | None = None) -> None:
        self.object = obj
        self.ancestry = (
            ancestry
            if ancestry is not None
            else getattr(obj, "ancestry", None) or Ancestry()
        )

    @property
    def record(self) -> dict[str, Any]:
        return {
            "ID": getattr(self.object, "id", None),
            "Ancestors": [
                getattr(item, "id", None)
                for item in self.ancestry.ancestors_of(self.object)
            ],
            "Descendants": [
                getattr(item, "id", None)
                for item in self.ancestry.descendants_of(self.object)
            ],
        }

    def __str__(self) -> str:
        record = self.record
        return (
            f"Metadata: (ID = {record['ID']}, "
            f"Ancestors = {record['Ancestors']}, "
            f"Descendants = {record['Descendants']})"
        )
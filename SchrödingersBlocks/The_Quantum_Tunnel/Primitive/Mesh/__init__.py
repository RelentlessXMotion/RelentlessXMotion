from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .mesh import Mesh

__all__ = ["Mesh"]


def __getattr__(name: str) -> type[Mesh]:
    if name == "Mesh":
        from .mesh import Mesh

        return Mesh
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

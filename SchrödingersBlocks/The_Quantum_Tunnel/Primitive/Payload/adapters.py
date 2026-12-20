from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .types import _require_nonempty_string


@dataclass(frozen=True)
class PayloadAdapter:
    """Trusted adapter for one concrete Python object type."""

    type_id: str
    version: int
    python_type: type
    encode: Callable[[Any], Any]
    decode: Callable[[Any], Any]
    snapshot: Callable[[Any], Any] | None = None
    summarize: Callable[[Any], str] | None = None

    def __post_init__(self) -> None:
        _require_nonempty_string("type_id", self.type_id)
        if type(self.version) is not int or self.version < 1:
            raise ValueError("adapter version must be a positive integer")
        if not isinstance(self.python_type, type):
            raise TypeError("python_type must be a Python type")
        if not callable(self.encode) or not callable(self.decode):
            raise TypeError("adapter encode and decode must be callable")
        if self.snapshot is not None and not callable(self.snapshot):
            raise TypeError("adapter snapshot must be callable")
        if self.summarize is not None and not callable(self.summarize):
            raise TypeError("adapter summarize must be callable")


class PayloadAdapterRegistry:
    """Host-trusted registry of explicit Python-object adapters."""

    def __init__(self) -> None:
        self._by_type: dict[type, PayloadAdapter] = {}
        self._by_id: dict[tuple[str, int], PayloadAdapter] = {}

    def register(self, adapter: PayloadAdapter) -> PayloadAdapter:
        if not isinstance(adapter, PayloadAdapter):
            raise TypeError("adapter must be a PayloadAdapter")
        existing_type = self._by_type.get(adapter.python_type)
        if existing_type is not None and existing_type is not adapter:
            raise ValueError(
                f"adapter already registered for {adapter.python_type!r}"
            )
        key = (adapter.type_id, adapter.version)
        existing_id = self._by_id.get(key)
        if existing_id is not None and existing_id is not adapter:
            raise ValueError(
                f"adapter already registered for {adapter.type_id}@{adapter.version}"
            )
        self._by_type[adapter.python_type] = adapter
        self._by_id[key] = adapter
        return adapter

    def get_for_value(self, value: Any) -> PayloadAdapter | None:
        return self._by_type.get(type(value))

    def get(self, type_id: str, version: int) -> PayloadAdapter:
        try:
            return self._by_id[(type_id, version)]
        except KeyError as error:
            raise LookupError(
                f"payload adapter {type_id}@{version} is not registered"
            ) from error


payload_adapter_registry = PayloadAdapterRegistry()

from typing import Any


class History:
    def __init__(self, initial_state: dict[str, Any]) -> None:
        self._current_state = dict(initial_state)
        self.record = [dict(self._current_state)]

    @property
    def current_state(self) -> dict[str, Any]:
        return dict(self._current_state)

    def transition(self, **changes: Any) -> dict[str, Any]:
        self._current_state.update(changes)
        snapshot = dict(self._current_state)
        self.record.append(snapshot)
        return dict(snapshot)

    def record_event(self, event: dict[str, Any]) -> dict[str, Any]:
        events = list(self._current_state.get("events", []))
        events.append(dict(event))
        return self.transition(events=events)

    def __iter__(self):
        return iter(self.record)

    def __len__(self) -> int:
        return len(self.record)

    def __getitem__(self, index: int) -> dict[str, Any]:
        return self.record[index]

    def __str__(self) -> str:
        return f"History({self.record})"
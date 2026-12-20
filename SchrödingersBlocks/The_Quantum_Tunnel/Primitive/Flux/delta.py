from typing import Any, Callable

from The_Quantum_Tunnel.Primitive.Annals.history import History
from The_Quantum_Tunnel.Primitive.Flux.change import Change
from The_Quantum_Tunnel.Primitive.Legacy import (
    Causality,
    Influence,
    Possibility,
)
from The_Quantum_Tunnel.Primitive.Payload import snapshot_payload, validate_payload


class DeltaRuntime:
    def __init__(self, state, transition):
        self.state = state
        self.transition = transition
        self.phase_count = 0
        self.history = []
        self.annals = History({"events": 0})

    def step(self):
        before = self.state
        self.state = self.transition(self.state)
        self.phase_count += 1
        events = self.annals.current_state["events"] + 1

        phase = {
            "number": self.phase_count,
            "events": events,
            "change": Change(before, self.state),
        }
        self.annals.transition(events=events, phase=phase)
        self.history.append(phase)
        return phase

    @staticmethod
    def interact(
        source: Any,
        destination: Any,
        transition: Callable[[Any], Any] | None = None,
        *,
        wire: Any | None = None,
        possibility: Possibility | None = None,
        explanation: str | None = None,
    ) -> dict[str, Any]:
        participants = [source, destination]
        if wire is not None:
            participants.append(wire)

        source_influence = getattr(source, "influence", None)
        destination_influence = getattr(destination, "influence", None)
        if not isinstance(source_influence, Influence) or not isinstance(
            destination_influence, Influence
        ):
            raise TypeError("interaction endpoints must provide Influence instances")
        if not source_influence.can_observe:
            raise PermissionError(f"{source.id} is not permitted to initiate an interaction")
        if not destination_influence.can_modify:
            raise PermissionError(f"{destination.id} is not permitted to be modified")
        if wire is not None:
            wire_influence = getattr(wire, "influence", None)
            if not isinstance(wire_influence, Influence):
                raise TypeError("wire must provide an Influence instance")
            if not wire_influence.can_modify:
                raise PermissionError(f"{wire.id} is not permitted to propagate changes")
            forward = wire.source is source and wire.destination is destination
            reverse = wire.source is destination and wire.destination is source
            bidirectional = (
                "directional" not in wire_influence.connection_rules
                or "bidirectional" in wire_influence.connection_rules
            )
            if not forward and not (reverse and bidirectional):
                raise ValueError("wire does not connect the interaction endpoints")
        elif source is not destination:
            raise ValueError("interactions between distinct objects require a Wire")

        participants = list({id(item): item for item in participants}.values())
        for participant in participants:
            if not isinstance(getattr(participant, "history", None), History):
                raise TypeError("interaction participants must provide Annals History")

        current_state = destination.value
        event_history = destination.history.current_state.get("events", [])
        context = {
            "source": source,
            "destination": destination,
            "wire": wire,
            "source_value": source.value,
            "destination_value": current_state,
            "influence": source_influence.merge(
                destination_influence,
                *((wire.influence,) if wire is not None else ()),
            ),
            "event_count": len(event_history),
            "history": tuple(event_history),
        }

        available: list[Possibility] = []
        if possibility is not None:
            available.append(possibility)
        else:
            for participant in participants:
                possibility_set = getattr(participant, "possibilities", None)
                if possibility_set is not None:
                    available.extend(possibility_set.valid(context))
        selected = available[0] if available else None
        if possibility is not None and not possibility.evaluate(context):
            raise ValueError(
                f"Possibility '{possibility.name}' is not valid in the supplied context."
            )
        if possibility is None:
            registered = any(
                bool(getattr(participant, "possibilities", None))
                for participant in participants
            )
            if registered and not available:
                raise ValueError("No valid possibilities were found for this interaction.")

        if transition is None:
            if selected is not None and callable(selected.outcome):
                transition = selected.outcome
            elif selected is not None and selected.outcome is not None:
                transition = lambda state: (
                    selected.outcome if selected.outcome is not None else state
                )
            else:
                transition = lambda state: state

        after = transition(source.value)
        validate_payload(after, allow_python_objects=True)
        after = snapshot_payload(after)
        event_number = len(event_history) + 1
        event_id = f"{destination.id}:E{event_number}"
        lineage = tuple(
            getattr(participant, "id", str(id(participant)))
            for participant in participants
        )
        interaction_influence = context["influence"]
        cause = interaction_influence.create_cause(
            explanation=explanation or f"{source.id} influenced {destination.id}",
            id=f"{event_id}:cause",
            lineage=lineage,
            metadata={"possibility": selected.name if selected is not None else None},
        )
        effect = interaction_influence.create_effect(
            before=current_state,
            after=after,
            cause=cause,
            id=f"{event_id}:effect",
            lineage=lineage,
            metadata={"source": source.id, "destination": destination.id},
        )
        causality = Causality(
            cause=cause,
            effect=effect,
            lineage=lineage,
            metadata={"event_id": event_id},
        )
        event = {
            "id": event_id,
            "causality": causality.record(),
            "influence": context["influence"].as_dict(),
            "possibility": selected.name if selected is not None else None,
        }

        apply_value = getattr(destination, "_apply_flux_value", None)
        if callable(apply_value):
            apply_value(after)
        else:
            destination.value = after
        if wire is not None:
            wire.source_value = source.value
            wire.destination_value = destination.value
        destination.history.transition(Value=snapshot_payload(after))
        ancestry = getattr(destination, "ancestry", None)
        if ancestry is not None:
            for participant in participants:
                ancestry.add_ancestry(participant, cause, {"relation": "cause"})
            ancestry.add_ancestry(cause, effect, {"relation": "effect"})
        for participant in participants:
            history = participant.history
            history.record_event(event)
            feedback = Influence(
                name=f"{participant.id}.annals",
                lineage=(event_id,),
                metadata={
                    "annals_events": len(history.current_state["events"]),
                    "last_cause": cause.explanation,
                    "last_effect": {"before": current_state, "after": after},
                },
            )
            participant.influence = participant.influence.merge(feedback)

        return {
            "id": event_id,
            "change": Change(current_state, after),
            "cause": cause,
            "effect": effect,
            "causality": causality,
            "possibility": selected,
            "influence": context["influence"],
        }

    def run(self, phases):
        if phases < 0:
            raise ValueError("phases must be zero or more")

        results = []
        for _ in range(phases):
            results.append(self.step())
        return results
    
if __name__ == "__main__":
    def transition(state):
        return state + 1

    delta_runtime = DeltaRuntime(state=0, transition=transition)
    results = delta_runtime.run(phases=5)
    for phase in results:
        print(f"Phase {phase['number']}: {phase['change'].before} -> {phase['change'].after}")
        print(f"               Events: {phase['events']}")
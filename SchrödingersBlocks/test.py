import sys
import time

from The_Quantum_Tunnel.Primitive.Legacy.possibility import Possibility
from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.pair import Block, Wire


def main() -> None:
    source = Block(value=0)
    destination = Block(value=0)
    wire = Wire(source, destination)

    wire.add_possibility(
        Possibility(
            name="initial propagation",
            condition=lambda context: context["event_count"] == 0,
            outcome=lambda value: value + 3,
        )
    )
    wire.add_possibility(
        Possibility(
            name="history-driven propagation",
            condition=lambda context: context["event_count"] > 0,
            outcome=lambda value: value + 10,
        )
    )

    mesh = Mesh()
    interactive = sys.stdout.isatty()
    events = []

    def show_graph(title: str) -> None:
        if interactive:
            print("\033[2J\033[H", end="")
        print(title)
        mesh.render(wire)
        if interactive:
            sys.stdout.flush()
            time.sleep(0.5)

    for _ in range(2):
        show_graph(f"Before next event: {destination.id}={destination.value}")
        event = wire.transmit()
        change = event["change"]
        show_graph(f"After {event['id']}: {change.before} -> {change.after}")
        events.append(event)

    print("Event details:")
    for event in events:
        print(
            f"{event['id']}: {event['change'].before} -> "
            f"{event['change'].after} ({event['possibility'].name})"
        )
        print(f"  Cause: {event['cause'].explanation}")
        print(f"  Effect: {event['effect'].before} -> {event['effect'].after}")

    print(f"Recorded destination events: {len(destination.history.current_state['events'])}")
    print(f"Annals feedback: {destination.influence.metadata['annals_events']}")


if __name__ == "__main__":
    main()

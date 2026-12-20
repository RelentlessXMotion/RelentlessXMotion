from typing import Any

from The_Quantum_Tunnel.Primitive.Payload import summarize_payload


class TreeRenderer:
    """Render a rooted Block/Wire structure as an ASCII diagram."""

    def render(self, root: Any, *, show_values: bool = True) -> None:
        def endpoints(wire: Any) -> list[Any]:
            result = []
            if hasattr(wire, "source"):
                result.append(wire.source)
            if hasattr(wire, "destination"):
                result.append(wire.destination)
            return result

        seen = set()
        order = []

        def visit(block: Any) -> None:
            if id(block) in seen:
                return
            seen.add(id(block))
            for endpoint in endpoints(block):
                visit(endpoint)
            order.append(block)

        visit(root)

        depth = {id(root): 0}
        for block in reversed(order):
            for endpoint in endpoints(block):
                depth[id(endpoint)] = max(
                    depth.get(id(endpoint), 0),
                    depth[id(block)] + 1,
                )

        max_depth = max(depth.values())

        def label_of(block: Any) -> str:
            if endpoints(block):
                wire = block
                if show_values and hasattr(wire, "value"):
                    return f"{wire.id}:{wire.value}"
                return wire.id
            if show_values and hasattr(block, "value"):
                return f":{block.id}:{summarize_payload(block.value)}:"
            return block.id

        labels = {
            id(block): label_of(block)
            for block in order
        }
        max_label_width = max(map(len, labels.values()), default=0)
        max_wire_label_width = max(
            (
                len(labels[id(block)])
                for block in order
                if endpoints(block)
            ),
            default=0,
        )
        x_spacing = max(max_label_width + 2, max_wire_label_width + 8)
        y_spacing = 4
        margin = x_spacing // 2 + 2

        columns = {}
        next_leaf = 0

        def place(block: Any) -> int:
            nonlocal next_leaf
            block_id = id(block)
            if block_id in columns:
                return columns[block_id]

            connected = endpoints(block)
            if not connected:
                column = next_leaf * x_spacing + margin
                next_leaf += 1
            else:
                child_columns = [place(endpoint) for endpoint in connected]
                column = (min(child_columns) + max(child_columns)) // 2
            columns[block_id] = column
            return column

        place(root)

        def position(block: Any) -> tuple[int, int]:
            block_id = id(block)
            return (
                columns[block_id],
                depth[block_id] * y_spacing,
            )

        width = max(columns.values()) + margin + (max_label_width + 1) // 2 + 2
        height = max_depth * y_spacing + 2
        canvas = [[" "] * width for _ in range(height)]

        def mark(x: int, y: int, character: str) -> None:
            if not (0 <= x < width and 0 <= y < height):
                return
            current = canvas[y][x]
            canvas[y][x] = character if current in (" ", character) else "+"

        for block in order:
            connected = endpoints(block)
            if not connected:
                continue

            wire = block
            _, wire_y = position(wire)
            endpoint_columns = [position(endpoint)[0] for endpoint in connected]
            left, right = min(endpoint_columns), max(endpoint_columns)

            for x in range(left + 1, right):
                mark(x, wire_y, "-")

            for endpoint in connected:
                endpoint_x, endpoint_y = position(endpoint)
                mark(endpoint_x, wire_y, ".")
                for y in range(wire_y + 1, endpoint_y):
                    mark(endpoint_x, y, "|")

        for block in order:
            x, y = position(block)
            label = labels[id(block)]
            start = x - len(label) // 2

            if endpoints(block):
                for index in range(start - 1, start + len(label) + 1):
                    if 0 <= index < width and canvas[y][index] == "-":
                        canvas[y][index] = " "

            for index, character in enumerate(label):
                if 0 <= start + index < width:
                    canvas[y][start + index] = character

        leftmost = min(
            (
                x
                for row in canvas
                for x, character in enumerate(row)
                if character != " "
            ),
            default=0,
        )
        print()
        for row in canvas:
            print("".join(row[leftmost:]).rstrip())


def render_tree(root: Any, show_values: bool = True) -> None:
    """Compatibility wrapper for callers of the original rendering function."""
    TreeRenderer().render(root, show_values=show_values)

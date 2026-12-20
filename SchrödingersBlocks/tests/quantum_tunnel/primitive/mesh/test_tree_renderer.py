import re
import unittest
from contextlib import redirect_stdout
from io import StringIO

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Mesh.tree_render_0 import render_tree
from The_Quantum_Tunnel.Primitive.pair import Block, Wire


class TreeRendererTests(unittest.TestCase):
    def test_wire_endpoints_have_room_for_their_labels(self) -> None:
        source = Block("source")
        destination = Block("destination")
        wire = Wire(source, destination)

        for render in (render_tree, Mesh().render):
            output = StringIO()
            with self.subTest(renderer=render), redirect_stdout(output):
                render(wire)

            diagram = output.getvalue()
            source_label = f":{source.id}:{source.value}:"
            destination_label = f":{destination.id}:{destination.value}:"
            self.assertIn(source_label, diagram)
            self.assertIn(destination_label, diagram)
            self.assertNotIn(source_label + destination_label, diagram)
            self.assertIn("-", diagram)
            self.assertIn("|", diagram)

    def test_wire_id_is_embedded_in_its_connector(self) -> None:
        wire = Wire(Block(), Block())
        output = StringIO()

        with redirect_stdout(output):
            Mesh().render(wire)

        diagram = output.getvalue()
        wire_row = next(line for line in diagram.splitlines() if wire.id in line)

        wire_label = f"{wire.id}:{wire.value}"
        self.assertRegex(
            wire_row,
            rf"\.-+\s+{re.escape(wire_label)}\s+-+\.",
        )
        self.assertIn(wire_label, wire_row)
        self.assertNotIn(f":{wire_label}:", wire_row)
        self.assertIn(f":{wire.source.id}:0:", diagram)
        self.assertIn(f":{wire.destination.id}:0:", diagram)

    def test_diagram_has_no_left_margin(self) -> None:
        wire = Wire(Block(), Block())
        output = StringIO()

        with redirect_stdout(output):
            Mesh().render(wire)

        content_lines = [
            line for line in output.getvalue().splitlines() if line.strip()
        ]
        self.assertTrue(any(not line.startswith(" ") for line in content_lines))

if __name__ == "__main__":
    unittest.main()

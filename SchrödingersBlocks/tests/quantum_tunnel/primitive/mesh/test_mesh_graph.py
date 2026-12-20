import unittest

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from The_Quantum_Tunnel.Primitive.Payload import BlockReference, WireReference


class MeshGraphTests(unittest.TestCase):
    def test_membership_and_typed_reference_resolution(self) -> None:
        mesh = Mesh()
        block = Block("block", mesh=mesh)
        other = Block("other", mesh=mesh)
        wire = Wire(block, other)

        self.assertEqual(mesh.blocks, (block, other))
        self.assertEqual(mesh.wires, (wire,))
        self.assertIs(mesh.resolve_reference(BlockReference(block.id)), block)
        self.assertIs(mesh.resolve_reference(WireReference(wire.id)), wire)

    def test_reference_resolution_checks_observation_permission(self) -> None:
        mesh = Mesh()
        block = Block("private", mesh=mesh)
        block.influence.can_observe = False

        with self.assertRaisesRegex(PermissionError, "not permitted to be observed"):
            mesh.resolve_reference(BlockReference(block.id))

    def test_cross_mesh_wires_are_rejected(self) -> None:
        first_mesh = Mesh()
        second_mesh = Mesh()
        first = Block("first", mesh=first_mesh)
        second = Block("second", mesh=second_mesh)

        with self.assertRaisesRegex(ValueError, "same Mesh"):
            Wire(first, second)

    def test_containment_walk_handles_cycles_and_keeps_only_internal_wires(self) -> None:
        mesh = Mesh()
        root = Block("root", mesh=mesh)
        child = Block("child", mesh=mesh)
        shared = Block("shared", mesh=mesh)
        boundary = Block("boundary", mesh=mesh)
        contained = Wire(root, child, relationship_kind="contains")
        nested = Wire(child, shared, relationship_kind="contains")
        internal = Wire(root, shared, relationship_kind="uses")
        cycle = Wire(shared, root, relationship_kind="contains")
        inbound = Wire(boundary, child, relationship_kind="uses")
        outbound = Wire(root, boundary, relationship_kind="uses")

        entities, wires = mesh.contained_subgraph(root)

        self.assertEqual(set(entities), {root, child, shared})
        self.assertEqual(set(wires), {contained, nested, internal, cycle})
        self.assertNotIn(inbound, wires)
        self.assertNotIn(outbound, wires)

    def test_relationship_metadata_is_separate_and_snapshotted(self) -> None:
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        destination = Block("destination", mesh=mesh)
        relationship_metadata = {"position": [1, 2]}

        wire = Wire(
            source,
            destination,
            relationship_kind="contains",
            relationship_metadata=relationship_metadata,
        )
        relationship_metadata["position"].append(3)

        self.assertEqual(wire.relationship_kind, "contains")
        self.assertEqual(wire.relationship_metadata, {"position": [1, 2]})
        self.assertEqual(wire.metadata.record["ID"], wire.id)


if __name__ == "__main__":
    unittest.main()

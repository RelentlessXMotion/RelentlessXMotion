import unittest
import json
import tempfile
from pathlib import Path

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Fork import (
    ForkWireChange,
    apply_fork_block_results,
    apply_fork_wire_results,
    create_contained_fork,
    create_whole_mesh_fork,
    load_fork_snapshot,
    save_fork_snapshot,
)
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from The_Quantum_Tunnel.Primitive.Payload import (
    BlockReference,
    PayloadKind,
    payload_kind,
)
from The_Quantum_Tunnel.Primitive.Payload import DiskBlobStore


class MeshForkTests(unittest.TestCase):
    def test_contained_fork_remaps_ids_and_keeps_only_internal_wires(self) -> None:
        mesh = Mesh()
        root = Block(
            {"child": BlockReference("missing")},
            mesh=mesh,
            id="root",
        )
        child = Block("child", mesh=mesh, id="child")
        boundary = Block("boundary", mesh=mesh, id="boundary")
        contained = Wire(
            root,
            child,
            mesh=mesh,
            id="contained",
            relationship_kind="contains",
        )
        boundary_wire = Wire(
            root,
            boundary,
            mesh=mesh,
            id="boundary-wire",
            relationship_kind="uses",
        )
        root.value = {"child": BlockReference(child.id)}

        snapshot = create_contained_fork(mesh, root)
        fork_root = next(
            block
            for block in snapshot.fork_mesh.blocks
            if block.id == snapshot.origin_to_fork_ids["root"]
        )

        self.assertEqual(snapshot.host_manifest["scope"], "contained")
        self.assertEqual(
            set(snapshot.origin_to_fork_ids),
            {"root", "child", "contained"},
        )
        self.assertNotIn("boundary", snapshot.origin_to_fork_ids)
        self.assertNotIn("boundary-wire", snapshot.origin_to_fork_ids)
        self.assertEqual(len(snapshot.fork_mesh.wires), 1)
        fork_child_id = snapshot.origin_to_fork_ids["child"]
        fork_root_value = fork_root.value
        self.assertEqual(
            fork_root_value["child"].block_id,
            fork_child_id,
        )

    def test_whole_mesh_fork_has_explicit_scope_and_includes_all_entities(self) -> None:
        mesh = Mesh()
        first = Block("first", mesh=mesh, id="first")
        second = Block("second", mesh=mesh, id="second")
        wire = Wire(first, second, mesh=mesh, id="whole-wire")

        snapshot = create_whole_mesh_fork(mesh)

        self.assertEqual(snapshot.host_manifest["scope"], "whole_mesh")
        self.assertEqual(
            set(snapshot.origin_to_fork_ids),
            {"first", "second", "whole-wire"},
        )
        first_id = snapshot.origin_to_fork_ids["first"]
        second_id = snapshot.origin_to_fork_ids["second"]
        fork_wire = snapshot.fork_mesh.wires[0]
        self.assertNotEqual(first.id, first_id)
        self.assertNotEqual(second.id, second_id)
        self.assertEqual(fork_wire.source.id, first_id)
        self.assertEqual(fork_wire.destination.id, second_id)

    def test_external_reference_fails_and_original_graph_is_not_mutated(self) -> None:
        mesh = Mesh()
        root = Block("root", mesh=mesh, id="root")
        outside = Block("outside", mesh=mesh, id="outside")
        root.value = {"outside": BlockReference("outside")}
        Wire(root, root, mesh=mesh, id="root-self")

        before = root.value
        with self.assertRaisesRegex(LookupError, "outside fork scope"):
            create_contained_fork(mesh, root)
        self.assertEqual(root.value, before)

    def test_unadapted_python_object_fails_fork_creation(self) -> None:
        mesh = Mesh()
        root = Block(object(), mesh=mesh, id="root")

        with self.assertRaisesRegex(TypeError, "unadapted Python object"):
            create_contained_fork(mesh, root)

    def test_history_is_host_manifest_only_and_clearly_opaque(self) -> None:
        mesh = Mesh()
        root = Block("root", mesh=mesh, id="root")
        root.history.transition(Value="changed")

        snapshot = create_contained_fork(mesh, root, include_history=True)

        self.assertIn("root", snapshot.host_manifest["histories"])
        self.assertEqual(
            snapshot.host_manifest["histories"]["root"][-1]["Value"],
            "changed",
        )
        self.assertNotIn(
            "histories",
            snapshot.graph_json,
        )

    def test_host_manifest_validates_fork_to_origin_mapping(self) -> None:
        mesh = Mesh()
        root = Block("root", mesh=mesh, id="origin")
        snapshot = create_whole_mesh_fork(mesh)

        fork_id = snapshot.origin_to_fork_ids["origin"]
        self.assertEqual(snapshot.fork_to_origin_ids[fork_id], "origin")
        self.assertNotEqual(fork_id, "origin")
        self.assertEqual(payload_kind(root.value), PayloadKind.SCALAR)

    def test_apply_fork_result_requires_approval_and_uses_flux(self) -> None:
        mesh = Mesh()
        root = Block("before", mesh=mesh, id="origin")
        snapshot = create_whole_mesh_fork(mesh)
        fork_id = snapshot.origin_to_fork_ids["origin"]
        approvals = []

        events = apply_fork_block_results(
            snapshot,
            {fork_id: "after"},
            approve=lambda *_args: approvals.append(_args) or True,
        )

        self.assertEqual(root.value, "after")
        self.assertEqual(len(events), 1)
        self.assertEqual(len(approvals), 1)
        self.assertEqual(root.history.current_state["Value"], "after")

    def test_apply_fork_result_rejects_unapproved_change(self) -> None:
        mesh = Mesh()
        root = Block("before", mesh=mesh, id="origin")
        snapshot = create_whole_mesh_fork(mesh)
        fork_id = snapshot.origin_to_fork_ids["origin"]

        with self.assertRaisesRegex(PermissionError, "was not approved"):
            apply_fork_block_results(
                snapshot,
                {fork_id: "after"},
                approve=lambda *_args: False,
            )
        self.assertEqual(root.value, "before")

    def test_apply_fork_result_rejects_unknown_and_non_block_fork_ids(self) -> None:
        mesh = Mesh()
        root = Block("before", mesh=mesh, id="origin")
        first = Block("first", mesh=mesh, id="first")
        wire = Wire(root, first, mesh=mesh, id="wire")
        snapshot = create_whole_mesh_fork(mesh)

        with self.assertRaisesRegex(LookupError, "not in the snapshot manifest"):
            apply_fork_block_results(
                snapshot,
                {"unknown": "value"},
                approve=lambda *_args: True,
            )
        fork_wire_id = snapshot.origin_to_fork_ids["wire"]
        with self.assertRaisesRegex(LookupError, "is not a fork Block"):
            apply_fork_block_results(
                snapshot,
                {fork_wire_id: "value"},
                approve=lambda *_args: True,
            )

    def test_apply_fork_result_remaps_fork_reference_back_to_origin(self) -> None:
        mesh = Mesh()
        root = Block("root", mesh=mesh, id="root")
        child = Block("child", mesh=mesh, id="child")
        Wire(root, child, mesh=mesh, id="contains", relationship_kind="contains")
        snapshot = create_contained_fork(mesh, root)
        fork_root_id = snapshot.origin_to_fork_ids["root"]
        fork_child_id = snapshot.origin_to_fork_ids["child"]

        apply_fork_block_results(
            snapshot,
            {fork_root_id: {"child": BlockReference(fork_child_id)}},
            approve=lambda *_args: True,
        )

        self.assertEqual(root.value["child"], BlockReference("child"))

    def test_apply_fork_wire_change_updates_origin_wire(self) -> None:
        mesh = Mesh()
        source = Block("source", mesh=mesh, id="source")
        destination = Block("destination", mesh=mesh, id="destination")
        other = Block("other", mesh=mesh, id="other")
        wire = Wire(source, destination, mesh=mesh, id="wire")
        snapshot = create_whole_mesh_fork(mesh)
        fork_wire_id = snapshot.origin_to_fork_ids["wire"]
        fork_source_id = snapshot.origin_to_fork_ids["source"]
        fork_destination_id = snapshot.origin_to_fork_ids["destination"]
        fork_other_id = snapshot.origin_to_fork_ids["other"]

        applied = apply_fork_wire_results(
            snapshot,
            changes={
                fork_wire_id: ForkWireChange(
                    source=BlockReference(fork_source_id),
                    destination=BlockReference(fork_other_id),
                    relationship_kind="contains",
                    relationship_metadata={"position": [2]},
                    value=7,
                )
            },
            approve=lambda *_args: True,
        )

        self.assertEqual(wire.destination, other)
        self.assertEqual(wire.relationship_kind, "contains")
        self.assertEqual(wire.relationship_metadata, {"position": [2]})
        self.assertEqual(wire.value, 7)
        self.assertEqual(applied[0]["kind"], "wire_change")

    def test_apply_fork_wire_removal_and_addition(self) -> None:
        mesh = Mesh()
        source = Block("source", mesh=mesh, id="source")
        destination = Block("destination", mesh=mesh, id="destination")
        wire = Wire(source, destination, mesh=mesh, id="wire")
        snapshot = create_whole_mesh_fork(mesh)
        fork_wire_id = snapshot.origin_to_fork_ids["wire"]
        fork_source_id = snapshot.origin_to_fork_ids["source"]
        fork_destination_id = snapshot.origin_to_fork_ids["destination"]

        fork_added = Wire(
            snapshot.fork_mesh.blocks[0],
            snapshot.fork_mesh.blocks[1],
            mesh=snapshot.fork_mesh,
            id="FW-added",
            relationship_kind="uses",
        )

        applied = apply_fork_wire_results(
            snapshot,
            removals=(fork_wire_id,),
            additions=(ForkWireChange(
                source=BlockReference(fork_source_id),
                destination=BlockReference(fork_destination_id),
                relationship_kind="contains",
                relationship_metadata={"new": True},
                value=3,
                fork_id=fork_added.id,
            ),),
            approve=lambda *_args: True,
        )

        self.assertEqual(len([result for result in applied if result["kind"] == "wire_removal"]), 1)
        additions = [result for result in applied if result["kind"] == "wire_addition"]
        self.assertEqual(len(additions), 1)
        origin_added = next(
            candidate
            for candidate in mesh.wires
            if candidate.id == additions[0]["origin_id"]
        )
        self.assertEqual(origin_added.source, source)
        self.assertEqual(origin_added.destination, destination)
        self.assertEqual(origin_added.relationship_kind, "contains")
        self.assertEqual(origin_added.relationship_metadata, {"new": True})
        self.assertEqual(origin_added.value, 3)

    def test_apply_fork_wire_change_requires_approval(self) -> None:
        mesh = Mesh()
        source = Block("source", mesh=mesh, id="source")
        destination = Block("destination", mesh=mesh, id="destination")
        Wire(source, destination, mesh=mesh, id="wire")
        snapshot = create_whole_mesh_fork(mesh)
        fork_wire_id = snapshot.origin_to_fork_ids["wire"]

        with self.assertRaisesRegex(PermissionError, "were not approved"):
            apply_fork_wire_results(
                snapshot,
                removals=(fork_wire_id,),
                approve=lambda *_args: False,
            )
        self.assertEqual(len(mesh.wires), 1)

    def test_save_and_load_fork_snapshot_preserves_graph_and_manifest(self) -> None:
        mesh = Mesh()
        root = Block("root", mesh=mesh, id="root")
        child = Block("child", mesh=mesh, id="child")
        Wire(root, child, mesh=mesh, id="wire", relationship_kind="contains")
        snapshot = create_contained_fork(mesh, root)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fork.snapshot.json"
            save_fork_snapshot(snapshot, path)
            restored = load_fork_snapshot(path, source_mesh=mesh)

            self.assertEqual(restored.origin_to_fork_ids, snapshot.origin_to_fork_ids)
            self.assertEqual(restored.fork_to_origin_ids, snapshot.fork_to_origin_ids)
            self.assertEqual(restored.host_manifest["scope"], "contained")
            self.assertEqual(len(restored.fork_mesh.blocks), 2)
            self.assertEqual(len(restored.fork_mesh.wires), 1)

    def test_load_fork_snapshot_rejects_missing_and_wrong_version(self) -> None:
        mesh = Mesh()
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            with self.assertRaisesRegex(LookupError, "does not exist"):
                load_fork_snapshot(missing, source_mesh=mesh)

            invalid = Path(directory) / "invalid.json"
            invalid.write_text(json.dumps({
                "format": "pi.fork_snapshot",
                "version": 999,
                "graph": {},
                "manifest": {},
                "blob_store": None,
            }))
            with self.assertRaisesRegex(ValueError, "unsupported snapshot version"):
                load_fork_snapshot(invalid, source_mesh=mesh)

    def test_save_and_load_fork_snapshot_preserves_disk_blob_reference(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            blob_store = DiskBlobStore(Path(directory) / "blobs")
            mesh = Mesh()
            root = Block(
                __import__(
                    "The_Quantum_Tunnel.Primitive.Payload",
                    fromlist=["BinaryPayload"],
                ).BinaryPayload.from_bytes(
                    b"persistent",
                    "application/octet-stream",
                    blob_store=blob_store,
                ),
                mesh=mesh,
                id="root",
            )
            snapshot = create_whole_mesh_fork(
                mesh,
                blob_store=blob_store,
            )
            bundle = Path(directory) / "fork.snapshot.json"
            save_fork_snapshot(snapshot, bundle, blob_store=blob_store)
            restored = load_fork_snapshot(bundle, source_mesh=mesh)

            payload = restored.fork_mesh.blocks[0].value
            reopened_store = DiskBlobStore(Path(directory) / "blobs")
            self.assertEqual(payload.read(reopened_store), b"persistent")


if __name__ == "__main__":
    unittest.main()

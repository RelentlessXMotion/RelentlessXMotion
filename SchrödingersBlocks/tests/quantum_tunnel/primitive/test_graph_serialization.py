import unittest
from dataclasses import dataclass
import tempfile

from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Mesh.serialization import (
    deserialize_mesh,
    serialize_mesh,
)
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobStore,
    DiskBlobStore,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadAdapter,
    PayloadAdapterRegistry,
    WireReference,
)


class GraphSerializationTests(unittest.TestCase):
    def test_round_trip_preserves_ids_cycles_shared_entities_and_payloads(self) -> None:
        mesh = Mesh()
        root = Block(
            {
                "text": "document",
                "media": BinaryPayload(b"\x00gif", "image/gif", {"width": 1}),
                "code": CodeArtifact(
                    source="raise RuntimeError('must remain inert')",
                    runtime="python",
                    dependencies=("stdlib",),
                ),
                "operation": OperationDescriptor(
                    "demo.inspect@1",
                    arguments={"detail": True},
                    inputs={"target": BlockReference("shared")},
                ),
                "self": BlockReference("root"),
                "wire": WireReference("root-shared"),
            },
            mesh=mesh,
            id="root",
        )
        shared = Block(["child"], mesh=mesh, id="shared")
        other = Block({"reference": BlockReference("shared")}, mesh=mesh, id="other")
        root_shared = Wire(
            root,
            shared,
            id="root-shared",
            relationship_kind="contains",
            relationship_metadata={"position": [1, 2]},
        )
        other_shared = Wire(
            other,
            shared,
            id="other-shared",
            relationship_kind="contains",
        )
        shared_root = Wire(
            shared,
            root,
            id="shared-root",
            relationship_kind="contains",
        )
        root.influence.can_execute = True

        restored = deserialize_mesh(serialize_mesh(mesh))
        restored_blocks = {block.id: block for block in restored.blocks}
        restored_wires = {wire.id: wire for wire in restored.wires}
        restored_root = restored_blocks["root"]
        restored_shared = restored_blocks["shared"]

        self.assertIsNot(restored_root, root)
        self.assertEqual(restored_root.value["text"], "document")
        self.assertEqual(restored_root.value["media"].read(), b"\x00gif")
        self.assertEqual(restored_root.value["self"], BlockReference("root"))
        self.assertEqual(restored_root.value["wire"], WireReference("root-shared"))
        self.assertEqual(
            restored_root.value["operation"].inputs,
            {"target": BlockReference("shared")},
        )
        self.assertIs(restored_wires["root-shared"].source, restored_root)
        self.assertIs(restored_wires["root-shared"].destination, restored_shared)
        self.assertIs(restored_wires["other-shared"].destination, restored_shared)
        self.assertEqual(
            restored_wires["root-shared"].relationship_metadata,
            {"position": [1, 2]},
        )
        self.assertIs(
            restored_wires["shared-root"].destination,
            restored_root,
        )
        self.assertFalse(restored_root.influence.can_execute)
        self.assertEqual(
            set(restored.contained_subgraph(restored_root)[0]),
            {restored_root, restored_shared},
        )
        self.assertEqual(root_shared.id, restored_wires[root_shared.id].id)

    def test_round_trip_preserves_wire_to_wire_cycles(self) -> None:
        mesh = Mesh()
        first_block = Block("first", mesh=mesh, id="first-block")
        second_block = Block("second", mesh=mesh, id="second-block")
        first = Wire(first_block, second_block, mesh=mesh, id="first-wire")
        second = Wire(second_block, first_block, mesh=mesh, id="second-wire")
        first.source = second
        second.destination = first

        restored = deserialize_mesh(serialize_mesh(mesh))
        wires = {wire.id: wire for wire in restored.wires}

        self.assertIs(wires["first-wire"].source, wires["second-wire"])
        self.assertIs(wires["second-wire"].destination, wires["first-wire"])

    def test_blob_references_require_their_store_for_portable_round_trip(self) -> None:
        blob_store = BlobStore()
        media = BinaryPayload.from_bytes(
            b"shared media",
            "image/gif",
            blob_store=blob_store,
        )
        mesh = Mesh()
        Block(media, mesh=mesh, id="media")
        serialized = serialize_mesh(mesh, blob_store=blob_store)

        with self.assertRaisesRegex(ValueError, "requires its BlobStore"):
            deserialize_mesh(serialized)

        restored = deserialize_mesh(serialized, blob_store=blob_store)
        self.assertEqual(restored.blocks[0].value.read(blob_store), b"shared media")

    def test_disk_blob_store_round_trip_uses_persistent_reference(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = DiskBlobStore(directory)
            mesh = Mesh()
            media = BinaryPayload.from_bytes(
                b"persistent media",
                "application/octet-stream",
                blob_store=store,
            )
            Block(media, mesh=mesh, id="media")

            serialized = serialize_mesh(mesh, blob_store=store)
            reopened_store = DiskBlobStore(directory)
            restored = deserialize_mesh(
                serialized,
                blob_store=reopened_store,
            )

            self.assertEqual(
                restored.blocks[0].value.read(reopened_store),
                b"persistent media",
            )

    def test_serialization_rejects_nonportable_and_external_payloads(self) -> None:
        mesh = Mesh()
        block = Block(object(), mesh=mesh)
        with self.assertRaisesRegex(TypeError, "unsupported portable"):
            serialize_mesh(mesh)

        block.value = BlockReference("missing")
        with self.assertRaisesRegex(LookupError, "not in this Mesh"):
            serialize_mesh(mesh)

    def test_deserializer_rejects_unknown_versions_and_invalid_references(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported graph version"):
            deserialize_mesh(
                '{"format":"pi.graph","version":2,"blocks":[],"wires":[]}'
            )
        with self.assertRaisesRegex(LookupError, "not in this graph"):
            deserialize_mesh(
                '{"format":"pi.graph","version":1,"blocks":'
                '[{"id":"root","value":{"kind":"block_reference",'
                '"version":1,"id":"missing"}}],"wires":[]}'
            )

    def test_serialization_requires_observation_permission(self) -> None:
        mesh = Mesh()
        block = Block("private", mesh=mesh)
        block.influence.can_observe = False

        with self.assertRaisesRegex(PermissionError, "not permitted to be observed"):
            serialize_mesh(mesh)

    def test_registered_python_object_adapter_round_trip(self) -> None:
        @dataclass
        class Vector:
            values: list[int]

        registry = PayloadAdapterRegistry()
        registry.register(PayloadAdapter(
            type_id="test.vector",
            version=1,
            python_type=Vector,
            encode=lambda value: {"values": list(value.values)},
            decode=lambda state: Vector(list(state["values"])),
            snapshot=lambda value: Vector(list(value.values)),
            summarize=lambda value: f"Vector({len(value.values)})",
        ))
        mesh = Mesh()
        Block(Vector([1, 2]), mesh=mesh)

        serialized = serialize_mesh(mesh, adapter_registry=registry)
        restored = deserialize_mesh(serialized, adapter_registry=registry)
        restored_value = restored.blocks[0].value

        self.assertIsInstance(restored_value, Vector)
        self.assertEqual(restored_value.values, [1, 2])

    def test_unregistered_adapter_id_fails_during_deserialization(self) -> None:
        serialized = (
            '{"format":"pi.graph","version":1,"blocks":[{"id":"root","value":'
            '{"kind":"python_object","version":1,"type_id":"test.missing",'
            '"adapter_version":1,"state":{"kind":"scalar","version":1,'
            '"value":null}}}],"wires":[]}'
        )

        with self.assertRaisesRegex(LookupError, "not registered"):
            deserialize_mesh(serialized)


if __name__ == "__main__":
    unittest.main()

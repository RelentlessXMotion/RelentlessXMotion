import unittest

from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobReference,
    BlobStore,
)


class BlockPayloadTests(unittest.TestCase):
    def test_structured_values_are_copied_on_construction_read_and_write(self) -> None:
        initial = {"items": [1]}
        block = Block(initial)

        initial["items"].append(2)
        exposed = block.value
        exposed["items"].append(3)

        self.assertEqual(block.value, {"items": [1]})
        block.value = {"items": [4]}
        self.assertEqual(block.value, {"items": [4]})
        self.assertEqual(block.history[0]["Value"], {"items": [1]})

    def test_equal_structured_assignment_does_not_create_an_interaction(self) -> None:
        block = Block({"items": [1]})

        block.value = {"items": [1]}

        self.assertEqual(block.history.current_state["events"], [])

    def test_binary_history_and_rendering_do_not_include_media_bytes(self) -> None:
        block = Block(BinaryPayload(b"first", "image/gif"))
        block.value = BinaryPayload(b"second", "image/gif")

        effect = block.history.current_state["events"][-1]["causality"]["effect"]
        self.assertEqual(
            effect["after"],
            {
                "kind": "binary_media",
                "media_type": "image/gif",
                "byte_length": 6,
                "metadata": {},
            },
        )
        self.assertNotIn("second", str(block))

    def test_blob_backed_media_history_stores_only_content_references(self) -> None:
        store = BlobStore()
        first = BinaryPayload.from_bytes(
            b"first", "image/gif", blob_store=store
        )
        second = BinaryPayload.from_bytes(
            b"second", "image/gif", blob_store=store
        )
        block = Block(first)
        block.value = second

        history_value = block.history[0]["Value"]
        effect_after = block.history.current_state["events"][-1]["causality"][
            "effect"
        ]["after"]
        self.assertIsInstance(history_value.data, BlobReference)
        self.assertEqual(
            effect_after["content_reference"],
            {
                "digest": second.data.digest,
                "byte_length": len(b"second"),
            },
        )
        self.assertNotIn("second", str(effect_after))

    def test_trusted_objects_remain_opaque_and_do_not_use_custom_equality(self) -> None:
        class Opaque:
            def __eq__(self, other):
                raise AssertionError("opaque equality must not run")

            def __repr__(self):
                raise AssertionError("opaque repr must not run")

        first = Opaque()
        second = Opaque()
        block = Block(first)
        block.value = first
        block.value = second

        self.assertIs(block.value, second)
        self.assertIn("PythonObject(", str(block))

    def test_invalid_flux_result_does_not_change_block_value(self) -> None:
        source = Block(1)
        destination = Block(2)
        wire = Wire(source, destination)

        with self.assertRaisesRegex(TypeError, "BinaryPayload"):
            wire.transmit(lambda _: b"untyped bytes")

        self.assertEqual(destination.value, 2)

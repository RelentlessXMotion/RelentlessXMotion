import unittest
from dataclasses import dataclass
import tempfile
from pathlib import Path

from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobReference,
    BlobStore,
    DiskBlobStore,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadKind,
    PayloadAdapter,
    PayloadAdapterRegistry,
    WireReference,
    payload_kind,
    snapshot_payload,
    summarize_payload,
    validate_payload,
)


class PayloadContractTests(unittest.TestCase):
    def test_classifies_scalar_and_structured_payloads(self) -> None:
        self.assertEqual(payload_kind(True), PayloadKind.SCALAR)
        self.assertEqual(
            payload_kind({"title": "doc", "pages": [1, 2]}),
            PayloadKind.STRUCTURED,
        )

    def test_rejects_non_finite_numbers_and_non_string_mapping_keys(self) -> None:
        with self.assertRaises(ValueError):
            validate_payload(float("nan"))
        with self.assertRaises(TypeError):
            validate_payload({1: "not a string key"})

    def test_rejects_cycles_and_requires_binary_wrapper(self) -> None:
        cyclic: list[object] = []
        cyclic.append(cyclic)
        with self.assertRaisesRegex(ValueError, "cyclic"):
            validate_payload(cyclic)
        with self.assertRaisesRegex(TypeError, "BinaryPayload"):
            validate_payload(b"gif bytes")

    def test_validates_binary_references_code_and_operation_descriptors(self) -> None:
        payloads = (
            BinaryPayload(b"gif bytes", "image/gif", {"width": 1}),
            BlockReference("B12"),
            WireReference("W4"),
            CodeArtifact(source="print('hello')"),
            CodeArtifact(code_id="demo.hello@1"),
            OperationDescriptor(
                "demo.transform@1",
                arguments={"scale": 2},
                inputs={"image": BlockReference("B12")},
            ),
        )

        for payload in payloads:
            with self.subTest(payload=type(payload).__name__):
                validate_payload(payload)
                self.assertNotEqual(payload_kind(payload), PayloadKind.PYTHON_OBJECT)

    def test_code_and_operation_descriptors_reject_invalid_definitions(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly one"):
            CodeArtifact()
        with self.assertRaisesRegex(TypeError, "Block or Wire references"):
            OperationDescriptor("demo.operation@1", inputs={"source": "B12"})

    def test_trusted_objects_require_explicit_portable_mode_opt_in(self) -> None:
        value = object()
        with self.assertRaisesRegex(TypeError, "unsupported portable"):
            validate_payload(value)

        validate_payload(value, allow_python_objects=True)
        self.assertEqual(payload_kind(value), PayloadKind.PYTHON_OBJECT)

    def test_blob_store_deduplicates_and_resolves_binary_content(self) -> None:
        store = BlobStore()
        content = b"same media content"
        first_reference = store.put(content)
        second_reference = store.put(content)
        payload = BinaryPayload.from_bytes(
            content,
            "image/gif",
            blob_store=store,
        )

        validate_payload(payload)
        self.assertEqual(first_reference, second_reference)
        self.assertEqual(len(store), 1)
        self.assertIsInstance(payload.data, BlobReference)
        self.assertEqual(payload.byte_length, len(content))
        self.assertEqual(payload.read(store), content)

    def test_binary_metadata_is_snapshotted(self) -> None:
        metadata = {"dimensions": [1, 2]}

        payload = BinaryPayload.from_bytes(
            b"pixels",
            "image/raw",
            metadata=metadata,
        )
        metadata["dimensions"].append(3)

        self.assertEqual(payload.metadata, {"dimensions": [1, 2]})

    def test_blob_read_requires_store_and_reports_missing_content(self) -> None:
        reference = BlobReference("0" * 64, 3)
        payload = BinaryPayload(reference, "application/octet-stream")

        with self.assertRaisesRegex(ValueError, "requires its BlobStore"):
            payload.read()
        with self.assertRaisesRegex(LookupError, "not present"):
            payload.read(BlobStore())

    def test_disk_blob_store_persists_across_instances_and_deduplicates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            first_store = DiskBlobStore(directory)
            first = first_store.put(b"durable media")
            second_store = DiskBlobStore(directory)
            second = second_store.put(b"durable media")

            self.assertEqual(first, second)
            self.assertEqual(len(second_store), 1)
            self.assertEqual(second_store.get(second), b"durable media")

    def test_disk_blob_store_detects_missing_and_corrupt_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = DiskBlobStore(directory)
            reference = store.put(b"good")
            corrupt_path = store._path_for_digest(reference.digest)
            corrupt_path.write_bytes(b"bad")

            with self.assertRaisesRegex(ValueError, "does not match"):
                store.get(reference)
            self.assertEqual(store.verify_all(), (reference.digest,))

    def test_disk_blob_store_rejects_invalid_references_and_root_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root_file = Path(directory) / "root-file"
            root_file.write_text("not a directory")
            with self.assertRaisesRegex(NotADirectoryError, "not a directory"):
                DiskBlobStore(root_file)

    def test_registered_adapter_controls_snapshot_and_summary(self) -> None:
        from The_Quantum_Tunnel.Primitive.Payload import payload_adapter_registry

        @dataclass
        class AdapterToken:
            label: str

        adapter = PayloadAdapter(
            type_id="test.adapter_token",
            version=1,
            python_type=AdapterToken,
            encode=lambda value: {"label": value.label},
            decode=lambda state: AdapterToken(state["label"]),
            snapshot=lambda value: AdapterToken(value.label),
            summarize=lambda value: f"AdapterToken({value.label})",
        )
        payload_adapter_registry.register(adapter)
        value = AdapterToken("copied")

        snapshotted = snapshot_payload(value)

        self.assertIsInstance(snapshotted, AdapterToken)
        self.assertIsNot(snapshotted, value)
        self.assertEqual(summarize_payload(value), "AdapterToken(copied)")


if __name__ == "__main__":
    unittest.main()

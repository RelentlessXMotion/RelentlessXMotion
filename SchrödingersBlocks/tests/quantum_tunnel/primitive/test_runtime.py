import unittest
import threading
import time
import tempfile
from pathlib import Path

from The_Quantum_Tunnel.Primitive.Legacy.influence import Influence
from The_Quantum_Tunnel.Primitive.pair import Block
from The_Quantum_Tunnel.Primitive.Payload import (
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
)
from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Fork import (
    create_contained_fork,
    create_whole_mesh_fork,
)
from The_Quantum_Tunnel.Primitive.Runtime import (
    CodeRegistry,
    CapabilityGrant,
    ExecutionLimits,
    ExecutionJob,
    ExecutionJobState,
    JobStore,
    IsolatedLinuxRuntime,
    OperationRegistry,
    TrustedLocalRuntime,
    WorkspacePolicy,
    DependencyRegistry,
)


class TrustedLocalRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runtime = TrustedLocalRuntime()

    def test_execution_requires_block_permission_before_user_approval(self) -> None:
        block = Block(CodeArtifact(source="result = 42"))
        approval_calls = []

        with self.assertRaises(PermissionError):
            self.runtime.execute_code(
                block,
                approve=lambda *args: approval_calls.append(args) or True,
            )

        self.assertEqual(approval_calls, [])

    def test_execution_permission_is_merged_and_recorded(self) -> None:
        influence = Influence().merge(Influence(can_execute=True))

        self.assertTrue(influence.can_execute)
        self.assertTrue(influence.as_dict()["can_execute"])

    def test_workspace_policy_rejects_capabilities_above_ceiling(self) -> None:
        policy = WorkspacePolicy(
            "workspace-a",
            allowed_operations={"demo.add@1"},
            capability_ceiling={"network"},
        )

        policy.grant(
            "grant-network",
            {"network"},
            operation_id="demo.add@1",
        )
        with self.assertRaisesRegex(PermissionError, "sandbox ceiling"):
            policy.grant(
                "grant-filesystem",
                {"filesystem_write"},
                operation_id="demo.add@1",
            )

    def test_workspace_policy_revocation_prevents_new_isolated_operation_runs(self) -> None:
        policy = WorkspacePolicy(
            "workspace-a",
            allowed_operations={"demo.add@1"},
            capability_ceiling={"network"},
        )
        grant = policy.grant(
            "grant-add",
            set(),
            operation_id="demo.add@1",
        )
        registry = OperationRegistry()
        registry.register(
            "demo.add@1",
            lambda left, right: left + right,
            isolated_source="def run(left, right):\n    return left + right\n",
        )
        runtime = IsolatedLinuxRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.add@1"},
            workspace_policy=policy,
            capability_grant_id=grant.grant_id,
        )
        mesh = Mesh()
        block = Block(
            OperationDescriptor(
                "demo.add@1",
                arguments={"left": 20, "right": 22},
            ),
            mesh=mesh,
            influence=Influence(can_execute=True),
        )
        fork = create_whole_mesh_fork(mesh)

        policy.revoke_grant(grant.grant_id)
        with self.assertRaisesRegex(PermissionError, "revoked"):
            runtime.invoke_operation(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            )

    def test_approved_execution_receives_unsandboxed_warning_and_returns_result(self) -> None:
        block = Block(
            CodeArtifact(source="result = 6 * 7"),
            influence=Influence(can_execute=True),
        )
        approval_requests = []

        result = self.runtime.execute_code(
            block,
            approve=lambda *args: approval_requests.append(args) or True,
        )

        self.assertEqual(result, 42)
        self.assertEqual(len(approval_requests), 1)
        self.assertIn("unsandboxed", approval_requests[0][2])
        self.assertEqual(block.history.current_state["events"], [])

    def test_rejected_execution_does_not_run_code(self) -> None:
        block = Block(
            CodeArtifact(source="raise AssertionError('must not run')"),
            influence=Influence(can_execute=True),
        )

        with self.assertRaisesRegex(PermissionError, "not approved"):
            self.runtime.execute_code(block, approve=lambda *_: False)

    def test_entry_point_result_is_validated_and_returned(self) -> None:
        block = Block(
            CodeArtifact(
                source="def main():\n    return {'answer': [42]}\n",
                entry_point="main",
            ),
            influence=Influence(can_execute=True),
        )

        result = self.runtime.execute_code(block, approve=lambda *_: True)

        self.assertEqual(result, {"answer": [42]})

    def test_code_identity_without_registered_implementation_fails_explicitly(self) -> None:
        block = Block(
            CodeArtifact(code_id="demo.missing@1"),
            influence=Influence(can_execute=True),
        )

        with self.assertRaisesRegex(PermissionError, "not allowlisted"):
            self.runtime.execute_code(block, approve=lambda *_: True)

    def test_registered_code_id_executes_with_allowlist_and_entry_point(self) -> None:
        registry = CodeRegistry()
        registry.register(
            "demo.answer@1",
            source="def main():\n    return {'answer': 42}\n",
            entry_point="main",
        )
        runtime = TrustedLocalRuntime(
            code_registry=registry,
            allowed_code_ids={"demo.answer@1"},
        )
        block = Block(
            CodeArtifact(code_id="demo.answer@1"),
            influence=Influence(can_execute=True),
        )

        result = runtime.execute_code(block, approve=lambda *_: True)

        self.assertEqual(result, {"answer": 42})

    def test_registered_code_id_is_default_deny_and_dependencies_fail_closed(self) -> None:
        registry = CodeRegistry()
        registry.register(
            "demo.answer@1",
            source="result = 42",
        )
        block = Block(
            CodeArtifact(code_id="demo.answer@1"),
            influence=Influence(can_execute=True),
        )
        denied_runtime = TrustedLocalRuntime(code_registry=registry)

        with self.assertRaisesRegex(PermissionError, "not allowlisted"):
            denied_runtime.execute_code(block, approve=lambda *_: True)

        registry = CodeRegistry()
        registry.register(
            "demo.dependent@1",
            source="result = 42",
            dependencies=("approved-package",),
        )
        runtime = TrustedLocalRuntime(
            code_registry=registry,
            allowed_code_ids={"demo.dependent@1"},
        )
        block = Block(
            CodeArtifact(code_id="demo.dependent@1"),
            influence=Influence(can_execute=True),
        )
        with self.assertRaisesRegex(LookupError, "preinstalled dependency .* is not registered"):
            runtime.execute_code(block, approve=lambda *_: True)

    def test_registered_operation_requires_allowlist_and_approval(self) -> None:
        registry = OperationRegistry()
        registry.register("demo.add@1", lambda left, right: left + right)
        runtime = TrustedLocalRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.add@1"},
        )
        block = Block(
            OperationDescriptor(
                "demo.add@1",
                arguments={"left": 2, "right": 3},
            ),
            influence=Influence(can_execute=True),
        )
        approval_requests = []

        result = runtime.invoke_operation(
            block,
            approve=lambda *args: approval_requests.append(args) or True,
        )

        self.assertEqual(result, 5)
        self.assertEqual(len(approval_requests), 1)
        self.assertIsInstance(approval_requests[0][1], OperationDescriptor)
        self.assertIn("unsandboxed", approval_requests[0][2])
        self.assertEqual(block.history.current_state["events"], [])

    def test_operation_allowlist_is_default_deny(self) -> None:
        registry = OperationRegistry()
        registry.register("demo.add@1", lambda left: left + 1)
        runtime = TrustedLocalRuntime(operation_registry=registry)
        block = Block(
            OperationDescriptor("demo.add@1", arguments={"left": 1}),
            influence=Influence(can_execute=True),
        )
        approval_calls = []

        with self.assertRaisesRegex(PermissionError, "not allowlisted"):
            runtime.invoke_operation(
                block,
                approve=lambda *args: approval_calls.append(args) or True,
            )

        self.assertEqual(approval_calls, [])

    def test_denied_approval_does_not_invoke_operation(self) -> None:
        calls = []
        registry = OperationRegistry()
        registry.register(
            "demo.noop@1",
            lambda: calls.append("called"),
        )
        runtime = TrustedLocalRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.noop@1"},
        )
        block = Block(
            OperationDescriptor("demo.noop@1"),
            influence=Influence(can_execute=True),
        )

        with self.assertRaisesRegex(PermissionError, "not approved"):
            runtime.invoke_operation(block, approve=lambda *_: False)

        self.assertEqual(calls, [])

    def test_operation_inputs_resolve_through_mesh_with_observation_permission(self) -> None:
        mesh = Mesh()
        source = Block(21, mesh=mesh)
        registry = OperationRegistry()
        calls = []

        def double(value):
            calls.append(value)
            return value * 2

        registry.register("demo.double@1", double)
        runtime = TrustedLocalRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.double@1"},
        )
        block = Block(
            OperationDescriptor(
                "demo.double@1",
                inputs={"value": BlockReference(source.id)},
            ),
            mesh=mesh,
            influence=Influence(can_execute=True),
        )

        self.assertEqual(
            runtime.invoke_operation(block, approve=lambda *_: True),
            42,
        )
        self.assertEqual(calls, [21])

        source.influence.can_observe = False
        with self.assertRaisesRegex(PermissionError, "not permitted to be observed"):
            runtime.invoke_operation(block, approve=lambda *_: True)
        self.assertEqual(calls, [21])

    def test_isolated_runtime_requires_fork_snapshot_and_approval(self) -> None:
        runtime = IsolatedLinuxRuntime()
        block = Block(
            CodeArtifact(source="result = 42"),
            influence=Influence(can_execute=True),
        )

        with self.assertRaisesRegex(LookupError, "fork snapshot"):
            runtime.execute_code(block, approve=lambda *_: True)

        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        with self.assertRaisesRegex(PermissionError, "not approved"):
            runtime.execute_code(
                block,
                approve=lambda *_: False,
                fork_snapshot=fork,
            )

    def test_isolated_runtime_executes_bounded_code_in_fork(self) -> None:
        runtime = IsolatedLinuxRuntime(
            limits=ExecutionLimits(
                cpu_seconds=2,
                memory_bytes=128 * 1024 * 1024,
                wall_seconds=5.0,
                process_count=4,
                output_bytes=4096,
            )
        )
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(
                source="result = {'answer': 42, 'snapshot': snapshot}",
            ),
            influence=Influence(can_execute=True),
        )

        job = runtime.execute_code(
            block,
            approve=lambda *_: True,
            fork_snapshot=fork,
        )

        self.assertEqual(job.state, ExecutionJobState.SUCCEEDED)
        self.assertEqual(job.result["answer"], 42)
        self.assertEqual(job.result["snapshot"]["format"], "pi.graph")
        self.assertTrue(job.job_id.startswith("J"))

    def test_isolated_registered_code_id_executes_in_worker(self) -> None:
        registry = CodeRegistry()
        registry.register(
            "demo.answer@1",
            source="def main():\n    return {'answer': 42}\n",
            entry_point="main",
        )
        runtime = IsolatedLinuxRuntime(
            code_registry=registry,
            allowed_code_ids={"demo.answer@1"},
        )
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(code_id="demo.answer@1"),
            influence=Influence(can_execute=True),
        )

        job = runtime.execute_code(
            block,
            approve=lambda *_: True,
            fork_snapshot=fork,
        )

        self.assertEqual(job.state, ExecutionJobState.SUCCEEDED)
        self.assertEqual(job.result, {"answer": 42})

    def test_isolated_source_operation_runs_in_worker(self) -> None:
        registry = OperationRegistry()
        registry.register(
            "demo.add@1",
            lambda left, right: left + right,
            isolated_source="def run(left, right):\n    return left + right\n",
            entry_point="run",
        )
        runtime = IsolatedLinuxRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.add@1"},
        )
        mesh = Mesh()
        block = Block(
            OperationDescriptor(
                "demo.add@1",
                arguments={"left": 20, "right": 22},
            ),
            mesh=mesh,
            influence=Influence(can_execute=True),
        )
        fork = create_whole_mesh_fork(mesh)

        job = runtime.invoke_operation(
            block,
            approve=lambda *_: True,
            fork_snapshot=fork,
        )

        self.assertEqual(job.state, ExecutionJobState.SUCCEEDED)
        self.assertEqual(job.result, 42)

    def test_job_store_save_load_list_and_delete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = JobStore(directory)
            job = ExecutionJob(
                job_id="J-retained",
                state=ExecutionJobState.SUCCEEDED,
                result={"answer": 42},
                logs="bounded output",
                started_at=1.0,
                completed_at=2.0,
            )

            path = store.save(job)
            record = store.load("J-retained")

            self.assertEqual(path.name, "J-retained.json")
            self.assertEqual(record["result"], {"answer": 42})
            self.assertEqual(record["logs"], "bounded output")
            self.assertEqual(len(store.list()), 1)
            store.delete("J-retained")
            with self.assertRaisesRegex(LookupError, "no retained job"):
                store.load("J-retained")

    def test_job_store_bounds_logs_and_results(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = JobStore(
                directory,
                max_log_bytes=8,
                max_result_bytes=16,
            )
            job = ExecutionJob(
                job_id="J-bounded",
                state=ExecutionJobState.SUCCEEDED,
                result={"payload": "x" * 100},
                logs="x" * 100,
                started_at=1.0,
                completed_at=2.0,
            )

            store.save(job)
            record = store.load("J-bounded")

            self.assertTrue(record["log_truncated"])
            self.assertIn("[log truncated]", record["logs"])
            self.assertTrue(record["result"]["truncated"])
            self.assertGreater(record["result"]["byte_length"], 16)

    def test_isolated_runtime_retains_terminal_job(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = JobStore(directory)
            runtime = IsolatedLinuxRuntime(job_store=store)
            mesh = Mesh()
            source = Block("source", mesh=mesh)
            fork = create_contained_fork(mesh, source)
            block = Block(
                CodeArtifact(source="result = 42"),
                influence=Influence(can_execute=True),
            )

            job = runtime.execute_code(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            )

            record = store.load(job.job_id)
            self.assertEqual(record["state"], "succeeded")
            self.assertEqual(record["result"], 42)

    def test_isolated_operation_resolves_input_from_fork_snapshot(self) -> None:
        mesh = Mesh()
        source = Block(21, mesh=mesh)
        registry = OperationRegistry()
        registry.register(
            "demo.double@1",
            lambda value: value * 2,
            isolated_source="def run(value):\n    return value * 2\n",
        )
        runtime = IsolatedLinuxRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.double@1"},
        )
        block = Block(
            OperationDescriptor(
                "demo.double@1",
                inputs={"value": BlockReference(source.id)},
            ),
            mesh=mesh,
            influence=Influence(can_execute=True),
        )
        fork = create_whole_mesh_fork(mesh)

        job = runtime.invoke_operation(
            block,
            approve=lambda *_: True,
            fork_snapshot=fork,
        )

        self.assertEqual(job.state, ExecutionJobState.SUCCEEDED)
        self.assertEqual(job.result, 42)

    def test_isolated_operation_requires_worker_source_and_dependencies_fail_closed(self) -> None:
        registry = OperationRegistry()
        registry.register("demo.callable@1", lambda: None)
        runtime = IsolatedLinuxRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.callable@1"},
        )
        mesh = Mesh()
        block = Block(
            OperationDescriptor("demo.callable@1"),
            mesh=mesh,
            influence=Influence(can_execute=True),
        )
        fork = create_contained_fork(mesh, block)

        with self.assertRaisesRegex(LookupError, "has no isolated worker source"):
            runtime.invoke_operation(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            )

        registry = OperationRegistry()
        registry.register(
            "demo.dependent@1",
            lambda: None,
            isolated_source="def run():\n    return 42\n",
            dependencies=("approved-package",),
        )
        runtime = IsolatedLinuxRuntime(
            operation_registry=registry,
            allowed_operation_ids={"demo.dependent@1"},
        )
        block = Block(
            OperationDescriptor("demo.dependent@1"),
            mesh=mesh,
            influence=Influence(can_execute=True),
        )
        with self.assertRaisesRegex(LookupError, "preinstalled dependency .* is not registered"):
            runtime.invoke_operation(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            )

    def test_isolated_runtime_reports_wall_time_limit(self) -> None:
        runtime = IsolatedLinuxRuntime(
            limits=ExecutionLimits(wall_seconds=0.5)
        )
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(source="while True:\n    pass"),
            influence=Influence(can_execute=True),
        )

        job = runtime.execute_code(
            block,
            approve=lambda *_: True,
            fork_snapshot=fork,
        )

        self.assertEqual(job.state, ExecutionJobState.TIMED_OUT)
        self.assertIn("wall-time", job.error)

    def test_isolated_runtime_rejects_unapproved_declared_dependencies(self) -> None:
        runtime = IsolatedLinuxRuntime()
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(
                source="result = 42",
                dependencies=("numpy",),
            ),
            influence=Influence(can_execute=True),
        )

        with self.assertRaisesRegex(LookupError, "preinstalled dependency .* is not registered"):
            runtime.execute_code(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            )

    def test_isolated_runtime_loads_preinstalled_dependency_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dependency_root = Path(directory)
            package = dependency_root / "approved_math"
            package.mkdir()
            (package / "__init__.py").write_text(
                "def double(value):\n    return value * 2\n",
                encoding="utf-8",
            )
            dependencies = DependencyRegistry()
            dependencies.register(
                "approved_math",
                import_name="approved_math",
                root=dependency_root,
            )
            runtime = IsolatedLinuxRuntime(
                dependency_registry=dependencies,
            )
            mesh = Mesh()
            source = Block("source", mesh=mesh)
            fork = create_contained_fork(mesh, source)
            block = Block(
                CodeArtifact(
                    source=(
                        "from approved_math import double\n"
                        "result = double(21)\n"
                    ),
                    dependencies=("approved_math",),
                ),
                influence=Influence(can_execute=True),
            )

            job = runtime.execute_code(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            )

            self.assertEqual(job.state, ExecutionJobState.SUCCEEDED)
            self.assertEqual(job.result, 42)

    def test_isolated_runtime_reports_output_size_limit(self) -> None:
        runtime = IsolatedLinuxRuntime(
            limits=ExecutionLimits(output_bytes=128)
        )
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(source="print('x' * 1024)\nresult = 42"),
            influence=Influence(can_execute=True),
        )

        job = runtime.execute_code(
            block,
            approve=lambda *_: True,
            fork_snapshot=fork,
        )

        self.assertEqual(job.state, ExecutionJobState.FAILED)
        self.assertIn("output-size", job.error)

    def test_workspace_grant_revocation_cancels_active_isolated_job(self) -> None:
        policy = WorkspacePolicy(
            "workspace-a",
            capability_ceiling={"network"},
        )
        grant = policy.grant("grant-code", set())
        runtime = IsolatedLinuxRuntime(
            workspace_policy=policy,
            capability_grant_id=grant.grant_id,
        )
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(source="while True:\n    pass"),
            influence=Influence(can_execute=True),
        )
        result = []

        thread = threading.Thread(
            target=lambda: result.append(runtime.execute_code(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            ))
        )
        thread.start()
        deadline = time.monotonic() + 2
        job = None
        while time.monotonic() < deadline:
            jobs = runtime.jobs
            if jobs:
                job = jobs[-1]
                if job.state == ExecutionJobState.RUNNING:
                    break
            time.sleep(0.01)
        self.assertIsNotNone(job)
        policy.revoke_grant(grant.grant_id)
        thread.join(timeout=6)

        self.assertFalse(thread.is_alive())
        self.assertTrue(result)
        self.assertEqual(result[0].state, ExecutionJobState.CANCELLED)

    def test_isolated_runtime_cancellation_terminates_running_job(self) -> None:
        runtime = IsolatedLinuxRuntime(
            limits=ExecutionLimits(wall_seconds=5)
        )
        mesh = Mesh()
        source = Block("source", mesh=mesh)
        fork = create_contained_fork(mesh, source)
        block = Block(
            CodeArtifact(source="while True:\n    pass"),
            influence=Influence(can_execute=True),
        )
        result = []

        thread = threading.Thread(
            target=lambda: result.append(runtime.execute_code(
                block,
                approve=lambda *_: True,
                fork_snapshot=fork,
            ))
        )
        thread.start()
        deadline = time.monotonic() + 2
        job = None
        while time.monotonic() < deadline:
            jobs = runtime.jobs
            if jobs:
                job = jobs[-1]
                if job.state == ExecutionJobState.RUNNING:
                    break
            time.sleep(0.01)
        self.assertIsNotNone(job)
        self.assertIsNotNone(job.process)
        runtime.cancel_job(job.job_id)
        thread.join(timeout=6)

        self.assertFalse(thread.is_alive())
        self.assertTrue(result)
        self.assertEqual(result[0].state, ExecutionJobState.CANCELLED)

    def test_registry_rejects_duplicate_and_unversioned_operation_ids(self) -> None:
        registry = OperationRegistry()
        implementation = lambda: None
        registry.register("demo.noop@1", implementation)

        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register("demo.noop@1", implementation)
        with self.assertRaisesRegex(ValueError, "namespace.operation@major"):
            registry.register("demo.noop", implementation)


if __name__ == "__main__":
    unittest.main()

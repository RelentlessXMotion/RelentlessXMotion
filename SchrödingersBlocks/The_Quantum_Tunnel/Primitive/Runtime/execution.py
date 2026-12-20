from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Protocol

from The_Quantum_Tunnel.Primitive.Legacy.influence import Influence
from The_Quantum_Tunnel.Primitive.Payload import (
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    WireReference,
    snapshot_payload,
    validate_payload,
)
from .jobs import ExecutionJob, ExecutionJobState, ExecutionLimits, JobStore
from .policy import CapabilityGrant, WorkspacePolicy
from .registries import (
    CodeRegistry,
    DependencyRegistry,
    OperationRegistry,
    PreinstalledDependency,
    _validate_operation_id,
)


ExecutionArtifact = CodeArtifact | OperationDescriptor

ApprovalCallback = Callable[[Any, ExecutionArtifact, str], bool]

class ExecutionRuntime(Protocol):
    def execute_code(
        self,
        block: Any,
        *,
        approve: ApprovalCallback,
    ) -> Any:
        """Execute a code payload after checking permission and approval."""
        ...

    def invoke_operation(
        self,
        block: Any,
        *,
        approve: ApprovalCallback,
    ) -> Any:
        """Invoke a registered operation after checking permission and approval."""
        ...

class TrustedLocalRuntime:
    """Run explicitly approved Python source with the host process privileges."""

    security_notice = (
        "This code or operation runs unsandboxed in the application process "
        "with its current privileges. Do not approve it unless you trust its "
        "implementation."
    )

    def __init__(
        self,
        *,
        operation_registry: OperationRegistry | None = None,
        allowed_operation_ids: Iterable[str] = (),
        code_registry: CodeRegistry | None = None,
        allowed_code_ids: Iterable[str] = (),
        dependency_registry: DependencyRegistry | None = None,
        workspace_policy: WorkspacePolicy | None = None,
        capability_grant_id: str | None = None,
        job_store: JobStore | None = None,
    ) -> None:
        if isinstance(allowed_operation_ids, str):
            raise TypeError("operation allowlist must be an iterable of IDs")
        self.operation_registry = (
            operation_registry
            if operation_registry is not None
            else OperationRegistry()
        )
        self.allowed_operation_ids = frozenset(allowed_operation_ids)
        for operation_id in self.allowed_operation_ids:
            _validate_operation_id(operation_id)
        if isinstance(allowed_code_ids, str):
            raise TypeError("code allowlist must be an iterable of IDs")
        self.code_registry = code_registry if code_registry is not None else CodeRegistry()
        self.allowed_code_ids = frozenset(allowed_code_ids)
        for code_id in self.allowed_code_ids:
            _validate_operation_id(code_id)
        if dependency_registry is not None and not isinstance(
            dependency_registry,
            DependencyRegistry,
        ):
            raise TypeError("dependency_registry must be a DependencyRegistry")
        self.dependency_registry = (
            dependency_registry
            if dependency_registry is not None
            else DependencyRegistry()
        )
        if workspace_policy is not None and not isinstance(
            workspace_policy,
            WorkspacePolicy,
        ):
            raise TypeError("workspace_policy must be a WorkspacePolicy")
        if capability_grant_id is not None and not isinstance(
            capability_grant_id,
            str,
        ):
            raise TypeError("capability_grant_id must be a string or None")
        self.workspace_policy = workspace_policy
        self.capability_grant_id = capability_grant_id
        if job_store is not None and not isinstance(job_store, JobStore):
            raise TypeError("job_store must be a JobStore")
        self.job_store = job_store
        if job_store is not None and not isinstance(job_store, JobStore):
            raise TypeError("job_store must be a JobStore")
        self.job_store = job_store
        if workspace_policy is not None and not isinstance(
            workspace_policy,
            WorkspacePolicy,
        ):
            raise TypeError("workspace_policy must be a WorkspacePolicy")
        if capability_grant_id is not None and not isinstance(
            capability_grant_id,
            str,
        ):
            raise TypeError("capability_grant_id must be a string or None")
        self.workspace_policy = workspace_policy
        self.capability_grant_id = capability_grant_id

    def execute_code(
        self,
        block: Any,
        *,
        approve: ApprovalCallback,
    ) -> Any:
        if not callable(approve):
            raise TypeError("an explicit execution approval callback is required")
        influence = getattr(block, "influence", None)
        if not isinstance(influence, Influence):
            raise TypeError("execution target must provide an Influence instance")
        if not influence.can_execute:
            raise PermissionError("execution is not permitted for this Block")

        artifact = getattr(block, "value", None)
        if not isinstance(artifact, CodeArtifact):
            raise TypeError("execution target must contain a CodeArtifact")
        requested_code_id = artifact.code_id
        resolved_dependencies: tuple[PreinstalledDependency, ...] = ()
        if artifact.source is None:
            if artifact.code_id not in self.allowed_code_ids:
                raise PermissionError(
                    f"code {artifact.code_id!r} is not allowlisted"
                )
            registration = self.code_registry.resolve(artifact.code_id)
            if registration.dependencies:
                resolved_dependencies = self.dependency_registry.resolve_all(
                    registration.dependencies
                )
            else:
                resolved_dependencies = ()
            artifact = CodeArtifact(
                source=registration.source,
                code_id=None,
                language=registration.language,
                runtime=registration.runtime,
                entry_point=registration.entry_point,
            )
        if artifact.language.casefold() != "python":
            raise NotImplementedError(
                f"the trusted local runtime does not support {artifact.language!r}"
            )
        if artifact.runtime not in (None, "python"):
            raise NotImplementedError(
                f"the trusted local runtime does not support {artifact.runtime!r}"
            )
        if approve(block, artifact, self.security_notice) is not True:
            raise PermissionError("code execution was not approved")

        namespace: dict[str, Any] = {
            "__builtins__": __builtins__,
            "__name__": "__main__",
        }
        code = compile(artifact.source, f"<{getattr(block, 'id', 'Block')}>", "exec")
        exec(code, namespace, namespace)

        if artifact.entry_point is None:
            if "result" not in namespace:
                raise ValueError(
                    "code must define a 'result' value when no entry point is specified"
                )
            result = namespace["result"]
        else:
            entry_point = namespace.get(artifact.entry_point)
            if not callable(entry_point):
                raise TypeError(
                    f"entry point {artifact.entry_point!r} is not callable"
                )
            result = entry_point()

        validate_payload(result, allow_python_objects=True)
        return result

    def invoke_operation(
        self,
        block: Any,
        *,
        approve: ApprovalCallback,
    ) -> Any:
        if not callable(approve):
            raise TypeError("an explicit operation approval callback is required")
        influence = getattr(block, "influence", None)
        if not isinstance(influence, Influence):
            raise TypeError("execution target must provide an Influence instance")
        if not influence.can_execute:
            raise PermissionError("execution is not permitted for this Block")

        descriptor = getattr(block, "value", None)
        if not isinstance(descriptor, OperationDescriptor):
            raise TypeError("execution target must contain an OperationDescriptor")
        operation_id = descriptor.operation_id
        _validate_operation_id(operation_id)
        if operation_id not in self.allowed_operation_ids:
            raise PermissionError(f"operation {operation_id!r} is not allowlisted")
        arguments = snapshot_payload(dict(descriptor.arguments))
        references = dict(descriptor.inputs)
        resolved_entities: dict[str, Any] = {}
        mesh = None
        if descriptor.inputs:
            mesh = getattr(block, "mesh", None)
            if mesh is None:
                raise LookupError("operation input references require a Mesh")
            resolved_entities = {
                name: mesh.resolve_reference(reference)
                for name, reference in references.items()
            }
            collisions = arguments.keys() & references.keys()
            if collisions:
                names = ", ".join(sorted(collisions))
                raise ValueError(
                    f"operation argument names conflict with input names: {names}"
                )
        implementation = self.operation_registry.resolve(operation_id)
        if approve(block, descriptor, self.security_notice) is not True:
            raise PermissionError("operation invocation was not approved")

        if resolved_entities:
            if mesh is None:
                raise LookupError("operation input references require a Mesh")
            arguments.update(
                {
                    name: mesh.resolve_reference(references[name]).value
                    for name in resolved_entities
                }
            )
        result = implementation(**arguments)
        validate_payload(result, allow_python_objects=True)
        return result

class IsolatedLinuxRuntime:
    """Run approved code in a Bubblewrap subprocess with bounded resources."""

    security_notice = (
        "This code runs in a Bubblewrap subprocess with network and PID "
        "namespaces disabled. It is not a substitute for host-level approval "
        "or capability policy."
    )

    def __init__(
        self,
        *,
        limits: ExecutionLimits | None = None,
        operation_registry: OperationRegistry | None = None,
        allowed_operation_ids: Iterable[str] = (),
        code_registry: CodeRegistry | None = None,
        allowed_code_ids: Iterable[str] = (),
        dependency_registry: DependencyRegistry | None = None,
        workspace_policy: WorkspacePolicy | None = None,
        capability_grant_id: str | None = None,
        job_store: JobStore | None = None,
    ) -> None:
        self.limits = limits or ExecutionLimits()
        if shutil.which("bwrap") is None:
            raise RuntimeError("Bubblewrap (bwrap) is required by IsolatedLinuxRuntime")
        if isinstance(allowed_operation_ids, str):
            raise TypeError("operation allowlist must be an iterable of IDs")
        self.operation_registry = (
            operation_registry
            if operation_registry is not None
            else OperationRegistry()
        )
        self.allowed_operation_ids = frozenset(allowed_operation_ids)
        for operation_id in self.allowed_operation_ids:
            _validate_operation_id(operation_id)
        if isinstance(allowed_code_ids, str):
            raise TypeError("code allowlist must be an iterable of IDs")
        self.code_registry = code_registry if code_registry is not None else CodeRegistry()
        self.allowed_code_ids = frozenset(allowed_code_ids)
        for code_id in self.allowed_code_ids:
            _validate_operation_id(code_id)
        if dependency_registry is not None and not isinstance(
            dependency_registry,
            DependencyRegistry,
        ):
            raise TypeError("dependency_registry must be a DependencyRegistry")
        self.dependency_registry = (
            dependency_registry
            if dependency_registry is not None
            else DependencyRegistry()
        )
        if workspace_policy is not None and not isinstance(
            workspace_policy,
            WorkspacePolicy,
        ):
            raise TypeError("workspace_policy must be a WorkspacePolicy")
        if capability_grant_id is not None and not isinstance(
            capability_grant_id,
            str,
        ):
            raise TypeError("capability_grant_id must be a string or None")
        self.workspace_policy = workspace_policy
        self.capability_grant_id = capability_grant_id
        if job_store is not None and not isinstance(job_store, JobStore):
            raise TypeError("job_store must be a JobStore")
        self.job_store = job_store
        self._jobs: dict[str, ExecutionJob] = {}
        self._counter = 0
        self._lock = threading.Lock()

    @property
    def jobs(self) -> tuple[ExecutionJob, ...]:
        with self._lock:
            return tuple(self._jobs.values())

    def get_job(self, job_id: str) -> ExecutionJob:
        try:
            return self._jobs[job_id]
        except KeyError as error:
            raise LookupError(f"no execution job {job_id!r}") from error

    def cancel_job(self, job_id: str) -> ExecutionJob:
        job = self.get_job(job_id)
        job.cancel()
        return job

    def _require_workspace_grant(
        self,
        *,
        capability_grant_id: str | None,
        operation_id: str | None = None,
        code_id: str | None = None,
    ) -> CapabilityGrant | None:
        grant_id = (
            capability_grant_id
            if capability_grant_id is not None
            else self.capability_grant_id
        )
        if self.workspace_policy is None:
            if grant_id is not None:
                raise PermissionError("no workspace policy is configured")
            return None
        if grant_id is None:
            raise PermissionError("an explicit capability grant is required")
        grant = self.workspace_policy.require_grant(
            grant_id,
            operation_id=operation_id,
            code_id=code_id,
        )
        return grant

    def _register_job_grant(
        self,
        grant: CapabilityGrant | None,
        job: ExecutionJob,
    ) -> None:
        if grant is None or self.workspace_policy is None:
            return
        self.workspace_policy.register_active_job(
            grant.grant_id,
            job.job_id,
            lambda: job.cancel(),
        )

    def _unregister_job_grant(
        self,
        grant: CapabilityGrant | None,
        job: ExecutionJob,
    ) -> None:
        if grant is None or self.workspace_policy is None:
            return
        self.workspace_policy.unregister_active_job(
            grant.grant_id,
            job.job_id,
        )

    def _retain_job(self, job: ExecutionJob) -> None:
        if self.job_store is not None:
            self.job_store.save(job)

    def execute_code(
        self,
        block: Any,
        *,
        approve: ApprovalCallback,
        fork_snapshot: Any | None = None,
        capability_grant_id: str | None = None,
    ) -> ExecutionJob:
        if not callable(approve):
            raise TypeError("an explicit execution approval callback is required")
        influence = getattr(block, "influence", None)
        if not isinstance(influence, Influence):
            raise TypeError("execution target must provide an Influence instance")
        if not influence.can_execute:
            raise PermissionError("execution is not permitted for this Block")
        artifact = getattr(block, "value", None)
        if not isinstance(artifact, CodeArtifact):
            raise TypeError("execution target must contain a CodeArtifact")
        requested_code_id = artifact.code_id
        resolved_dependencies: tuple[PreinstalledDependency, ...] = ()
        if artifact.source is None:
            if artifact.code_id not in self.allowed_code_ids:
                raise PermissionError(
                    f"code {artifact.code_id!r} is not allowlisted"
                )
            registration = self.code_registry.resolve(artifact.code_id)
            if registration.dependencies:
                resolved_dependencies = self.dependency_registry.resolve_all(
                    registration.dependencies
                )
            else:
                resolved_dependencies = ()
            artifact = CodeArtifact(
                source=registration.source,
                code_id=None,
                language=registration.language,
                runtime=registration.runtime,
                entry_point=registration.entry_point,
            )
        if artifact.language.casefold() != "python":
            raise NotImplementedError(
                f"the isolated runtime does not support {artifact.language!r}"
            )
        if artifact.runtime not in (None, "python"):
            raise NotImplementedError(
                f"the isolated runtime does not support {artifact.runtime!r}"
            )
        if artifact.dependencies:
            resolved_dependencies = self.dependency_registry.resolve_all(
                artifact.dependencies
            )
        if fork_snapshot is None:
            raise LookupError(
                "isolated execution requires an explicit fork snapshot"
            )
        grant = self._require_workspace_grant(
            capability_grant_id=capability_grant_id,
            code_id=requested_code_id,
        )
        if approve(block, artifact, self.security_notice) is not True:
            raise PermissionError("code execution was not approved")

        with self._lock:
            self._counter += 1
            job_id = f"J{self._counter}"
            job = ExecutionJob(job_id=job_id)
            self._jobs[job_id] = job
        self._register_job_grant(grant, job)

        job.state = ExecutionJobState.STARTING
        job.started_at = time.monotonic()
        try:
            result = self._run_worker(
                job,
                block,
                artifact,
                fork_snapshot,
                dependencies=resolved_dependencies,
            )
            if job.cancelled:
                job.state = ExecutionJobState.CANCELLED
                job.completed_at = time.monotonic()
                self._unregister_job_grant(grant, job)
                self._retain_job(job)
                return job
            job.result = result
            job.state = ExecutionJobState.SUCCEEDED
            job.completed_at = time.monotonic()
        except TimeoutError as error:
            job.state = ExecutionJobState.TIMED_OUT
            job.error = str(error)
            job.completed_at = time.monotonic()
        except PermissionError as error:
            job.state = ExecutionJobState.CANCELLED
            job.error = str(error)
            job.completed_at = time.monotonic()
        except Exception as error:
            job.state = ExecutionJobState.FAILED
            job.error = f"{type(error).__name__}: {error}"
            job.completed_at = time.monotonic()
        self._unregister_job_grant(grant, job)
        self._retain_job(job)
        return job

    def invoke_operation(
        self,
        block: Any,
        *,
        approve: ApprovalCallback,
        fork_snapshot: Any | None = None,
        capability_grant_id: str | None = None,
    ) -> ExecutionJob:
        if not callable(approve):
            raise TypeError("an explicit operation approval callback is required")
        influence = getattr(block, "influence", None)
        if not isinstance(influence, Influence):
            raise TypeError("execution target must provide an Influence instance")
        if not influence.can_execute:
            raise PermissionError("execution is not permitted for this Block")
        descriptor = getattr(block, "value", None)
        if not isinstance(descriptor, OperationDescriptor):
            raise TypeError("execution target must contain an OperationDescriptor")
        operation_id = descriptor.operation_id
        _validate_operation_id(operation_id)
        if operation_id not in self.allowed_operation_ids:
            raise PermissionError(f"operation {operation_id!r} is not allowlisted")
        if fork_snapshot is None:
            raise LookupError(
                "isolated operation invocation requires an explicit fork snapshot"
            )

        registration = self.operation_registry.resolve_registration(operation_id)
        if registration.isolated_source is None:
            raise LookupError(
                f"operation {operation_id!r} has no isolated worker source"
            )
        if registration.dependencies:
            resolved_dependencies = self.dependency_registry.resolve_all(
                registration.dependencies
            )
        else:
            resolved_dependencies = ()

        arguments = snapshot_payload(dict(descriptor.arguments))
        collisions = arguments.keys() & descriptor.inputs.keys()
        if collisions:
            names = ", ".join(sorted(collisions))
            raise ValueError(
                f"operation argument names conflict with input names: {names}"
            )

        source_mesh = getattr(block, "mesh", None)
        manifest = getattr(fork_snapshot, "host_manifest", None)
        fork_mesh = getattr(fork_snapshot, "fork_mesh", None)
        if not isinstance(manifest, dict) or fork_mesh is None:
            raise TypeError("fork_snapshot must provide its host manifest and fork Mesh")
        origin_to_fork = manifest.get("origin_to_fork")
        if not isinstance(origin_to_fork, dict):
            raise ValueError("fork manifest origin-to-fork map is invalid")

        resolved_inputs: dict[str, Any] = {}
        for name, reference in descriptor.inputs.items():
            if source_mesh is not None:
                source_entity = source_mesh.resolve_reference(reference)
            else:
                source_entity = None
            origin_id = getattr(source_entity, "id", None)
            if origin_id not in origin_to_fork:
                raise LookupError(
                    f"operation input {name!r} is outside the fork scope"
                )
            fork_id = origin_to_fork[origin_id]
            if isinstance(reference, BlockReference):
                fork_reference = BlockReference(fork_id)
            else:
                fork_reference = WireReference(fork_id)
            fork_entity = fork_mesh.resolve_reference(fork_reference)
            resolved_inputs[name] = snapshot_payload(fork_entity.value)
        arguments.update(resolved_inputs)
        validate_payload(arguments, allow_python_objects=False)

        grant = self._require_workspace_grant(
            capability_grant_id=capability_grant_id,
            operation_id=operation_id,
        )

        if approve(block, descriptor, self.security_notice) is not True:
            raise PermissionError("operation invocation was not approved")

        artifact = CodeArtifact(
            source=registration.isolated_source,
            entry_point=registration.entry_point,
        )
        with self._lock:
            self._counter += 1
            job_id = f"J{self._counter}"
            job = ExecutionJob(job_id=job_id)
            self._jobs[job_id] = job
        self._register_job_grant(grant, job)
        job.state = ExecutionJobState.STARTING
        job.started_at = time.monotonic()
        try:
            result = self._run_worker(
                job,
                block,
                artifact,
                fork_snapshot,
                arguments=arguments,
                dependencies=resolved_dependencies,
            )
            if job.cancelled:
                job.state = ExecutionJobState.CANCELLED
                job.completed_at = time.monotonic()
                self._unregister_job_grant(grant, job)
                self._retain_job(job)
                return job
            job.result = result
            job.state = ExecutionJobState.SUCCEEDED
            job.completed_at = time.monotonic()
        except TimeoutError as error:
            job.state = ExecutionJobState.TIMED_OUT
            job.error = str(error)
            job.completed_at = time.monotonic()
        except PermissionError as error:
            job.state = ExecutionJobState.CANCELLED
            job.error = str(error)
            job.completed_at = time.monotonic()
        except Exception as error:
            job.state = ExecutionJobState.FAILED
            job.error = f"{type(error).__name__}: {error}"
            job.completed_at = time.monotonic()
        self._unregister_job_grant(grant, job)
        self._retain_job(job)
        return job

    def _run_worker(
        self,
        job: ExecutionJob,
        block: Any,
        artifact: CodeArtifact,
        fork_snapshot: Any,
        arguments: dict[str, Any] | None = None,
        dependencies: tuple[PreinstalledDependency, ...] = (),
    ) -> Any:
        graph_json = getattr(fork_snapshot, "graph_json", None)
        if not isinstance(graph_json, str):
            raise TypeError("fork_snapshot must provide graph_json")
        json.loads(graph_json)

        work_dir = tempfile.TemporaryDirectory(
            prefix="schrodingersblocks-job-",
        )
        work_path = Path(work_dir.name)
        try:
            (work_path / "snapshot.json").write_text(
                graph_json,
                encoding="utf-8",
            )
            (work_path / "artifact.json").write_text(
                json.dumps(
                    {
                        "source": artifact.source,
                        "entry_point": artifact.entry_point,
                        "dependencies": list(artifact.dependencies),
                        "resolved_dependencies": [
                            {
                                "name": dependency.name,
                                "import_name": dependency.import_name,
                            }
                            for dependency in dependencies
                        ],
                        "arguments": arguments or {},
                    }
                ),
                encoding="utf-8",
            )
            (work_path / "worker.py").write_text(
                _WORKER_SOURCE,
                encoding="utf-8",
            )
            command = _bubblewrap_command(
                work_path,
                dependencies=dependencies,
            )
            command.extend([
                str(self.limits.cpu_seconds),
                str(self.limits.memory_bytes),
                str(self.limits.process_count),
            ])
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
                env={"PATH": "/usr/bin:/bin"},
            )
            job.process = process
            job.state = ExecutionJobState.RUNNING
            try:
                stdout, stderr = process.communicate(
                    timeout=self.limits.wall_seconds,
                )
            except subprocess.TimeoutExpired:
                process.kill()
                stdout, stderr = process.communicate()
                if job.cancelled:
                    raise PermissionError("isolated execution was cancelled")
                raise TimeoutError(
                    f"wall-time limit of {self.limits.wall_seconds} seconds exceeded"
                )
            if job.cancelled:
                raise PermissionError("isolated execution was cancelled")
            bounded_stderr = stderr[: self.limits.output_bytes]
            bounded_stdout = stdout[: self.limits.output_bytes]
            if len(stderr) > self.limits.output_bytes:
                bounded_stderr += "\n[stderr truncated]"
            if len(stdout) > self.limits.output_bytes:
                job.logs = (
                    bounded_stderr
                    or stdout[: self.limits.output_bytes]
                    + "\n[stdout truncated]"
                )
                raise RuntimeError(
                    f"output-size limit of {self.limits.output_bytes} bytes exceeded"
                )
            job.logs = bounded_stderr or bounded_stdout
            if process.returncode != 0:
                raise RuntimeError(
                    bounded_stderr.strip()
                    or bounded_stdout.strip()
                    or f"isolated worker exited with status {process.returncode}"
                )
            result = json.loads(bounded_stdout)
            validate_payload(result, allow_python_objects=False)
            return result
        finally:
            work_dir.cleanup()

_WORKER_SOURCE = r'''
import json
import resource
import sys

with open("artifact.json", "r", encoding="utf-8") as handle:
    artifact = json.load(handle)
with open("snapshot.json", "r", encoding="utf-8") as handle:
    snapshot = json.load(handle)

limits = {
    "cpu_seconds": int(sys.argv[1]),
    "memory_bytes": int(sys.argv[2]),
    "process_count": int(sys.argv[3]),
}
resource.setrlimit(
    resource.RLIMIT_CPU,
    (limits["cpu_seconds"], limits["cpu_seconds"]),
)
resource.setrlimit(
    resource.RLIMIT_AS,
    (limits["memory_bytes"], limits["memory_bytes"]),
)
resource.setrlimit(
    resource.RLIMIT_NPROC,
    (limits["process_count"], limits["process_count"]),
)

namespace = {"__builtins__": __builtins__, "__name__": "__main__", "snapshot": snapshot}
import importlib
import os
for index, dependency in enumerate(artifact.get("resolved_dependencies", [])):
    if not isinstance(dependency, dict):
        raise TypeError("resolved dependency metadata must be an object")
    import_name = dependency.get("import_name")
    if not isinstance(import_name, str):
        raise TypeError("resolved dependency import_name must be a string")
    mount = f"/deps/{index}"
    if mount not in os.environ.get("PYTHONPATH", "").split(":"):
        raise LookupError("resolved dependency is not mounted in the worker")
    sys.path.insert(0, mount)
    importlib.import_module(import_name)

source = artifact["source"]
code = compile(source, "<isolated-fork>", "exec")
exec(code, namespace, namespace)

entry_point = artifact["entry_point"]
if entry_point is None:
    if "result" not in namespace:
        raise ValueError("code must define a 'result' value")
    result = namespace["result"]
else:
    function = namespace.get(entry_point)
    if not callable(function):
        raise TypeError("entry point is not callable")
    result = function(**artifact["arguments"])

print(json.dumps(result, allow_nan=False, separators=(",", ":")))
'''

def _bubblewrap_command(
    work_path: Path,
    *,
    dependencies: tuple[PreinstalledDependency, ...] = (),
) -> list[str]:
    command = [
        "bwrap",
        "--die-with-parent",
        "--unshare-user-try",
        "--unshare-pid",
        "--unshare-net",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind-try",
        "/usr/local",
        "/usr/local",
        "--ro-bind-try",
        "/lib",
        "/lib",
        "--ro-bind-try",
        "/lib64",
        "/lib64",
        "--bind",
        str(work_path),
        "/work",
    ]
    dependency_paths = []
    for index, dependency in enumerate(dependencies):
        mount = f"/deps/{index}"
        dependency_paths.append(mount)
        command.extend([
            "--ro-bind",
            dependency.root,
            mount,
        ])
    command.extend([
        "--chdir",
        "/work",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "PYTHONPATH",
        ":".join(dependency_paths),
        "--setenv",
        "HOME",
        "/work",
        "/usr/bin/python3",
        "/work/worker.py",
    ])
    return command

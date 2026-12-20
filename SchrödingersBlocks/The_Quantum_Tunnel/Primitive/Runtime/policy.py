from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .registries import _validate_operation_id


_SUPPORTED_CAPABILITIES = frozenset({
    "network",
    "filesystem_read",
    "filesystem_write",
    "processes",
    "devices",
})


@dataclass(frozen=True)
class CapabilityGrant:
    grant_id: str
    capabilities: frozenset[str]
    workspace_id: str | None = None
    operation_id: str | None = None
    code_id: str | None = None
    revoked: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.grant_id, str) or not self.grant_id.strip():
            raise ValueError("grant_id must be a non-empty string")
        if not isinstance(self.capabilities, (set, frozenset)):
            raise TypeError("grant capabilities must be a set or frozenset")
        unknown = set(self.capabilities) - _SUPPORTED_CAPABILITIES
        if unknown:
            raise ValueError(
                f"unsupported capabilities: {', '.join(sorted(unknown))}"
            )
        for field_name in ("workspace_id", "operation_id", "code_id"):
            value = getattr(self, field_name)
            if value is not None:
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(
                        f"{field_name} must be a non-empty string or None"
                    )
        object.__setattr__(
            self,
            "capabilities",
            frozenset(self.capabilities),
        )

class WorkspacePolicy:
    """Host-controlled workspace allowlists and per-run capability grants."""

    def __init__(
        self,
        workspace_id: str,
        *,
        allowed_operations: Iterable[str] = (),
        allowed_codes: Iterable[str] = (),
        capability_ceiling: Iterable[str] = (),
    ) -> None:
        if not isinstance(workspace_id, str) or not workspace_id.strip():
            raise ValueError("workspace_id must be a non-empty string")
        if isinstance(allowed_operations, str) or isinstance(allowed_codes, str):
            raise TypeError("workspace allowlists must be iterables of IDs")
        self.workspace_id = workspace_id
        self.allowed_operations = set()
        self.allowed_codes = set()
        for operation_id in allowed_operations:
            _validate_operation_id(operation_id)
            self.allowed_operations.add(operation_id)
        for code_id in allowed_codes:
            _validate_operation_id(code_id)
            self.allowed_codes.add(code_id)
        ceiling = frozenset(capability_ceiling)
        unknown = ceiling - _SUPPORTED_CAPABILITIES
        if unknown:
            raise ValueError(
                f"unsupported capability ceiling: {', '.join(sorted(unknown))}"
            )
        self.capability_ceiling = ceiling
        self.grants: dict[str, CapabilityGrant] = {}
        self.active_grants: dict[str, set[str]] = {}
        self.cancel_callbacks: dict[str, Callable[[], None]] = {}

    def allow_operation(self, operation_id: str) -> None:
        _validate_operation_id(operation_id)
        self.allowed_operations.add(operation_id)

    def revoke_operation(self, operation_id: str) -> tuple[str, ...]:
        _validate_operation_id(operation_id)
        self.allowed_operations.discard(operation_id)
        return self._revoke_matching_grants(
            operation_id=operation_id,
        )

    def allow_code(self, code_id: str) -> None:
        _validate_operation_id(code_id)
        self.allowed_codes.add(code_id)

    def revoke_code(self, code_id: str) -> tuple[str, ...]:
        _validate_operation_id(code_id)
        self.allowed_codes.discard(code_id)
        return self._revoke_matching_grants(
            code_id=code_id,
        )

    def grant(
        self,
        grant_id: str,
        capabilities: Iterable[str],
        *,
        operation_id: str | None = None,
        code_id: str | None = None,
    ) -> CapabilityGrant:
        if not isinstance(grant_id, str) or not grant_id.strip():
            raise ValueError("grant_id must be a non-empty string")
        if isinstance(capabilities, str):
            raise TypeError("grant capabilities must be an iterable")
        if operation_id is not None:
            _validate_operation_id(operation_id)
            if operation_id not in self.allowed_operations:
                raise PermissionError(
                    f"operation {operation_id!r} is not workspace-allowlisted"
                )
        if code_id is not None:
            _validate_operation_id(code_id)
            if code_id not in self.allowed_codes:
                raise PermissionError(
                    f"code {code_id!r} is not workspace-allowlisted"
                )
        requested = frozenset(capabilities)
        unknown = requested - _SUPPORTED_CAPABILITIES
        if unknown:
            raise ValueError(
                f"unsupported requested capabilities: {', '.join(sorted(unknown))}"
            )
        effective = requested & self.capability_ceiling
        if effective != requested:
            denied = requested - effective
            raise PermissionError(
                f"requested capabilities exceed sandbox ceiling: "
                f"{', '.join(sorted(denied))}"
            )
        result = CapabilityGrant(
            grant_id=grant_id,
            capabilities=effective,
            workspace_id=self.workspace_id,
            operation_id=operation_id,
            code_id=code_id,
        )
        self.grants[grant_id] = result
        self.active_grants.setdefault(grant_id, set())
        return result

    def revoke_grant(self, grant_id: str) -> tuple[str, ...]:
        grant = self.grants.get(grant_id)
        if grant is None:
            raise LookupError(f"no capability grant {grant_id!r}")
        if grant.revoked:
            return tuple(sorted(self.active_grants.get(grant_id, set())))
        object.__setattr__(grant, "revoked", True)
        job_ids = tuple(sorted(self.active_grants.get(grant_id, set())))
        for job_id in job_ids:
            callback = self.cancel_callbacks.get(job_id)
            if callback is not None:
                callback()
        return job_ids

    def register_active_job(
        self,
        grant_id: str,
        job_id: str,
        cancel_callback: Callable[[], None],
    ) -> None:
        grant = self.grants.get(grant_id)
        if grant is None:
            raise LookupError(f"no capability grant {grant_id!r}")
        if grant.revoked:
            raise PermissionError(f"capability grant {grant_id!r} is revoked")
        self.active_grants.setdefault(grant_id, set()).add(job_id)
        self.cancel_callbacks[job_id] = cancel_callback

    def unregister_active_job(self, grant_id: str, job_id: str) -> None:
        self.active_grants.setdefault(grant_id, set()).discard(job_id)
        self.cancel_callbacks.pop(job_id, None)

    def require_grant(
        self,
        grant_id: str,
        *,
        operation_id: str | None = None,
        code_id: str | None = None,
    ) -> CapabilityGrant:
        grant = self.grants.get(grant_id)
        if grant is None:
            raise LookupError(f"no capability grant {grant_id!r}")
        if grant.revoked:
            raise PermissionError(f"capability grant {grant_id!r} is revoked")
        if grant.workspace_id != self.workspace_id:
            raise PermissionError("capability grant belongs to another workspace")
        if operation_id is not None and grant.operation_id not in (None, operation_id):
            raise PermissionError("capability grant does not cover this operation")
        if code_id is not None and grant.code_id not in (None, code_id):
            raise PermissionError("capability grant does not cover this code")
        return grant

    def _revoke_matching_grants(
        self,
        *,
        operation_id: str | None = None,
        code_id: str | None = None,
    ) -> tuple[str, ...]:
        cancelled: list[str] = []
        for grant_id, grant in tuple(self.grants.items()):
            if (
                operation_id is not None
                and grant.operation_id not in (None, operation_id)
            ):
                continue
            if code_id is not None and grant.code_id not in (None, code_id):
                continue
            cancelled.extend(self.revoke_grant(grant_id))
        return tuple(sorted(set(cancelled)))

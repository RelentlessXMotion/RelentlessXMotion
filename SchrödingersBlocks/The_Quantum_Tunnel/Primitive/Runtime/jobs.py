from __future__ import annotations

import json
import os
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any


class ExecutionJobState(str, Enum):
    QUEUED = "queued"
    STARTING = "starting"
    RUNNING = "running"
    CANCELLING = "cancelling"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class ExecutionLimits:
    cpu_seconds: int = 5
    memory_bytes: int = 128 * 1024 * 1024
    wall_seconds: float = 10.0
    process_count: int = 16
    output_bytes: int = 64 * 1024

    def __post_init__(self) -> None:
        for name in ("cpu_seconds", "memory_bytes", "process_count", "output_bytes"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if type(self.wall_seconds) not in (int, float) or self.wall_seconds <= 0:
            raise ValueError("wall_seconds must be a positive number")


@dataclass
class ExecutionJob:
    job_id: str
    state: ExecutionJobState = ExecutionJobState.QUEUED
    result: Any = None
    logs: str = ""
    error: str | None = None
    started_at: float | None = None
    completed_at: float | None = None
    process: subprocess.Popen[str] | None = None
    cancelled: bool = False

    def cancel(self) -> None:
        if self.state in (
            ExecutionJobState.SUCCEEDED,
            ExecutionJobState.FAILED,
            ExecutionJobState.TIMED_OUT,
            ExecutionJobState.CANCELLED,
        ):
            return
        self.cancelled = True
        self.state = ExecutionJobState.CANCELLING
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=1.0)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

class JobStore:
    """Persist bounded host-side terminal execution records."""

    def __init__(
        self,
        root: str | os.PathLike[str],
        *,
        max_log_bytes: int = 64 * 1024,
        max_result_bytes: int = 64 * 1024,
        max_records: int = 100,
    ) -> None:
        if not isinstance(root, (str, os.PathLike)):
            raise TypeError("job store root must be a path")
        for name, value in (
            ("max_log_bytes", max_log_bytes),
            ("max_result_bytes", max_result_bytes),
            ("max_records", max_records),
        ):
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_dir():
            raise NotADirectoryError(
                f"job store root is not a directory: {self.root}"
            )
        self.max_log_bytes = max_log_bytes
        self.max_result_bytes = max_result_bytes
        self.max_records = max_records

    def save(self, job: ExecutionJob) -> Path:
        if not isinstance(job, ExecutionJob):
            raise TypeError("job must be an ExecutionJob")
        if job.state not in (
            ExecutionJobState.SUCCEEDED,
            ExecutionJobState.FAILED,
            ExecutionJobState.TIMED_OUT,
            ExecutionJobState.CANCELLED,
        ):
            raise ValueError("only terminal execution jobs can be retained")

        try:
            result_json = json.dumps(
                job.result,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
        except (TypeError, ValueError) as error:
            result_json = json.dumps(
                {
                    "retention_error":
                        f"{type(job.result).__name__} is not JSON-payload-safe"
                },
                separators=(",", ":"),
            )
        result_bytes = result_json.encode("utf-8")
        if len(result_bytes) > self.max_result_bytes:
            result_payload: Any = {
                "truncated": True,
                "byte_length": len(result_bytes),
            }
        else:
            result_payload = job.result

        log_bytes = job.logs.encode("utf-8", errors="replace")
        truncated_log = len(log_bytes) > self.max_log_bytes
        if truncated_log:
            log_text = log_bytes[: self.max_log_bytes].decode(
                "utf-8",
                errors="replace",
            ) + "\n[log truncated]"
        else:
            log_text = job.logs

        record = {
            "format": "pi.job",
            "version": 1,
            "job_id": job.job_id,
            "state": job.state.value,
            "result": result_payload,
            "logs": log_text,
            "error": job.error,
            "started_at": job.started_at,
            "completed_at": job.completed_at,
            "log_truncated": truncated_log,
        }
        target = self.root / f"{job.job_id}.json"
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".pi-job-",
            dir=self.root,
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(
                    record,
                    handle,
                    ensure_ascii=False,
                    allow_nan=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, target)
        except Exception:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
            raise
        self._prune()
        return target

    def load(self, job_id: str) -> dict[str, Any]:
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job_id must be a non-empty string")
        target = self.root / f"{job_id}.json"
        try:
            record = json.loads(target.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise LookupError(f"no retained job {job_id!r}") from error
        except json.JSONDecodeError as error:
            raise ValueError(f"retained job {job_id!r} is corrupt") from error
        if not isinstance(record, dict):
            raise ValueError("retained job record must be an object")
        if record.get("format") != "pi.job" or record.get("version") != 1:
            raise ValueError("unsupported retained job format or version")
        if record.get("job_id") != job_id:
            raise ValueError("retained job ID does not match its filename")
        return record

    def list(self) -> tuple[dict[str, Any], ...]:
        records = []
        for path in sorted(
            self.root.glob("*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        ):
            job_id = path.stem
            try:
                records.append(self.load(job_id))
            except (LookupError, ValueError):
                continue
        return tuple(records)

    def delete(self, job_id: str) -> None:
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job_id must be a non-empty string")
        target = self.root / f"{job_id}.json"
        try:
            target.unlink()
        except FileNotFoundError as error:
            raise LookupError(f"no retained job {job_id!r}") from error

    def _prune(self) -> None:
        paths = sorted(
            self.root.glob("*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for path in paths[self.max_records:]:
            path.unlink(missing_ok=True)

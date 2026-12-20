from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable


OperationImplementation = Callable[..., Any]

_OPERATION_ID_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9_.-]*\.[A-Za-z0-9][A-Za-z0-9_.-]*@[1-9][0-9]*"
)


@dataclass(frozen=True)
class OperationRegistration:
    implementation: OperationImplementation
    isolated_source: str | None = None
    entry_point: str = "run"
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class CodeRegistration:
    source: str
    language: str = "python"
    runtime: str | None = "python"
    entry_point: str | None = None
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class PreinstalledDependency:
    name: str
    import_name: str
    root: str

    def __post_init__(self) -> None:
        for field_name in ("name", "import_name", "root"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{field_name} must be a non-empty string"
                )
        object.__setattr__(self, "root", str(Path(self.root).expanduser().resolve()))

class DependencyRegistry:
    """Host-approved preinstalled dependencies, never installed or downloaded."""

    def __init__(self) -> None:
        self._dependencies: dict[str, PreinstalledDependency] = {}

    def register(
        self,
        name: str,
        *,
        import_name: str,
        root: str | os.PathLike[str],
    ) -> PreinstalledDependency:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("dependency name must be a non-empty string")
        if name in self._dependencies:
            raise ValueError(f"dependency {name!r} is already registered")
        root_path = Path(root).expanduser().resolve()
        if not root_path.exists():
            raise LookupError(
                f"preinstalled dependency root does not exist: {root_path}"
            )
        if not root_path.is_dir():
            raise NotADirectoryError(
                f"preinstalled dependency root is not a directory: {root_path}"
            )
        dependency = PreinstalledDependency(
            name=name,
            import_name=import_name,
            root=str(root_path),
        )
        if not self._has_importable_module(root_path, dependency.import_name):
            raise LookupError(
                f"dependency {name!r} import {dependency.import_name!r} "
                f"is not present under {root_path}"
            )
        self._dependencies[name] = dependency
        return dependency

    def resolve(self, name: str) -> PreinstalledDependency:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("dependency name must be a non-empty string")
        try:
            return self._dependencies[name]
        except KeyError as error:
            raise LookupError(
                f"preinstalled dependency {name!r} is not registered"
            ) from error

    def resolve_all(
        self,
        names: Iterable[str],
    ) -> tuple[PreinstalledDependency, ...]:
        if isinstance(names, str):
            raise TypeError("dependency names must be an iterable")
        resolved = []
        for name in names:
            resolved.append(self.resolve(name))
        return tuple(resolved)

    @staticmethod
    def _has_importable_module(root: Path, import_name: str) -> bool:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", import_name):
            return False
        relative = Path(*import_name.split("."))
        package_file = root / relative.parent / f"{relative.name}.py"
        package_init = root / relative / "__init__.py"
        namespace_dir = root / relative
        return (
            package_file.is_file()
            or package_init.is_file()
            or namespace_dir.is_dir()
        )

class CodeRegistry:
    """Registry for trusted code implementations addressed by code ID."""

    def __init__(self) -> None:
        self._codes: dict[str, CodeRegistration] = {}

    def register(
        self,
        code_id: str,
        *,
        source: str,
        language: str = "python",
        runtime: str | None = "python",
        entry_point: str | None = None,
        dependencies: Iterable[str] = (),
    ) -> None:
        _validate_operation_id(code_id)
        if not isinstance(source, str) or not source.strip():
            raise ValueError("registered code source must be non-empty")
        if not isinstance(language, str) or not language.strip():
            raise ValueError("registered code language must be non-empty")
        if runtime is not None and (
            not isinstance(runtime, str) or not runtime.strip()
        ):
            raise ValueError("registered code runtime must be non-empty or None")
        if entry_point is not None and (
            not isinstance(entry_point, str) or not entry_point.strip()
        ):
            raise ValueError("registered entry point must be non-empty or None")
        if isinstance(dependencies, str):
            raise TypeError("code dependencies must be an iterable of names")
        dependencies_tuple = tuple(dependencies)
        for dependency in dependencies_tuple:
            if not isinstance(dependency, str) or not dependency.strip():
                raise ValueError("code dependency names must be non-empty strings")
        if code_id in self._codes:
            raise ValueError(f"code implementation {code_id!r} is already registered")
        self._codes[code_id] = CodeRegistration(
            source=source,
            language=language,
            runtime=runtime,
            entry_point=entry_point,
            dependencies=dependencies_tuple,
        )

    def resolve(self, code_id: str) -> CodeRegistration:
        _validate_operation_id(code_id)
        try:
            return self._codes[code_id]
        except KeyError as error:
            raise LookupError(
                f"no trusted code implementation is registered for {code_id!r}"
            ) from error

class OperationRegistry:
    """Registry for implementations supplied by trusted application code."""

    def __init__(self) -> None:
        self._operations: dict[str, OperationRegistration] = {}

    def register(
        self,
        operation_id: str,
        implementation: OperationImplementation,
        *,
        isolated_source: str | None = None,
        entry_point: str = "run",
        dependencies: Iterable[str] = (),
    ) -> None:
        _validate_operation_id(operation_id)
        if not callable(implementation):
            raise TypeError("operation implementation must be callable")
        if operation_id in self._operations:
            raise ValueError(f"operation {operation_id!r} is already registered")
        if isinstance(dependencies, str):
            raise TypeError("operation dependencies must be an iterable of names")
        dependencies_tuple = tuple(dependencies)
        for dependency in dependencies_tuple:
            if not isinstance(dependency, str) or not dependency.strip():
                raise ValueError("operation dependency names must be non-empty strings")
        if isolated_source is not None:
            if not isinstance(isolated_source, str) or not isolated_source.strip():
                raise ValueError("isolated_source must be non-empty source text")
            if not isinstance(entry_point, str) or not entry_point.strip():
                raise ValueError("operation entry_point must be a non-empty string")
        elif entry_point != "run":
            raise ValueError("entry_point requires isolated_source")
        self._operations[operation_id] = OperationRegistration(
            implementation=implementation,
            isolated_source=isolated_source,
            entry_point=entry_point,
            dependencies=dependencies_tuple,
        )

    def resolve(self, operation_id: str) -> OperationImplementation:
        return self.resolve_registration(operation_id).implementation

    def resolve_registration(self, operation_id: str) -> OperationRegistration:
        _validate_operation_id(operation_id)
        try:
            return self._operations[operation_id]
        except KeyError as error:
            raise LookupError(
                f"no trusted implementation is registered for {operation_id!r}"
            ) from error

def _validate_operation_id(operation_id: str) -> None:
    if not isinstance(operation_id, str) or not _OPERATION_ID_PATTERN.fullmatch(
        operation_id
    ):
        raise ValueError(
            "operation IDs must use the 'namespace.operation@major' format"
        )

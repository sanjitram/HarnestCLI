"""Repository-scoped tools and isolated test execution."""

from __future__ import annotations

import difflib
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

from config import HarnessConfig
from permissions import PermissionManager
from prompts import TOOL_DEFINITIONS


EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".tox",
    "dist",
    "build",
    ".ssh",
    ".aws",
    ".gnupg",
}
EXCLUDED_FILES = {
    ".netrc",
    ".npmrc",
    ".pypirc",
    "credentials",
    "authorized_keys",
    "known_hosts",
}
MAX_FILE_BYTES = 1_000_000
MAX_SEARCH_MATCHES = 200


class ToolError(ValueError):
    pass


class RepositoryTools:
    def __init__(
        self,
        repo: Path,
        config: HarnessConfig,
        permissions: PermissionManager,
    ) -> None:
        self.repo = repo.resolve(strict=True)
        if not self.repo.is_dir():
            raise ValueError(f"Repository is not a directory: {self.repo}")
        self.config = config
        self.permissions = permissions
        self._handlers = {
            "list_files": self.list_files,
            "read_file": self.read_file,
            "search_codebase": self.search_codebase,
            "edit_file": self.edit_file,
            "create_file": self.create_file,
            "run_tests": self.run_tests,
        }

    def enabled_definitions(self) -> list[dict]:
        return [
            TOOL_DEFINITIONS[name]
            for name in self.config.available_tools
            if self.config.tool_is_enabled(name)
        ]

    def execute(self, name: str, arguments: Any) -> Any:
        if name not in self._handlers:
            return {"error": f"Unknown tool: {name}"}
        try:
            self.permissions.ensure_tool_allowed(name)
            if not isinstance(arguments, dict):
                raise ToolError("Tool arguments must be an object")
            return self._handlers[name](**arguments)
        except (ToolError, PermissionError, OSError, UnicodeError) as exc:
            return {"error": str(exc)}
        except (TypeError, ValueError) as exc:
            return {"error": f"Invalid arguments for {name}: {exc}"}

    @staticmethod
    def _excluded(path: Path) -> bool:
        if any(part in EXCLUDED_DIRS for part in path.parts):
            return True
        if path.name in EXCLUDED_FILES:
            return True
        lowered = path.name.lower()
        return (
            lowered.startswith(".env")
            or lowered.endswith((".pem", ".key", ".p12", ".pfx"))
            or lowered.startswith(("id_", "credentials", "service-account", "service_account"))
            or "secret" in lowered
        )

    def _resolve_path(self, raw_path: str) -> Path:
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ToolError("path must be a non-empty string")
        if "\\" in raw_path:
            raise ToolError("Backslashes are not allowed in repository paths")
        requested = Path(raw_path)
        if requested.is_absolute() or ".." in requested.parts:
            raise ToolError("path must be repository-relative and cannot traverse parents")
        candidate = self.repo / requested

        current = self.repo
        for part in requested.parts:
            current = current / part
            if current.is_symlink():
                raise ToolError("Symlinks are not allowed in repository paths")
        resolved = candidate.resolve(strict=False)
        try:
            relative = resolved.relative_to(self.repo)
        except ValueError as exc:
            raise ToolError("Path resolves outside the repository") from exc
        if self._excluded(relative):
            raise ToolError("Access to excluded or sensitive paths is not allowed")
        return resolved

    def list_files(self) -> str:
        entries: list[str] = []
        for current, dirs, files in os.walk(self.repo, followlinks=False):
            current_path = Path(current)
            dirs[:] = sorted(
                name
                for name in dirs
                if not self._excluded((current_path / name).relative_to(self.repo))
                and not (current_path / name).is_symlink()
            )
            for name in sorted(files):
                path = current_path / name
                relative = path.relative_to(self.repo)
                if not path.is_symlink() and not self._excluded(relative):
                    entries.append(relative.as_posix())
            for name in dirs:
                entries.append((current_path / name).relative_to(self.repo).as_posix() + "/")
        return "\n".join(sorted(entries)) if entries else "(no visible files)"

    def read_file(self, path: str) -> str:
        target = self._resolve_path(path)
        if not target.is_file():
            raise ToolError(f"Not a file: {path}")
        if target.stat().st_size > MAX_FILE_BYTES:
            raise ToolError(f"File exceeds the {MAX_FILE_BYTES}-byte read limit")
        return target.read_text(encoding="utf-8")

    def search_codebase(self, query: str) -> str:
        if not isinstance(query, str) or not query:
            raise ToolError("query must be a non-empty string")
        matches: list[str] = []
        for current, dirs, files in os.walk(self.repo, followlinks=False):
            current_path = Path(current)
            dirs[:] = [
                name
                for name in dirs
                if not self._excluded((current_path / name).relative_to(self.repo))
                and not (current_path / name).is_symlink()
            ]
            for name in files:
                target = current_path / name
                relative = target.relative_to(self.repo)
                if target.is_symlink() or self._excluded(relative):
                    continue
                try:
                    if target.stat().st_size > MAX_FILE_BYTES:
                        continue
                    content = target.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    continue
                for line_number, line in enumerate(content.splitlines(), start=1):
                    if query.casefold() in line.casefold():
                        matches.append(f"{relative.as_posix()}:{line_number}: {line}")
                        if len(matches) >= MAX_SEARCH_MATCHES:
                            return "\n".join(matches) + "\n(search result limit reached)"
        return "\n".join(matches) if matches else "(no matches)"

    def edit_file(self, path: str, old_text: str, new_text: str) -> str:
        target = self._resolve_path(path)
        if not target.is_file():
            raise ToolError(f"Not an existing file: {path}")
        if not isinstance(old_text, str) or not old_text:
            raise ToolError("old_text must be a non-empty string")
        if not isinstance(new_text, str):
            raise ToolError("new_text must be a string")
        if target.stat().st_size > MAX_FILE_BYTES:
            raise ToolError(f"File exceeds the {MAX_FILE_BYTES}-byte edit limit")
        before = target.read_text(encoding="utf-8")
        occurrences = before.count(old_text)
        if occurrences != 1:
            raise ToolError(f"Expected exactly one occurrence of old_text; found {occurrences}")
        after = before.replace(old_text, new_text, 1)
        diff = "".join(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
            )
        )
        self.permissions.approve_modification("edit_file", path, diff)
        target.write_text(after, encoding="utf-8")
        return f"Updated {path}\n{diff}"

    def create_file(self, path: str, content: str) -> str:
        target = self._resolve_path(path)
        if not isinstance(content, str):
            raise ToolError("content must be a string")
        if target.exists():
            raise ToolError(f"File already exists: {path}")
        parent = target.parent
        if not parent.is_dir():
            raise ToolError("Parent directory does not exist")
        diff = "".join(
            difflib.unified_diff(
                [],
                content.splitlines(keepends=True),
                fromfile="/dev/null",
                tofile=f"b/{path}",
            )
        )
        self.permissions.approve_modification("create_file", path, diff)
        target.write_text(content, encoding="utf-8")
        return f"Created {path}\n{diff}"

    def run_tests(self) -> str:
        container_name = f"adaptive-harness-tests-{uuid.uuid4().hex[:12]}"
        with tempfile.TemporaryDirectory(prefix="adaptive-harness-tests-") as temp_dir:
            os.chmod(temp_dir, 0o755)
            snapshot = Path(temp_dir) / "repo"
            self._copy_test_snapshot(snapshot)
            command = [
                "docker",
                "run",
                "--rm",
                "--name",
                container_name,
                "--init",
                "--network=none",
                "--read-only",
                "--memory=512m",
                "--cpus=1",
                "--pids-limit=128",
                "--security-opt=no-new-privileges",
                "--cap-drop=ALL",
                "--user=65534:65534",
                "--env=PYTHONDONTWRITEBYTECODE=1",
                "--env=HOME=/tmp",
                "--volume",
                f"{snapshot}:/repo:ro",
                "--workdir=/repo",
                "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                self.config.docker_image,
                "sh",
                "-lc",
                self.config.test_command,
            ]
            try:
                completed = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=self.config.test_timeout,
                    check=False,
                )
            except FileNotFoundError as exc:
                raise ToolError(
                    "Docker is required to run tests; no host-execution fallback is available"
                ) from exc
            except subprocess.TimeoutExpired as exc:
                stdout = exc.stdout or ""
                stderr = exc.stderr or ""
                if isinstance(stdout, bytes):
                    stdout = stdout.decode("utf-8", errors="replace")
                if isinstance(stderr, bytes):
                    stderr = stderr.decode("utf-8", errors="replace")
                output = stdout + stderr
                cleanup_note = ""
                try:
                    cleanup = subprocess.run(
                        ["docker", "rm", "--force", container_name],
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                    if cleanup.returncode != 0:
                        cleanup_note = f"\nContainer cleanup reported: {cleanup.stderr.strip()}"
                except subprocess.TimeoutExpired:
                    cleanup_note = "\nWarning: timed-out container cleanup also exceeded 10 seconds."
                raise ToolError(
                    f"Test command timed out after {self.config.test_timeout} seconds."
                    f"{cleanup_note}\n{output}"
                ) from exc
        result = f"Exit code: {completed.returncode}\n"
        if completed.stdout:
            result += f"stdout:\n{completed.stdout}"
        if completed.stderr:
            result += f"\nstderr:\n{completed.stderr}"
        if completed.returncode != 0:
            result += "\nTests failed."
        elif not completed.stdout and not completed.stderr:
            result += "Container exited successfully with no output."
        return result

    def _copy_test_snapshot(self, destination: Path) -> None:
        destination.mkdir()
        for current, dirs, files in os.walk(self.repo, followlinks=False):
            current_path = Path(current)
            relative_dir = current_path.relative_to(self.repo)
            target_dir = destination / relative_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            dirs[:] = [
                name
                for name in dirs
                if not self._excluded((relative_dir / name))
                and not (current_path / name).is_symlink()
            ]
            for name in files:
                source = current_path / name
                relative_file = relative_dir / name
                if source.is_symlink() or not source.is_file() or self._excluded(relative_file):
                    continue
                shutil.copyfile(source, target_dir / name)

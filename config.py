"""Configuration loading for the coding harness."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_TOOLS = (
    "list_files",
    "read_file",
    "search_codebase",
    "edit_file",
    "create_file",
    "run_tests",
)


@dataclass(frozen=True)
class HarnessConfig:
    system_prompt: str
    available_tools: tuple[str, ...] = DEFAULT_TOOLS
    tool_permissions: dict[str, bool] = field(default_factory=dict)
    max_iterations: int = 12
    test_command: str = "python -m unittest discover -s . -p 'test*.py'"
    test_timeout: int = 120
    docker_image: str = "python:3.12-slim"

    def tool_is_enabled(self, name: str) -> bool:
        return name in self.available_tools and self.tool_permissions.get(name, True)


DEFAULT_CONFIG = HarnessConfig(
    system_prompt=(
        "You are a careful coding assistant working only in the provided local "
        "repository. Inspect relevant files before editing, make focused changes, "
        "and run tests when useful. Use the provided tools; never claim a test "
        "passed unless run_tests returns successful output. File changes require "
        "explicit user approval from the harness."
    )
)


def load_config(path: Path | None) -> HarnessConfig:
    if path is None:
        return DEFAULT_CONFIG

    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not load config file {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Config file must contain a JSON object")

    allowed_keys = {
        "system_prompt",
        "available_tools",
        "tool_permissions",
        "max_iterations",
        "test_command",
        "test_timeout",
        "docker_image",
    }
    unknown = set(raw) - allowed_keys
    if unknown:
        raise ValueError(f"Unknown config option(s): {', '.join(sorted(unknown))}")

    prompt = raw.get("system_prompt", DEFAULT_CONFIG.system_prompt)
    tools = raw.get("available_tools", list(DEFAULT_TOOLS))
    permissions = raw.get("tool_permissions", {})
    max_iterations = raw.get("max_iterations", 12)
    test_timeout = raw.get("test_timeout", 120)
    test_command = raw.get("test_command", DEFAULT_CONFIG.test_command)
    docker_image = raw.get("docker_image", DEFAULT_CONFIG.docker_image)

    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("system_prompt must be a non-empty string")
    if not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
        raise ValueError("available_tools must be a list of tool names")
    if not isinstance(permissions, dict) or not all(
        isinstance(key, str) and isinstance(value, bool)
        for key, value in permissions.items()
    ):
        raise ValueError("tool_permissions must map tool names to booleans")
    if not isinstance(max_iterations, int) or isinstance(max_iterations, bool) or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")
    if not isinstance(test_timeout, int) or isinstance(test_timeout, bool) or test_timeout < 1:
        raise ValueError("test_timeout must be a positive integer")
    if not isinstance(test_command, str) or not test_command.strip():
        raise ValueError("test_command must be a non-empty string")
    if not isinstance(docker_image, str) or not docker_image.strip():
        raise ValueError("docker_image must be a non-empty string")
    unknown_tools = set(tools) - set(DEFAULT_TOOLS)
    if unknown_tools:
        raise ValueError(f"Unknown tool(s): {', '.join(sorted(unknown_tools))}")

    return HarnessConfig(
        system_prompt=prompt,
        available_tools=tuple(dict.fromkeys(tools)),
        tool_permissions=permissions,
        max_iterations=max_iterations,
        test_command=test_command,
        test_timeout=test_timeout,
        docker_image=docker_image,
    )

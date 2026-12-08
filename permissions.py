"""Harness-enforced tool access and interactive change approval."""

from __future__ import annotations

from collections.abc import Callable

from config import HarnessConfig


ApprovalCallback = Callable[[str, str, str], bool]


class PermissionDenied(PermissionError):
    pass


class PermissionManager:
    def __init__(
        self,
        config: HarnessConfig,
        approval_callback: ApprovalCallback,
    ) -> None:
        self._config = config
        self._approval_callback = approval_callback

    def ensure_tool_allowed(self, tool_name: str) -> None:
        if not self._config.tool_is_enabled(tool_name):
            raise PermissionDenied(f"Permission denied: tool '{tool_name}' is disabled")

    def approve_modification(self, tool_name: str, path: str, diff: str) -> None:
        self.ensure_tool_allowed(tool_name)
        # Configuration can disable writes but cannot bypass explicit user approval.
        if not self._approval_callback(tool_name, path, diff):
            raise PermissionDenied(f"User declined the proposed change to '{path}'")

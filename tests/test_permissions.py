import unittest
from dataclasses import replace

from config import DEFAULT_CONFIG
from permissions import PermissionDenied, PermissionManager


class PermissionTests(unittest.TestCase):
    def test_disabled_tools_are_denied(self):
        config = replace(DEFAULT_CONFIG, tool_permissions={"edit_file": False})
        manager = PermissionManager(config, lambda *_: True)
        with self.assertRaises(PermissionDenied):
            manager.ensure_tool_allowed("edit_file")

    def test_modification_requires_callback_approval(self):
        config = DEFAULT_CONFIG
        manager = PermissionManager(config, lambda *_: False)
        with self.assertRaises(PermissionDenied):
            manager.approve_modification("edit_file", "src/app.py", "-old\n+new\n")

    def test_approval_callback_receives_diff(self):
        received = []
        manager = PermissionManager(
            DEFAULT_CONFIG,
            lambda tool, path, diff: received.append((tool, path, diff)) or True,
        )
        manager.approve_modification("create_file", "new.py", "+pass\n")
        self.assertEqual(received, [("create_file", "new.py", "+pass\n")])


if __name__ == "__main__":
    unittest.main()

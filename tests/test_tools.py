import tempfile
import unittest
from pathlib import Path

from config import DEFAULT_CONFIG
from permissions import PermissionManager
from tools import RepositoryTools


def make_tools(repo: Path, approve=True, config=DEFAULT_CONFIG):
    return RepositoryTools(
        repo,
        config,
        PermissionManager(config, lambda _tool, _path, _diff: approve),
    )


class RepositoryToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "sample.py").write_text("value = 1\n", encoding="utf-8")
        (self.repo / ".env").write_text("TOKEN=private\n", encoding="utf-8")
        (self.repo / ".git").mkdir()
        (self.repo / ".git" / "config").write_text("hidden\n", encoding="utf-8")
        self.tools = make_tools(self.repo)

    def tearDown(self):
        self.temp.cleanup()

    def test_list_and_search_exclude_sensitive_paths(self):
        listing = self.tools.list_files()
        self.assertIn("src/sample.py", listing)
        self.assertNotIn(".env", listing)
        self.assertNotIn(".git", listing)
        self.assertIn("src/sample.py:1: value = 1", self.tools.search_codebase("VALUE"))

    def test_test_snapshot_omits_secrets_and_symlinks(self):
        outside = self.repo.parent / f"{self.repo.name}-snapshot-secret"
        outside.write_text("external secret\n", encoding="utf-8")
        try:
            (self.repo / "service-account.json").write_text("private\n", encoding="utf-8")
            (self.repo / "escape").symlink_to(outside)
            destination = self.repo.parent / f"{self.repo.name}-snapshot"
            try:
                self.tools._copy_test_snapshot(destination)
                self.assertTrue((destination / "src/sample.py").is_file())
                self.assertFalse((destination / ".env").exists())
                self.assertFalse((destination / "service-account.json").exists())
                self.assertFalse((destination / "escape").exists())
            finally:
                import shutil

                shutil.rmtree(destination, ignore_errors=True)
        finally:
            outside.unlink(missing_ok=True)

    def test_path_traversal_and_excluded_file_are_rejected(self):
        self.assertIn("error", self.tools.execute("read_file", {"path": "../outside"}))
        self.assertIn("error", self.tools.execute("read_file", {"path": ".env"}))

    def test_symlink_escape_is_rejected(self):
        outside = Path(self.temp.name).parent / f"{Path(self.temp.name).name}-outside"
        outside.write_text("outside\n", encoding="utf-8")
        try:
            (self.repo / "escape").symlink_to(outside)
            result = self.tools.execute("read_file", {"path": "escape"})
            self.assertIn("error", result)
            self.assertNotIn("outside\n", str(result))
        finally:
            outside.unlink(missing_ok=True)

    def test_edit_requires_approval_and_unique_match(self):
        denied = make_tools(self.repo, approve=False)
        result = denied.execute(
            "edit_file",
            {"path": "src/sample.py", "old_text": "value = 1", "new_text": "value = 2"},
        )
        self.assertIn("error", result)
        self.assertEqual((self.repo / "src/sample.py").read_text(), "value = 1\n")

        result = self.tools.edit_file("src/sample.py", "value = 1", "value = 2")
        self.assertIn("-value = 1", result)
        self.assertEqual((self.repo / "src/sample.py").read_text(), "value = 2\n")
        (self.repo / "src/sample.py").write_text("value = 2\nvalue = 2\n")
        duplicate = self.tools.execute(
            "edit_file",
            {"path": "src/sample.py", "old_text": "value", "new_text": "x"},
        )
        self.assertIn("error", duplicate)

    def test_create_file_requires_approval(self):
        denied = make_tools(self.repo, approve=False)
        result = denied.execute("create_file", {"path": "new.py", "content": "pass\n"})
        self.assertIn("error", result)
        self.assertFalse((self.repo / "new.py").exists())

        self.assertIn("Created new.py", self.tools.create_file("new.py", "pass\n"))
        self.assertEqual((self.repo / "new.py").read_text(), "pass\n")

    def test_disabled_tool_is_enforced_by_executor(self):
        from dataclasses import replace

        config = replace(DEFAULT_CONFIG, tool_permissions={"read_file": False})
        disabled = make_tools(self.repo, config=config)
        result = disabled.execute("read_file", {"path": "src/sample.py"})
        self.assertIn("Permission denied", result["error"])


if __name__ == "__main__":
    unittest.main()

"""Unit tests for filesystem tools."""

import asyncio
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pocketdev.tools.filesystem import FilesystemTools


class TestFilesystemTools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.tools = FilesystemTools(self.tmp)

    def _run(self, coro):
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()

    def test_create_and_read_file(self):
        res = self._run(self.tools.create_file("hello.txt", "world"))
        self.assertTrue(res.success, res.error)
        res = self._run(self.tools.read_file("hello.txt"))
        self.assertTrue(res.success)
        self.assertEqual(res.output["content"], "world")

    def test_create_file_no_overwrite(self):
        self._run(self.tools.create_file("a.txt", "1"))
        res = self._run(self.tools.create_file("a.txt", "2"))
        self.assertFalse(res.success)

    def test_create_file_overwrite(self):
        self._run(self.tools.create_file("a.txt", "1"))
        res = self._run(self.tools.create_file("a.txt", "2", overwrite=True))
        self.assertTrue(res.success)
        res = self._run(self.tools.read_file("a.txt"))
        self.assertEqual(res.output["content"], "2")

    def test_edit_file(self):
        self._run(self.tools.create_file("edit.txt", "foo bar foo"))
        res = self._run(self.tools.edit_file("edit.txt", "foo", "baz", replace_all=True))
        self.assertTrue(res.success)
        res = self._run(self.tools.read_file("edit.txt"))
        self.assertEqual(res.output["content"], "baz bar baz")

    def test_edit_file_not_found(self):
        res = self._run(self.tools.edit_file("edit.txt", "zzz", "aaa"))
        self.assertFalse(res.success)

    def test_delete_file(self):
        self._run(self.tools.create_file("del.txt", "x"))
        res = self._run(self.tools.delete_file("del.txt"))
        self.assertTrue(res.success)
        res = self._run(self.tools.read_file("del.txt"))
        self.assertFalse(res.success)

    def test_list_directory(self):
        self._run(self.tools.create_file("one.txt", "1"))
        self._run(self.tools.create_file("two.txt", "2"))
        res = self._run(self.tools.list_directory("."))
        self.assertTrue(res.success)
        names = {e["name"] for e in res.output["entries"]}
        self.assertIn("one.txt", names)
        self.assertIn("two.txt", names)

    def test_search_files(self):
        self._run(self.tools.create_file("deep/nested.txt", "x")) if False else None
        os.makedirs(os.path.join(self.tmp, "deep"), exist_ok=True)
        with open(os.path.join(self.tmp, "deep", "nested.txt"), "w") as f:
            f.write("x")
        res = self._run(self.tools.search_files("**/*.txt"))
        self.assertTrue(res.success)
        paths = {m["path"] for m in res.output["matches"]}
        self.assertIn("deep/nested.txt", paths)

    def test_move_file(self):
        self._run(self.tools.create_file("src.txt", "mv"))
        res = self._run(self.tools.move_file("src.txt", "moved.txt"))
        self.assertTrue(res.success)
        res = self._run(self.tools.read_file("moved.txt"))
        self.assertEqual(res.output["content"], "mv")

    def test_path_traversal_blocked(self):
        res = self._run(self.tools.read_file("../../etc/passwd"))
        self.assertFalse(res.success)


if __name__ == "__main__":
    unittest.main()

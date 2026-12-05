"""Unit tests for security/validation."""

import unittest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pocketdev.security.permissions import SecurityPolicy
from pocketdev.security.validation import (
    ValidationError,
    safe_project_name,
    safe_port,
    safe_path_component,
)


class TestValidation(unittest.TestCase):
    def test_safe_project_name_valid(self):
        self.assertEqual(safe_project_name("my-app"), "my-app")
        self.assertEqual(safe_project_name("app_1"), "app_1")

    def test_safe_project_name_invalid(self):
        with self.assertRaises(ValidationError):
            safe_project_name("../etc")
        with self.assertRaises(ValidationError):
            safe_project_name("")

    def test_safe_port(self):
        self.assertEqual(safe_port(8000), 8000)
        with self.assertRaises(ValidationError):
            safe_port(99999)
        with self.assertRaises(ValidationError):
            safe_port(0)

    def test_safe_path_component(self):
        self.assertEqual(safe_path_component("src/main.py"), "src/main.py")
        with self.assertRaises(ValidationError):
            safe_path_component("../secret")
        with self.assertRaises(ValidationError):
            safe_path_component("/etc/passwd")


class TestSecurityPolicy(unittest.TestCase):
    def setUp(self):
        self.policy = SecurityPolicy(
            workspace_root="/tmp/pocketdev_ws",
            allow_network_exposure=False,
            allow_destructive_commands=False,
        )
        os.makedirs("/tmp/pocketdev_ws/proj", exist_ok=True)

    def test_resolve_within_project(self):
        ok, resolved, err = self.policy.resolve_and_validate("/tmp/pocketdev_ws/proj", "src/main.py")
        self.assertTrue(ok, err)
        self.assertTrue(resolved.endswith("/tmp/pocketdev_ws/proj/src/main.py"))

    def test_resolve_path_traversal_blocked(self):
        ok, resolved, err = self.policy.resolve_and_validate("/tmp/pocketdev_ws/proj", "../../etc/passwd")
        self.assertFalse(ok)

    def test_classify_destructive_blocked(self):
        res = self.policy.classify_command("rm -rf /tmp/x")
        self.assertFalse(res.allowed)
        self.assertTrue(res.requires_approval)

    def test_classify_network_blocked(self):
        res = self.policy.classify_command("cloudflared tunnel --url http://localhost:8000")
        self.assertFalse(res.allowed)
        self.assertTrue(res.requires_approval)

    def test_classify_safe_allowed(self):
        res = self.policy.classify_command("ls -la")
        self.assertTrue(res.allowed)


if __name__ == "__main__":
    unittest.main()

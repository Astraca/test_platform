import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from usermanager.config import load_config
from usermanager.errors import ConfigurationError


class ConfigTests(unittest.TestCase):
    def _write(self, directory, content):
        path = Path(directory) / "portal.ini"
        path.write_text(content, encoding="utf-8")
        return path

    def test_missing_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ConfigurationError, "配置文件不存在"):
                load_config(Path(directory) / "missing.ini")

    def test_required_portal_keys_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(directory, "[portal]\nbase_url=https://example.invalid\nusername=demo\n")
            with self.assertRaisesRegex(ConfigurationError, "password"):
                load_config(path)

    def test_placeholder_values_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(
                directory,
                "[portal]\nbase_url=https://example.invalid\nusername=CHANGE_ME\npassword=secret\n",
            )
            with self.assertRaisesRegex(ConfigurationError, "username 仍是占位值"):
                load_config(path)

    def test_password_percent_is_loaded_without_interpolation(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            path = self._write(
                directory,
                "[portal]\nbase_url=https://example.invalid\nusername=demo\npassword=100%SafePassA1\n",
            )
            config = load_config(path)
            self.assertEqual(config.password, "100%SafePassA1")

    def test_base_url_must_be_portal_root(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(
                directory,
                "[portal]\nbase_url=https://example.invalid/sysadmin\nusername=demo\npassword=secret\n",
            )
            with self.assertRaisesRegex(ConfigurationError, "只能填写门户根地址"):
                load_config(path)


if __name__ == "__main__":
    unittest.main()

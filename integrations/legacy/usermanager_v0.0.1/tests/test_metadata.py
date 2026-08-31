import json
import tempfile
import unittest
from pathlib import Path

from usermanager.metadata import MetadataStore


def snapshot(role="CommonUser", department_id=1):
    return {
        "captured_at": "2026-08-14T10:00:00+08:00",
        "departments": [{
            "path": "本单位(defaultDep)",
            "name_cn": "本单位",
            "name_en": "defaultDep",
            "dep_id": department_id,
            "parent_id": None,
            "depth": 1,
        }],
        "roles": [{"role": role}],
    }


class MetadataTests(unittest.TestCase):
    def test_first_sync_writes_all_metadata_files(self):
        with tempfile.TemporaryDirectory() as directory:
            result = MetadataStore(directory).sync(snapshot(), "https://example.invalid", "demo")
            self.assertTrue(result.changed)
            self.assertIn("首次保存", result.reason)
            for path in (result.metadata_path, result.departments_path, result.roles_path):
                self.assertTrue(path.is_file())
            self.assertEqual(json.loads(result.roles_path.read_text(encoding="utf-8"))["roles"], [{"role": "CommonUser"}])

    def test_same_snapshot_is_not_rewritten_as_changed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MetadataStore(directory)
            store.sync(snapshot(), "https://example.invalid", "demo")
            later = dict(snapshot(), captured_at="2026-08-14T11:00:00+08:00")
            result = store.sync(later, "https://example.invalid", "demo")
            self.assertFalse(result.changed)
            self.assertEqual(result.reason, "门户部门和角色未变化")
            metadata = json.loads(result.metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["captured_at"], "2026-08-14T10:00:00+08:00")
            self.assertNotEqual(metadata["last_checked_at"], metadata["captured_at"])

    def test_role_change_updates_local_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MetadataStore(directory)
            store.sync(snapshot(), "https://example.invalid", "demo")
            result = store.sync(snapshot(role="Admin"), "https://example.invalid", "demo")
            self.assertTrue(result.changed)
            self.assertIn("门户部门或角色已更新", result.reason)
            self.assertEqual(json.loads(result.roles_path.read_text(encoding="utf-8"))["roles"], [{"role": "Admin"}])

    def test_url_or_username_change_refreshes_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MetadataStore(directory)
            store.sync(snapshot(), "https://example.invalid", "demo")
            result = store.sync(snapshot(), "https://other.invalid", "other")
            self.assertTrue(result.changed)
            self.assertIn("base_url 或 username 已变化", result.reason)
            self.assertEqual(json.loads(result.metadata_path.read_text(encoding="utf-8"))["username"], "other")

    def test_missing_cache_file_is_repaired(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MetadataStore(directory)
            store.sync(snapshot(), "https://example.invalid", "demo")
            Path(store.roles_path).unlink()
            result = store.sync(snapshot(), "https://example.invalid", "demo")
            self.assertTrue(result.changed)
            self.assertIn("本地门户元数据文件缺失", result.reason)
            self.assertTrue(store.roles_path.is_file())


if __name__ == "__main__":
    unittest.main()

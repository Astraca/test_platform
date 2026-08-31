import tempfile
import unittest
import json
from pathlib import Path

from usermanager.roles import load_role_catalog, parse_roles, sync_role_catalog


class RoleTests(unittest.TestCase):
    def test_numeric_roles_use_stable_builtin_mapping(self):
        self.assertEqual(parse_roles("1,3"), ("Admin", "CommonUser"))

    def test_custom_role_number_comes_from_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "roles.csv"
            path.write_text(
                "number,code,name\n1,Admin,系统管理员\n100,ProjectReviewer,项目审查员\n",
                encoding="utf-8",
            )
            catalog = load_role_catalog(path)
            self.assertEqual(parse_roles("100", catalog), ("ProjectReviewer",))

    def test_sync_adds_portal_role_and_excludes_special_role(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "roles.csv"
            history = Path(directory) / "role_catalog_history.json"
            path.write_text(
                "number,code,name\n1,Admin,系统管理员\n2,CommonUser,普通用户\n",
                encoding="utf-8",
            )
            result = sync_role_catalog(
                path,
                [
                    {"role": "Admin", "roleCn": "系统管理员", "status": "enable"},
                    {"role": "CommonUser", "roleCn": "普通用户", "status": "enable"},
                    {"role": "QA", "roleCn": "qa", "status": "enable"},
                    {"role": "UserGroupManager", "roleCn": "调度用户组管理员", "status": "enable"},
                ],
                history,
            )

            self.assertTrue(result.changed)
            self.assertEqual(result.added, ("QA",))
            self.assertEqual(result.excluded, ("UserGroupManager",))
            self.assertEqual(load_role_catalog(path)["3"], "QA")
            self.assertIn("3,QA,qa", path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(history.read_text(encoding="utf-8"))["codes"]["QA"], 3)

    def test_sync_removes_stale_role_without_reusing_its_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "roles.csv"
            history = Path(directory) / "role_catalog_history.json"
            path.write_text(
                "number,code,name\n1,Admin,系统管理员\n2,OldRole,旧角色\n",
                encoding="utf-8",
            )

            first = sync_role_catalog(path, [{"role": "Admin", "roleCn": "系统管理员"}], history)
            self.assertEqual(first.removed, ("OldRole",))

            second = sync_role_catalog(path, [{"role": "Admin"}, {"role": "NewRole"}], history)
            self.assertEqual(second.added, ("NewRole",))
            self.assertEqual(load_role_catalog(path)["3"], "NewRole")


if __name__ == "__main__":
    unittest.main()

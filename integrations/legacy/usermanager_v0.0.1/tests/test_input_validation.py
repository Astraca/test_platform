import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from usermanager.errors import InputValidationError
from usermanager.input_data import map_department_records, parse_input
from usermanager.models import UserRecord
from usermanager.validation import valid_id_number, validate_records


class InputValidationTests(unittest.TestCase):
    def test_csv_can_use_only_department_id_and_map_path_in_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "users.csv"
            path.write_text(
                "登录账号,用户中文名,用户密码,所属部门,所属部门ID\n"
                "demo_user,示例用户,ExamplePassA1,,3\n",
                encoding="utf-8",
            )
            records = parse_input(path)
            mapped, unresolved = map_department_records(
                records,
                [{"path": "本单位(defaultDep)/开发部(Dev)/质量部(QA)", "dep_id": 3}],
            )

            self.assertEqual(unresolved, [])
            self.assertEqual(mapped[0].department_path, "本单位(defaultDep)/开发部(Dev)/质量部(QA)")
            self.assertEqual(records[0].department_path, "")

    def test_unknown_department_id_is_returned_for_cli_policy(self):
        record = UserRecord(
            row_number=2,
            login_name="unknown_department",
            display_name="未知部门用户",
            password="ExamplePassA1",
            department_id=999,
        )

        mapped, unresolved = map_department_records([record], {1: "本单位(defaultDep)"})

        self.assertEqual(mapped, [])
        self.assertEqual(unresolved, [record])

    def test_csv_roles_accept_chinese_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "users.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["登录账号", "用户中文名", "用户密码", "所属部门", "用户角色"])
                writer.writerow(["demo_user", "示例用户", "ExamplePassA1", "本单位(defaultDep)", "普通用户,授权管控员"])
            records = parse_input(path)
            self.assertEqual(records[0].roles, ("CommonUser", "Security"))

    def test_csv_accepts_optional_department_id_for_cross_check(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "users.csv"
            path.write_text(
                "登录账号,用户中文名,用户密码,所属部门,所属部门ID\n"
                "demo_user,示例用户,ExamplePassA1,本单位(defaultDep),1\n",
                encoding="utf-8",
            )
            records = parse_input(path)
            self.assertEqual(records[0].department_id, 1)

    def test_duplicate_login_is_rejected(self):
        records = parse_input(Path("input/users.example.csv"))
        records = records + [records[0].__class__(**{**records[0].__dict__, "row_number": 3})]
        with self.assertRaises(InputValidationError):
            validate_records(records)

    def test_password_whitespace_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "users.csv"
            path.write_text("登录账号,用户中文名,用户密码,所属部门\ndemo,示例, ExamplePassA1,本单位(defaultDep)\n", encoding="utf-8")
            records = parse_input(path)
            with self.assertRaises(InputValidationError):
                validate_records(records)

    def test_department_admin_rules_are_checked_locally(self):
        root_record = UserRecord(
            row_number=2,
            login_name="root_admin",
            display_name="根部门管理员",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            roles=("DepAdmin",),
        )
        conflicting_record = UserRecord(
            row_number=3,
            login_name="dept_admin",
            display_name="二级部门管理员",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)/研发部(dev)",
            roles=("DepAdmin", "Security"),
        )

        with self.assertRaises(InputValidationError) as error:
            validate_records([root_record, conflicting_record])

        messages = [issue.message for issue in error.exception.issues]
        self.assertIn("部门管理员不能分配给根部门用户", messages)
        self.assertIn("部门管理员不能与系统管理员、安全审计员或授权管控员同时选择", messages)

    def test_multilevel_department_admin_is_allowed_below_root(self):
        record = UserRecord(
            row_number=2,
            login_name="qa_admin",
            display_name="质量部管理员",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)/研发部(dev)/质量部(qa)",
            roles=("DepAdmin",),
        )

        validate_records([record])

    def test_each_department_path_segment_must_be_complete(self):
        record = UserRecord(
            row_number=2,
            login_name="bad_department",
            display_name="部门路径错误",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)/研发部",
            roles=("CommonUser",),
        )

        with self.assertRaises(InputValidationError) as error:
            validate_records([record])

        self.assertIn("每一级都应使用 中文名(英文名) 格式，多级部门用 / 分隔", [issue.message for issue in error.exception.issues])

    def test_portal_special_role_is_rejected_before_preflight(self):
        record = UserRecord(
            row_number=2,
            login_name="special_role_user",
            display_name="特殊角色用户",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            roles=("UserGroupManager",),
        )

        with self.assertRaises(InputValidationError) as error:
            validate_records([record])

        self.assertIn("门户特殊角色不能用于新增用户: UserGroupManager", [issue.message for issue in error.exception.issues])

    def test_expiration_date_must_be_tomorrow_or_later(self):
        base = {
            "row_number": 2,
            "login_name": "date_user",
            "display_name": "日期用户",
            "password": "ExamplePassA1",
            "department_path": "本单位(defaultDep)",
            "roles": ("CommonUser",),
        }
        validate_records(
            [UserRecord(expiration_date="2026-08-15", **base)],
            today=date(2026, 8, 14),
        )

        for value in ("2026-08-14", "2026-02-30", "2026-8-15"):
            with self.subTest(value=value):
                with self.assertRaises(InputValidationError):
                    validate_records(
                        [UserRecord(expiration_date=value, **base)],
                        today=date(2026, 8, 14),
                    )

    def test_identity_number_checks_date_and_checksum(self):
        self.assertTrue(valid_id_number("11010519491231002X"))
        self.assertFalse(valid_id_number("110105194912310021"))
        self.assertFalse(valid_id_number("11010519491331002X"))


if __name__ == "__main__":
    unittest.main()

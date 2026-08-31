import json
import io
import tempfile
import unittest
from pathlib import Path

from usermanager.models import UserRecord
from usermanager.reporting import render_banner, render_summary, write_reports
from usermanager.workflow import ItemResult
from rich.console import Console
from rich.cells import cell_len


class ReportingTests(unittest.TestCase):
    def test_banners_use_the_same_terminal_width(self):
        output = io.StringIO()
        console = Console(file=output, force_terminal=True, color_system="standard", width=72)
        render_banner(console, "门户地址可访问")
        render_banner(console, "门户部门和角色配置未变化", "cyan")
        rules = [line for line in output.getvalue().splitlines() if line.startswith("=")]
        self.assertEqual(len(rules), 2)
        self.assertEqual(cell_len(rules[0]), cell_len(rules[1]))

    def test_summary_uses_local_department_id_before_remote_resolution(self):
        record = UserRecord(
            row_number=2,
            login_name="demo_user",
            display_name="示例用户",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            department_id=1,
        )
        output = io.StringIO()
        render_summary(
            Console(file=output, force_terminal=True, color_system="standard"),
            [ItemResult(record, "success", "validated", "本地校验通过")],
            "validate",
            Path("logs/test.log"),
        )
        self.assertIn("1", output.getvalue())

    def test_portal_snapshot_is_saved_separately_and_referenced(self):
        record = UserRecord(
            row_number=2,
            login_name="demo_user",
            display_name="示例用户",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            roles=("CommonUser",),
        )
        snapshot = {
            "captured_at": "2026-08-14T10:00:00+08:00",
            "departments": [{"path": "本单位(defaultDep)", "dep_id": 1}],
            "roles": [{"role": "CommonUser"}],
        }

        with tempfile.TemporaryDirectory() as directory:
            paths = write_reports(
                [ItemResult(record, "success", "preflighted", "预检通过", 1)],
                "preflight",
                "users.csv",
                "https://example.invalid",
                directory,
                "run-1",
                portal_snapshot=snapshot,
                metadata_status="首次保存",
                metadata_files={
                    "metadata": "config/portal_metadata.json",
                    "departments": "config/portal_departments.json",
                    "roles": "config/portal_roles.json",
                },
                department_labels={1: "质量部(QA)"},
            )
            snapshot_path = Path(directory) / "portal-snapshot-run-1.json"
            report_path = Path(directory) / "users-preflight-run-1.json"

            self.assertIn(snapshot_path, paths)
            self.assertEqual(json.loads(snapshot_path.read_text(encoding="utf-8")), snapshot)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["portal_snapshot_file"], str(snapshot_path))
            self.assertEqual(report["metadata_files"]["roles"], "config/portal_roles.json")
            self.assertIn("远程预检", (Path(directory) / "users-preflight-run-1.md").read_text(encoding="utf-8"))
            self.assertIn("成功", (Path(directory) / "users-preflight-run-1.md").read_text(encoding="utf-8"))
            self.assertIn("ID：1（质量部(QA)）", (Path(directory) / "users-preflight-run-1.md").read_text(encoding="utf-8"))

    def test_report_counts_skipped_existing_users(self):
        record = UserRecord(
            row_number=2,
            login_name="existing_user",
            display_name="已存在用户",
            password="ExamplePassA1",
            department_path="本单位(defaultDep)",
            department_id=1,
        )
        with tempfile.TemporaryDirectory() as directory:
            write_reports(
                [ItemResult(record, "skipped", "existing", "用户已存在，按策略跳过", 1)],
                "all",
                "users.csv",
                "https://example.invalid",
                directory,
                "run-2",
            )
            report = json.loads((Path(directory) / "users-all-run-2.json").read_text(encoding="utf-8"))
            self.assertEqual(report["success"], 0)
            self.assertEqual(report["skipped"], 1)
            self.assertEqual(report["failed"], 0)
            self.assertEqual(report["existing_users"], ["existing_user"])


if __name__ == "__main__":
    unittest.main()

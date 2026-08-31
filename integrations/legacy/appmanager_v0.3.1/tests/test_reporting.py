import logging
from pathlib import Path

from app_manager.reporting import (
    AppResult,
    RunReport,
    configure_logging,
    read_successful_app_ids,
    write_result_report,
)


def test_log_does_not_include_credentials_when_caller_logs_safe_fields(tmp_path: Path):
    logger, path, _, run_id = configure_logging(tmp_path)
    logger.info("HTTP method=POST path=/appform/ajaxlogin status=200")
    for handler in logger.handlers:
        handler.flush()
    content = path.read_text(encoding="utf-8")
    assert "password" not in content.lower()
    assert "cookie" not in content.lower()
    assert "token" not in content.lower()
    assert run_id in path.name


def test_markdown_result_report_contains_summary_and_recovery(tmp_path: Path):
    report = RunReport(
        [
            AppResult(
                "terminal",
                "success",
                "all",
                "创建、上线和授权全部完成",
                "node-a",
                "4核 (ID 2)",
                duration_seconds=1.25,
            ),
            AppResult(
                "editor",
                "failed",
                "online",
                "创建成功但上线失败",
                "node-b",
                "2核 (ID 1)",
                "uv run app online --app-id editor",
                2.5,
            ),
        ]
    )

    path = write_result_report(
        tmp_path,
        "20260813-120000-000001",
        report,
        action="all",
        config_path=Path("api.csv"),
        portal_config_path=Path("config/portal.ini"),
        base_url="https://192.0.2.10",
    )
    content = path.read_text(encoding="utf-8")

    assert path.name == "app-manager-all-20260813-120000-000001.md"
    assert "# 应用处理结果 - 完整流程" in content
    assert "成功：**1**" in content
    assert "失败：**1**" in content
    assert "| terminal | 成功 | 完整流程 | node-a | 4核 (ID 2) | 1.25 |" in content
    assert "## 可恢复命令" in content
    assert "uv run app online --app-id editor" in content
    assert "plain-text-password-value" not in content
    assert "session-cookie-value" not in content


def test_markdown_result_report_identifies_validate_and_preflight(tmp_path: Path):
    report = RunReport([AppResult("terminal", "success", "validate", "CSV 参数有效")])

    validate_path = write_result_report(
        tmp_path,
        "20260813-120000-000002",
        report,
        action="validate",
        config_path=Path("api.csv"),
        portal_config_path=Path("config/portal.ini"),
        base_url="https://172.28.xxx.xxx",
    )
    preflight_path = write_result_report(
        tmp_path,
        "20260813-120000-000003",
        report,
        action="preflight",
        config_path=Path("api.csv"),
        portal_config_path=Path("config/portal.ini"),
        base_url="https://192.0.2.10",
    )

    assert validate_path.name.startswith("app-manager-validate-")
    assert "# 应用处理结果 - 本地校验" in validate_path.read_text(encoding="utf-8")
    assert preflight_path.name.startswith("app-manager-preflight-")
    assert "# 应用处理结果 - 远程预检" in preflight_path.read_text(encoding="utf-8")


def test_read_successful_app_ids_only_returns_success_rows(tmp_path: Path):
    report = RunReport(
        [
            AppResult("keep", "success", "all", "完成"),
            AppResult("skip", "skipped", "preflight", "已有"),
        ]
    )
    path = write_result_report(
        tmp_path,
        "20260813-120000-000004",
        report,
        action="all",
        config_path=Path("api.csv"),
        portal_config_path=Path("config/portal.ini"),
        base_url="https://192.0.2.10",
    )
    assert read_successful_app_ids(path) == {"keep"}

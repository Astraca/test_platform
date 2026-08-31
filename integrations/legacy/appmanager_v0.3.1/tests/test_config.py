from pathlib import Path

import pytest

from app_manager.config import (
    DEFAULT_BASE_URL,
    DEFAULT_USERNAME,
    AppConfig,
    ConfigError,
    load_config,
    load_portal_settings,
    validate_base_url,
    validate_password,
    validate_username,
)


def app_row(**overrides):
    row = {
        "appId": "terminal_xfce",
        "appName": "terminal_xfce",
        "appPath": "/usr/bin/xfce4-terminal",
        "appOs": "linux",
        "resourceComboId": "2",
    }
    row.update(overrides)
    return row


def test_csv_defaults_match_interactive_form():
    app = AppConfig.from_mapping(app_row(), 2)
    app.validate()
    assert app.en_name == "terminal_xfce"
    assert app.app_type == "desktop"
    assert app.app_mode == "app"
    assert app.app_shell == "/bin/bash"
    assert app.app_cwd == "${HOME}"
    assert app.cpu_usage == "95"
    assert app.start_type == "NORMAL"
    assert app.share_session is False


def test_session_recycling_values_are_parsed_from_csv():
    app = AppConfig.from_mapping(app_row(idleTime="30", idleCpuThreshold="15"), 2)
    app.validate()
    assert app.idle_time == 30
    assert app.idle_cpu_threshold == 15


def test_session_recycling_idle_time_rejects_out_of_range_value():
    app = AppConfig.from_mapping(app_row(idleTime="10001"), 2)
    with pytest.raises(ConfigError, match="idleTime 必须是 0 到 10000"):
        app.validate()


def test_session_recycling_cpu_threshold_rejects_out_of_range_value():
    app = AppConfig.from_mapping(app_row(idleCpuThreshold="-1"), 2)
    with pytest.raises(ConfigError, match="idleCpuThreshold 必须是 0 到 10000"):
        app.validate()


def test_session_recycling_values_must_be_integers():
    with pytest.raises(ConfigError, match="idleCpuThreshold 必须是整数"):
        AppConfig.from_mapping(app_row(idleCpuThreshold="12.5"), 2)


def test_session_recycling_values_are_allowed_for_multiapp():
    app = AppConfig.from_mapping(
        app_row(
            appId="wordpad_multiapp",
            appName="WordPad",
            appPath=r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
            appOs="windows",
            desktopResourceId="1",
            idleTime="3",
            idleCpuThreshold="60",
        ),
        2,
    )
    app.validate()
    assert app.share_session is True
    assert app.idle_time == 3
    assert app.idle_cpu_threshold == 60


def test_missing_os_is_rejected():
    app = AppConfig.from_mapping(app_row(appOs=""), 2)
    with pytest.raises(ConfigError, match="appOs"):
        app.validate()


def test_windows_cwd_defaults_to_shortcut_start_in_directory():
    app = AppConfig.from_mapping(
        app_row(
            appId="wordpad",
            appName="WordPad",
            appPath=r'"C:\Program Files\Windows NT\Accessories\wordpad.exe"',
            appOs="windows",
        ),
        2,
    )

    app.validate()

    assert app.app_cwd == r"C:\Program Files\Windows NT\Accessories"


def test_windows_explicit_cwd_directory_is_preserved():
    app = AppConfig.from_mapping(
        app_row(
            appPath=r"C:\Apps\Editor\editor.exe",
            appOs="windows",
            appCwd=r"D:\AppData\Editor",
        ),
        2,
    )

    app.validate()

    assert app.app_cwd == r"D:\AppData\Editor"


def test_windows_explicit_cwd_removes_quotes_and_normalizes_slashes():
    app = AppConfig.from_mapping(
        app_row(
            appPath=r"C:\Apps\Editor\editor.exe",
            appOs="windows",
            appCwd='"C:/Program Files/Editor/"',
        ),
        2,
    )

    app.validate()

    assert app.app_cwd == r"C:\Program Files\Editor"


def test_windows_cwd_preserves_drive_root():
    app = AppConfig.from_mapping(
        app_row(appPath=r"C:\editor.exe", appOs="windows"),
        2,
    )

    app.validate()

    assert app.app_cwd == "C:\\"


@pytest.mark.parametrize(
    "app_cwd",
    [
        r"C:\Apps\Editor\editor.exe",
        r'"C:\Apps\Editor\start.cmd"',
    ],
)
def test_windows_cwd_rejects_executable_or_script_path(app_cwd):
    app = AppConfig.from_mapping(
        app_row(
            appPath=r"C:\Apps\Editor\editor.exe",
            appOs="windows",
            appCwd=app_cwd,
        ),
        2,
    )

    with pytest.raises(ConfigError, match="起始位置"):
        app.validate()


def test_windows_path_without_directory_requires_explicit_cwd():
    app = AppConfig.from_mapping(
        app_row(appPath="editor.exe", appOs="windows"),
        2,
    )

    with pytest.raises(ConfigError, match="起始位置"):
        app.validate()


def test_desktop_mode_requires_desktop_type():
    app = AppConfig.from_mapping(app_row(appMode="desktop"), 2)
    with pytest.raises(ConfigError, match="desktopType"):
        app.validate()


def test_legacy_real_account_column_warns():
    app = AppConfig.from_mapping(
        app_row(appOs="windows", userRealAccountStart="true"), 2
    )
    assert app.use_real_account_start is True
    assert "userRealAccountStart" in app.warnings[0]


@pytest.mark.parametrize(
    ("app_id", "share_session", "realname"),
    [
        ("wordpad_multiapp_roaming", True, False),
        ("wordpad_roaming_multiapp", True, False),
        ("wordpad_realname_roaming", False, True),
        ("wordpad_roaming_realname", False, True),
    ],
)
def test_app_id_variants_are_order_independent(app_id, share_session, realname):
    app = AppConfig.from_mapping(
        app_row(
            appId=app_id,
            appName="WordPad",
            appPath=r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
            appOs="windows",
            resourceComboId="" if share_session else "2",
        ),
        2,
    )

    app.validate()

    assert app.share_session is share_session
    assert app.use_real_account_start is realname
    assert app.start_type == "SANDBOX"
    assert app.sandbox_config is not None
    assert app.sandbox_config["appId"] == app_id


def test_app_id_romaing_typo_is_rejected():
    with pytest.raises(ConfigError, match="拼写错误，请使用 'roaming'"):
        AppConfig.from_mapping(
            app_row(
                appId="wordpad_romaing",
                appName="WordPad",
                appPath=r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
                appOs="windows",
            ),
            2,
        )


def test_app_id_variants_override_conflicting_csv_fields():
    app = AppConfig.from_mapping(
        app_row(
            appId="wordpad_realname",
            appName="WordPad",
            appPath=r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
            appOs="windows",
            shareSession="true",
            startType="SANDBOX",
            sandboxConfig='{"includePaths": ["C:\\\\Temp"]}',
        ),
        2,
    )

    app.validate()

    assert app.share_session is False
    assert app.use_real_account_start is True
    assert app.start_type == "NORMAL"
    assert app.sandbox_config is None
    assert any("appId 状态标记优先" in warning for warning in app.warnings)


@pytest.mark.parametrize(
    "app_id",
    ["wordpad_multiapp_realname", "wordpad_realname_multiapp"],
)
def test_multiapp_and_realname_in_app_id_are_mutually_exclusive(app_id):
    with pytest.raises(ConfigError, match="multiapp 与 realname"):
        AppConfig.from_mapping(
            app_row(
                appId=app_id,
                appName="WordPad",
                appPath=r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
                appOs="windows",
            ),
            2,
        )


def test_app_id_variant_markers_must_be_a_contiguous_suffix():
    with pytest.raises(ConfigError, match="连续位于 appId 末尾"):
        AppConfig.from_mapping(app_row(appId="wordpad_roaming_tools"), 2)


def test_manual_multiapp_and_realname_are_also_mutually_exclusive():
    app = AppConfig.from_mapping(
        app_row(
            appId="wordpad",
            appName="WordPad",
            appPath=r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
            appOs="windows",
            shareSession="true",
            desktopResourceId="1",
            useRealAccountStart="true",
        ),
        2,
    )

    with pytest.raises(ConfigError, match="会话复用与实名启动不能同时启用"):
        app.validate()


def test_duplicate_ids_fail_before_network(tmp_path: Path):
    csv_path = tmp_path / "apps.csv"
    csv_path.write_text(
        "appId,appName,appPath,appOs,resourceComboId\n"
        "dup,One,/one,linux,1\n"
        "dup,Two,/two,linux,1\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="重复"):
        load_config(csv_path)


@pytest.mark.parametrize("invalid_id", ["word-pad", "应用1", "app id", "app.id"])
def test_app_id_allows_only_ascii_letters_digits_and_underscore(invalid_id: str):
    app = AppConfig.from_mapping(app_row(appId=invalid_id), 2)
    with pytest.raises(ConfigError, match="只能包含英文大小写字母、数字和下划线"):
        app.validate()


@pytest.mark.parametrize("valid_id", ["A", "app_01", "WordPad2", "_private"])
def test_app_id_accepts_ascii_letters_digits_and_underscore(valid_id: str):
    app = AppConfig.from_mapping(app_row(appId=valid_id), 2)
    app.validate()


def test_unknown_nonempty_column_is_rejected():
    with pytest.raises(ConfigError, match="unknownField"):
        AppConfig.from_mapping(app_row(unknownField="value"), 2)


def test_current_csv_selects_terminal_xfce():
    config = load_config(Path("api.csv"))
    selected = config.select(["terminal_xfce"], False)
    assert len(selected) == 1
    assert selected[0].app_path == "/usr/bin/xfce4-terminal"
    assert selected[0].resource_combo_id == 2


def test_selection_must_be_explicit():
    config = type("Config", (), {"apps": []})()
    from app_manager.config import ConfigSet

    with pytest.raises(ConfigError, match="--app-id"):
        ConfigSet([]).select([], False)


def test_select_all_reads_only_enabled_csv_rows(tmp_path: Path):
    csv_path = tmp_path / "apps.csv"
    csv_path.write_text(
        "appId,appName,appPath,appOs,resourceComboId,enabled\n"
        "default-on,Default,/one,linux,1,\n"
        "explicit-on,Enabled,/two,linux,1,true\n"
        "disabled,Disabled,/three,linux,1,false\n",
        encoding="utf-8",
    )

    selected = load_config(csv_path).select([], True)

    assert [app.app_id for app in selected] == ["default-on", "explicit-on"]


def test_default_base_url_is_documented_placeholder():
    assert DEFAULT_BASE_URL == "https://172.28.xxx.xxx"
    with pytest.raises(ConfigError, match="占位地址"):
        validate_base_url(DEFAULT_BASE_URL)
    assert validate_base_url(DEFAULT_BASE_URL, allow_placeholder=True) == DEFAULT_BASE_URL


@pytest.mark.parametrize(
    "value",
    [
        "172.28.1.2",
        "ftp://172.28.1.2",
        "https://user:secret@172.28.1.2",
        "https://172.28.1.2/sysadmin",
    ],
)
def test_base_url_rejects_unsafe_or_incomplete_values(value):
    with pytest.raises(ConfigError, match="Base URL"):
        validate_base_url(value)


def test_base_url_normalizes_trailing_slash():
    assert validate_base_url("https://192.0.2.10/") == "https://192.0.2.10"


def test_default_username_is_documented_placeholder():
    assert DEFAULT_USERNAME == "CHANGE_ME"
    with pytest.raises(ConfigError, match="占位值"):
        validate_username(DEFAULT_USERNAME)
    assert validate_username(DEFAULT_USERNAME, allow_placeholder=True) == DEFAULT_USERNAME


def test_username_is_trimmed_and_must_not_be_empty():
    assert validate_username(" portal-admin ") == "portal-admin"
    with pytest.raises(ConfigError, match="不能为空"):
        validate_username("  ")


def test_password_placeholder_is_rejected_for_remote_commands():
    with pytest.raises(ConfigError, match="password"):
        validate_password("CHANGE_ME")
    assert validate_password("p%ss word") == "p%ss word"


def test_portal_ini_loads_credentials_and_literal_percent_password(tmp_path: Path):
    path = tmp_path / "portal.ini"
    path.write_text(
        "[portal]\n"
        "base_url = https://192.0.2.10\n"
        "username = portal-admin\n"
        "password = p%ss word\n"
        "ca_bundle = /tmp/internal-ca.pem\n"
        "timeout = 45\n"
        "insecure = true\n",
        encoding="utf-8",
    )

    settings = load_portal_settings(path)

    assert settings.base_url == "https://192.0.2.10"
    assert settings.username == "portal-admin"
    assert settings.password == "p%ss word"
    assert settings.ca_bundle == "/tmp/internal-ca.pem"
    assert settings.timeout_seconds == 45
    assert settings.insecure is True


def test_portal_environment_overrides_ini(tmp_path: Path):
    path = tmp_path / "portal.ini"
    path.write_text(
        "[portal]\nbase_url = https://192.0.2.10\n"
        "username = ini-user\npassword = ini-password\n",
        encoding="utf-8",
    )

    settings = load_portal_settings(
        path,
        {
            "APP_PORTAL_BASE_URL": "https://192.0.2.20",
            "APP_PORTAL_USERNAME": "env-user",
            "APP_PORTAL_PASSWORD": "env-password",
            "APP_PORTAL_TIMEOUT": "30",
            "APP_PORTAL_INSECURE": "false",
        },
    )

    assert settings.base_url == "https://192.0.2.20"
    assert settings.username == "env-user"
    assert settings.password == "env-password"
    assert settings.timeout_seconds == 30
    assert settings.insecure is False


@pytest.mark.parametrize(
    "content, message",
    [
        ("base_url = https://192.0.2.10\n", r"\[portal\]"),
        ("[portal]\nunknown = value\n", "未知字段"),
        ("[portal]\ntimeout = zero\n", "timeout"),
        ("[portal]\ninsecure = perhaps\n", "insecure"),
    ],
)
def test_invalid_portal_ini_is_rejected(tmp_path: Path, content: str, message: str):
    path = tmp_path / "portal.ini"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError, match=message):
        load_portal_settings(path)

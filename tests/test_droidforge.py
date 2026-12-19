"""DroidForge tests. All subprocess calls are faked; no real Gradle or adb."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from droidforge import cli, core
from droidforge.errors import DroidForgeError
from droidforge.ops import logs as logs_op

GROOVY = """
android {
    defaultConfig {
        applicationId "com.example.groovyapp"
        versionCode 12
        versionName "1.4.2"
    }
}
"""

KTS = """
android {
    defaultConfig {
        applicationId = "com.example.ktsapp"
        versionCode = 3
        versionName = "0.9"
    }
}
"""

ADB_DEVICES = (
    "List of devices attached\n"
    "emulator-5554\tdevice product:sdk model:Pixel_7 device:emu64a\n"
    "R3CT123456\toffline\n"
    "\n"
)


class FakeRunner:
    """Stands in for core.run. Routes by command content."""

    def __init__(self, handler=None):
        self.calls: list[list[str]] = []
        self.handler = handler

    def __call__(self, cmd, cwd=None, stream=False):
        cmd = [str(part) for part in cmd]
        self.calls.append(cmd)
        if self.handler is not None:
            return self.handler(cmd)
        return core.Result(returncode=0, stdout="", stderr="")


@pytest.fixture()
def fake(monkeypatch):
    runner = FakeRunner()
    monkeypatch.setattr(core, "run", runner)
    return runner


@pytest.fixture()
def project(tmp_path):
    """A minimal fake Android project with a Groovy build file."""
    (tmp_path / "gradlew").write_text("#!/bin/sh\n")
    (tmp_path / "gradlew.bat").write_text("@echo off\n")
    app = tmp_path / "app"
    app.mkdir()
    (app / "build.gradle").write_text(GROOVY)
    return tmp_path


@pytest.fixture(autouse=True)
def fake_adb_env(monkeypatch):
    monkeypatch.setenv("DROIDFORGE_ADB", "adb")
    monkeypatch.delenv("DROIDFORGE_GRADLE", raising=False)


def route(fake, **routes):
    """routes: substring of the joined command -> Result to return."""

    def handler(cmd):
        joined = " ".join(cmd)
        for key, result in routes.items():
            if key in joined:
                return result
        return core.Result(returncode=0, stdout="", stderr="")

    fake.handler = handler


# ---------------------------------------------------------------------------
# Parsing


def test_parse_groovy():
    assert core.parse_application_id(GROOVY) == "com.example.groovyapp"
    assert core.parse_version_name(GROOVY) == "1.4.2"
    assert core.parse_version_code(GROOVY) == 12


def test_parse_kts():
    assert core.parse_application_id(KTS) == "com.example.ktsapp"
    assert core.parse_version_name(KTS) == "0.9"
    assert core.parse_version_code(KTS) == 3


def test_parse_missing_returns_none():
    assert core.parse_application_id("nothing here") is None
    assert core.parse_version_code("nothing here") is None


# ---------------------------------------------------------------------------
# Config


def test_config_defaults(project):
    cfg = core.load_config(project)
    assert cfg.package is None
    assert cfg.module == "app"


def test_config_load_and_precedence(project):
    (project / "droidforge.json").write_text(
        json.dumps({"package": "com.cfg.app", "module": "app"})
    )
    cfg = core.load_config(project)
    assert cfg.package == "com.cfg.app"
    # Config beats the applicationId in build.gradle.
    assert core.resolve_package(project, cfg) == "com.cfg.app"


def test_package_falls_back_to_gradle(project):
    cfg = core.load_config(project)
    assert core.resolve_package(project, cfg) == "com.example.groovyapp"


def test_config_bad_json(project):
    (project / "droidforge.json").write_text("{not json")
    with pytest.raises(DroidForgeError):
        core.load_config(project)


# ---------------------------------------------------------------------------
# Build


def _make_apk(project: Path) -> Path:
    folder = project / "app" / "build" / "outputs" / "apk" / "debug"
    folder.mkdir(parents=True)
    apk = folder / "app-debug.apk"
    apk.write_bytes(b"PK")
    return apk


def test_build_success_prints_apk_path(project, fake, capsys):
    _make_apk(project)
    code = cli.main(["build", "--project", str(project)])
    assert code == 0
    out = capsys.readouterr().out
    assert "app-debug.apk" in out
    assert any("assembleDebug" in " ".join(c) for c in fake.calls)


def test_build_failure_surfaces_exit_code(project, fake, capsys):
    route(fake, assembleDebug=core.Result(7, stdout="", stderr="compile boom"))
    code = cli.main(["build", "--project", str(project)])
    assert code == 7
    assert "exit code 7" in capsys.readouterr().err


def test_missing_gradlew_is_plain_error(tmp_path, fake, capsys):
    code = cli.main(["build", "--project", str(tmp_path)])
    assert code == 1
    assert "Gradle wrapper not found" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Devices and install


def test_devices_table_parsing(project, fake, capsys):
    route(
        fake,
        devices=core.Result(0, stdout=ADB_DEVICES),
        getprop=core.Result(0, stdout="Pixel 7\n"),
    )
    devices = core.list_devices()
    assert [(d.serial, d.state) for d in devices] == [
        ("emulator-5554", "device"),
        ("R3CT123456", "offline"),
    ]
    assert devices[0].model == "Pixel 7"
    code = cli.main(["devices", "--project", str(project)])
    assert code == 0
    out = capsys.readouterr().out
    assert "emulator-5554" in out and "SERIAL" in out


def test_install_no_device_errors(project, fake, capsys):
    route(fake, devices=core.Result(0, stdout="List of devices attached\n\n"))
    code = cli.main(["install", "--project", str(project)])
    assert code == 1
    assert "No device connected" in capsys.readouterr().err


def test_install_success(project, fake, capsys):
    _make_apk(project)
    route(
        fake,
        devices=core.Result(0, stdout=ADB_DEVICES),
        install=core.Result(0, stdout="Success\n"),
    )
    code = cli.main(["install", "--project", str(project)])
    assert code == 0
    install_calls = [c for c in fake.calls if "install" in c]
    assert install_calls and "-r" in install_calls[0]


# ---------------------------------------------------------------------------
# Logs


def test_logs_resolves_pid(project, fake, capsys):
    route(
        fake,
        devices=core.Result(0, stdout=ADB_DEVICES),
        pidof=core.Result(0, stdout="4321\n"),
        logcat=core.Result(0, stdout="line one\nline two\n"),
    )
    code = cli.main(["logs", "--project", str(project)])
    assert code == 0
    out = capsys.readouterr().out
    assert "line one" in out
    logcat_calls = [c for c in fake.calls if "logcat" in c]
    assert any("--pid=4321" in " ".join(c) for c in logcat_calls)
    assert logs_op.app_pid("emulator-5554", "com.example.groovyapp") == "4321"


def test_logs_app_not_running(project, fake, capsys):
    route(
        fake,
        devices=core.Result(0, stdout=ADB_DEVICES),
        pidof=core.Result(1, stdout=""),
    )
    code = cli.main(["logs", "--project", str(project)])
    assert code == 1
    assert "not running" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Test command and info


def test_unit_test_task(project, fake):
    code = cli.main(["test", "--project", str(project)])
    assert code == 0
    assert any("testDebugUnitTest" in " ".join(c) for c in fake.calls)


def test_connected_test_needs_device(project, fake, capsys):
    route(fake, devices=core.Result(0, stdout="List of devices attached\n\n"))
    code = cli.main(["test", "--connected", "--project", str(project)])
    assert code == 1
    assert "No device connected" in capsys.readouterr().err


def test_info_json_shape(project, fake, capsys):
    route(
        fake,
        version=core.Result(0, stdout="Android Debug Bridge version 35.0.2\n"),
        devices=core.Result(0, stdout=ADB_DEVICES),
    )
    code = cli.main(["info", "--project", str(project)])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data["package"] == "com.example.groovyapp"
    assert data["module"] == "app"
    assert data["version_name"] == "1.4.2"
    assert data["version_code"] == 12
    assert data["gradle_wrapper"] is True
    assert data["adb"] is True
    assert data["devices_connected"] == 1

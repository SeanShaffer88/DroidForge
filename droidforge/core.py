"""Shared helpers: subprocess runner, tool lookup, project and Gradle parsing."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .errors import DroidForgeError

CONFIG_NAME = "droidforge.json"


@dataclass
class Result:
    """Outcome of one subprocess call."""

    returncode: int
    stdout: str = ""
    stderr: str = ""


def run(cmd: list[str], cwd: Path | None = None, stream: bool = False) -> Result:
    """Run one command. Every subprocess call in DroidForge goes through here.

    With stream=True the child's output flows to our stdout/stderr live and
    nothing is captured. Tests monkeypatch this function.
    """
    if stream:
        proc = subprocess.run(cmd, cwd=cwd)
        return Result(returncode=proc.returncode)
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return Result(returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)


# ---------------------------------------------------------------------------
# Executable resolution


def gradle_cmd(project: Path) -> str:
    """Path to the project's Gradle wrapper, or a plain error."""
    override = os.environ.get("DROIDFORGE_GRADLE")
    if override:
        return override
    name = "gradlew.bat" if os.name == "nt" else "gradlew"
    wrapper = project / name
    if wrapper.is_file():
        return str(wrapper)
    raise DroidForgeError(
        f"Gradle wrapper not found: no {name} in {project}. "
        "Run DroidForge inside an Android project, or pass --project."
    )


def adb_cmd() -> str:
    """Path to adb, or a plain error naming what is missing."""
    override = os.environ.get("DROIDFORGE_ADB")
    if override:
        return override
    name = "adb.exe" if os.name == "nt" else "adb"
    found = shutil.which(name) or shutil.which("adb")
    if found:
        return found
    raise DroidForgeError(
        "adb not found on PATH. Install the Android SDK platform-tools "
        "and add them to PATH."
    )


def has_gradle(project: Path) -> bool:
    """True when the project has a Gradle wrapper (or an env override)."""
    if os.environ.get("DROIDFORGE_GRADLE"):
        return True
    name = "gradlew.bat" if os.name == "nt" else "gradlew"
    return (project / name).is_file()


def has_adb() -> bool:
    """True when adb resolves (or an env override is set)."""
    if os.environ.get("DROIDFORGE_ADB"):
        return True
    return shutil.which("adb") is not None


def adb_version() -> str | None:
    """First line of `adb version`, or None when adb is missing."""
    if not has_adb():
        return None
    res = run([adb_cmd(), "version"])
    if res.returncode != 0:
        return None
    lines = res.stdout.strip().splitlines()
    return lines[0].strip() if lines else None


# ---------------------------------------------------------------------------
# Project, config, and Gradle file parsing


@dataclass
class Config:
    """Resolved project settings."""

    package: str | None = None
    module: str = "app"
    extra: dict = field(default_factory=dict)


def load_config(project: Path) -> Config:
    """Read droidforge.json from the project root, when present."""
    path = project / CONFIG_NAME
    if not path.is_file():
        return Config()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DroidForgeError(f"Cannot read {CONFIG_NAME}: {exc}") from exc
    if not isinstance(data, dict):
        raise DroidForgeError(f"{CONFIG_NAME} must hold a JSON object.")
    cfg = Config(
        package=data.get("package") or None,
        module=data.get("module") or "app",
        extra={k: v for k, v in data.items() if k not in ("package", "module")},
    )
    return cfg


def gradle_file(project: Path, module: str) -> Path | None:
    """The module's build.gradle.kts or build.gradle, whichever exists."""
    mod_dir = project / module
    for name in ("build.gradle.kts", "build.gradle"):
        candidate = mod_dir / name
        if candidate.is_file():
            return candidate
    return None


def _gradle_text(project: Path, module: str) -> str:
    path = gradle_file(project, module)
    if path is None:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _search(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None


def parse_application_id(text: str) -> str | None:
    """applicationId from Gradle text. Handles Groovy and Kotlin DSL."""
    return _search(r"""applicationId\s*(?:=|\s)\s*["']([\w.]+)["']""", text)


def parse_version_name(text: str) -> str | None:
    """versionName from Gradle text."""
    return _search(r"""versionName\s*(?:=|\s)\s*["']([^"']+)["']""", text)


def parse_version_code(text: str) -> int | None:
    """versionCode from Gradle text."""
    raw = _search(r"versionCode\s*(?:=|\s)\s*(\d+)", text)
    return int(raw) if raw is not None else None


def resolve_package(project: Path, cfg: Config) -> str:
    """Config package wins. Else parse applicationId. Else a plain error."""
    if cfg.package:
        return cfg.package
    found = parse_application_id(_gradle_text(project, cfg.module))
    if found:
        return found
    raise DroidForgeError(
        "No package id found. Set \"package\" in droidforge.json, or add "
        f"applicationId to {cfg.module}/build.gradle."
    )


def apk_path(project: Path, module: str, release: bool) -> Path:
    """Expected APK path for a variant. Picks the first APK in the folder."""
    variant = "release" if release else "debug"
    folder = project / module / "build" / "outputs" / "apk" / variant
    if folder.is_dir():
        apks = sorted(folder.glob("*.apk"))
        if apks:
            return apks[0]
    stem = f"{module}-{variant}.apk"
    if release:
        stem = f"{module}-release-unsigned.apk"
    return folder / stem


# ---------------------------------------------------------------------------
# Devices


@dataclass
class Device:
    """One row of `adb devices` output."""

    serial: str
    state: str
    model: str | None = None


def list_devices() -> list[Device]:
    """Parse `adb devices`. Skips the header and daemon noise."""
    res = run([adb_cmd(), "devices"])
    if res.returncode != 0:
        raise DroidForgeError(f"adb devices failed: {res.stderr.strip()}")
    devices: list[Device] = []
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        model: str | None = None
        for part in parts[2:]:
            if part.startswith("model:"):
                model = part.split(":", 1)[1].replace("_", " ")
        devices.append(Device(serial=serial, state=state, model=model))
    return devices


def ready_devices() -> list[Device]:
    """Devices in the usable `device` state."""
    return [d for d in list_devices() if d.state == "device"]


def pick_device(serial: str | None) -> Device:
    """The requested device, or the only ready one. Plain errors otherwise."""
    devices = ready_devices()
    if serial:
        for dev in devices:
            if dev.serial == serial:
                return dev
        raise DroidForgeError(f"Device {serial} is not connected and ready.")
    if not devices:
        raise DroidForgeError(
            "No device connected. Plug in a device or start an emulator, "
            "then check `droidforge devices`."
        )
    if len(devices) > 1:
        names = ", ".join(d.serial for d in devices)
        raise DroidForgeError(
            f"More than one device connected ({names}). Pick one with --device."
        )
    return devices[0]


def device_model(serial: str) -> str | None:
    """ro.product.model for one device, when readable."""
    res = run([adb_cmd(), "-s", serial, "shell", "getprop", "ro.product.model"])
    if res.returncode != 0:
        return None
    model = res.stdout.strip()
    return model or None


def emit(text: str, quiet: bool) -> None:
    """Print one status line unless quiet."""
    if not quiet:
        print(text)


def tail_lines(text: str, count: int) -> list[str]:
    """The last `count` non-empty lines of text."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return lines[-count:]

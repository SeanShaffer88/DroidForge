"""`droidforge logs`: logcat for the app's process."""

from __future__ import annotations

from pathlib import Path

from .. import core
from ..errors import DroidForgeError


def app_pid(serial: str, package: str) -> str | None:
    """The app's pid on one device, via `adb shell pidof`. None if not running."""
    res = core.run([core.adb_cmd(), "-s", serial, "shell", "pidof", package])
    if res.returncode != 0:
        return None
    pid = res.stdout.strip().split()
    return pid[0] if pid else None


def show_logs(
    project: Path,
    cfg: core.Config,
    package: str | None,
    clear: bool,
    lines: int,
    device: str | None,
    quiet: bool,
) -> int:
    """Print the last N logcat lines for the app's pid."""
    pkg = package or core.resolve_package(project, cfg)
    target = core.pick_device(device)
    adb = core.adb_cmd()
    if clear:
        core.run([adb, "-s", target.serial, "logcat", "-c"])
    pid = app_pid(target.serial, pkg)
    if pid is None:
        raise DroidForgeError(
            f"{pkg} is not running on {target.serial}. "
            "Start it with `droidforge run`."
        )
    res = core.run([adb, "-s", target.serial, "logcat", "-d", f"--pid={pid}"])
    if res.returncode != 0:
        raise DroidForgeError(f"logcat failed: {res.stderr.strip()}")
    out_lines = res.stdout.splitlines()[-lines:] if lines > 0 else res.stdout.splitlines()
    for line in out_lines:
        print(line)
    return 0

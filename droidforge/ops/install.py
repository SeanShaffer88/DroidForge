"""`droidforge install`: build if needed, then `adb install -r`."""

from __future__ import annotations

from pathlib import Path

from .. import core
from ..errors import DroidForgeError
from .build import run_build


def install(
    project: Path,
    cfg: core.Config,
    release: bool,
    device: str | None,
    no_build: bool,
    quiet: bool,
) -> Path:
    """Install the variant APK on one device. Return the APK path."""
    target = core.pick_device(device)
    apk = core.apk_path(project, cfg.module, release)
    if no_build:
        if not apk.is_file():
            raise DroidForgeError(
                f"No APK at {apk}. Build first, or drop --no-build."
            )
    else:
        apk = run_build(project, cfg, release, quiet)
    core.emit(f"Installing {apk.name} on {target.serial}...", quiet)
    res = core.run(
        [core.adb_cmd(), "-s", target.serial, "install", "-r", str(apk)]
    )
    out = (res.stdout + res.stderr).strip()
    if res.returncode != 0 or "Success" not in out:
        raise DroidForgeError(f"adb install failed: {out or 'no output'}")
    core.emit("Installed.", quiet)
    return apk

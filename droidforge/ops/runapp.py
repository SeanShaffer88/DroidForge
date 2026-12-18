"""`droidforge run`: install, then launch the app with monkey."""

from __future__ import annotations

from pathlib import Path

from .. import core
from ..errors import DroidForgeError
from .install import install


def run_app(
    project: Path,
    cfg: core.Config,
    release: bool,
    device: str | None,
    quiet: bool,
) -> int:
    """Install the APK, then start the app's launcher activity via monkey."""
    package = core.resolve_package(project, cfg)
    install(project, cfg, release, device, no_build=False, quiet=quiet)
    target = core.pick_device(device)
    core.emit(f"Launching {package} on {target.serial}...", quiet)
    res = core.run(
        [
            core.adb_cmd(), "-s", target.serial, "shell", "monkey",
            "-p", package, "-c", "android.intent.category.LAUNCHER", "1",
        ]
    )
    if res.returncode != 0:
        raise DroidForgeError(
            f"Launch failed: {(res.stderr or res.stdout).strip()}"
        )
    core.emit("Launched.", quiet)
    return 0

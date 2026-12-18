"""`droidforge build`: run the Gradle wrapper for one variant."""

from __future__ import annotations

from pathlib import Path

from .. import core
from ..errors import DroidForgeError


def run_build(project: Path, cfg: core.Config, release: bool, quiet: bool) -> Path:
    """Assemble the APK. Stream output. Return the APK path on success."""
    gradle = core.gradle_cmd(project)
    task = "assembleRelease" if release else "assembleDebug"
    variant = "release" if release else "debug"
    core.emit(f"Building {variant} APK with Gradle task {task}...", quiet)
    res = core.run([gradle, task], cwd=project, stream=not quiet)
    if res.returncode != 0:
        if quiet:
            # Output was captured. Show the tail so the failure is visible.
            shown = core.tail_lines(res.stderr + "\n" + res.stdout, 20)
            for line in shown:
                print(line)
        raise DroidForgeError(
            f"Gradle {task} failed with exit code {res.returncode}.",
            exit_code=res.returncode if res.returncode != 0 else 1,
        )
    apk = core.apk_path(project, cfg.module, release)
    core.emit(f"APK: {apk}", quiet)
    return apk

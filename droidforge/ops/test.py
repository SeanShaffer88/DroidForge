"""`droidforge test`: unit tests or connected (on-device) tests."""

from __future__ import annotations

from pathlib import Path

from .. import core
from ..errors import DroidForgeError


def run_tests(
    project: Path, cfg: core.Config, connected: bool, quiet: bool
) -> int:
    """Run one Gradle test task. Connected tests need a ready device."""
    gradle = core.gradle_cmd(project)
    if connected:
        core.pick_device(None)  # plain error when nothing is connected
        task = "connectedDebugAndroidTest"
        label = "connected tests"
    else:
        task = "testDebugUnitTest"
        label = "unit tests"
    core.emit(f"Running {label} with Gradle task {task}...", quiet)
    res = core.run([gradle, task], cwd=project, stream=not quiet)
    if res.returncode != 0:
        if quiet:
            shown = core.tail_lines(res.stderr + "\n" + res.stdout, 20)
            for line in shown:
                print(line)
        raise DroidForgeError(
            f"Gradle {task} failed with exit code {res.returncode}.",
            exit_code=res.returncode if res.returncode != 0 else 1,
        )
    core.emit("Tests passed.", quiet)
    return 0

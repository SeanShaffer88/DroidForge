"""DroidForge command line: build, install, run, and test one Android project."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import core
from .errors import DroidForgeError
from .ops import build as build_op
from .ops import devices as devices_op
from .ops import info as info_op
from .ops import install as install_op
from .ops import logs as logs_op
from .ops import runapp as run_op
from .ops import test as test_op


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--project",
        default=".",
        help="Android project root (default: current folder).",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Print less status output."
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one subparser per subcommand."""
    parser = argparse.ArgumentParser(
        prog="droidforge",
        description="Build, install, run, and test one Android project. No IDE.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Assemble the APK with Gradle.")
    p_build.add_argument("--release", action="store_true", help="Release variant.")
    _add_common(p_build)

    p_install = sub.add_parser("install", help="Build, then adb install -r.")
    p_install.add_argument("--release", action="store_true")
    p_install.add_argument("--device", default=None, help="Device serial.")
    p_install.add_argument(
        "--no-build", action="store_true", help="Install the existing APK."
    )
    _add_common(p_install)

    p_run = sub.add_parser("run", help="Install, then launch the app.")
    p_run.add_argument("--release", action="store_true")
    p_run.add_argument("--device", default=None, help="Device serial.")
    _add_common(p_run)

    p_test = sub.add_parser("test", help="Run unit or connected tests.")
    group = p_test.add_mutually_exclusive_group()
    group.add_argument("--unit", action="store_true", help="JVM unit tests (default).")
    group.add_argument(
        "--connected", action="store_true", help="On-device tests. Needs a device."
    )
    _add_common(p_test)

    p_devices = sub.add_parser("devices", help="List connected devices.")
    _add_common(p_devices)

    p_logs = sub.add_parser("logs", help="Show logcat for the app process.")
    p_logs.add_argument("--package", default=None, help="Package id override.")
    p_logs.add_argument(
        "--clear", action="store_true", help="Clear the log buffer first."
    )
    p_logs.add_argument(
        "--lines", type=int, default=200, help="Lines to show (default 200)."
    )
    p_logs.add_argument("--device", default=None, help="Device serial.")
    _add_common(p_logs)

    p_info = sub.add_parser("info", help="Project and tool facts as JSON.")
    _add_common(p_info)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point. Returns a process exit code."""
    args = build_parser().parse_args(argv)
    project = Path(args.project).resolve()
    quiet = bool(getattr(args, "quiet", False))
    try:
        if not project.is_dir():
            raise DroidForgeError(f"Project folder not found: {project}")
        cfg = core.load_config(project)
        command = args.command
        if command == "build":
            build_op.run_build(project, cfg, args.release, quiet)
        elif command == "install":
            install_op.install(
                project, cfg, args.release, args.device,
                args.no_build, quiet,
            )
        elif command == "run":
            run_op.run_app(project, cfg, args.release, args.device, quiet)
        elif command == "test":
            test_op.run_tests(project, cfg, args.connected, quiet)
        elif command == "devices":
            devices_op.show_devices(project, cfg, quiet)
        elif command == "logs":
            logs_op.show_logs(
                project, cfg, args.package, args.clear, args.lines,
                args.device, quiet,
            )
        elif command == "info":
            info_op.show_info(project, cfg)
        return 0
    except DroidForgeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code

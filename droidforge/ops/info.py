"""`droidforge info`: project and toolchain facts as JSON."""

from __future__ import annotations

import json
from pathlib import Path

from .. import core


def show_info(project: Path, cfg: core.Config) -> int:
    """Print project path, package, versions, and tool presence as JSON."""
    text = core._gradle_text(project, cfg.module)
    package = cfg.package or core.parse_application_id(text)
    devices = []
    if core.has_adb():
        try:
            devices = core.list_devices()
        except Exception:
            devices = []
    data = {
        "project": str(project),
        "package": package,
        "module": cfg.module,
        "version_name": core.parse_version_name(text),
        "version_code": core.parse_version_code(text),
        "gradle_wrapper": core.has_gradle(project),
        "adb": core.has_adb(),
        "adb_version": core.adb_version(),
        "devices_connected": len(
            [d for d in devices if d.state == "device"]
        ),
    }
    print(json.dumps(data, indent=2))
    return 0

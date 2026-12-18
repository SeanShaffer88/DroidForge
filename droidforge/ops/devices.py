"""`droidforge devices`: list connected devices as a clean table."""

from __future__ import annotations

from pathlib import Path

from .. import core


def show_devices(project: Path, cfg: core.Config, quiet: bool) -> int:
    """Print serial, state, and model for each device."""
    devices = core.list_devices()
    if not devices:
        core.emit("No devices connected.", quiet)
        return 0
    for dev in devices:
        if dev.model is None and dev.state == "device":
            dev.model = core.device_model(dev.serial)
    rows = [("SERIAL", "STATE", "MODEL")]
    rows += [(d.serial, d.state, d.model or "-") for d in devices]
    widths = [max(len(row[i]) for row in rows) for i in range(3)]
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))
    return 0

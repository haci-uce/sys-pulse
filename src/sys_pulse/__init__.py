"""SysPulse — Zero-background-footprint Ubuntu system status monitor."""

from __future__ import annotations

import signal
import sys


def main() -> None:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import GLib  # noqa: E402

    from sys_pulse.ui import SysPulseApplication

    app = SysPulseApplication()

    def _quit_cleanly() -> bool:
        app.quit()
        return False

    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGINT, _quit_cleanly)
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, _quit_cleanly)

    exit_code = 0
    try:
        exit_code = app.run(sys.argv)
    finally:
        sys.exit(exit_code)

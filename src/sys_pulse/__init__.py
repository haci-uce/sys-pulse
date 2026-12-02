"""SysPulse — Zero-background-footprint Ubuntu system status monitor."""

from __future__ import annotations

import signal
import sys


def main() -> None:
    from sys_pulse.ui import SysPulseApp

    app = SysPulseApp()

    def _handle_signal(_signum: int, _frame: object) -> None:
        app.shutdown()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    try:
        app.run()
    finally:
        sys.exit(0)

# SysPulse

A lightweight **GTK4 + Libadwaita** system and hardware monitor for Ubuntu designed with **zero background footprint** — no daemon, background service, or tray process runs when the window is closed.

## Features

Five views organized in a responsive Libadwaita sidebar:

- **Overview:** Summary cards for CPU, RAM, battery/power, CPU & NVMe temperatures, plus live status rows for discrete GPU, root partition, network traffic, and uptime.
- **Hardware & GPU:** Per-core CPU usage and frequency, RAM & Swap usage, hybrid GPU status (reads `/sys/bus/pci/devices/.../power/runtime_status` directly without calling `nvidia-smi` or waking the dGPU), `prime-select` mode, integrated GPU, root/physical disk usage, NVMe temperature, and battery health/power profile.
- **Network & Connections:** Active Wi-Fi/Ethernet interface, local IPv4 address, live download/upload rates, and mount check for `~/GoogleDrive`.
- **Processes:** Searchable process table sortable by RAM or CPU usage.
- **System Info:** Device name, hardware model, BIOS/firmware version, OS release, architecture, GNOME version, windowing system (Wayland/X11), kernel version, uptime, and one-click summary copy.

## Requirements

- Linux / Ubuntu with GTK4 & Libadwaita Python bindings (`python3-gi`)
- Python 3.14+ and [`uv`](https://docs.astral.sh/uv/)

## Running

```bash
git clone https://github.com/haci-uce/sys-pulse.git
cd sys-pulse
uv venv --system-site-packages --python /usr/bin/python3 --allow-existing
uv sync
uv run sys-pulse
```

**Keyboard Shortcuts:** `F5` or `Ctrl+R` (refresh), `Ctrl+Q` (quit).

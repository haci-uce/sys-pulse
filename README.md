# SysPulse

A modern **GTK4 + Libadwaita** Ubuntu system and hardware monitor with **zero background footprint** — it leaves no background service, daemon, or tray process running when closed, runs only while open, and exits cleanly when the window is closed.

## Features

Five clean views organized in a responsive navigation sidebar:

- **Overview**: At-a-glance summary of CPU, RAM, battery/power, temperatures (CPU & NVMe), discrete NVIDIA GPU state, disk, network, and uptime.
- **Hardware & GPU**: CPU model, frequency, package temperature, per-core usage grid; RAM & Swap; discrete NVIDIA GPU power state (read directly via `/sys/bus/pci/devices/.../power/runtime_status` without invoking `nvidia-smi` or waking the GPU), `prime-select` mode, and integrated GPU; root (`/`) usage, total physical disk capacity, NVMe SSD temperature, and battery health/power profile.
- **Network & Connections**: Active Wi-Fi/Ethernet interface, local IPv4 address, live download/upload speeds, and Google Drive (`~/GoogleDrive`) mount status.
- **Processes**: Spacious, scrollable, searchable process list sortable by RAM or CPU.
- **System Info**: Device name, hardware model, firmware/BIOS version, Ubuntu release, architecture, GNOME version, windowing system (Wayland/X11), kernel version, uptime, and one-click summary copy.

## Running

The application uses system GTK4/Libadwaita (`python3-gi`) bindings:

```bash
uv venv --system-site-packages --python /usr/bin/python3 --allow-existing
uv sync
uv run sys-pulse
```

Shortcuts: `F5` / `Ctrl+R` (refresh), `Ctrl+Q` (clean quit).

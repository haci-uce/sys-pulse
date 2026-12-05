"""Hardware and system telemetry collectors with zero background footprint.

All reads are performed on-demand from sysfs, procfs, and psutil.
The discrete NVIDIA GPU status is read strictly from sysfs
(``/sys/bus/pci/devices/.../power/runtime_status``) so it is never woken up.
"""

from __future__ import annotations

import os
import platform
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import psutil


@dataclass
class CpuInfo:
    model: str
    overall_percent: float
    per_core_percent: list[float]
    freq_mhz: float | None
    freq_max_mhz: float | None
    package_temp_c: float | None
    temp_source: str


@dataclass
class MemoryInfo:
    ram_used_gb: float
    ram_total_gb: float
    ram_percent: float
    swap_used_gb: float
    swap_total_gb: float
    swap_percent: float


@dataclass
class GpuInfo:
    found: bool
    model: str
    pci_address: str | None
    runtime_status: str  # e.g. "suspended", "active", "unknown"
    prime_mode: str
    integrated_model: str


@dataclass
class BatteryInfo:
    present: bool
    percent: float | None
    status: str  # Charging, Discharging, Full, Not charging, Unknown
    ac_connected: bool | None
    power_watts: float | None
    remaining_text: str
    health_percent: float | None
    power_profile: str


@dataclass
class DiskNetInfo:
    root_used_gb: float
    root_total_gb: float
    root_percent: float
    physical_total_gb: float | None
    nvme_temp_c: float | None
    gdrive_mounted: bool
    gdrive_detail: str
    net_interface: str
    net_type: str  # Wi-Fi, Ethernet, Yok
    local_ip: str
    down_bps: float
    up_bps: float


@dataclass
class ProcessInfo:
    pid: int
    name: str
    cpu_percent: float
    ram_mb: float
    ram_percent: float


@dataclass
class SystemSummary:
    device_name: str
    hardware_model: str
    firmware_version: str
    os_name: str
    os_type: str
    gnome_version: str
    windowing_system: str
    kernel: str
    uptime_text: str
    total_processes: int = 0
    processes: list[ProcessInfo] = field(default_factory=list)
    top_by_ram: list[ProcessInfo] = field(default_factory=list)
    top_by_cpu: list[ProcessInfo] = field(default_factory=list)


@dataclass
class SystemSnapshot:
    timestamp: str
    cpu: CpuInfo
    memory: MemoryInfo
    gpu: GpuInfo
    battery: BatteryInfo
    disk_net: DiskNetInfo
    summary: SystemSummary


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return None


def _read_int(path: Path) -> int | None:
    text = _read_text(path)
    if text is None:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _get_cpu_model() -> str:
    cpuinfo = _read_text(Path("/proc/cpuinfo"))
    if cpuinfo:
        for line in cpuinfo.splitlines():
            if line.lower().startswith("model name"):
                _, _, value = line.partition(":")
                cleaned = " ".join(value.split())
                if cleaned:
                    return cleaned
    return platform.processor() or "Bilinmeyen CPU"


def _get_os_name() -> str:
    os_release = _read_text(Path("/etc/os-release"))
    if os_release:
        for line in os_release.splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    return f"{platform.system()} {platform.release()}"


def _get_device_name() -> str:
    try:
        name = socket.gethostname().strip()
        if name:
            return name
    except OSError:
        pass
    return platform.node() or "Bilinmiyor"


def _get_hardware_model() -> str:
    dmi = Path("/sys/devices/virtual/dmi/id")
    vendor = _read_text(dmi / "sys_vendor") or ""
    product = _read_text(dmi / "product_name") or ""
    if vendor and product:
        if product.lower().startswith(vendor.lower()):
            return product
        return f"{vendor} {product}"
    return product or vendor or "Bilinmiyor"


def _get_firmware_version() -> str:
    return _read_text(Path("/sys/devices/virtual/dmi/id/bios_version")) or "Bilinmiyor"


def _get_os_type() -> str:
    bits = platform.architecture()[0]
    if bits == "64bit":
        return "64-bit"
    if bits == "32bit":
        return "32-bit"
    return platform.machine() or "Bilinmiyor"


def _get_gnome_version() -> str:
    try:
        proc = subprocess.run(
            ["gnome-shell", "--version"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        out = proc.stdout.strip()
        if proc.returncode == 0 and out:
            if out.lower().startswith("gnome shell "):
                return f"GNOME {out[12:].strip()}"
            return out
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").strip()
    return desktop or "Bilinmiyor"


def _get_windowing_system() -> str:
    session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if session == "wayland":
        return "Wayland"
    if session == "x11":
        return "X11"
    if session:
        return session.capitalize()
    if os.environ.get("WAYLAND_DISPLAY"):
        return "Wayland"
    if os.environ.get("DISPLAY"):
        return "X11"
    return "Bilinmiyor"


def _get_total_disk_capacity_gb() -> float | None:
    """Sum physical non-removable disk capacities in decimal GB from sysfs."""
    block_root = Path("/sys/block")
    if not block_root.is_dir():
        return None
    skip_prefixes = ("loop", "ram", "dm-", "zram", "sr")
    total_bytes = 0
    for dev in sorted(block_root.iterdir()):
        if dev.name.startswith(skip_prefixes):
            continue
        removable = _read_int(dev / "removable")
        if removable == 1:
            continue
        sectors = _read_int(dev / "size")
        if sectors and sectors > 0:
            total_bytes += sectors * 512
    if total_bytes <= 0:
        return None
    return total_bytes / 1_000_000_000.0


def _lookup_pci_device_name(vendor_hex: str, device_hex: str) -> str | None:
    """Resolve PCI device name from local pci.ids without touching PCI config space."""
    vendor_id = vendor_hex.lower().removeprefix("0x")
    device_id = device_hex.lower().removeprefix("0x")

    for candidate in (
        Path("/usr/share/misc/pci.ids"),
        Path("/usr/share/hwdata/pci.ids"),
    ):
        if not candidate.is_file():
            continue
        in_vendor = False
        try:
            with candidate.open("r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if not line or line.startswith("#"):
                        continue
                    if not line[0].isspace():
                        in_vendor = line.lower().startswith(vendor_id + " ")
                    elif in_vendor and line.startswith("\t") and not line.startswith("\t\t"):
                        stripped = line.lstrip("\t").strip()
                        if stripped.lower().startswith(device_id + " "):
                            return stripped[len(device_id) :].strip()
        except OSError:
            continue
    return None


def _find_nvidia_pci_device() -> tuple[Path | None, str]:
    """Locate discrete NVIDIA GPU in sysfs without waking it."""
    pci_root = Path("/sys/bus/pci/devices")
    if not pci_root.is_dir():
        return None, "Bulunamadı"

    for dev_dir in sorted(pci_root.iterdir()):
        vendor = _read_text(dev_dir / "vendor")
        dev_class = _read_text(dev_dir / "class")
        if not vendor or not dev_class:
            continue
        # 0x10de = NVIDIA, class 0x03xxxx = Display controller (VGA / 3D)
        if vendor.lower() == "0x10de" and dev_class.lower().startswith("0x03"):
            device_id = _read_text(dev_dir / "device") or ""
            resolved = _lookup_pci_device_name(vendor, device_id)
            model = f"NVIDIA {resolved}" if resolved else f"NVIDIA GPU ({device_id})"
            return dev_dir, model

    return None, "Harici NVIDIA GPU yok"


def _find_integrated_gpu() -> str:
    """Locate integrated/non-NVIDIA GPU in sysfs without waking discrete GPUs."""
    pci_root = Path("/sys/bus/pci/devices")
    if not pci_root.is_dir():
        return "Bulunamadı"

    vendor_names = {
        "0x8086": "Intel",
        "0x1002": "AMD",
        "0x1022": "AMD",
    }
    for dev_dir in sorted(pci_root.iterdir()):
        vendor = (_read_text(dev_dir / "vendor") or "").lower()
        dev_class = (_read_text(dev_dir / "class") or "").lower()
        if not vendor or not dev_class:
            continue
        if vendor != "0x10de" and dev_class.startswith("0x03"):
            device_id = _read_text(dev_dir / "device") or ""
            resolved = _lookup_pci_device_name(vendor, device_id)
            prefix = vendor_names.get(vendor, "")
            if resolved:
                if prefix and not resolved.lower().startswith(prefix.lower()):
                    return f"{prefix} {resolved}"
                return resolved
            return f"{prefix or vendor} GPU ({device_id})"

    return "Bulunamadı"


def _query_prime_select() -> str:
    try:
        proc = subprocess.run(
            ["prime-select", "query"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        out = proc.stdout.strip()
        if proc.returncode == 0 and out:
            return out
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    return "Bilinmiyor"


def _query_power_profile() -> str:
    try:
        proc = subprocess.run(
            ["powerprofilesctl", "get"],
            capture_output=True,
            text=True,
            timeout=1.0,
            check=False,
        )
        out = proc.stdout.strip()
        if proc.returncode == 0 and out:
            return out
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass

    acpi_profile = _read_text(Path("/sys/firmware/acpi/platform_profile"))
    if acpi_profile:
        return acpi_profile
    return "Bilinmiyor"


def _find_nvme_temp_file() -> Path | None:
    """Locate NVMe composite temperature sysfs sensor under hwmon."""
    hwmon_root = Path("/sys/class/hwmon")
    if not hwmon_root.is_dir():
        return None
    for entry in sorted(hwmon_root.glob("hwmon*")):
        name = (_read_text(entry / "name") or "").lower()
        if "nvme" in name:
            temp_file = entry / "temp1_input"
            if temp_file.is_file():
                return temp_file
    return None


def _find_package_thermal_zone() -> tuple[Path | None, str]:
    """Select the best thermal zone for CPU package temperature."""
    thermal_root = Path("/sys/class/thermal")
    if not thermal_root.is_dir():
        return None, ""

    zones: list[tuple[str, Path]] = []
    for zone in sorted(thermal_root.glob("thermal_zone*")):
        ztype = _read_text(zone / "type")
        if ztype and (zone / "temp").is_file():
            zones.append((ztype, zone))

    priority = ("x86_pkg_temp", "tcpu", "k10temp", "coretemp", "cpu_thermal", "acpitz")
    for target in priority:
        for ztype, zone in zones:
            if ztype.lower() == target:
                return zone, ztype

    if zones:
        return zones[0][1], zones[0][0]
    return None, ""


def _find_system_battery() -> Path | None:
    """Find laptop main battery (BAT*), ignoring peripheral hidpp batteries."""
    ps_root = Path("/sys/class/power_supply")
    if not ps_root.is_dir():
        return None

    for entry in sorted(ps_root.iterdir()):
        if entry.name.startswith("BAT"):
            return entry

    for entry in sorted(ps_root.iterdir()):
        if "hidpp" in entry.name.lower():
            continue
        if (_read_text(entry / "type") or "").lower() == "battery":
            return entry
    return None


def _is_ac_connected() -> bool | None:
    ps_root = Path("/sys/class/power_supply")
    if not ps_root.is_dir():
        return None
    for entry in sorted(ps_root.iterdir()):
        if (_read_text(entry / "type") or "").lower() == "mains":
            online = _read_int(entry / "online")
            if online is not None:
                return online == 1
    return None


def format_duration(seconds: float) -> str:
    total_mins = max(0, int(seconds // 60))
    days, rem_mins = divmod(total_mins, 24 * 60)
    hours, mins = divmod(rem_mins, 60)
    parts: list[str] = []
    if days > 0:
        parts.append(f"{days} gün")
    if hours > 0:
        parts.append(f"{hours} sa")
    parts.append(f"{mins} dk")
    return " ".join(parts)


def format_speed(bps: float) -> str:
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.2f} MB/s"


class SystemMonitor:
    """Stateful on-demand telemetry collector updated by the UI main loop."""

    def __init__(self) -> None:
        self._cpu_model = _get_cpu_model()
        self._device_name = _get_device_name()
        self._hardware_model = _get_hardware_model()
        self._firmware_version = _get_firmware_version()
        self._os_name = _get_os_name()
        self._os_type = _get_os_type()
        self._gnome_version = _get_gnome_version()
        self._windowing_system = _get_windowing_system()
        self._kernel = platform.release()
        self._physical_disk_gb = _get_total_disk_capacity_gb()
        self._thermal_zone, self._thermal_source = _find_package_thermal_zone()
        self._nvme_temp_file = _find_nvme_temp_file()
        self._nvidia_dir, self._nvidia_model = _find_nvidia_pci_device()
        self._integrated_gpu_model = _find_integrated_gpu()
        self._battery_dir = _find_system_battery()
        self._gdrive_path = os.path.realpath(os.path.expanduser("~/GoogleDrive"))
        self._prime_mode = _query_prime_select()
        self._prime_check_counter = 0

        # Prime CPU & network delta counters so first live update is accurate
        psutil.cpu_percent(interval=None, percpu=True)
        self._last_net_time = time.monotonic()
        self._last_net_io = psutil.net_io_counters(pernic=True)
        self._prime_processes()

    def _prime_processes(self) -> None:
        for proc in psutil.process_iter(attrs=["pid"]):
            try:
                proc.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    def collect(self) -> SystemSnapshot:
        now_str = time.strftime("%H:%M:%S")
        return SystemSnapshot(
            timestamp=now_str,
            cpu=self._collect_cpu(),
            memory=self._collect_memory(),
            gpu=self._collect_gpu(),
            battery=self._collect_battery(),
            disk_net=self._collect_disk_net(),
            summary=self._collect_summary(),
        )

    def _collect_cpu(self) -> CpuInfo:
        per_core = psutil.cpu_percent(interval=None, percpu=True)
        overall = sum(per_core) / len(per_core) if per_core else 0.0

        freq = psutil.cpu_freq()
        freq_mhz = freq.current if freq else None
        freq_max_mhz = freq.max if (freq and freq.max > 0) else None

        temp_c: float | None = None
        if self._thermal_zone is not None:
            raw = _read_int(self._thermal_zone / "temp")
            if raw is not None:
                temp_c = raw / 1000.0

        return CpuInfo(
            model=self._cpu_model,
            overall_percent=overall,
            per_core_percent=per_core,
            freq_mhz=freq_mhz,
            freq_max_mhz=freq_max_mhz,
            package_temp_c=temp_c,
            temp_source=self._thermal_source,
        )

    def _collect_memory(self) -> MemoryInfo:
        vm = psutil.virtual_memory()
        sm = psutil.swap_memory()
        gb = 1024**3
        return MemoryInfo(
            ram_used_gb=vm.used / gb,
            ram_total_gb=vm.total / gb,
            ram_percent=vm.percent,
            swap_used_gb=sm.used / gb,
            swap_total_gb=sm.total / gb,
            swap_percent=sm.percent,
        )

    def _collect_gpu(self) -> GpuInfo:
        # Refresh prime-select infrequently (every 10 ticks = ~20s)
        self._prime_check_counter += 1
        if self._prime_check_counter >= 10:
            self._prime_check_counter = 0
            self._prime_mode = _query_prime_select()

        if self._nvidia_dir is None:
            return GpuInfo(
                found=False,
                model=self._nvidia_model,
                pci_address=None,
                runtime_status="unknown",
                prime_mode=self._prime_mode,
                integrated_model=self._integrated_gpu_model,
            )

        status = _read_text(self._nvidia_dir / "power" / "runtime_status") or "unknown"
        return GpuInfo(
            found=True,
            model=self._nvidia_model,
            pci_address=self._nvidia_dir.name,
            runtime_status=status,
            prime_mode=self._prime_mode,
            integrated_model=self._integrated_gpu_model,
        )

    def _collect_battery(self) -> BatteryInfo:
        ac_connected = _is_ac_connected()
        power_profile = _query_power_profile()
        if self._battery_dir is None:
            return BatteryInfo(
                present=False,
                percent=None,
                status="Pil yok",
                ac_connected=ac_connected,
                power_watts=None,
                remaining_text="Masaüstü / AC Güç",
                health_percent=None,
                power_profile=power_profile,
            )

        capacity = _read_int(self._battery_dir / "capacity")
        status = _read_text(self._battery_dir / "status") or "Unknown"

        # Battery health: prefer energy_full / energy_full_design, fallback to charge_full / charge_full_design
        health_percent: float | None = None
        energy_full = _read_int(self._battery_dir / "energy_full")
        energy_design = _read_int(self._battery_dir / "energy_full_design")
        if energy_full is not None and energy_design and energy_design > 0:
            health_percent = min(100.0, (energy_full / energy_design) * 100.0)
        else:
            charge_full = _read_int(self._battery_dir / "charge_full")
            charge_design = _read_int(self._battery_dir / "charge_full_design")
            if charge_full is not None and charge_design and charge_design > 0:
                health_percent = min(100.0, (charge_full / charge_design) * 100.0)

        # Power in Watts: prefer power_now (µW), fallback to current_now (µA) * voltage_now (µV)
        power_watts: float | None = None
        power_now = _read_int(self._battery_dir / "power_now")
        if power_now is not None:
            power_watts = abs(power_now) / 1_000_000.0
        else:
            current_now = _read_int(self._battery_dir / "current_now")
            voltage_now = _read_int(self._battery_dir / "voltage_now")
            if current_now is not None and voltage_now is not None:
                power_watts = abs(current_now * voltage_now) / 1e12

        ps_bat = psutil.sensors_battery()
        percent = float(capacity) if capacity is not None else (ps_bat.percent if ps_bat else None)
        if ac_connected is None and ps_bat is not None:
            ac_connected = ps_bat.power_plugged

        remaining_text = self._compute_battery_remaining(status, ac_connected, ps_bat)
        return BatteryInfo(
            present=True,
            percent=percent,
            status=status,
            ac_connected=ac_connected,
            power_watts=power_watts,
            remaining_text=remaining_text,
            health_percent=health_percent,
            power_profile=power_profile,
        )

    def _compute_battery_remaining(
        self,
        status: str,
        ac_connected: bool | None,
        ps_bat: object | None,
    ) -> str:
        low_status = status.lower()
        if low_status == "full":
            return "Tam dolu"
        if low_status == "not charging":
            return "Prizde (Şarj olmuyor)"

        secs_left: float | None = None
        if ps_bat is not None:
            raw_secs = getattr(ps_bat, "secsleft", None)
            if isinstance(raw_secs, (int, float)) and raw_secs > 0 and raw_secs < 10**7:
                secs_left = float(raw_secs)

        # Fallback estimate from sysfs charge/energy counters
        if secs_left is None and self._battery_dir is not None:
            energy_now = _read_int(self._battery_dir / "energy_now")
            energy_full = _read_int(self._battery_dir / "energy_full")
            power_now = _read_int(self._battery_dir / "power_now")
            if energy_now is not None and power_now and power_now > 0:
                if low_status == "discharging":
                    secs_left = (energy_now / power_now) * 3600.0
                elif low_status == "charging" and energy_full and energy_full > energy_now:
                    secs_left = ((energy_full - energy_now) / power_now) * 3600.0
            else:
                charge_now = _read_int(self._battery_dir / "charge_now")
                charge_full = _read_int(self._battery_dir / "charge_full")
                current_now = _read_int(self._battery_dir / "current_now")
                if charge_now is not None and current_now and abs(current_now) > 0:
                    curr = abs(current_now)
                    if low_status == "discharging":
                        secs_left = (charge_now / curr) * 3600.0
                    elif low_status == "charging" and charge_full and charge_full > charge_now:
                        secs_left = ((charge_full - charge_now) / curr) * 3600.0

        if secs_left is not None:
            suffix = "dolmaya kalan" if low_status == "charging" else "kalan"
            return f"{format_duration(secs_left)} ({suffix})"

        if ac_connected:
            return "Prizde"
        return "Hesaplanıyor..."

    def _check_gdrive_mount(self) -> tuple[bool, str]:
        mounts = _read_text(Path("/proc/mounts"))
        if mounts:
            for line in mounts.splitlines():
                parts = line.split()
                if len(parts) >= 3:
                    source, target, fstype = parts[0], parts[1], parts[2]
                    # Unescape octal spaces if any
                    target_unescaped = target.replace("\\040", " ")
                    if os.path.realpath(target_unescaped) == self._gdrive_path:
                        return True, f"{source} ({fstype})"
        return False, "Bağlı değil"

    def _collect_disk_net(self) -> DiskNetInfo:
        gb = 1024**3
        disk = psutil.disk_usage("/")

        nvme_temp_c: float | None = None
        if self._nvme_temp_file is not None:
            raw_nvme = _read_int(self._nvme_temp_file)
            if raw_nvme is not None:
                nvme_temp_c = raw_nvme / 1000.0

        gdrive_mounted, gdrive_detail = self._check_gdrive_mount()

        # Find active network interface & IPv4
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        active_iface = ""
        active_ip = "—"
        active_type = "Yok"

        candidates: list[tuple[int, str, str, str]] = []
        for iface, st in stats.items():
            if not st.isup or iface == "lo":
                continue
            if iface.startswith(("docker", "br-", "veth", "virbr", "tailscale", "tun")):
                continue
            ipv4 = None
            for addr in addrs.get(iface, []):
                if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                    ipv4 = addr.address
                    break
            if not ipv4:
                continue
            is_wifi = Path(f"/sys/class/net/{iface}/wireless").is_dir() or iface.startswith("wl")
            net_type = "Wi-Fi" if is_wifi else "Ethernet"
            priority = 0 if is_wifi else 1
            candidates.append((priority, iface, ipv4, net_type))

        if candidates:
            candidates.sort(key=lambda item: item[0])
            _, active_iface, active_ip, active_type = candidates[0]

        now = time.monotonic()
        dt = max(0.1, now - self._last_net_time)
        current_io = psutil.net_io_counters(pernic=True)

        down_bps = 0.0
        up_bps = 0.0
        if active_iface and active_iface in current_io and active_iface in self._last_net_io:
            cur = current_io[active_iface]
            prev = self._last_net_io[active_iface]
            down_bps = max(0.0, (cur.bytes_recv - prev.bytes_recv) / dt)
            up_bps = max(0.0, (cur.bytes_sent - prev.bytes_sent) / dt)

        self._last_net_time = now
        self._last_net_io = current_io

        return DiskNetInfo(
            root_used_gb=disk.used / gb,
            root_total_gb=disk.total / gb,
            root_percent=disk.percent,
            physical_total_gb=self._physical_disk_gb,
            nvme_temp_c=nvme_temp_c,
            gdrive_mounted=gdrive_mounted,
            gdrive_detail=gdrive_detail,
            net_interface=active_iface or "Bağlantı yok",
            net_type=active_type,
            local_ip=active_ip,
            down_bps=down_bps,
            up_bps=up_bps,
        )

    def _collect_summary(self) -> SystemSummary:
        uptime_secs = max(0.0, time.time() - psutil.boot_time())
        num_cpus = max(1, psutil.cpu_count(logical=True) or 1)

        procs: list[ProcessInfo] = []
        for proc in psutil.process_iter(
            attrs=["pid", "name", "cpu_percent", "memory_percent", "memory_info"]
        ):
            try:
                info = proc.info
                mem_info = info.get("memory_info")
                ram_mb = (mem_info.rss / (1024 * 1024)) if mem_info else 0.0
                raw_cpu = info.get("cpu_percent") or 0.0
                # Normalize CPU% to 0-100% total system scale
                cpu_pct = min(100.0, raw_cpu / num_cpus)
                procs.append(
                    ProcessInfo(
                        pid=info["pid"],
                        name=info.get("name") or "?",
                        cpu_percent=cpu_pct,
                        ram_mb=ram_mb,
                        ram_percent=info.get("memory_percent") or 0.0,
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        top_by_ram = sorted(procs, key=lambda p: p.ram_mb, reverse=True)[:30]
        top_by_cpu = sorted(procs, key=lambda p: p.cpu_percent, reverse=True)[:30]

        return SystemSummary(
            device_name=self._device_name,
            hardware_model=self._hardware_model,
            firmware_version=self._firmware_version,
            os_name=self._os_name,
            os_type=self._os_type,
            gnome_version=self._gnome_version,
            windowing_system=self._windowing_system,
            kernel=self._kernel,
            uptime_text=format_duration(uptime_secs),
            total_processes=len(procs),
            processes=procs,
            top_by_ram=top_by_ram,
            top_by_cpu=top_by_cpu,
        )

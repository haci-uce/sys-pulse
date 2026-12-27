"""Hardware & GPU page — per-core CPU, memory, GPUs, disk, and power."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

from sys_pulse.collectors import SystemSnapshot
from sys_pulse.ui.widgets import (
    battery_bar_class,
    battery_tone,
    make_badge,
    make_progress_bar,
    make_scrolled_page,
    make_value_row,
    set_bar_level,
    set_tone,
    temp_tone,
    usage_bar_class,
)


class HardwareView(Gtk.Box):
    """Detailed hardware telemetry: CPU cores, Memory, Hybrid GPU, Disk/NVMe, Battery."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        scrolled, content = make_scrolled_page(max_width=940)
        self.append(scrolled)

        # --- CPU Section ---
        cpu_group = Adw.PreferencesGroup(title="Processor (CPU)")
        content.append(cpu_group)

        cpu_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        cpu_card.add_css_class("card")
        cpu_card.add_css_class("metric-card")

        cpu_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._cpu_model_lbl = Gtk.Label(label="...", xalign=0)
        self._cpu_model_lbl.add_css_class("heading")
        self._cpu_model_lbl.set_hexpand(True)
        self._cpu_model_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        cpu_top.append(self._cpu_model_lbl)

        self._cpu_overall_badge = make_badge("0.0%", "accent")
        cpu_top.append(self._cpu_overall_badge)
        cpu_card.append(cpu_top)

        cpu_meta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._cpu_freq_lbl = Gtk.Label(label="Frequency: —", xalign=0)
        self._cpu_freq_lbl.add_css_class("dim-label")
        self._cpu_freq_lbl.add_css_class("monospace")
        cpu_meta.append(self._cpu_freq_lbl)

        self._cpu_temp_badge = make_badge("Temp: —")
        cpu_meta.append(self._cpu_temp_badge)
        cpu_card.append(cpu_meta)

        self._cores_grid = Gtk.Grid(column_spacing=8, row_spacing=8)
        self._cores_grid.set_column_homogeneous(True)
        cpu_card.append(self._cores_grid)
        self._core_widgets: list[tuple[Gtk.ProgressBar, Gtk.Label]] = []

        cpu_group.add(cpu_card)

        # --- Memory Section ---
        mem_group = Adw.PreferencesGroup(title="Memory (RAM &amp; Swap)")
        content.append(mem_group)

        mem_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        mem_card.add_css_class("card")
        mem_card.add_css_class("metric-card")

        ram_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ram_title = Gtk.Label(label="RAM", xalign=0)
        ram_title.add_css_class("heading")
        ram_title.set_hexpand(True)
        ram_hdr.append(ram_title)
        self._ram_val_lbl = Gtk.Label(label="—", xalign=1)
        self._ram_val_lbl.add_css_class("monospace")
        self._ram_val_lbl.add_css_class("numeric")
        ram_hdr.append(self._ram_val_lbl)
        mem_card.append(ram_hdr)

        self._ram_bar = make_progress_bar(bar_class="bar-violet")
        mem_card.append(self._ram_bar)

        swap_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        swap_hdr.set_margin_top(6)
        swap_title = Gtk.Label(label="Swap", xalign=0)
        swap_title.add_css_class("heading")
        swap_title.set_hexpand(True)
        swap_hdr.append(swap_title)
        self._swap_val_lbl = Gtk.Label(label="—", xalign=1)
        self._swap_val_lbl.add_css_class("monospace")
        self._swap_val_lbl.add_css_class("numeric")
        self._swap_val_lbl.add_css_class("dim-label")
        swap_hdr.append(self._swap_val_lbl)
        mem_card.append(swap_hdr)

        self._swap_bar = make_progress_bar(thin=True, bar_class="bar-accent")
        mem_card.append(self._swap_bar)

        mem_group.add(mem_card)

        # --- GPU Section ---
        gpu_group = Adw.PreferencesGroup(
            title="GPU (Hybrid Graphics)",
            description="State is read via sysfs runtime_status; nvidia-smi is never invoked and the dGPU stays asleep.",
        )
        content.append(gpu_group)

        self._dgpu_row = Adw.ActionRow(title="Discrete NVIDIA GPU", subtitle="—", use_markup=False)
        self._dgpu_badge = make_badge("—")
        self._dgpu_row.add_suffix(self._dgpu_badge)
        gpu_group.add(self._dgpu_row)

        self._prime_row, self._prime_val = make_value_row("prime-select Mode", value="—")
        gpu_group.add(self._prime_row)

        self._pci_row, self._pci_val = make_value_row("PCI Address", value="—")
        gpu_group.add(self._pci_row)

        self._igpu_row, self._igpu_val = make_value_row("Integrated GPU", value="—", monospace=False)
        gpu_group.add(self._igpu_row)

        # --- Storage & NVMe Section ---
        disk_group = Adw.PreferencesGroup(title="Storage &amp; NVMe")
        content.append(disk_group)

        disk_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        disk_card.add_css_class("card")
        disk_card.add_css_class("metric-card")
        disk_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        d_title = Gtk.Label(label="Root Partition (/)", xalign=0)
        d_title.add_css_class("heading")
        d_title.set_hexpand(True)
        disk_hdr.append(d_title)
        self._disk_val_lbl = Gtk.Label(label="—", xalign=1)
        self._disk_val_lbl.add_css_class("monospace")
        self._disk_val_lbl.add_css_class("numeric")
        disk_hdr.append(self._disk_val_lbl)
        disk_card.append(disk_hdr)
        self._disk_bar = make_progress_bar(bar_class="bar-orange")
        disk_card.append(self._disk_bar)
        disk_group.add(disk_card)

        self._phys_disk_row, self._phys_disk_val = make_value_row("Total Physical Disk Capacity", value="—")
        disk_group.add(self._phys_disk_row)

        self._nvme_row = Adw.ActionRow(title="NVMe SSD Temperature", subtitle="hwmon sensor")
        self._nvme_badge = make_badge("—")
        self._nvme_row.add_suffix(self._nvme_badge)
        disk_group.add(self._nvme_row)

        # --- Battery & Power Section ---
        bat_group = Adw.PreferencesGroup(title="Battery &amp; Power Management")
        content.append(bat_group)

        bat_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        bat_card.add_css_class("card")
        bat_card.add_css_class("metric-card")
        bat_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        b_title = Gtk.Label(label="Battery Charge", xalign=0)
        b_title.add_css_class("heading")
        b_title.set_hexpand(True)
        bat_hdr.append(b_title)
        self._bat_pct_badge = make_badge("—%")
        bat_hdr.append(self._bat_pct_badge)
        bat_card.append(bat_hdr)
        self._bat_bar = make_progress_bar(bar_class="bar-ok")
        bat_card.append(self._bat_bar)
        bat_group.add(bat_card)

        self._ac_row, self._ac_val = make_value_row("Power Adapter", value="—", monospace=False)
        bat_group.add(self._ac_row)
        self._watt_row, self._watt_val = make_value_row("Live Power Draw", value="—")
        bat_group.add(self._watt_row)
        self._rem_row, self._rem_val = make_value_row("Remaining Time / Status", value="—", monospace=False)
        bat_group.add(self._rem_row)
        self._health_row, self._health_val = make_value_row("Battery Health", value="—")
        bat_group.add(self._health_row)
        self._profile_row, self._profile_val = make_value_row("Active Power Profile", value="—")
        bat_group.add(self._profile_row)

    def _ensure_core_widgets(self, count: int) -> None:
        if len(self._core_widgets) == count:
            return
        child = self._cores_grid.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._cores_grid.remove(child)
            child = nxt
        self._core_widgets.clear()

        cols = 4 if count >= 8 else 2
        for idx in range(count):
            r, c = divmod(idx, cols)
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            tile.add_css_class("core-tile")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            c_lbl = Gtk.Label(label=f"C{idx}", xalign=0)
            c_lbl.add_css_class("caption")
            c_lbl.add_css_class("dim-label")
            c_lbl.add_css_class("monospace")
            c_lbl.set_hexpand(True)
            top.append(c_lbl)

            pct_lbl = Gtk.Label(label="0%", xalign=1)
            pct_lbl.add_css_class("caption")
            pct_lbl.add_css_class("monospace")
            pct_lbl.add_css_class("numeric")
            top.append(pct_lbl)
            tile.append(top)

            bar = make_progress_bar(thin=True)
            tile.append(bar)

            self._cores_grid.attach(tile, c, r, 1, 1)
            self._core_widgets.append((bar, pct_lbl))

    def update(self, snap: SystemSnapshot) -> None:
        # CPU
        cpu = snap.cpu
        self._cpu_model_lbl.set_label(cpu.model)
        self._cpu_overall_badge.set_label(f"{cpu.overall_percent:.1f}%")
        set_tone(
            self._cpu_overall_badge,
            "error" if cpu.overall_percent >= 85 else ("warning" if cpu.overall_percent >= 65 else "accent"),
        )
        if cpu.freq_mhz is not None:
            max_str = f" / {cpu.freq_max_mhz:.0f}" if cpu.freq_max_mhz else ""
            self._cpu_freq_lbl.set_label(f"Frequency: {cpu.freq_mhz:.0f}{max_str} MHz")
        else:
            self._cpu_freq_lbl.set_label("Frequency: —")

        if cpu.package_temp_c is not None:
            self._cpu_temp_badge.set_label(f"Package: {cpu.package_temp_c:.1f} °C")
            set_tone(self._cpu_temp_badge, temp_tone(cpu.package_temp_c))
        else:
            self._cpu_temp_badge.set_label("Package: —")
            set_tone(self._cpu_temp_badge, "dim-label")

        self._ensure_core_widgets(len(cpu.per_core_percent))
        for (bar, lbl), pct in zip(self._core_widgets, cpu.per_core_percent):
            set_bar_level(bar, pct, usage_bar_class(pct))
            lbl.set_label(f"{pct:.0f}%")

        # Memory
        mem = snap.memory
        self._ram_val_lbl.set_label(
            f"{mem.ram_used_gb:.2f} / {mem.ram_total_gb:.2f} GB  ({mem.ram_percent:.1f}%)"
        )
        set_bar_level(
            self._ram_bar,
            mem.ram_percent,
            usage_bar_class(mem.ram_percent, default="bar-violet"),
        )
        self._swap_val_lbl.set_label(
            f"{mem.swap_used_gb:.2f} / {mem.swap_total_gb:.2f} GB  ({mem.swap_percent:.1f}%)"
        )
        set_bar_level(self._swap_bar, mem.swap_percent, usage_bar_class(mem.swap_percent))

        # GPU
        gpu = snap.gpu
        self._dgpu_row.set_subtitle(gpu.model)
        status_low = gpu.runtime_status.lower()
        if not gpu.found:
            self._dgpu_badge.set_label("Not Found")
            set_tone(self._dgpu_badge, "dim-label")
        elif status_low == "suspended":
            self._dgpu_badge.set_label("● Suspended")
            set_tone(self._dgpu_badge, "success")
        elif status_low == "active":
            self._dgpu_badge.set_label("● Active")
            set_tone(self._dgpu_badge, "warning")
        else:
            self._dgpu_badge.set_label(gpu.runtime_status.upper())
            set_tone(self._dgpu_badge, "dim-label")

        self._prime_val.set_label(gpu.prime_mode)
        self._pci_val.set_label(gpu.pci_address or "—")
        self._igpu_val.set_label(gpu.integrated_model)

        # Storage
        dn = snap.disk_net
        self._disk_val_lbl.set_label(
            f"{dn.root_used_gb:.1f} / {dn.root_total_gb:.1f} GB  ({dn.root_percent:.1f}%)"
        )
        set_bar_level(
            self._disk_bar,
            dn.root_percent,
            usage_bar_class(dn.root_percent, default="bar-orange"),
        )
        self._phys_disk_val.set_label(
            f"{dn.physical_total_gb:.1f} GB" if dn.physical_total_gb is not None else "—"
        )
        if dn.nvme_temp_c is not None:
            self._nvme_badge.set_label(f"{dn.nvme_temp_c:.1f} °C")
            set_tone(self._nvme_badge, temp_tone(dn.nvme_temp_c, warn=55.0, crit=68.0))
        else:
            self._nvme_badge.set_label("—")
            set_tone(self._nvme_badge, "dim-label")

        # Battery
        bat = snap.battery
        if bat.present and bat.percent is not None:
            self._bat_pct_badge.set_label(f"{bat.percent:.0f}%")
            set_tone(self._bat_pct_badge, battery_tone(bat.percent))
            set_bar_level(self._bat_bar, bat.percent, battery_bar_class(bat.percent))
        else:
            self._bat_pct_badge.set_label("AC")
            set_tone(self._bat_pct_badge, "accent")
            set_bar_level(self._bat_bar, 100.0, "bar-accent")

        if bat.ac_connected is True:
            self._ac_val.set_label("Plugged In (AC)")
            set_tone(self._ac_val, "success")
        elif bat.ac_connected is False:
            self._ac_val.set_label("On Battery")
            set_tone(self._ac_val, "warning")
        else:
            self._ac_val.set_label("Unknown")
            set_tone(self._ac_val, "dim-label")

        self._watt_val.set_label(f"{bat.power_watts:.1f} W" if bat.power_watts is not None else "—")
        self._rem_val.set_label(bat.remaining_text)
        if bat.health_percent is not None:
            self._health_val.set_label(f"{bat.health_percent:.1f}%")
            set_tone(self._health_val, battery_tone(bat.health_percent))
        else:
            self._health_val.set_label("—")
            set_tone(self._health_val, "dim-label")
        self._profile_val.set_label(bat.power_profile)

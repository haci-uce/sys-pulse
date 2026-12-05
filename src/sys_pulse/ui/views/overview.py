"""Overview (Genel Bakış) page — concise, breathable summary cards."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from sys_pulse.collectors import SystemSnapshot, format_speed
from sys_pulse.ui.widgets import (
    SummaryMetricCard,
    battery_bar_class,
    battery_tone,
    make_badge,
    make_scrolled_page,
    make_value_row,
    set_bar_level,
    set_tone,
    temp_tone,
    usage_bar_class,
    usage_tone,
)


class OverviewView(Gtk.Box):
    """High-level system status overview."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        scrolled, content = make_scrolled_page(max_width=940)
        self.append(scrolled)

        # 2-column grid of primary summary cards
        grid = Gtk.Grid(column_spacing=14, row_spacing=14)
        grid.set_column_homogeneous(True)
        content.append(grid)

        self._cpu_card = SummaryMetricCard("CPU Kullanımı", "computer-symbolic", with_bar=True)
        grid.attach(self._cpu_card, 0, 0, 1, 1)

        self._ram_card = SummaryMetricCard("Bellek (RAM)", "drive-harddisk-symbolic", with_bar=True)
        grid.attach(self._ram_card, 1, 0, 1, 1)

        self._bat_card = SummaryMetricCard("Pil ve Güç", "battery-good-symbolic", with_bar=True)
        grid.attach(self._bat_card, 0, 1, 1, 1)

        self._temp_card = SummaryMetricCard("Sıcaklıklar", "weather-clear-symbolic", with_bar=False)
        grid.attach(self._temp_card, 1, 1, 1, 1)

        # Quick Status Group (GPU, Disk, Network, Uptime)
        status_group = Adw.PreferencesGroup(
            title="Hızlı Durum",
            description="Sistemin anlık özet bileşenleri",
        )
        content.append(status_group)

        self._gpu_row = Adw.ActionRow(title="Harici NVIDIA GPU", subtitle="sysfs runtime_status", use_markup=False)
        self._gpu_badge = make_badge("—")
        self._gpu_row.add_suffix(self._gpu_badge)
        status_group.add(self._gpu_row)

        self._disk_row, self._disk_val = make_value_row("Kök Dizin (/)", value="—")
        status_group.add(self._disk_row)

        self._net_row, self._net_val = make_value_row("Ağ Trafiği", value="—")
        self._net_row.set_use_markup(False)
        status_group.add(self._net_row)

        self._uptime_row, self._uptime_val = make_value_row("Çalışma Süresi", value="—")
        self._uptime_row.set_use_markup(False)
        status_group.add(self._uptime_row)

    def update(self, snap: SystemSnapshot) -> None:
        # CPU
        cpu = snap.cpu
        self._cpu_card.value_label.set_label(f"{cpu.overall_percent:.1f}%")
        set_tone(self._cpu_card.value_label, usage_tone(cpu.overall_percent))
        if self._cpu_card.bar is not None:
            set_bar_level(self._cpu_card.bar, cpu.overall_percent, usage_bar_class(cpu.overall_percent))
        freq_txt = f"{cpu.freq_mhz:.0f} MHz" if cpu.freq_mhz is not None else "—"
        core_count = len(cpu.per_core_percent)
        self._cpu_card.detail_label.set_label(f"{core_count} çekirdek • {freq_txt}")
        if cpu.package_temp_c is not None:
            self._cpu_card.set_badge(f"{cpu.package_temp_c:.0f} °C", temp_tone(cpu.package_temp_c))
        else:
            self._cpu_card.set_badge(None)

        # RAM
        mem = snap.memory
        self._ram_card.value_label.set_label(f"{mem.ram_percent:.1f}%")
        set_tone(self._ram_card.value_label, usage_tone(mem.ram_percent, default="accent"))
        if self._ram_card.bar is not None:
            set_bar_level(
                self._ram_card.bar,
                mem.ram_percent,
                usage_bar_class(mem.ram_percent, default="bar-violet"),
            )
        self._ram_card.detail_label.set_label(
            f"{mem.ram_used_gb:.2f} / {mem.ram_total_gb:.2f} GB • Swap %{mem.swap_percent:.0f}"
        )

        # Battery
        bat = snap.battery
        if bat.present and bat.percent is not None:
            self._bat_card.value_label.set_label(f"{bat.percent:.0f}%")
            set_tone(self._bat_card.value_label, battery_tone(bat.percent))
            if self._bat_card.bar is not None:
                set_bar_level(self._bat_card.bar, bat.percent, battery_bar_class(bat.percent))
            watt_txt = f"{bat.power_watts:.1f} W" if bat.power_watts is not None else "—"
            self._bat_card.detail_label.set_label(f"{watt_txt} • {bat.remaining_text}")
            self._bat_card.set_badge(bat.power_profile, "accent")
        else:
            self._bat_card.value_label.set_label("AC Güç")
            set_tone(self._bat_card.value_label, "accent")
            if self._bat_card.bar is not None:
                set_bar_level(self._bat_card.bar, 100.0, "bar-accent")
            self._bat_card.detail_label.set_label(f"Masaüstü / AC • {bat.power_profile}")
            self._bat_card.set_badge("AC", "accent")

        # Temperatures
        cpu_t = cpu.package_temp_c
        nvme_t = snap.disk_net.nvme_temp_c
        if cpu_t is not None:
            self._temp_card.value_label.set_label(f"{cpu_t:.1f} °C")
            set_tone(self._temp_card.value_label, temp_tone(cpu_t))
        else:
            self._temp_card.value_label.set_label("—")
            set_tone(self._temp_card.value_label, "dim-label")
        nvme_str = f"NVMe: {nvme_t:.1f} °C" if nvme_t is not None else "NVMe: —"
        src_str = f"CPU ({cpu.temp_source})" if cpu.temp_source else "CPU"
        self._temp_card.detail_label.set_label(f"{src_str} • {nvme_str}")
        if nvme_t is not None:
            self._temp_card.set_badge(f"SSD {nvme_t:.0f} °C", temp_tone(nvme_t, warn=55.0, crit=68.0))
        else:
            self._temp_card.set_badge(None)

        # Quick Status Rows
        gpu = snap.gpu
        self._gpu_row.set_subtitle(f"{gpu.model} • prime-select: {gpu.prime_mode}")
        status_low = gpu.runtime_status.lower()
        if not gpu.found:
            self._gpu_badge.set_label("Bulunamadı")
            set_tone(self._gpu_badge, "dim-label")
        elif status_low == "suspended":
            self._gpu_badge.set_label("● Uykuda (Suspended)")
            set_tone(self._gpu_badge, "success")
        elif status_low == "active":
            self._gpu_badge.set_label("● Aktif (Active)")
            set_tone(self._gpu_badge, "warning")
        else:
            self._gpu_badge.set_label(gpu.runtime_status.upper())
            set_tone(self._gpu_badge, "dim-label")

        dn = snap.disk_net
        self._disk_val.set_label(
            f"{dn.root_used_gb:.1f} / {dn.root_total_gb:.1f} GB ({dn.root_percent:.1f}%)"
        )
        self._net_row.set_subtitle(
            f"{dn.net_type} ({dn.net_interface}) • {dn.local_ip}"
            if dn.net_type != "Yok"
            else "Aktif ağ bağlantısı yok"
        )
        self._net_val.set_label(f"↓ {format_speed(dn.down_bps)}   ↑ {format_speed(dn.up_bps)}")

        s = snap.summary
        self._uptime_row.set_subtitle(f"{s.device_name} • {s.os_name}")
        self._uptime_val.set_label(s.uptime_text)

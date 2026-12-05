"""System Info (Sistem Bilgisi) page — native GNOME Settings-style identity rows."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from sys_pulse.collectors import SystemSnapshot
from sys_pulse.ui.widgets import make_scrolled_page, make_value_row


class SystemInfoView(Gtk.Box):
    """Device, hardware identity, firmware, OS, GNOME, Wayland/X11, and Kernel info."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._last_snapshot: SystemSnapshot | None = None
        self._copy_reset_id: int | None = None

        scrolled, content = make_scrolled_page(max_width=860)
        self.append(scrolled)

        # Device & Hardware Group
        hw_group = Adw.PreferencesGroup(title="Cihaz ve Donanım")

        self._copy_btn = Gtk.Button(label="Özeti Kopyala")
        self._copy_btn.set_icon_name("edit-copy-symbolic")
        self._copy_btn.add_css_class("flat")
        self._copy_btn.connect("clicked", self._on_copy_clicked)
        hw_group.set_header_suffix(self._copy_btn)
        content.append(hw_group)

        self._device_row, self._device_val = make_value_row("Cihaz Adı", monospace=False)
        hw_group.add(self._device_row)

        self._model_row, self._model_val = make_value_row("Donanım Modeli", monospace=False)
        hw_group.add(self._model_row)

        self._fw_row, self._fw_val = make_value_row("Firmware / BIOS Sürümü", monospace=True)
        hw_group.add(self._fw_row)

        self._cpu_row, self._cpu_val = make_value_row("İşlemci", monospace=False)
        hw_group.add(self._cpu_row)

        self._ram_row, self._ram_val = make_value_row("Toplam Bellek", monospace=True)
        hw_group.add(self._ram_row)

        self._igpu_row, self._igpu_val = make_value_row("Dahili Grafik", monospace=False)
        hw_group.add(self._igpu_row)

        self._dgpu_row, self._dgpu_val = make_value_row("Harici Grafik", monospace=False)
        hw_group.add(self._dgpu_row)

        self._disk_row, self._disk_val = make_value_row("Disk Kapasitesi", monospace=True)
        hw_group.add(self._disk_row)

        # OS & Software Group
        os_group = Adw.PreferencesGroup(title="Yazılım ve İşletim Sistemi")
        content.append(os_group)

        self._os_row, self._os_val = make_value_row("İşletim Sistemi", monospace=False)
        os_group.add(self._os_row)

        self._arch_row, self._arch_val = make_value_row("Sistem Mimarisi", monospace=True)
        os_group.add(self._arch_row)

        self._gnome_row, self._gnome_val = make_value_row("Masaüstü Ortamı", monospace=False)
        os_group.add(self._gnome_row)

        self._win_row, self._win_val = make_value_row("Pencere Sistemi", monospace=False)
        os_group.add(self._win_row)

        self._kernel_row, self._kernel_val = make_value_row("Kernel Sürümü", monospace=True)
        os_group.add(self._kernel_row)

        self._uptime_row, self._uptime_val = make_value_row("Çalışma Süresi", monospace=False)
        os_group.add(self._uptime_row)

    def update(self, snap: SystemSnapshot) -> None:
        self._last_snapshot = snap
        s = snap.summary
        self._device_val.set_label(s.device_name)
        self._model_val.set_label(s.hardware_model)
        self._fw_val.set_label(s.firmware_version)
        self._cpu_val.set_label(snap.cpu.model)
        self._ram_val.set_label(f"{snap.memory.ram_total_gb:.2f} GB")
        self._igpu_val.set_label(snap.gpu.integrated_model)
        self._dgpu_val.set_label(snap.gpu.model)
        self._disk_val.set_label(
            f"{snap.disk_net.physical_total_gb:.1f} GB"
            if snap.disk_net.physical_total_gb is not None
            else f"{snap.disk_net.root_total_gb:.1f} GB (/)"
        )

        self._os_val.set_label(s.os_name)
        self._arch_val.set_label(s.os_type)
        self._gnome_val.set_label(s.gnome_version)
        self._win_val.set_label(s.windowing_system)
        self._kernel_val.set_label(s.kernel)
        self._uptime_val.set_label(s.uptime_text)

    def _on_copy_clicked(self, _btn: Gtk.Button) -> None:
        if self._last_snapshot is None:
            return
        snap = self._last_snapshot
        s = snap.summary
        lines = [
            f"Cihaz Adı: {s.device_name}",
            f"Donanım Modeli: {s.hardware_model}",
            f"Firmware: {s.firmware_version}",
            f"İşlemci: {snap.cpu.model}",
            f"Bellek: {snap.memory.ram_total_gb:.2f} GB",
            f"Dahili GPU: {snap.gpu.integrated_model}",
            f"Harici GPU: {snap.gpu.model} ({snap.gpu.runtime_status})",
            f"İşletim Sistemi: {s.os_name} ({s.os_type})",
            f"Masaüstü: {s.gnome_version} • {s.windowing_system}",
            f"Kernel: {s.kernel}",
            f"Çalışma Süresi: {s.uptime_text}",
        ]
        display = Gdk.Display.get_default()
        if display is not None:
            display.get_clipboard().set("\n".join(lines))

        self._copy_btn.set_label("Kopyalandı")
        if self._copy_reset_id is not None:
            GLib.source_remove(self._copy_reset_id)
        self._copy_reset_id = GLib.timeout_add(1800, self._reset_copy_label)

    def _reset_copy_label(self) -> bool:
        self._copy_btn.set_label("Özeti Kopyala")
        self._copy_reset_id = None
        return False

"""Network & Connections page."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from sys_pulse.collectors import SystemSnapshot, format_speed
from sys_pulse.ui.widgets import (
    SummaryMetricCard,
    make_badge,
    make_scrolled_page,
    make_value_row,
    set_tone,
)


class NetworkView(Gtk.Box):
    """Live network speeds, active interface details, and Google Drive mount status."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        scrolled, content = make_scrolled_page(max_width=880)
        self.append(scrolled)

        # Speed Cards
        speed_grid = Gtk.Grid(column_spacing=14, row_spacing=14)
        speed_grid.set_column_homogeneous(True)
        content.append(speed_grid)

        self._down_card = SummaryMetricCard("↓ Download Speed", "network-receive-symbolic", with_bar=False)
        set_tone(self._down_card.value_label, "success")
        speed_grid.attach(self._down_card, 0, 0, 1, 1)

        self._up_card = SummaryMetricCard("↑ Upload Speed", "network-transmit-symbolic", with_bar=False)
        set_tone(self._up_card.value_label, "accent")
        speed_grid.attach(self._up_card, 1, 0, 1, 1)

        # Active Interface Details
        net_group = Adw.PreferencesGroup(title="Active Network Interface")
        content.append(net_group)

        self._type_row = Adw.ActionRow(title="Connection Type")
        self._type_badge = make_badge("—")
        self._type_row.add_suffix(self._type_badge)
        net_group.add(self._type_row)

        self._iface_row, self._iface_val = make_value_row("Interface Name", value="—")
        net_group.add(self._iface_row)

        self._ip_row, self._ip_val = make_value_row("Local IPv4 Address", value="—")
        net_group.add(self._ip_row)

        # Cloud / Mount Status
        mount_group = Adw.PreferencesGroup(
            title="Cloud &amp; Mounted Drives",
            description="Live check via /proc/mounts",
        )
        content.append(mount_group)

        self._gdrive_row = Adw.ActionRow(
            title="Google Drive",
            subtitle="~/GoogleDrive",
        )
        self._gdrive_badge = make_badge("Checking...")
        self._gdrive_row.add_suffix(self._gdrive_badge)
        mount_group.add(self._gdrive_row)

        self._gdrive_src_row, self._gdrive_src_val = make_value_row("Mount Source", value="—")
        mount_group.add(self._gdrive_src_row)

    def update(self, snap: SystemSnapshot) -> None:
        dn = snap.disk_net
        self._down_card.value_label.set_label(format_speed(dn.down_bps))
        self._up_card.value_label.set_label(format_speed(dn.up_bps))

        iface_hint = f"{dn.net_type} • {dn.net_interface}" if dn.net_type != "None" else "No connection"
        self._down_card.detail_label.set_label(iface_hint)
        self._up_card.detail_label.set_label(f"Local IP: {dn.local_ip}")

        self._type_badge.set_label(dn.net_type)
        set_tone(self._type_badge, "success" if dn.net_type != "None" else "error")
        self._iface_val.set_label(dn.net_interface)
        self._ip_val.set_label(dn.local_ip)

        if dn.gdrive_mounted:
            self._gdrive_badge.set_label("● Mounted")
            set_tone(self._gdrive_badge, "success")
            self._gdrive_src_val.set_label(dn.gdrive_detail)
        else:
            self._gdrive_badge.set_label("● Not Mounted")
            set_tone(self._gdrive_badge, "error")
            self._gdrive_src_val.set_label("—")

"""Processes page — spacious, searchable, sortable process table."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

from sys_pulse.collectors import ProcessInfo, SystemSnapshot
from sys_pulse.ui.widgets import make_badge, set_tone

MAX_VISIBLE_ROWS = 35


class ProcessesView(Gtk.Box):
    """Searchable and sortable process list (RAM / CPU)."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._sort_mode = "ram"
        self._query = ""
        self._last_snapshot: SystemSnapshot | None = None

        # Top Toolbar (Search + Sort Toggle + Count)
        clamp_top = Adw.Clamp(maximum_size=960, tightening_threshold=600)
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        toolbar.set_margin_top(16)
        toolbar.set_margin_bottom(12)
        toolbar.set_margin_start(20)
        toolbar.set_margin_end(20)

        self._search = Gtk.SearchEntry()
        self._search.set_placeholder_text("Search process name or PID...")
        self._search.set_hexpand(True)
        self._search.connect("search-changed", self._on_search_changed)
        toolbar.append(self._search)

        sort_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        sort_box.add_css_class("linked")

        self._btn_ram = Gtk.ToggleButton(label="By RAM")
        self._btn_ram.set_active(True)
        self._btn_ram.connect("toggled", self._on_ram_toggled)
        sort_box.append(self._btn_ram)

        self._btn_cpu = Gtk.ToggleButton(label="By CPU")
        self._btn_cpu.set_group(self._btn_ram)
        self._btn_cpu.connect("toggled", self._on_cpu_toggled)
        sort_box.append(self._btn_cpu)
        toolbar.append(sort_box)

        self._count_badge = make_badge("0 processes", "dim-label")
        toolbar.append(self._count_badge)

        clamp_top.set_child(toolbar)
        self.append(clamp_top)

        # Scrollable Table Container
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.set_hexpand(True)

        clamp_list = Adw.Clamp(maximum_size=960, tightening_threshold=600)
        list_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        list_wrap.set_margin_bottom(24)
        list_wrap.set_margin_start(20)
        list_wrap.set_margin_end(20)

        # Column Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hdr.add_css_class("proc-header")
        hdr.append(self._make_col_label("PID", width_chars=8, xalign=0, mono=True))
        name_h = self._make_col_label("PROCESS NAME", width_chars=20, xalign=0, mono=False)
        name_h.set_hexpand(True)
        hdr.append(name_h)
        hdr.append(self._make_col_label("MEMORY (RAM)", width_chars=18, xalign=1, mono=True))
        hdr.append(self._make_col_label("CPU %", width_chars=9, xalign=1, mono=True))
        list_wrap.append(hdr)

        self._listbox = Gtk.ListBox()
        self._listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self._listbox.add_css_class("boxed-list")
        list_wrap.append(self._listbox)

        # Pre-allocate reusable rows to avoid widget churn on 2s ticks
        self._rows: list[tuple[Gtk.ListBoxRow, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Label]] = []
        for _ in range(MAX_VISIBLE_ROWS):
            row = Gtk.ListBoxRow()
            row.set_activatable(False)
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            box.add_css_class("proc-row")

            pid_l = self._make_col_label("—", width_chars=8, xalign=0, mono=True)
            pid_l.add_css_class("dim-label")
            box.append(pid_l)

            name_l = self._make_col_label("—", width_chars=20, xalign=0, mono=False)
            name_l.set_hexpand(True)
            name_l.set_ellipsize(Pango.EllipsizeMode.END)
            box.append(name_l)

            ram_l = self._make_col_label("—", width_chars=18, xalign=1, mono=True)
            ram_l.add_css_class("numeric")
            box.append(ram_l)

            cpu_l = self._make_col_label("—", width_chars=9, xalign=1, mono=True)
            cpu_l.add_css_class("numeric")
            box.append(cpu_l)

            row.set_child(box)
            row.set_visible(False)
            self._listbox.append(row)
            self._rows.append((row, pid_l, name_l, ram_l, cpu_l))

        self._empty_label = Gtk.Label(label="No matching processes found.")
        self._empty_label.add_css_class("dim-label")
        self._empty_label.set_margin_top(24)
        self._empty_label.set_visible(False)
        list_wrap.append(self._empty_label)

        clamp_list.set_child(list_wrap)
        scrolled.set_child(clamp_list)
        self.append(scrolled)

    @staticmethod
    def _make_col_label(text: str, width_chars: int, xalign: float, mono: bool) -> Gtk.Label:
        lbl = Gtk.Label(label=text, xalign=xalign)
        lbl.set_width_chars(width_chars)
        if mono:
            lbl.add_css_class("monospace")
        return lbl

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._query = entry.get_text().strip().lower()
        if self._last_snapshot is not None:
            self._render_rows(self._last_snapshot)

    def _on_ram_toggled(self, btn: Gtk.ToggleButton) -> None:
        if btn.get_active():
            self._sort_mode = "ram"
            if self._last_snapshot is not None:
                self._render_rows(self._last_snapshot)

    def _on_cpu_toggled(self, btn: Gtk.ToggleButton) -> None:
        if btn.get_active():
            self._sort_mode = "cpu"
            if self._last_snapshot is not None:
                self._render_rows(self._last_snapshot)

    def update(self, snap: SystemSnapshot) -> None:
        self._last_snapshot = snap
        self._render_rows(snap)

    def _render_rows(self, snap: SystemSnapshot) -> None:
        source: list[ProcessInfo] = snap.summary.processes
        if self._query:
            filtered = [
                p
                for p in source
                if self._query in p.name.lower() or self._query in str(p.pid)
            ]
        else:
            filtered = list(source)

        if self._sort_mode == "ram":
            filtered.sort(key=lambda p: p.ram_mb, reverse=True)
        else:
            filtered.sort(key=lambda p: p.cpu_percent, reverse=True)

        visible = filtered[:MAX_VISIBLE_ROWS]
        total = snap.summary.total_processes
        if self._query:
            self._count_badge.set_label(f"{len(filtered)} / {total} processes")
        else:
            self._count_badge.set_label(f"{total} processes")

        self._empty_label.set_visible(len(visible) == 0)
        self._listbox.set_visible(len(visible) > 0)

        for idx, (row, pid_l, name_l, ram_l, cpu_l) in enumerate(self._rows):
            if idx < len(visible):
                p = visible[idx]
                pid_l.set_label(str(p.pid))
                name_l.set_label(p.name)
                ram_l.set_label(f"{p.ram_mb:.0f} MB ({p.ram_percent:.1f}%)")
                cpu_l.set_label(f"{p.cpu_percent:.1f}%")

                set_tone(cpu_l, "error" if p.cpu_percent >= 50 else ("warning" if p.cpu_percent >= 20 else "accent"))
                set_tone(ram_l, "warning" if p.ram_percent >= 15 else None)
                row.set_visible(True)
            else:
                row.set_visible(False)

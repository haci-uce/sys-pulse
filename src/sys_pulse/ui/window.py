"""Main GTK4 + Libadwaita application window for SysPulse (zero background footprint)."""

from __future__ import annotations

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from sys_pulse.collectors import SystemMonitor, SystemSnapshot
from sys_pulse.ui.views.hardware import HardwareView
from sys_pulse.ui.views.network import NetworkView
from sys_pulse.ui.views.overview import OverviewView
from sys_pulse.ui.views.processes import ProcessesView
from sys_pulse.ui.views.system_info import SystemInfoView

APP_ID = "com.haci.SysPulse"
REFRESH_INTERVAL_MS = 2000

_NAV_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("overview", "Genel Bakış", "view-grid-symbolic"),
    ("hardware", "Donanım & GPU", "computer-symbolic"),
    ("network", "Ağ & Bağlantılar", "network-wireless-symbolic"),
    ("processes", "İşlemler", "view-list-symbolic"),
    ("system_info", "Sistem Bilgisi", "dialog-information-symbolic"),
)


class SysPulseWindow(Adw.ApplicationWindow):
    """Responsive sidebar-based Libadwaita window with single 2s refresh loop."""

    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app)
        self.set_title("SysPulse")
        self.set_default_size(1040, 720)
        self.set_size_request(680, 520)

        self._monitor = SystemMonitor()
        self._timer_id: int | None = None
        self._closing = False
        self._pulse_dim = False
        self._last_snapshot: SystemSnapshot | None = None

        self._build_ui()
        self.connect("close-request", self._on_close_request)

        # First live collection & 2-second periodic loop
        self._tick()
        self._start_timer()

    def _build_ui(self) -> None:
        self._split_view = Adw.NavigationSplitView()
        self._split_view.set_min_sidebar_width(210)
        self._split_view.set_max_sidebar_width(260)

        # Responsive breakpoint for narrow windows
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
        bp.add_setter(self._split_view, "collapsed", True)
        self.add_breakpoint(bp)

        # --- Sidebar ---
        sidebar_toolbar = Adw.ToolbarView()
        sidebar_header = Adw.HeaderBar()
        sidebar_title = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._pulse_dot = Gtk.Box()
        self._pulse_dot.add_css_class("pulse-dot")
        self._pulse_dot.set_valign(Gtk.Align.CENTER)
        sidebar_title.append(self._pulse_dot)

        brand_lbl = Gtk.Label(label="SysPulse")
        brand_lbl.add_css_class("heading")
        sidebar_title.append(brand_lbl)
        sidebar_header.set_title_widget(sidebar_title)
        sidebar_toolbar.add_top_bar(sidebar_header)

        self._nav_list = Gtk.ListBox()
        self._nav_list.add_css_class("navigation-sidebar")
        self._nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)

        self._nav_rows: dict[str, Gtk.ListBoxRow] = {}
        for page_id, label, icon_name in _NAV_ITEMS:
            row = Gtk.ListBoxRow()
            row.page_id = page_id  # type: ignore[attr-defined]
            row.page_title = label  # type: ignore[attr-defined]

            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            box.set_margin_top(8)
            box.set_margin_bottom(8)
            box.set_margin_start(6)
            box.set_margin_end(6)

            icon = Gtk.Image.new_from_icon_name(icon_name)
            box.append(icon)
            lbl = Gtk.Label(label=label, xalign=0)
            box.append(lbl)

            row.set_child(box)
            self._nav_list.append(row)
            self._nav_rows[page_id] = row

        self._nav_list.connect("row-selected", self._on_nav_selected)

        nav_scroll = Gtk.ScrolledWindow()
        nav_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        nav_scroll.set_child(self._nav_list)
        sidebar_toolbar.set_content(nav_scroll)

        sidebar_page = Adw.NavigationPage.new(sidebar_toolbar, "SysPulse")
        self._split_view.set_sidebar(sidebar_page)

        # --- Content Area ---
        content_toolbar = Adw.ToolbarView()
        content_header = Adw.HeaderBar()

        self._content_title = Adw.WindowTitle(title="Genel Bakış", subtitle="Zero-Footprint Sistem Monitörü")
        content_header.set_title_widget(self._content_title)

        self._updated_lbl = Gtk.Label(label="Güncelleniyor...")
        self._updated_lbl.add_css_class("timestamp-pill")
        self._updated_lbl.add_css_class("dim-label")
        self._updated_lbl.add_css_class("monospace")
        content_header.pack_end(self._updated_lbl)

        refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic")
        refresh_btn.set_tooltip_text("Şimdi Yenile (F5)")
        refresh_btn.connect("clicked", lambda _b: self.manual_refresh())
        content_header.pack_end(refresh_btn)

        content_toolbar.add_top_bar(content_header)

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(140)

        self._views = {
            "overview": OverviewView(),
            "hardware": HardwareView(),
            "network": NetworkView(),
            "processes": ProcessesView(),
            "system_info": SystemInfoView(),
        }
        for page_id, view in self._views.items():
            self._stack.add_named(view, page_id)

        content_toolbar.set_content(self._stack)
        self._content_page = Adw.NavigationPage.new(content_toolbar, "Genel Bakış")
        self._split_view.set_content(self._content_page)

        self.set_content(self._split_view)

        # Select initial page
        self._nav_list.select_row(self._nav_rows["overview"])

    def _on_nav_selected(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        if row is None:
            return
        page_id: str = row.page_id  # type: ignore[attr-defined]
        page_title: str = row.page_title  # type: ignore[attr-defined]
        self._stack.set_visible_child_name(page_id)
        self._content_title.set_title(page_title)
        self._content_page.set_title(page_title)
        if self._split_view.get_collapsed():
            self._split_view.set_show_content(True)

    def _start_timer(self) -> None:
        self._stop_timer()
        if not self._closing:
            self._timer_id = GLib.timeout_add(REFRESH_INTERVAL_MS, self._on_timeout)

    def _stop_timer(self) -> None:
        if self._timer_id is not None:
            GLib.source_remove(self._timer_id)
            self._timer_id = None

    def _on_timeout(self) -> bool:
        if self._closing:
            self._timer_id = None
            return False
        self._tick()
        return True

    def manual_refresh(self) -> None:
        self._tick()
        self._start_timer()

    def _tick(self) -> None:
        if self._closing:
            return
        snap = self._monitor.collect()
        self._last_snapshot = snap
        self._render(snap)

        # Subtle live pulse dot toggle
        self._pulse_dim = not self._pulse_dim
        if self._pulse_dim:
            self._pulse_dot.add_css_class("dim")
        else:
            self._pulse_dot.remove_css_class("dim")

    def _render(self, snap: SystemSnapshot) -> None:
        self._updated_lbl.set_label(f"{snap.timestamp} • 2s")
        for view in self._views.values():
            view.update(snap)

    def _on_close_request(self, _window: Gtk.Window) -> bool:
        self._closing = True
        self._stop_timer()
        return False  # Allow window to close and application to exit cleanly


class SysPulseApplication(Adw.Application):
    """Single-window Adw.Application that exits completely when closed."""

    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self._window: SysPulseWindow | None = None

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self._load_css()

        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda _a, _p: self.quit())
        self.add_action(quit_action)
        self.set_accels_for_action("app.quit", ["<Primary>q"])

        refresh_action = Gio.SimpleAction.new("refresh", None)
        refresh_action.connect("activate", self._on_refresh_action)
        self.add_action(refresh_action)
        self.set_accels_for_action("app.refresh", ["F5", "<Primary>r"])

    def _load_css(self) -> None:
        css_path = Path(__file__).with_name("style.css")
        if not css_path.is_file():
            return
        provider = Gtk.CssProvider()
        provider.load_from_path(str(css_path))
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def _on_refresh_action(self, _action: Gio.SimpleAction, _param: object) -> None:
        if self._window is not None:
            self._window.manual_refresh()

    def do_activate(self) -> None:
        if self._window is None:
            self._window = SysPulseWindow(self)
        self._window.present()

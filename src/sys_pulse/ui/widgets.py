"""Shared GTK4 / Libadwaita UI helper widgets for SysPulse."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

_BAR_CLASSES = ("bar-ok", "bar-accent", "bar-warn", "bar-crit", "bar-violet", "bar-orange")
_TONE_CLASSES = ("success", "warning", "error", "accent", "dim-label")


def set_tone(widget: Gtk.Widget, tone: str | None) -> None:
    """Apply a single Libadwaita semantic color class to a widget."""
    for cls in _TONE_CLASSES:
        widget.remove_css_class(cls)
    if tone:
        widget.add_css_class(tone)


def set_bar_level(
    bar: Gtk.ProgressBar,
    percent: float,
    bar_class: str = "bar-accent",
) -> None:
    """Set progress fraction (0-100) and semantic fill class."""
    clamped = max(0.0, min(100.0, percent))
    bar.set_fraction(clamped / 100.0)
    for cls in _BAR_CLASSES:
        bar.remove_css_class(cls)
    if bar_class:
        bar.add_css_class(bar_class)


def usage_bar_class(percent: float, default: str = "bar-accent") -> str:
    if percent >= 85.0:
        return "bar-crit"
    if percent >= 65.0:
        return "bar-warn"
    return default


def usage_tone(percent: float, default: str = "accent") -> str:
    if percent >= 85.0:
        return "error"
    if percent >= 65.0:
        return "warning"
    return default


def temp_tone(temp_c: float | None, warn: float = 68.0, crit: float = 82.0) -> str:
    if temp_c is None:
        return "dim-label"
    if temp_c >= crit:
        return "error"
    if temp_c >= warn:
        return "warning"
    return "success"


def battery_tone(percent: float | None) -> str:
    if percent is None:
        return "dim-label"
    if percent <= 20.0:
        return "error"
    if percent <= 40.0:
        return "warning"
    return "success"


def battery_bar_class(percent: float | None) -> str:
    if percent is None:
        return "bar-accent"
    if percent <= 20.0:
        return "bar-crit"
    if percent <= 40.0:
        return "bar-warn"
    return "bar-ok"


def make_scrolled_page(max_width: int = 920) -> tuple[Gtk.ScrolledWindow, Gtk.Box]:
    """Create a standard spacious Adw.Clamp page inside a Gtk.ScrolledWindow."""
    scrolled = Gtk.ScrolledWindow()
    scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scrolled.set_vexpand(True)
    scrolled.set_hexpand(True)

    clamp = Adw.Clamp()
    clamp.set_maximum_size(max_width)
    clamp.set_tightening_threshold(600)

    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
    content.set_margin_top(20)
    content.set_margin_bottom(24)
    content.set_margin_start(20)
    content.set_margin_end(20)

    clamp.set_child(content)
    scrolled.set_child(clamp)
    return scrolled, content


def make_badge(text: str = "—", tone: str = "dim-label") -> Gtk.Label:
    lbl = Gtk.Label(label=text)
    lbl.add_css_class("status-badge")
    lbl.set_valign(Gtk.Align.CENTER)
    set_tone(lbl, tone)
    return lbl


def make_progress_bar(thin: bool = False, bar_class: str = "bar-accent") -> Gtk.ProgressBar:
    bar = Gtk.ProgressBar()
    bar.add_css_class("sp-progress")
    if thin:
        bar.add_css_class("thin")
    bar.add_css_class(bar_class)
    bar.set_hexpand(True)
    return bar


def make_value_row(
    title: str,
    subtitle: str | None = None,
    value: str = "—",
    monospace: bool = True,
) -> tuple[Adw.ActionRow, Gtk.Label]:
    """Create an Adw.ActionRow with a right-aligned value label."""
    row = Adw.ActionRow(title=title)
    if subtitle:
        row.set_subtitle(subtitle)
    val_lbl = Gtk.Label(label=value)
    val_lbl.set_halign(Gtk.Align.END)
    val_lbl.set_valign(Gtk.Align.CENTER)
    val_lbl.set_selectable(True)
    val_lbl.set_ellipsize(Pango.EllipsizeMode.END)
    val_lbl.set_max_width_chars(46)
    val_lbl.add_css_class("numeric")
    if monospace:
        val_lbl.add_css_class("monospace")
    row.add_suffix(val_lbl)
    return row, val_lbl


class SummaryMetricCard(Gtk.Box):
    """Spacious Libadwaita .card displaying a headline metric, optional bar, and subtitle."""

    def __init__(
        self,
        title: str,
        icon_name: str,
        with_bar: bool = True,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("card")
        self.add_css_class("metric-card")
        self.set_hexpand(True)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.add_css_class("dim-label")
        header.append(icon)

        title_lbl = Gtk.Label(label=title, xalign=0)
        title_lbl.add_css_class("heading")
        title_lbl.set_hexpand(True)
        header.append(title_lbl)

        self.badge = make_badge("—")
        self.badge.set_visible(False)
        header.append(self.badge)
        self.append(header)

        self.value_label = Gtk.Label(label="—", xalign=0)
        self.value_label.add_css_class("metric-value")
        self.value_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.append(self.value_label)

        self.bar: Gtk.ProgressBar | None = None
        if with_bar:
            self.bar = make_progress_bar()
            self.append(self.bar)

        self.detail_label = Gtk.Label(label="—", xalign=0)
        self.detail_label.add_css_class("dim-label")
        self.detail_label.add_css_class("metric-sub")
        self.detail_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.append(self.detail_label)

    def set_badge(self, text: str | None, tone: str = "dim-label") -> None:
        if not text:
            self.badge.set_visible(False)
            return
        self.badge.set_label(text)
        set_tone(self.badge, tone)
        self.badge.set_visible(True)

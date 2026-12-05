"""Modern dark-mode Tkinter UI for SysPulse (zero background footprint)."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from typing import Callable

from sys_pulse.collectors import (
    ProcessInfo,
    SystemMonitor,
    SystemSnapshot,
    format_speed,
)

# Color Palette (Modern Ubuntu / GitHub Dark inspired)
BG_WINDOW = "#0d1117"
BG_CARD = "#161b22"
BG_CHIP = "#1f2630"
BG_BAR_TRACK = "#262e3a"
BORDER_CARD = "#2b3340"

FG_PRIMARY = "#f0f6fc"
FG_SECONDARY = "#8b949e"
FG_MUTED = "#6e7681"

ACCENT_BLUE = "#58a6ff"
ACCENT_GREEN = "#3fb950"
ACCENT_AMBER = "#d29922"
ACCENT_RED = "#f85149"
ACCENT_VIOLET = "#a371f7"
ACCENT_ORANGE = "#f0883e"

FONT_FAMILY = "Ubuntu"
FONT_MONO = "Ubuntu Mono"

REFRESH_INTERVAL_MS = 2000


def _usage_color(percent: float) -> str:
    if percent >= 85:
        return ACCENT_RED
    if percent >= 65:
        return ACCENT_AMBER
    return ACCENT_BLUE


def _temp_color(temp_c: float | None) -> str:
    if temp_c is None:
        return FG_SECONDARY
    if temp_c >= 82:
        return ACCENT_RED
    if temp_c >= 68:
        return ACCENT_AMBER
    return ACCENT_GREEN


def _nvme_temp_color(temp_c: float | None) -> str:
    if temp_c is None:
        return FG_SECONDARY
    if temp_c >= 68:
        return ACCENT_RED
    if temp_c >= 55:
        return ACCENT_AMBER
    return ACCENT_GREEN


def _battery_color(percent: float | None) -> str:
    if percent is None:
        return FG_SECONDARY
    if percent <= 20:
        return ACCENT_RED
    if percent <= 40:
        return ACCENT_AMBER
    return ACCENT_GREEN


class ProgressBar(tk.Canvas):
    """Lightweight flat progress bar drawn on a Tkinter Canvas."""

    def __init__(
        self,
        parent: tk.Misc,
        height: int = 8,
        bg: str = BG_CARD,
        track_color: str = BG_BAR_TRACK,
        fill_color: str = ACCENT_BLUE,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._height = height
        self._track_color = track_color
        self._fill_color = fill_color
        self._percent = 0.0
        self.bind("<Configure>", lambda _e: self._redraw())

    def set(self, percent: float, fill_color: str | None = None) -> None:
        self._percent = max(0.0, min(100.0, percent))
        if fill_color is not None:
            self._fill_color = fill_color
        self._redraw()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(1, self.winfo_width())
        h = self._height
        self.create_rectangle(0, 0, w, h, fill=self._track_color, outline="")
        fill_w = int(w * (self._percent / 100.0))
        if fill_w > 0:
            self.create_rectangle(0, 0, fill_w, h, fill=self._fill_color, outline="")


class Card(tk.Frame):
    """Bordered card container with a consistent header."""

    def __init__(self, parent: tk.Misc, title: str, accent: str = ACCENT_BLUE) -> None:
        super().__init__(
            parent,
            bg=BG_CARD,
            highlightbackground=BORDER_CARD,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        header = tk.Frame(self, bg=BG_CARD)
        header.pack(fill="x", pady=(0, 8))

        dot = tk.Canvas(header, width=8, height=8, bg=BG_CARD, highlightthickness=0)
        dot.create_oval(1, 1, 7, 7, fill=accent, outline="")
        dot.pack(side="left", padx=(0, 7))

        tk.Label(
            header,
            text=title,
            bg=BG_CARD,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(side="left")

        self.header_right = tk.Frame(header, bg=BG_CARD)
        self.header_right.pack(side="right")

        self.body = tk.Frame(self, bg=BG_CARD)
        self.body.pack(fill="both", expand=True)


class SysPulseApp:
    """Main desktop application window with single-loop 2s refresh and clean exit."""

    def __init__(self) -> None:
        self.root = tk.Tk(className="Syspulse")
        self.root.title("SysPulse — Ubuntu Sistem Monitörü")
        self.root.configure(bg=BG_WINDOW)
        self.root.minsize(920, 720)
        self._icon_image: tk.PhotoImage | None = None
        self._apply_window_icon()
        self._center_window(1080, 820)

        self._monitor = SystemMonitor()
        self._after_id: str | None = None
        self._closing = False
        self._pulse_state = True
        self._proc_sort_mode = "ram"  # "ram" or "cpu"
        self._last_snapshot: SystemSnapshot | None = None

        self.root.protocol("WM_DELETE_WINDOW", self.shutdown)
        self.root.bind("<Control-q>", lambda _e: self.shutdown())
        self.root.bind("<Control-Q>", lambda _e: self.shutdown())

        self._build_layout()
        self._tick()

    def _apply_window_icon(self) -> None:
        candidates = (
            Path("/usr/share/icons/Yaru/256x256/apps/utilities-system-monitor.png"),
            Path("/usr/share/icons/Yaru/48x48@2x/apps/utilities-system-monitor.png"),
            Path("/usr/share/icons/Yaru/48x48/apps/utilities-system-monitor.png"),
            Path("/usr/share/icons/hicolor/256x256/apps/utilities-system-monitor.png"),
            Path("/usr/share/icons/hicolor/48x48/apps/utilities-system-monitor.png"),
        )
        for icon_path in candidates:
            if icon_path.is_file():
                try:
                    self._icon_image = tk.PhotoImage(file=str(icon_path))
                    self.root.iconphoto(True, self._icon_image)
                    return
                except tk.TclError:
                    continue

    def _center_window(self, width: int, height: int) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _build_layout(self) -> None:
        # Top Header Bar
        top_bar = tk.Frame(self.root, bg=BG_WINDOW, padx=18, pady=12)
        top_bar.pack(fill="x")

        title_wrap = tk.Frame(top_bar, bg=BG_WINDOW)
        title_wrap.pack(side="left")

        self._pulse_canvas = tk.Canvas(
            title_wrap, width=12, height=12, bg=BG_WINDOW, highlightthickness=0
        )
        self._pulse_dot = self._pulse_canvas.create_oval(
            2, 2, 10, 10, fill=ACCENT_GREEN, outline=""
        )
        self._pulse_canvas.pack(side="left", padx=(0, 8))

        tk.Label(
            title_wrap,
            text="SysPulse",
            bg=BG_WINDOW,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 15, "bold"),
        ).pack(side="left")

        tk.Label(
            title_wrap,
            text="  •  Zero-Footprint Donanım & Sistem Monitörü",
            bg=BG_WINDOW,
            fg=FG_SECONDARY,
            font=(FONT_FAMILY, 10),
        ).pack(side="left", pady=(2, 0))

        right_wrap = tk.Frame(top_bar, bg=BG_WINDOW)
        right_wrap.pack(side="right")

        self._updated_label = tk.Label(
            right_wrap,
            text="Güncelleniyor...",
            bg=BG_CHIP,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9),
            padx=10,
            pady=4,
        )
        self._updated_label.pack(side="left", padx=(0, 8))

        refresh_btn = tk.Button(
            right_wrap,
            text="↻ Yenile",
            command=self._manual_refresh,
            bg=BG_CHIP,
            fg=FG_PRIMARY,
            activebackground=BORDER_CARD,
            activeforeground=FG_PRIMARY,
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            font=(FONT_FAMILY, 9, "bold"),
        )
        refresh_btn.pack(side="left")

        # Device & Hardware Identity Strip
        id_bar = tk.Frame(
            self.root,
            bg=BG_CARD,
            highlightbackground=BORDER_CARD,
            highlightthickness=1,
            padx=14,
            pady=6,
        )
        id_bar.pack(fill="x", padx=16, pady=(0, 10))

        self._device_info_lbl = tk.Label(
            id_bar,
            text="Cihaz: —  •  Model: —",
            bg=BG_CARD,
            fg=FG_PRIMARY,
            font=(FONT_MONO, 9),
            anchor="w",
        )
        self._device_info_lbl.pack(side="left")

        self._firmware_lbl = tk.Label(
            id_bar,
            text="Firmware: —",
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9),
            anchor="e",
        )
        self._firmware_lbl.pack(side="right")

        # Main 2-column Grid
        grid = tk.Frame(self.root, bg=BG_WINDOW)
        grid.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")
        grid.rowconfigure(0, weight=3)
        grid.rowconfigure(1, weight=2)
        grid.rowconfigure(2, weight=3)

        self._build_cpu_card(grid)
        self._build_memory_card(grid)
        self._build_gpu_card(grid)
        self._build_battery_card(grid)
        self._build_disk_net_card(grid)
        self._build_summary_card(grid)

    # ------------------------------------------------------------------
    # Card 1: CPU
    # ------------------------------------------------------------------
    def _build_cpu_card(self, parent: tk.Frame) -> None:
        card = Card(parent, "CPU (İşlemci)", accent=ACCENT_BLUE)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 7), pady=(0, 10))

        self._cpu_overall_badge = tk.Label(
            card.header_right,
            text="0.0%",
            bg=BG_CHIP,
            fg=ACCENT_BLUE,
            font=(FONT_MONO, 11, "bold"),
            padx=8,
            pady=2,
        )
        self._cpu_overall_badge.pack(side="right")

        self._cpu_model_lbl = tk.Label(
            card.body,
            text="...",
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=(FONT_FAMILY, 9),
            anchor="w",
        )
        self._cpu_model_lbl.pack(fill="x", pady=(0, 6))

        # Frequency & Temperature Pills
        pills = tk.Frame(card.body, bg=BG_CARD)
        pills.pack(fill="x", pady=(0, 8))

        self._cpu_freq_lbl = tk.Label(
            pills,
            text="Frekans: — MHz",
            bg=BG_CHIP,
            fg=FG_PRIMARY,
            font=(FONT_MONO, 9),
            padx=8,
            pady=3,
        )
        self._cpu_freq_lbl.pack(side="left", padx=(0, 8))

        self._cpu_temp_lbl = tk.Label(
            pills,
            text="Paket Sıcaklığı: — °C",
            bg=BG_CHIP,
            fg=ACCENT_GREEN,
            font=(FONT_MONO, 9, "bold"),
            padx=8,
            pady=3,
        )
        self._cpu_temp_lbl.pack(side="left")

        self._cpu_cores_frame = tk.Frame(card.body, bg=BG_CARD)
        self._cpu_cores_frame.pack(fill="both", expand=True)
        self._core_widgets: list[tuple[ProgressBar, tk.Label]] = []

    def _ensure_core_widgets(self, count: int) -> None:
        if len(self._core_widgets) == count:
            return
        for child in self._cpu_cores_frame.winfo_children():
            child.destroy()
        self._core_widgets.clear()

        cols = 4 if count >= 8 else 2
        for c in range(cols):
            self._cpu_cores_frame.columnconfigure(c, weight=1, uniform="core")

        for idx in range(count):
            r, c = divmod(idx, cols)
            cell = tk.Frame(self._cpu_cores_frame, bg=BG_CARD, padx=3, pady=2)
            cell.grid(row=r, column=c, sticky="ew")

            top = tk.Frame(cell, bg=BG_CARD)
            top.pack(fill="x")
            tk.Label(
                top,
                text=f"C{idx}",
                bg=BG_CARD,
                fg=FG_MUTED,
                font=(FONT_MONO, 8),
            ).pack(side="left")
            pct_lbl = tk.Label(
                top,
                text="0%",
                bg=BG_CARD,
                fg=FG_SECONDARY,
                font=(FONT_MONO, 8),
            )
            pct_lbl.pack(side="right")

            bar = ProgressBar(cell, height=5, bg=BG_CARD)
            bar.pack(fill="x", pady=(1, 0))
            self._core_widgets.append((bar, pct_lbl))

    # ------------------------------------------------------------------
    # Card 2: Memory (RAM & Swap)
    # ------------------------------------------------------------------
    def _build_memory_card(self, parent: tk.Frame) -> None:
        card = Card(parent, "Bellek (RAM & Swap)", accent=ACCENT_VIOLET)
        card.grid(row=0, column=1, sticky="nsew", padx=(7, 0), pady=(0, 10))

        # RAM Section
        ram_row = tk.Frame(card.body, bg=BG_CARD)
        ram_row.pack(fill="x", pady=(4, 4))
        tk.Label(
            ram_row,
            text="RAM",
            bg=BG_CARD,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 10, "bold"),
        ).pack(side="left")
        self._ram_val_lbl = tk.Label(
            ram_row,
            text="0.00 / 0.00 GB  (0.0%)",
            bg=BG_CARD,
            fg=ACCENT_VIOLET,
            font=(FONT_MONO, 10, "bold"),
        )
        self._ram_val_lbl.pack(side="right")

        self._ram_bar = ProgressBar(card.body, height=12, fill_color=ACCENT_VIOLET)
        self._ram_bar.pack(fill="x", pady=(0, 18))

        # Swap Section
        swap_row = tk.Frame(card.body, bg=BG_CARD)
        swap_row.pack(fill="x", pady=(4, 4))
        tk.Label(
            swap_row,
            text="Swap",
            bg=BG_CARD,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 10, "bold"),
        ).pack(side="left")
        self._swap_val_lbl = tk.Label(
            swap_row,
            text="0.00 / 0.00 GB  (0.0%)",
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 10),
        )
        self._swap_val_lbl.pack(side="right")

        self._swap_bar = ProgressBar(card.body, height=10, fill_color=ACCENT_BLUE)
        self._swap_bar.pack(fill="x", pady=(0, 14))

        self._mem_hint_lbl = tk.Label(
            card.body,
            text="Bellek verileri anlık psutil.virtual_memory() üzerinden okunur.",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self._mem_hint_lbl.pack(fill="x", side="bottom")

    # ------------------------------------------------------------------
    # Card 3: GPU (Hybrid NVIDIA)
    # ------------------------------------------------------------------
    def _build_gpu_card(self, parent: tk.Frame) -> None:
        card = Card(parent, "GPU (Hibrit NVIDIA)", accent=ACCENT_GREEN)
        card.grid(row=1, column=0, sticky="nsew", padx=(0, 7), pady=(0, 10))

        self._gpu_status_badge = tk.Label(
            card.header_right,
            text="Bilinmiyor",
            bg=BG_CHIP,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9, "bold"),
            padx=8,
            pady=2,
        )
        self._gpu_status_badge.pack(side="right")

        self._gpu_model_lbl = tk.Label(
            card.body,
            text="...",
            bg=BG_CARD,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        )
        self._gpu_model_lbl.pack(fill="x", pady=(2, 8))

        info_grid = tk.Frame(card.body, bg=BG_CARD)
        info_grid.pack(fill="x")

        self._gpu_prime_lbl = self._make_kv_chip(info_grid, "prime-select Modu", "—")
        self._gpu_prime_lbl.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self._gpu_pci_lbl = self._make_kv_chip(info_grid, "PCI Adresi", "—")
        self._gpu_pci_lbl.pack(side="left", fill="x", expand=True, padx=(6, 0))

        igpu_row = tk.Frame(card.body, bg=BG_CHIP, padx=9, pady=5)
        igpu_row.pack(fill="x", pady=(8, 0))
        tk.Label(
            igpu_row,
            text="Dahili GPU",
            bg=BG_CHIP,
            fg=FG_MUTED,
            font=(FONT_FAMILY, 8),
        ).pack(side="left")
        self._igpu_model_lbl = tk.Label(
            igpu_row,
            text="—",
            bg=BG_CHIP,
            fg=FG_PRIMARY,
            font=(FONT_MONO, 9, "bold"),
            anchor="e",
        )
        self._igpu_model_lbl.pack(side="right")

        tk.Label(
            card.body,
            text="Durum sysfs runtime_status üzerinden okunur (nvidia-smi çağrılmaz, GPU uyanmaz).",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=(FONT_FAMILY, 8),
            anchor="w",
        ).pack(fill="x", side="bottom", pady=(8, 0))

    # ------------------------------------------------------------------
    # Card 4: Battery & Power
    # ------------------------------------------------------------------
    def _build_battery_card(self, parent: tk.Frame) -> None:
        card = Card(parent, "Pil ve Güç", accent=ACCENT_AMBER)
        card.grid(row=1, column=1, sticky="nsew", padx=(7, 0), pady=(0, 10))

        self._bat_pct_badge = tk.Label(
            card.header_right,
            text="—%",
            bg=BG_CHIP,
            fg=ACCENT_GREEN,
            font=(FONT_MONO, 11, "bold"),
            padx=8,
            pady=2,
        )
        self._bat_pct_badge.pack(side="right")

        self._bat_bar = ProgressBar(card.body, height=10, fill_color=ACCENT_GREEN)
        self._bat_bar.pack(fill="x", pady=(2, 10))

        chips = tk.Frame(card.body, bg=BG_CARD)
        chips.pack(fill="x")

        self._bat_ac_lbl = self._make_kv_chip(chips, "Güç Adaptörü", "—")
        self._bat_ac_lbl.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self._bat_watt_lbl = self._make_kv_chip(chips, "Anlık Tüketim", "— W")
        self._bat_watt_lbl.pack(side="left", fill="x", expand=True, padx=5)

        self._bat_rem_lbl = self._make_kv_chip(chips, "Kalan Süre / Durum", "—")
        self._bat_rem_lbl.pack(side="left", fill="x", expand=True, padx=(5, 0))

        # Single-line Battery Health & Active Power Profile row
        bat_meta = tk.Frame(card.body, bg=BG_CHIP, padx=10, pady=5)
        bat_meta.pack(fill="x", pady=(8, 0))

        self._bat_health_lbl = tk.Label(
            bat_meta,
            text="Pil Sağlığı: —",
            bg=BG_CHIP,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9, "bold"),
        )
        self._bat_health_lbl.pack(side="left")

        self._bat_profile_lbl = tk.Label(
            bat_meta,
            text="Güç Profili: —",
            bg=BG_CHIP,
            fg=ACCENT_BLUE,
            font=(FONT_MONO, 9, "bold"),
        )
        self._bat_profile_lbl.pack(side="right")

    # ------------------------------------------------------------------
    # Card 5: Disk & Network
    # ------------------------------------------------------------------
    def _build_disk_net_card(self, parent: tk.Frame) -> None:
        card = Card(parent, "Disk ve Ağ", accent=ACCENT_ORANGE)
        card.grid(row=2, column=0, sticky="nsew", padx=(0, 7))

        # Root Disk
        disk_row = tk.Frame(card.body, bg=BG_CARD)
        disk_row.pack(fill="x", pady=(0, 4))
        tk.Label(
            disk_row,
            text="Kök Dizin (/)",
            bg=BG_CARD,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left")
        self._disk_val_lbl = tk.Label(
            disk_row,
            text="0.0 / 0.0 GB (0.0%)",
            bg=BG_CARD,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9),
        )
        self._disk_val_lbl.pack(side="right")

        self._disk_bar = ProgressBar(card.body, height=8, fill_color=ACCENT_ORANGE)
        self._disk_bar.pack(fill="x", pady=(0, 8))

        # Single-line Physical Disk Capacity & NVMe SSD Temperature row
        nvme_box = tk.Frame(card.body, bg=BG_CHIP, padx=10, pady=5)
        nvme_box.pack(fill="x", pady=(0, 6))
        self._disk_cap_lbl = tk.Label(
            nvme_box,
            text="Disk Kapasitesi: —",
            bg=BG_CHIP,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 9, "bold"),
        )
        self._disk_cap_lbl.pack(side="left")
        self._nvme_temp_lbl = tk.Label(
            nvme_box,
            text="NVMe: — °C",
            bg=BG_CHIP,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9, "bold"),
        )
        self._nvme_temp_lbl.pack(side="right")

        # Google Drive Mount
        gd_box = tk.Frame(card.body, bg=BG_CHIP, padx=10, pady=5)
        gd_box.pack(fill="x", pady=(0, 8))
        tk.Label(
            gd_box,
            text="Google Drive (~/GoogleDrive)",
            bg=BG_CHIP,
            fg=FG_PRIMARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left")
        self._gdrive_lbl = tk.Label(
            gd_box,
            text="Kontrol ediliyor...",
            bg=BG_CHIP,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 9, "bold"),
        )
        self._gdrive_lbl.pack(side="right")

        # Network info & speeds
        net_chips = tk.Frame(card.body, bg=BG_CARD)
        net_chips.pack(fill="x", pady=(0, 8))

        self._net_iface_lbl = self._make_kv_chip(net_chips, "Aktif Arayüz", "—")
        self._net_iface_lbl.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self._net_ip_lbl = self._make_kv_chip(net_chips, "Yerel IP", "—")
        self._net_ip_lbl.pack(side="left", fill="x", expand=True, padx=(5, 0))

        speed_chips = tk.Frame(card.body, bg=BG_CARD)
        speed_chips.pack(fill="x")

        self._net_down_lbl = self._make_kv_chip(
            speed_chips, "↓ İndirme", "0 B/s", value_color=ACCENT_GREEN
        )
        self._net_down_lbl.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self._net_up_lbl = self._make_kv_chip(
            speed_chips, "↑ Yükleme", "0 B/s", value_color=ACCENT_BLUE
        )
        self._net_up_lbl.pack(side="left", fill="x", expand=True, padx=(5, 0))

    # ------------------------------------------------------------------
    # Card 6: System Summary & Top 5 Processes
    # ------------------------------------------------------------------
    def _build_summary_card(self, parent: tk.Frame) -> None:
        card = Card(parent, "Sistem Özeti & İlk 5 İşlem", accent=ACCENT_BLUE)
        card.grid(row=2, column=1, sticky="nsew", padx=(7, 0))

        # Toggle buttons for RAM / CPU sort
        self._btn_ram = self._make_toggle_btn(
            card.header_right, "RAM", lambda: self._set_proc_sort("ram")
        )
        self._btn_ram.pack(side="left", padx=(0, 4))

        self._btn_cpu = self._make_toggle_btn(
            card.header_right, "CPU", lambda: self._set_proc_sort("cpu")
        )
        self._btn_cpu.pack(side="left")
        self._update_sort_buttons()

        # OS / Architecture / GNOME / Windowing / Kernel / Uptime box
        sys_meta_box = tk.Frame(card.body, bg=BG_CHIP, padx=8, pady=5)
        sys_meta_box.pack(fill="x", pady=(0, 8))

        self._sys_meta_lbl = tk.Label(
            sys_meta_box,
            text="Ubuntu • 64-bit • GNOME • Wayland",
            bg=BG_CHIP,
            fg=FG_PRIMARY,
            font=(FONT_MONO, 8, "bold"),
            anchor="w",
        )
        self._sys_meta_lbl.pack(fill="x")

        self._sys_kernel_lbl = tk.Label(
            sys_meta_box,
            text="Kernel • Açık",
            bg=BG_CHIP,
            fg=FG_SECONDARY,
            font=(FONT_MONO, 8),
            anchor="w",
        )
        self._sys_kernel_lbl.pack(fill="x", pady=(2, 0))

        # Process Table Header
        tbl_hdr = tk.Frame(card.body, bg=BG_CARD, padx=4)
        tbl_hdr.pack(fill="x", pady=(0, 3))
        tk.Label(
            tbl_hdr, text="PID", width=7, anchor="w", bg=BG_CARD, fg=FG_MUTED, font=(FONT_MONO, 8, "bold")
        ).pack(side="left")
        tk.Label(
            tbl_hdr, text="CPU %", width=7, anchor="e", bg=BG_CARD, fg=FG_MUTED, font=(FONT_MONO, 8, "bold")
        ).pack(side="right")
        tk.Label(
            tbl_hdr, text="RAM", width=17, anchor="e", bg=BG_CARD, fg=FG_MUTED, font=(FONT_MONO, 8, "bold")
        ).pack(side="right", padx=(0, 6))
        tk.Label(
            tbl_hdr, text="İŞLEM", anchor="w", bg=BG_CARD, fg=FG_MUTED, font=(FONT_MONO, 8, "bold")
        ).pack(side="left", fill="x", expand=True)

        self._proc_rows: list[tuple[tk.Label, tk.Label, tk.Label, tk.Label]] = []
        for idx in range(5):
            row_bg = BG_CHIP if idx % 2 == 0 else BG_CARD
            row = tk.Frame(card.body, bg=row_bg, padx=4, pady=3)
            row.pack(fill="x", pady=1)

            pid_l = tk.Label(row, text="—", width=7, anchor="w", bg=row_bg, fg=FG_MUTED, font=(FONT_MONO, 9))
            pid_l.pack(side="left")
            cpu_l = tk.Label(row, text="—", width=7, anchor="e", bg=row_bg, fg=ACCENT_BLUE, font=(FONT_MONO, 9))
            cpu_l.pack(side="right")
            ram_l = tk.Label(row, text="—", width=17, anchor="e", bg=row_bg, fg=ACCENT_VIOLET, font=(FONT_MONO, 9))
            ram_l.pack(side="right", padx=(0, 6))
            name_l = tk.Label(row, text="—", anchor="w", bg=row_bg, fg=FG_PRIMARY, font=(FONT_FAMILY, 9))
            name_l.pack(side="left", fill="x", expand=True)
            self._proc_rows.append((pid_l, name_l, ram_l, cpu_l))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _make_kv_chip(
        self,
        parent: tk.Misc,
        key: str,
        val: str,
        value_color: str = FG_PRIMARY,
    ) -> tk.Frame:
        box = tk.Frame(parent, bg=BG_CHIP, padx=9, pady=6)
        tk.Label(
            box,
            text=key,
            bg=BG_CHIP,
            fg=FG_MUTED,
            font=(FONT_FAMILY, 8),
            anchor="w",
        ).pack(fill="x")
        val_lbl = tk.Label(
            box,
            text=val,
            bg=BG_CHIP,
            fg=value_color,
            font=(FONT_MONO, 9, "bold"),
            anchor="w",
        )
        val_lbl.pack(fill="x", pady=(2, 0))
        box.value_label = val_lbl  # type: ignore[attr-defined]
        return box

    def _make_toggle_btn(
        self, parent: tk.Misc, text: str, command: Callable[[], None]
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            relief="flat",
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            font=(FONT_MONO, 8, "bold"),
        )

    def _set_proc_sort(self, mode: str) -> None:
        self._proc_sort_mode = mode
        self._update_sort_buttons()
        if self._last_snapshot is not None:
            self._render_processes(self._last_snapshot)

    def _update_sort_buttons(self) -> None:
        if self._proc_sort_mode == "ram":
            self._btn_ram.configure(bg=ACCENT_VIOLET, fg=BG_WINDOW, activebackground=ACCENT_VIOLET)
            self._btn_cpu.configure(bg=BG_CHIP, fg=FG_SECONDARY, activebackground=BORDER_CARD)
        else:
            self._btn_cpu.configure(bg=ACCENT_BLUE, fg=BG_WINDOW, activebackground=ACCENT_BLUE)
            self._btn_ram.configure(bg=BG_CHIP, fg=FG_SECONDARY, activebackground=BORDER_CARD)

    # ------------------------------------------------------------------
    # Data Refresh Loop (Single Main Loop, 2s interval)
    # ------------------------------------------------------------------
    def _manual_refresh(self) -> None:
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self._tick()

    def _tick(self) -> None:
        if self._closing:
            return

        snapshot = self._monitor.collect()
        self._last_snapshot = snapshot
        self._render(snapshot)

        # Subtle live pulse toggle
        self._pulse_state = not self._pulse_state
        dot_color = ACCENT_GREEN if self._pulse_state else "#238636"
        self._pulse_canvas.itemconfig(self._pulse_dot, fill=dot_color)

        self._after_id = self.root.after(REFRESH_INTERVAL_MS, self._tick)

    def _render(self, snap: SystemSnapshot) -> None:
        self._updated_label.configure(text=f"Son güncelleme: {snap.timestamp}  (2s)")

        # CPU
        cpu = snap.cpu
        self._cpu_model_lbl.configure(text=cpu.model)
        self._cpu_overall_badge.configure(
            text=f"{cpu.overall_percent:.1f}%",
            fg=_usage_color(cpu.overall_percent),
        )
        if cpu.freq_mhz is not None:
            max_str = f" / {cpu.freq_max_mhz:.0f}" if cpu.freq_max_mhz else ""
            self._cpu_freq_lbl.configure(text=f"Frekans: {cpu.freq_mhz:.0f}{max_str} MHz")
        else:
            self._cpu_freq_lbl.configure(text="Frekans: —")

        if cpu.package_temp_c is not None:
            self._cpu_temp_lbl.configure(
                text=f"Paket Sıcaklığı: {cpu.package_temp_c:.1f} °C",
                fg=_temp_color(cpu.package_temp_c),
            )
        else:
            self._cpu_temp_lbl.configure(text="Paket Sıcaklığı: —", fg=FG_SECONDARY)

        self._ensure_core_widgets(len(cpu.per_core_percent))
        for (bar, lbl), pct in zip(self._core_widgets, cpu.per_core_percent):
            color = _usage_color(pct)
            bar.set(pct, fill_color=color)
            lbl.configure(text=f"{pct:.0f}%", fg=FG_PRIMARY if pct >= 50 else FG_SECONDARY)

        # Memory
        mem = snap.memory
        self._ram_val_lbl.configure(
            text=f"{mem.ram_used_gb:.2f} / {mem.ram_total_gb:.2f} GB  ({mem.ram_percent:.1f}%)",
            fg=_usage_color(mem.ram_percent) if mem.ram_percent >= 65 else ACCENT_VIOLET,
        )
        self._ram_bar.set(
            mem.ram_percent,
            fill_color=_usage_color(mem.ram_percent) if mem.ram_percent >= 65 else ACCENT_VIOLET,
        )
        self._swap_val_lbl.configure(
            text=f"{mem.swap_used_gb:.2f} / {mem.swap_total_gb:.2f} GB  ({mem.swap_percent:.1f}%)"
        )
        self._swap_bar.set(mem.swap_percent, fill_color=_usage_color(mem.swap_percent))

        # GPU
        gpu = snap.gpu
        self._gpu_model_lbl.configure(text=gpu.model)
        status_low = gpu.runtime_status.lower()
        if not gpu.found:
            self._gpu_status_badge.configure(text="BULUNAMADI", fg=FG_MUTED)
        elif status_low == "suspended":
            self._gpu_status_badge.configure(text="● UYKUDA (Suspended)", fg=ACCENT_GREEN)
        elif status_low == "active":
            self._gpu_status_badge.configure(text="● AKTİF (Active)", fg=ACCENT_ORANGE)
        else:
            self._gpu_status_badge.configure(text=f"● {gpu.runtime_status.upper()}", fg=ACCENT_AMBER)

        self._gpu_prime_lbl.value_label.configure(text=gpu.prime_mode)  # type: ignore[attr-defined]
        self._gpu_pci_lbl.value_label.configure(text=gpu.pci_address or "—")  # type: ignore[attr-defined]
        self._igpu_model_lbl.configure(text=gpu.integrated_model)

        # Battery
        bat = snap.battery
        if bat.present and bat.percent is not None:
            bcolor = _battery_color(bat.percent)
            self._bat_pct_badge.configure(text=f"{bat.percent:.0f}%", fg=bcolor)
            self._bat_bar.set(bat.percent, fill_color=bcolor)
        else:
            self._bat_pct_badge.configure(text="AC", fg=ACCENT_BLUE)
            self._bat_bar.set(100.0, fill_color=ACCENT_BLUE)

        if bat.ac_connected is True:
            ac_text, ac_col = "Takılı (AC)", ACCENT_GREEN
        elif bat.ac_connected is False:
            ac_text, ac_col = "Pilde", ACCENT_AMBER
        else:
            ac_text, ac_col = "Bilinmiyor", FG_SECONDARY

        self._bat_ac_lbl.value_label.configure(text=ac_text, fg=ac_col)  # type: ignore[attr-defined]
        watt_text = f"{bat.power_watts:.1f} W" if bat.power_watts is not None else "—"
        self._bat_watt_lbl.value_label.configure(text=watt_text)  # type: ignore[attr-defined]
        self._bat_rem_lbl.value_label.configure(text=bat.remaining_text)  # type: ignore[attr-defined]

        if bat.health_percent is not None:
            h_color = _battery_color(bat.health_percent)
            self._bat_health_lbl.configure(
                text=f"Pil Sağlığı: %{bat.health_percent:.1f}", fg=h_color
            )
        else:
            self._bat_health_lbl.configure(text="Pil Sağlığı: —", fg=FG_SECONDARY)

        profile_low = bat.power_profile.lower()
        if "saver" in profile_low:
            p_color = ACCENT_GREEN
        elif "performance" in profile_low:
            p_color = ACCENT_ORANGE
        else:
            p_color = ACCENT_BLUE
        self._bat_profile_lbl.configure(
            text=f"Güç Profili: {bat.power_profile}", fg=p_color
        )

        # Disk & Network
        dn = snap.disk_net
        self._disk_val_lbl.configure(
            text=f"{dn.root_used_gb:.1f} / {dn.root_total_gb:.1f} GB  ({dn.root_percent:.1f}%)"
        )
        self._disk_bar.set(
            dn.root_percent,
            fill_color=_usage_color(dn.root_percent) if dn.root_percent >= 65 else ACCENT_ORANGE,
        )

        if dn.physical_total_gb is not None:
            self._disk_cap_lbl.configure(text=f"Disk Kapasitesi: {dn.physical_total_gb:.1f} GB")
        else:
            self._disk_cap_lbl.configure(text="Disk Kapasitesi: —")

        if dn.nvme_temp_c is not None:
            self._nvme_temp_lbl.configure(
                text=f"NVMe: {dn.nvme_temp_c:.1f} °C",
                fg=_nvme_temp_color(dn.nvme_temp_c),
            )
        else:
            self._nvme_temp_lbl.configure(text="NVMe: —", fg=FG_SECONDARY)

        if dn.gdrive_mounted:
            self._gdrive_lbl.configure(text=f"● Bağlı  [{dn.gdrive_detail}]", fg=ACCENT_GREEN)
        else:
            self._gdrive_lbl.configure(text="● Bağlı Değil", fg=ACCENT_RED)

        iface_text = f"{dn.net_type} ({dn.net_interface})" if dn.net_type != "Yok" else "Bağlantı yok"
        self._net_iface_lbl.value_label.configure(text=iface_text)  # type: ignore[attr-defined]
        self._net_ip_lbl.value_label.configure(text=dn.local_ip)  # type: ignore[attr-defined]
        self._net_down_lbl.value_label.configure(text=format_speed(dn.down_bps))  # type: ignore[attr-defined]
        self._net_up_lbl.value_label.configure(text=format_speed(dn.up_bps))  # type: ignore[attr-defined]

        # System Summary
        s = snap.summary
        self._device_info_lbl.configure(
            text=f"Cihaz: {s.device_name}  •  Model: {s.hardware_model}"
        )
        self._firmware_lbl.configure(text=f"Firmware: {s.firmware_version}")
        self._sys_meta_lbl.configure(
            text=f"{s.os_name} ({s.os_type})  •  {s.gnome_version}  •  {s.windowing_system}"
        )
        self._sys_kernel_lbl.configure(
            text=f"Kernel {s.kernel}  •  Açık: {s.uptime_text}"
        )
        self._render_processes(snap)

    def _render_processes(self, snap: SystemSnapshot) -> None:
        procs: list[ProcessInfo] = (
            snap.summary.top_by_ram
            if self._proc_sort_mode == "ram"
            else snap.summary.top_by_cpu
        )
        for idx, (pid_l, name_l, ram_l, cpu_l) in enumerate(self._proc_rows):
            if idx < len(procs):
                p = procs[idx]
                pid_l.configure(text=str(p.pid))
                name_l.configure(text=p.name)
                ram_l.configure(text=f"{p.ram_mb:.0f} MB ({p.ram_percent:.1f}%)")
                cpu_l.configure(text=f"{p.cpu_percent:.1f}%")
            else:
                pid_l.configure(text="—")
                name_l.configure(text="—")
                ram_l.configure(text="—")
                cpu_l.configure(text="—")

    def run(self) -> None:
        self.root.mainloop()

    def shutdown(self) -> None:
        if self._closing:
            return
        self._closing = True
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        try:
            self.root.quit()
            self.root.destroy()
        except tk.TclError:
            pass
        sys.exit(0)

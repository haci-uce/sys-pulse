# SysPulse

Kapalıyken arka planda hiçbir servis, daemon veya sistem tepsisi (tray) süreci bırakmayan (**zero background footprint**), yalnızca açıldığında çalışan ve pencere kapatıldığında tamamen sonlanan modern **GTK4 + Libadwaita** Ubuntu sistem durumu ve donanım izleme uygulaması.

## Özellikler

Sol kenar çubuğuyla ayrılmış 5 ferah bölüm:

- **Genel Bakış**: CPU, RAM, pil/güç, sıcaklıklar (CPU & NVMe), harici NVIDIA GPU durumu ve ağ/disk hızlı özeti.
- **Donanım & GPU**: İşlemci modeli, frekans, paket sıcaklığı, çekirdek bazlı kullanım ızgarası; RAM & Swap; harici NVIDIA GPU güç durumu (`/sys/bus/pci/devices/.../power/runtime_status` üzerinden `nvidia-smi` çağırmadan ve GPU'yu uyandırmadan), `prime-select` modu, dahili GPU; kök dizin (`/`), fiziksel disk kapasitesi, NVMe sıcaklığı ve pil sağlığı/güç profili.
- **Ağ & Bağlantılar**: Aktif Wi-Fi/Ethernet arayüzü, yerel IP, anlık indirme/yükleme hızı ve Google Drive (`~/GoogleDrive`) mount durumu.
- **İşlemler**: Geniş, kaydırılabilir, aranabilir işlem listesi (RAM / CPU sıralama).
- **Sistem Bilgisi**: Cihaz adı, donanım modeli, firmware/BIOS, Ubuntu sürümü, mimari, GNOME, pencere sistemi (Wayland/X11), kernel sürümü, çalışma süresi ve tek tıkla özet kopyalama.

## Çalıştırma

Uygulama sistemdeki GTK4/Libadwaita (`python3-gi`) bağlamalarını kullanır:

```bash
uv venv --system-site-packages --python /usr/bin/python3 --allow-existing
uv sync
uv run sys-pulse
```

Kısayollar: `F5` / `Ctrl+R` (yenile), `Ctrl+Q` (temiz çıkış).

Ubuntu uygulama menüsünden (Super tuşu) **SysPulse** aratarak da doğrudan başlatabilirsiniz.

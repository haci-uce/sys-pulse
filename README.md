# SysPulse

Kapalıyken arka planda hiçbir servis, daemon veya sistem tepsisi (tray) süreci bırakmayan (**zero background footprint**), yalnızca açıldığında çalışan ve pencere kapatıldığında `exit(0)` ile tamamen sonlanan Ubuntu sistem durumu ve donanım izleme uygulaması.

## Özellikler

- **CPU**: İşlemci modeli, çekirdek bazlı kullanım yüzdeleri, anlık frekans (MHz) ve paket sıcaklığı (`/sys/class/thermal/`).
- **Bellek (RAM & Swap)**: Kullanılan / Toplam GB ve yüzde oranı.
- **GPU (Hibrit NVIDIA)**: Harici NVIDIA GPU'nun anlık güç durumu (`/sys/bus/pci/devices/.../power/runtime_status` üzerinden, `nvidia-smi` çağırmadan ve GPU'yu uyandırmadan) ve `prime-select` modu.
- **Pil ve Güç**: Şarj yüzdesi, güç adaptörü durumu, anlık güç tüketimi (Watt) ve tahmini kalan süre.
- **Disk ve Ağ**: Kök dizin (`/`) doluluk oranı, Google Drive (`~/GoogleDrive`) mount durumu, aktif Wi-Fi/Ethernet arayüzü, yerel IP ve anlık indirme/yükleme hızı.
- **Sistem Özeti**: Ubuntu sürümü, çekirdek (kernel) sürümü, çalışma süresi (uptime) ve en çok RAM/CPU tüketen ilk 5 işlem.

## Çalıştırma

```bash
uv run sys-pulse
```

Ubuntu uygulama menüsünden (Super tuşu) **SysPulse** aratarak da doğrudan başlatabilirsiniz.

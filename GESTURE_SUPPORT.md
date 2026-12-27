# Gestur Foxlauncher Classic

## Di Home

Nilai awal setelah [penyesuaian Classic](ci/customize.py). Preferensi lama bisa
berbeda. Kolom terakhir berisi pemeriksaan manual di XOS.

| Input | Aksi bawaan | Pemeriksaan |
| --- | --- | --- |
| Ketuk dua kali | `Sleep` | Periksa dukungan penguncian dan penolakan izin. |
| Geser cepat ke atas lalu lepas | `OpenAppSearch` | Ketik nama aplikasi dan buka hasilnya. Uji juga preferensi lama `OpenAppDrawer` yang diarahkan ke pencarian. |
| Geser bawah | `OpenNotifications` | Pastikan widget yang bisa digulir tetap menerima sentuhan. |
| Dua jari ke atas | `NoOp` | Pastikan perpindahan pointer tidak memicu gestur satu jari. |
| Dua jari ke bawah | `OpenQuickSettings` | Periksa dukungan sistem dan pesan jika akses tidak tersedia. |
| Home dan Back | `NoOp` untuk aksi tambahan | Pertahankan navigasi bawaan dan perilaku Back sistem. |

Uji geser horizontal antarhalaman dan di dock, gulir widget, aksi ikon, tekan
lama, seret dan pembatalan sentuhan. Pastikan pencarian tidak terbuka saat
gestur dibatalkan atau arahnya berbalik sebelum dilepas.

## Dari tepi bawah saat aplikasi lain terbuka

Usap cepat ke atas lalu lepas untuk Home. Usap ke atas, tahan sebentar dan
lepas untuk Recents. Uji juga berpindah tugas, membatalkan usapan dan Back.
Di **Gestur → Periksa Home dan Recents**, lihat paket penyedia dan status
koneksi. Ketuk lagi untuk memperbarui hasil. Status tersambung masih perlu
dikonfirmasi dengan kedua gestur. [Integrasi Quickstep](xos/README.md)
memerlukan konfigurasi sistem.

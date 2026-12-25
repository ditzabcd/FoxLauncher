# Dukungan gestur pada basis Lawnchair

Nilai bawaan ini berasal dari `PreferenceManager2.kt` di
[revisi yang diaudit](REBASE_NOTES.md). `GestureController.kt` menjalankan aksi
sesuai preferensi. Kolom terakhir berisi pemeriksaan yang belum diuji pada XOS.

| Input | Aksi bawaan | Pemeriksaan |
| --- | --- | --- |
| Ketuk dua kali | `Sleep` | Periksa dukungan penguncian dan penolakan izin. |
| Geser atas | `OpenAppDrawer` | Sediakan aksi pengganti saat mode klasik aktif. |
| Geser bawah | `OpenNotifications` | Pastikan widget yang bisa digulir tetap menerima sentuhan. |
| Dua jari ke atas | `NoOp` | Pastikan perpindahan pointer tidak memicu gestur satu jari. |
| Dua jari ke bawah | `OpenQuickSettings` | Periksa dukungan sistem dan pesan jika akses tidak tersedia. |
| Home dan Back | `NoOp` untuk aksi tambahan | Pertahankan navigasi bawaan dan perilaku Back sistem. |

Geser horizontal perlu diuji bersama paging `Workspace`. Uji tekan lama bersama
drag-and-drop, menu dan pembatalan sentuhan. Integrasi Recents memiliki syarat
terpisah dari gestur di dalam launcher.

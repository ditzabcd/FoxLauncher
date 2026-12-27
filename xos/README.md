# Foxlauncher untuk produk uji Android 16

**Khusus produk uji terisolasi. Jangan flash ZIP ini.** Pertahankan XOS Launcher
beserta datanya. Untuk uji Home biasa, cukup gunakan `FoxlauncherClassic.apk`
setelah memeriksa checksum dan `signing.txt`. Jika `different-signer-from-6`,
gunakan perangkat uji tanpa instalasi #6. Kunci uji runner dapat berganti.
Jangan gunakan APK ini sebagai penyedia Recents di ROM produksi.

1. Ekstrak artefak CI, jalankan `sha256sum -c FoxlauncherClassic.apk.sha256`, lalu
   tempatkan isi lengkapnya di `vendor/foxlauncher` dalam tree produk uji.
2. Di makefile produk uji, sertakan
   `$(call inherit-product, vendor/foxlauncher/product.mk)`. Soong mengimpor APK
   bertanda tangan ke `system_ext/priv-app`, `privapp-permissions-foxlauncher.xml`
   ke `system_ext/etc/permissions`, dan RRO Recents ke `system_ext/overlay`.
   Pastikan paket, izin, RRO, serta `system_ext/overlay/config/config.xml` ada
   di keluaran produk. Pertahankan pemeriksaan bawaan platform dan simpan produk
   acuan yang berfungsi.
3. Periksa overlay efektif. RRO `com.ditz.foxlauncher.recents.overlay` harus
   aktif dan immutable. `system_ext` memiliki precedence di atas `product`,
   sehingga RRO dapat mengalahkan `X6886_overlay_android` dari `tr_product`.
   Pastikan kedua nilai efektif menjadi Foxlauncher, lalu cocokkan dengan
   `overlay/frameworks/base/core/res/res/values/fox_recents.xml`.
   Di X6886 SP09, `X6886_overlay_android` dari `tr_product` menunjuk ke
   `com.transsion.launcher3` untuk kedua nilai. Jangan mengandalkan urutan
   makefile untuk mengalahkan overlay runtime.
4. Periksa paket `com.ditz.foxlauncher.debug` dan izin efektif. XML mengizinkan
   sepuluh izin privileged dan menolak tujuh lainnya. Periksa secara terpisah
   `MONITOR_INPUT`, `MANAGE_ACTIVITY_TASKS` dan `STATUS_BAR_SERVICE`, yang
   bergantung pada penetapan Recents. Hentikan uji jika ada pelanggaran izin.
5. Pilih Foxlauncher sebagai Home dan aktifkan navigasi gestur. Di pengaturan
   Gestur Foxlauncher, periksa kedua nama paket, koneksi SystemUI dan input.
   Uji usap cepat dan usap-tahan dari dalam aplikasi, setelah mulai ulang, serta
   Home layar kedua bila tersedia. Hentikan uji bila muncul kegagalan izin atau
   SystemUI berulang kali berhenti.
6. Untuk kembali, gunakan produk acuan lengkap dengan konfigurasi framework,
   overlay dan HOME semula. Uji pemulihan itu sebelum pengujian tanpa launcher
   vendor di produk terpisah. Mengganti pilihan HOME saja tidak memulihkan Recents.

CI memeriksa APK dan menyiapkan berkas ini. Kompilasi produk Soong, pemberian
izin oleh ROM, perilaku SystemUI vendor dan pemulihan perlu diuji terpisah.

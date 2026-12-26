# Foxlauncher untuk produk uji Android 16

**Khusus ROM uji terisolasi.** Jangan flash ZIP ini atau menghapus launcher bawaan.
APK debug hanya untuk pengembangan. Kunci debug bisa berbeda di setiap build.
Jangan kirim aplikasi debug sebagai penyedia Recents di ROM produksi.

1. Ekstrak artefak CI, jalankan `sha256sum -c FoxlauncherDebug.apk.sha256`, lalu
   tempatkan isi lengkapnya di `vendor/foxlauncher` dalam tree produk uji.
2. Di makefile produk uji, sertakan
   `$(call inherit-product, vendor/foxlauncher/product.mk)`. Soong mengimpor APK
   bertanda tangan ke `system_ext/app`. Pertahankan pemeriksaan APK, izin dan
   tanda tangan bawaan platform. Simpan produk acuan dan HOME cadangan yang berfungsi.
3. Periksa overlay efektif. Di X6886 SP09, `X6886_overlay_android` dari
   `tr_product` menunjuk ke `com.transsion.launcher3` untuk kedua nilai. Jika
   overlay itu menang, sesuaikan **kedua nilai di sumber overlay produk uji**
   sesuai `overlay/frameworks/base/core/res/res/values/fox_recents.xml`.
   Jangan mengandalkan urutan makefile untuk mengalahkan overlay runtime.
4. Pastikan produk hasil build mengenali `com.ditz.foxlauncher.debug` sebagai
   aplikasi sistem. Pilih Home dan navigasi gestur di sistem uji. Di pengaturan
   Gestur Foxlauncher, periksa kedua nama paket, koneksi SystemUI dan input.
   Uji usap cepat dan usap-tahan dari dalam aplikasi, setelah mulai ulang, serta
   Home layar kedua bila tersedia. Hentikan uji bila muncul kegagalan izin atau
   SystemUI berulang kali berhenti.
5. Untuk kembali, gunakan produk acuan lengkap dengan konfigurasi framework,
   overlay dan HOME semula. Uji pemulihan itu sebelum pengujian tanpa launcher
   vendor di produk terpisah. Mengganti pilihan HOME saja tidak memulihkan Recents.

CI memeriksa APK dan menyiapkan berkas ini. Kompilasi produk Soong, pemberian
izin oleh ROM, perilaku SystemUI vendor dan pemulihan perlu diuji terpisah.

# Riwayat perubahan

## 27 Desember 2026 · Classic

- Mengarahkan usapan ke atas di Home ke pencarian dan menjaga gestur tepi bawah
  untuk sistem. Menambahkan pemeriksaan koneksi Quickstep di pengaturan Gestur.
- Mengisi Home baru dari model aplikasi dan menyediakan pemulihan ikon manual.
- Beralih ke varian release ARM64 dengan R8, penyusutan resource, bahasa Inggris
  dan Indonesia, serta perbandingan sertifikat terhadap build #6.
- Menghapus permintaan `CAPTURE_BLACKOUT_CONTENT` dari manifest WM Shell setelah
  verifikasi APK build #7 mendeteksinya. CI tetap menolak izin ini.
- Memperbaiki pemeriksaan sertifikat yang menghentikan build #8. CI menghitung
  SHA-256 dari satu sertifikat hasil `apksigner verify --print-certs-pem` per APK.
- Menyiapkan APK dan kebijakan izin `system_ext` untuk produk uji Android 16.
  Integrasi SystemUI vendor dan rollback masih memerlukan uji perangkat.

## 25 Desember 2026

- Menambahkan workflow manual GitHub Actions dengan sumber Lawnchair `1ca9f98`
  dan submodule SystemUI dari gitlink upstream.
- Menambahkan tes offline untuk workflow dan filter HOME. Runner memeriksa APK
  dan mengemas checksum serta lisensi.
- Mendokumentasikan varian, batas integrasi Recents dan rencana pengujian XOS 16.
  Kode aplikasi masih mengikuti upstream.

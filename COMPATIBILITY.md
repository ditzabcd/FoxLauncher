# Validasi XOS 16

Target pengujian: Infinix HOT 60 Pro+ X6886, Android 16 / API 36. Versi Android
target perangkat berada di atas `minSdk` 26. Build memakai `compileSdk` 37.2
dan `targetSdk` 37. Kompatibilitas runtime tetap perlu dibuktikan di perangkat.

## APK biasa

Periksa [sertifikat dan checksum](BUILD_GUIDE.md) dulu. Uji manual berikut masih
memerlukan perangkat ARM64. Simpan tata letak dan biarkan launcher XOS aktif.

- Pilih Foxlauncher di pemilih Home. Bandingkan pemasangan baru dengan pembaruan
  yang kompatibel: hanya Home baru yang boleh otomatis diisi. Uji pencarian,
  aplikasi tersembunyi dan **Tambahkan ikon yang belum ada**.
- Uji navigasi kembali, Home, Recents bawaan dan [gestur](GESTURE_SUPPORT.md)
  tanpa mengganti komponen sistem atau memberikan izin istimewa.
- Uji widget, pemilih wallpaper, ikon aplikasi baru dan profil kerja. Pastikan
  peluncuran ulang mempertahankan susunan layar.
- Cadangkan tata letak uji sebelum mengecilkan grid. Periksa ikon, label,
  folder dan widget yang berdekatan dengan tepi layar.
- Untuk kembali, pilih XOS Launcher sebagai Home. Pastikan Home dan Recents
  bekerja dari dalam aplikasi tanpa menghapus data kedua launcher.

## Produk uji dengan Quickstep

Di SP09, pengguna melaporkan gestur Home dan Recents gagal ketika launcher
XOS dinonaktifkan. Jangan ulangi langkah itu di perangkat utama. Uji penetapan
Recents, izin efektif, koneksi SystemUI, input dan pemulihan secara terpisah
sesuai [panduan produk uji](xos/README.md). CI hanya memvalidasi APK dan
menyiapkan berkas untuk Soong.

Catat versi APK, commit sumber, hasil aktual dan langkah reproduksi ketika
menemukan masalah. Hindari menyertakan data pribadi dalam log publik.

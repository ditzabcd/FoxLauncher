# Validasi XOS 16

Target pengujian: Infinix HOT 60 Pro+ X6886, Android 16 / API 36. Versi Android
target perangkat berada di atas `minSdk` 26. Build memakai `compileSdk` 37.2
dan `targetSdk` 37. Kompatibilitas runtime tetap perlu dibuktikan di perangkat.

## Cakupan CI

CI memeriksa tanda tangan APK dan deklarasi HOME. Pengujian berikut memerlukan
persetujuan pemilik perangkat dan belum dijalankan:

- Pastikan paket uji dapat dibuka dan muncul di pemilih HOME. Pertahankan
  launcher stock dan datanya.
- Uji navigasi kembali, Home, Recents bawaan dan [gestur](GESTURE_SUPPORT.md)
  tanpa mengganti komponen sistem atau memberikan izin istimewa.
- Uji widget, pemilih wallpaper, ikon aplikasi baru dan profil kerja. Pastikan
  peluncuran ulang mempertahankan susunan layar.
- Cadangkan tata letak uji sebelum mengecilkan grid. Periksa ikon, label,
  folder dan widget yang berdekatan dengan tepi layar.

Catat versi APK, commit sumber, hasil aktual dan langkah reproduksi ketika
menemukan masalah. Hindari menyertakan data pribadi dalam log publik.

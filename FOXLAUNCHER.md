# Batas perubahan Foxlauncher

Tahap awal mempertahankan Lawnchair apa adanya untuk memisahkan masalah build
upstream dari perubahan aplikasi. Perubahan berikut perlu diuji satu per satu:

1. Pisahkan ID, label dan ikon aplikasi sambil mempertahankan kredit upstream.
2. Terapkan tema abu gelap di komponen bersama.
3. Tampilkan aplikasi di halaman HOME dengan penempatan yang menghormati folder,
   widget, profil pengguna dan ikon yang sengaja dihapus.
4. Pakai pengaturan grid dan ukuran ikon yang ada. Pastikan migrasi aman sebelum
   mengubah nilai bawaan.
5. Sesuaikan [gestur](GESTURE_SUPPORT.md) dan lakukan [pengujian XOS](COMPATIBILITY.md).

Launcher stock harus tetap tersedia. Setiap perubahan performa memerlukan
pengukuran dengan isi layar, versi sistem dan tipe build yang sama.

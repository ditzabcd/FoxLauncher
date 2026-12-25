# Memeriksa hasil GitHub Actions

Ikuti [panduan menjalankan build](README.md#build-apk-di-github). Gunakan
`Run workflow` sekali untuk setiap revisi yang ingin diuji. Lihat SHA `main`
pada halaman run untuk menemukan versi workflow. Nilai `ref` di langkah kedua
checkout adalah SHA Lawnchair yang dikompilasi.

## Jika build gagal

| Tahap | Pemeriksaan pertama |
| --- | --- |
| Job gagal tanpa step | Baca **Annotations**. Periksa izin Actions dan batas penggunaan akun. |
| Test workflow and manifest checks | Jalankan tes offline dari [README](README.md#cek-lokal-tanpa-internet) di root repo. |
| Check out Lawnchair | Pastikan commit upstream dan gitlink SystemUI tersedia. |
| Assemble GitHub debug APK | Baca error Gradle pertama. Cocokkan JDK, SDK, versi wrapper dan varian dengan [konfigurasi upstream](REBASE_NOTES.md#konfigurasi-build). |
| Verify signature, package and HOME intent | Periksa jumlah APK, hasil `apksigner` dan manifest paket akhir. Perubahan identitas aplikasi juga harus memperbarui tes. |

## Memeriksa unduhan opsional

Setelah mengekstrak artefak, jalankan perintah ini di direktori yang berisi APK
dan checksum. Tidak ada unduhan, instalasi atau akses perangkat oleh perintah ini.

```sh
sha256sum -c -- *.apk.sha256
```

Checksum memeriksa isi file yang diunduh. Untuk membandingkan antar-run,
perhatikan perubahan tanda tangan debug dan commit sumber.

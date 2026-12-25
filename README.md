# Foxlauncher

Proyek launcher HOME mandiri untuk XOS 16 di Infinix X6886. Tahap awal menguji
[Lawnchair 16-dev](https://github.com/LawnchairLauncher/lawnchair/tree/1ca9f981d8a37955118801e244d944262ae44274)
tanpa mengubah kode aplikasi. APK masih bernama **Lawnchair (Debug)** dengan
paket `app.lawnchair.debug`. Branding Foxlauncher, tema dan mode klasik menyusul
setelah validasi dasar. Lihat [rencana Foxlauncher](FOXLAUNCHER.md),
[audit upstream](REBASE_NOTES.md) dan [riwayat perubahan](CHANGELOG.md).

## Cek lokal tanpa internet

Dari root repo, gunakan Python 3 dan Perl dengan modul standar `CPAN::Meta::YAML`
dan `JSON::PP`:

```sh
python3 -B -m unittest discover -s ci -v
```

Tes membaca YAML, memeriksa pemicu manual, izin, versi tindakan GitHub, submodule
dan target Gradle, lalu menguji contoh manifest valid dan cacat. Kompilasi dan
validasi APK asli berjalan di GitHub Actions.

## Build APK di GitHub

1. Buka [Actions → Foxlauncher - Lawnchair debug](https://github.com/ditzabcd/FoxLauncher/actions/workflows/build.yml).
2. Pilih **Run workflow** pada `main`. Push dan pull request tidak memicu build.
3. Setelah sukses, buka **Artifacts → Foxlauncher-upstream-debug-…** untuk APK
   debug, checksum `.sha256` dan lisensi upstream. Artefak serta log CI terlihat
   publik. Masa simpan artefak tujuh hari.

Runner mengambil sumber dan submodule SystemUI sesuai commit di
[workflow](.github/workflows/build.yml). Gradle Wrapper upstream dan Android
Gradle Plugin mengurus dependensi serta paket SDK pada runner. Build memakai
JDK 21 dan `:assembleLawnWithQuickstepGithubDebug`. Publikasi build scan dimatikan.

Sebelum upload, [verifikator](ci/verify.py) memeriksa satu APK, tanda tangan,
nama paket dan filter `MAIN` + `HOME` + `DEFAULT` pada activity yang diekspor.
Tidak ada instalasi, pengubahan HOME, atau publikasi release otomatis. Kunci debug
bisa berbeda antar-run sehingga APK berikutnya mungkin gagal dipasang sebagai
update. Simpan data launcher sebelum menguji APK lain.

[Panduan pemeriksaan build](BUILD_GUIDE.md) menjelaskan cara membaca kegagalan
CI dan memeriksa checksum. Lihat [cakupan uji XOS 16](COMPATIBILITY.md) untuk
pengujian di perangkat.

## Sumber dan lisensi

Lawnchair dikembangkan oleh kontributor Lawnchair dan Android Open Source Project.
Lihat [LICENSE.txt](https://github.com/LawnchairLauncher/lawnchair/blob/1ca9f981d8a37955118801e244d944262ae44274/LICENSE.txt)
(Apache 2.0) dan lisensi tiap dependensi. Repo ini menyimpan konfigurasi CI dan
tes lokal. Semua kode aplikasi diambil dari upstream di runner GitHub.

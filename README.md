# Foxlauncher Classic · ARM64

Foxlauncher Classic untuk Infinix X6886, XOS 16 SP09, memakai
[Lawnchair 16-dev](https://github.com/LawnchairLauncher/lawnchair/tree/1ca9f981d8a37955118801e244d944262ae44274)
sebagai basis. Aplikasi pribadi mengisi halaman Home baru. Usap cepat ke atas
di Home membuka pencarian. Lihat [perilaku Classic](FOXLAUNCHER.md) dan
[gestur](GESTURE_SUPPORT.md).

**Biarkan launcher XOS aktif.** APK biasa bisa dipilih sebagai Home. Di SP09,
SystemUI masih memakai launcher XOS untuk Recents dan navigasi dari tepi bawah.
Lihat [uji APK](COMPATIBILITY.md) dan [integrasi produk terisolasi](xos/README.md).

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

1. Buka [Actions → build.yml](https://github.com/ditzabcd/FoxLauncher/actions/workflows/build.yml).
2. Pilih **Run workflow** pada `foxlauncher/classic`. Build hanya berjalan manual.
3. Setelah sukses, buka **Artifacts → Foxlauncher-classic-arm64-…**. Artefak
   publik tersedia selama tujuh hari. Ekstrak ZIP lalu periksa `signing.txt`
   dan [checksum APK](BUILD_GUIDE.md) sebelum menguji `FoxlauncherClassic.apk`.

Runner mengambil sumber dan submodule SystemUI sesuai commit di
[workflow](.github/workflows/build.yml). Gradle Wrapper upstream dan Android
Gradle Plugin mengurus dependensi serta paket SDK pada runner. Build memakai
JDK 21 dan `:assembleLawnWithQuickstepGithubRelease`. Publikasi build scan dimatikan.

Varian release memakai R8 dan mempertahankan ID build #6,
`com.ditz.foxlauncher.debug`. Kunci uji runner bisa berbeda antar-build.
Jika artefak bertanda `different-signer-from-6`, pertahankan instalasi #6 dan
uji di perangkat terpisah yang belum memiliki paket tersebut.

[Catatan upstream](REBASE_NOTES.md) · [Riwayat perubahan](CHANGELOG.md)

## Sumber dan lisensi

Lawnchair dikembangkan oleh kontributor Lawnchair dan Android Open Source Project.
Lihat [LICENSE.txt](https://github.com/LawnchairLauncher/lawnchair/blob/1ca9f981d8a37955118801e244d944262ae44274/LICENSE.txt)
(Apache 2.0) dan lisensi tiap dependensi. Runner menerapkan [perubahan](ci/customize.py)
dan [sumber Foxlauncher](fox/) ke checkout sementara.

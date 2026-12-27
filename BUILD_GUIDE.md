# Memeriksa hasil GitHub Actions

Ikuti [panduan menjalankan build](README.md#build-apk-di-github). Gunakan
`Run workflow` sekali untuk setiap revisi yang ingin diuji. Lihat SHA `foxlauncher/classic`
pada halaman run untuk menemukan versi workflow. Nilai `ref` di langkah kedua
checkout adalah SHA Lawnchair yang dikompilasi.

## Jika build gagal

| Tahap | Pemeriksaan pertama |
| --- | --- |
| Job gagal tanpa step | Baca **Annotations**. Periksa izin Actions dan batas penggunaan akun. |
| Test workflow and manifest checks | Jalankan tes offline dari [README](README.md#cek-lokal-tanpa-internet) di root repo. |
| Check out Lawnchair | Pastikan commit upstream dan gitlink SystemUI tersedia. |
| Verify the signed build 6 reference | Periksa akses dan masa simpan artefak [#6](https://github.com/ditzabcd/FoxLauncher/actions/runs/51941470026). SHA-256 harus cocok sebelum sertifikatnya dipakai. |
| Apply Foxlauncher and check Quickstep | Periksa kecocokan sumber dengan pin serta hasil uji keputusan Quickstep dan pemilihan ikon. |
| Assemble optimized ARM64 APK | Baca error Gradle pertama. Cocokkan JDK, SDK, wrapper dan varian dengan [konfigurasi upstream](REBASE_NOTES.md#konfigurasi-build). |
| Verify APK and stage the test product files | Cek mapping R8, alignment, ABI, kompresi DEX/JNI, manifest akhir dan tanda tangan. Tinjau izin baru terhadap framework SP09 sebelum memperbarui kebijakan. |

## Memeriksa unduhan opsional

Setelah mengekstrak artefak, jalankan perintah ini di direktori yang berisi APK
dan checksum. Tidak ada unduhan, instalasi atau akses perangkat oleh perintah ini.

```sh
sha256sum -c FoxlauncherClassic.apk.sha256
cat signing.txt
```

Bandingkan SHA-256 APK dengan log verifikasi di GitHub. `signing.txt` memuat
SHA-256 **sertifikat** dari `apksigner` untuk #6 dan Classic:

- `same-signer-as-6`: sertifikat cocok dengan #6. Pastikan APK terpasang memang
  #6 dan cadangkan tata letak sebelum menguji pembaruan. Instalasi dan migrasi
  data tetap perlu diuji.
- `different-signer-from-6`: Android akan menolak pembaruan langsung dari #6.
  Gunakan perangkat uji terpisah tanpa paket tersebut. Jangan hapus data #6.

Untuk pembaruan dari build lain, cocokkan sertifikat build itu secara terpisah.
`versionCode` = `1600020100 + GITHUB_RUN_NUMBER`. Menjalankan ulang run yang
sama mempertahankan nomor versi, tetapi kunci uji bisa berganti.

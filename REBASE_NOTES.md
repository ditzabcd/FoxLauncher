# Audit awal Lawnchair 16-dev

Pada 25 Desember 2026, `16-dev` menunjuk ke
[`1ca9f98`](https://github.com/LawnchairLauncher/lawnchair/tree/1ca9f981d8a37955118801e244d944262ae44274).
Workflow menggunakan commit lengkap ini dan gitlink SystemUI `3a7369c`.
Tag `v16.0.0-beta1.0` menunjuk ke `e4b8835`, revisi berbeda.

## Konfigurasi build

| Sumber upstream | Temuan |
| --- | --- |
| `gradle/libs.versions.toml` | JDK 21, AGP 9.5.3, Kotlin 2.4.21 |
| `gradle/wrapper/gradle-wrapper.properties` | Gradle 9.9.4 bin, dengan SHA-256 |
| `build.gradle` | Platform 37 minor 2, Build Tools 37.0.0, min SDK 26, target SDK 37 |
| `settings.gradle`, `.gitmodules` | Google, Maven Central, Plugin Portal, JitPack, modul SystemUI dan compatLib |
| `.github/workflows/ci.yml` | Upstream menguji GitHub Debug, Play Debug dan Nightly Release |

Varian yang dideklarasikan: `lawn` × `withQuickstep` × `github`, `play`,
`nightly` × `debug`, `release`. CI Foxlauncher menguji satu kombinasi:
`lawnWithQuickstepGithubDebug`. Untuk runner tanpa cache, Gradle berukuran
135,1 MB dan Build Tools Linux 66,1 MB. Estimasi awal dependensi Gradle
300–800 MB belum diukur. Total juga bergantung pada platform, JDK, checkout
dan cache runner. Tidak ada kebutuhan SDK atau distribusi Gradle di host lokal.

## Titik perubahan untuk XOS 16

- **HOME.** `quickstep/AndroidManifest-launcher.xml` mengekspor
  `app.lawnchair.LawnchairLauncher`. Saat mengganti ID, tinjau lagi manifest
  gabungan, authority provider, izin, deep link, nilai `launcher_component`
  dan pemeriksaan paket di `ci/verify.py`.
- **Recents.** `quickstep/AndroidManifest.xml` mendeklarasikan `RecentsActivity`
  dan `TouchInteractionService` dengan izin pemanggil `STATUS_BAR_SERVICE`.
  Menjadi HOME saja tidak memberi akses ke navigasi sistem. Upstream menyebut
  QuickSwitch dan root untuk integrasi Recents Android 15–16. Uji HOME mandiri
  dengan Recents bawaan XOS. Akses API nonpublik dan binding widget tetap perlu
  diuji di perangkat.
- **Gestur.** `LawnchairLauncher.kt` memasang `VerticalSwipeTouchController`.
  `gestures/GestureController.kt` membaca handler dari `PreferenceManager2`
  untuk double tap, swipe vertikal satu/dua jari, Home dan Back. Aksi bawaan
  swipe atas `OpenAppDrawer` perlu dialihkan ketika mode klasik diaktifkan.
  Uji geser halaman, long press, widget dan Back sistem untuk mendeteksi konflik.
- **Halaman.** Pertahankan `Workspace`, `LauncherModel`, `AllAppsList` dan
  `ModelWriter`. `AddWorkspaceItemsTask` memeriksa duplikat per pengguna dan
  memakai `WorkspaceItemSpaceFinder` untuk penempatan. Uji pemasangan baru,
  uninstall, ikon yang sengaja dihapus, profil kerja, folder dan halaman penuh.
- **Grid dan ikon.** `DeviceProfileOverrides.kt` membaca `workspaceRows`,
  `workspaceColumns` dan ukuran hotseat untuk nama database. Tinjau
  `GridSizeMigrationLogic.kt` sebelum mengubah default. `PreferenceManager2`
  sudah menyediakan `homeIconSizeFactor`, `showIconLabelsOnHomeScreen` dan
  `homeIconLabelSizeFactor`. Uji migrasi tanpa kehilangan ikon dan widget.

## Memperbarui sumber

Pertahankan `main` sebagai acuan CI yang bisa dikembalikan. Buat branch
pengembangan dari commit yang sudah lolos, lalu tinjau selisih upstream,
gitlink, wrapper, varian, lisensi dan manifest. Ubah pin di workflow melalui
commit terpisah dan jalankan ulang build manual. Simpan perubahan aplikasi
per fitur setelah audit. Tidak perlu menyalin riwayat upstream ke host lokal
atau melakukan force-push. Belum ada rebase atau perubahan aplikasi pada tahap ini.

# Rancangan Aplikasi Kelompok 7 PBP C (Mobile Version)

## 1. Nama Aplikasi
**Bakara** (Mobile App)

## 2. Anggota Kelompok
- Faatir Wibowo Rachmad - 2506595146
- Kesya Clara Dania - 2506656892
- Nurul Zakyah Ovi - 2506617582
- James Adi Putra - 2506624644
- Darrel Rifathir Arwa - 2506536420

## 3. Deskripsi Aplikasi
Bakara adalah aplikasi mobile berbagi barang khusus mahasiswa Universitas Indonesia yang memungkinkan mahasiswa untuk membeli, meminjam, atau mendonasikan barang yang sudah tidak digunakan kepada mahasiswa lain di lingkungan UI, baik antar kating (kakak tingkat) maupun deting (adik tingkat).

Ide ini terutama ditujukan untuk mahasiswa baru dan mahasiswa perantauan yang sering membutuhkan berbagai barang ketika pertama kali tinggal di kos/asrama dan memulai perkuliahan di UI. Misalnya, seorang maba membutuhkan hanger, lampu belajar, rice cooker, buku kuliah, kalkulator, kabel, alat makan, ataupun perlengkapan kos. Daripada langsung membeli barang baru, ia dapat mencari barang tersebut di Bakara via aplikasi mobile dan mendapatkannya dari kating yang sudah tidak membutuhkannya.

### Value Proposition (VP) Questions
**A. What are the purposes/visions of this mobile app?**
Membangun ekosistem berbagi dan penggunaan kembali barang di lingkungan UI berbasis aplikasi mobile, agar mahasiswa bisa memenuhi kebutuhan tanpa harus selalu membeli barang baru.

**B. What problems will this mobile app solve?**
- Mahasiswa (terutama maba/anak kos baru) terpaksa beli barang baru padahal barang serupa sudah ada di sekitar mereka.
- Banyak barang kating yang masih layak pakai tapi menganggur/tidak terpakai.
- Barang tak terpakai berpotensi jadi sampah padahal masih punya nilai guna.
- Sulit menemukan sesama mahasiswa UI yang butuh/punya barang tertentu karena info tersebar di banyak platform (grup chat, IG story, twitter, dll).

**C. Whom will this mobile app help?**
- Utama: Mahasiswa baru/deting UI yang butuh perlengkapan kuliah & kos.
- Kedua: Kating/mahasiswa senior yang ingin menyalurkan barang tak terpakai.
- Tambahan: Organisasi/fakultas UI untuk kegiatan donasi atau reuse jika memungkinkan.

**D. How will this mobile app help them?**
Menyediakan aplikasi mobile yang terpusat untuk mencari, membeli, meminjam, atau mendonasikan barang antar mahasiswa UI lengkap dengan pencarian by kategori/lokasi, chat langsung dengan pemilik barang di dalam aplikasi, serta sistem rating/review, sehingga proses reuse jadi lebih mudah dan terpusat dibanding hanya lewat grup chat atau story.

## 4. Perbandingan dengan Aplikasi Serupa

Bakara memiliki fokus yang berbeda dibanding platform jual-beli umum maupun platform reuse khusus kampus yang sudah ada (di luar maupun di dalam negeri):

| Platform | Fokus | Perbedaan Bakara (Mobile) |
|---|---|---|
| Carousell | Jual-beli barang bekas, skala umum | Bakara fokus pada komunitas mahasiswa UI dalam format aplikasi seluler, bukan sekadar jual-beli |
| OLX | Marketplace barang bekas, skala umum | Bakara punya konsep gratis, tukar, pinjam, dan jual murah antar mahasiswa |
| Facebook Marketplace | Jual-beli lokal, skala umum | Bakara lebih spesifik untuk kebutuhan mahasiswa/kampus UI via aplikasi mobile |
| ReSwap (University of Southern California, California) | Marketplace khusus mahasiswa untuk beli, jual, tukar, dan sewa barang per kategori (pakaian, kebutuhan harian, hunian, carpool) | Bakara berfokus khusus pada sirkulasi barang kebutuhan kuliah & kos via aplikasi seluler, dengan penekanan pada kebutuhan maba/deting |
| Swapp (Cornell University, New York) | Marketplace jual-beli barang preloved khusus mahasiswa, untuk mengurangi sampah saat peak moving season | Bakara berbasis aplikasi mobile serta menambahkan opsi donasi & pinjam, tidak hanya jual-beli |
| BaranginAja (UNESA, Surabaya) | Jual-beli barang bekas antar mahasiswa se-kampus dengan sistem komisi platform | Bakara tidak berorientasi profit/komisi, lebih menekankan sirkulasi & berbagi antar kating-deting |
| Loak.in (Undika, Surabaya) | Jual-beli barang bekas terhubung ke tukang loak via peta | Bakara menyasar sirkulasi barang antar sesama mahasiswa secara eksklusif dalam aplikasi, bukan ke pengepul barang bekas |

**Our Insight**: beberapa platform reuse *khusus kampus* (ReSwap, Swapp) sudah ditemukan di luar negeri, tetapi implementasinya di Indonesia masih sangat jarang, dan yang sudah ada (BaranginAja, Loak.in) masih murni berorientasi jual-beli tanpa elemen pinjam/donasi. Bakara mengisi gap ini dengan menggabungkan jual, pinjam, dan donasi dalam satu ekosistem mobile berbasis komunitas UI.

## 5. Daftar Modul

| No | Modul | Entitas Utama | CRUD | PIC |
|---:|---|---|---|---|
| 1 | **Autentikasi & Profil Pengguna** | User | **Create:** Registrasi akun (email @ui.ac.id/upload KTM)<br>**Read:** Lihat profil sendiri/orang lain<br>**Update:** Edit profil, nomor WA, foto<br>**Delete:** Nonaktifkan akun | Kesya Clara Dania |
| 2 | **Katalog & Listing Barang** | Barang | **Create:** Upload barang baru<br>**Read:** Lihat detail barang, browse katalog<br>**Update:** Edit info barang (deskripsi, foto, status)<br>**Delete:** Hapus listing barang | Darrel Rifathirn Arwa |
| 3 | **Kontak & Minat** | Minat | **Create:** Tandai tertarik pada barang<br>**Read:** Lihat daftar yang tertarik untuk pemilik barang<br>**Update:** Tidak diperlukan, cukup create/delete<br>**Delete:** Batalkan tanda tertarik | Faatir Wibowo Rachmad |
| 4 | **Transaksi & Tracking Status** | Transaksi | **Create:** Mulai transaksi dari minat<br>**Read:** Lihat status & riwayat transaksi<br>**Update:** Ubah status (nego → selesai)<br>**Delete:** Batalkan transaksi | James Adi Putra |
| 5 | **Rating & Review** | Review | **Create:** Beri rating & ulasan setelah transaksi selesai<br>**Read:** Lihat rating/review di profil user<br>**Update:** Edit review sendiri<br>**Delete:** Hapus review sendiri | Nurul Zakiyah Ovi |

## 6. Sumber Public API / Mock API

| API | Kegunaan |
|---|---|
| **OpenStreetMap API** | Digunakan untuk kebutuhan lokasi pada aplikasi mobile, seperti lokasi kampus/fakultas UI, lokasi barang, dan titik pengambilan barang. |
| **DummyJSON API** | Digunakan sebagai mock API / data dummy untuk keperluan prototyping dan testing awal tampilan daftar barang, kategori, serta ulasan pada aplikasi seluler sebelum diintegrasikan penuh dengan backend. |
| **Open Library API** | Digunakan untuk mengambil metadata buku secara otomatis, seperti judul, penulis, dan sampul buku ketika pengguna mengunggah atau mencari buku kuliah preloved di aplikasi. |
              

## 7. Jenis/Peran Pengguna Aplikasi (User Role & Target User)

### Mahasiswa (role utama)
Dapat melakukan:
- Mencari barang lewat aplikasi seluler
- Mengunggah barang ke platform
- Mendonasikan, meminjamkan, atau menjual barang
- Melakukan request/pengajuan barang
- Memberikan review transaksi

**Target utama:** mahasiswa baru/deting dan mahasiswa perantauan yang sedang membutuhkan perlengkapan kuliah/kos.

### Admin
Dapat melakukan:
- Mengelola pengguna aplikasi
- Menghapus postingan barang bermasalah
- Menangani laporan pelanggaran
- Mengelola kategori
- Memantau aktivitas platform mobile

### Organisasi/Fakultas (role tambahan jika memungkinkan)
Dapat melakukan:
- Membuat program donasi via aplikasi
- Menyediakan barang/fasilitas drop-off
- Mengadakan kegiatan reuse di lingkungan UI

## 8. Tautan Deployment / Akses Aplikasi Mobile
https://darrel-rifathir-bakara.pws.cs.ui.ac.id/ *(Dapat disesuaikan ke tautan unduh build/APK/Expo mobile app)*

## 9. Tautan Desain Figma
https://www.figma.com/design/pU7PzvdlefcBJJkBS5NqQB/Untitled?node-id=2-4&t=QdZKyKytq6PMkH4r-1

## 10. AI Disclosure
Dokumentasi penggunaan asisten kecerdasan buatan (AI) oleh anggota tim dalam proses perancangan, pengembangan, dan pengujian aplikasi Bakara versi mobile.

--- 

### James Adi Putra — Layout & Refactor
* **Tools yang Digunakan:** Claude (Anthropic) & DeepSeek
* **Bagian yang Dibantu AI:**
  * Merancang dan menyusun struktur routing/navigasi untuk modul transaksi mengikuti konvensi penamaan RESTful berbahasa Indonesia (`buat/`, `ubah-status/`, `batalkan/`, `api/list/`) serta penjelasan penempatan parameter UUID (`ubah-status/<uuid:transaksi_id>/`).
  * Mereview dan merefaktorisasi struktur komponen *view* transaksi agar mematuhi standar kerangka kerja mobile dengan memisahkan penataan styling ke dalam berkas terpisah.
  * Menjelaskan fungsi logika perenderan tombol aksi dinamis `buildActionButtonsHtml()` dan relevansinya terhadap alur transaksi pengguna di aplikasi mobile.
  * Menulis ulang kode antarmuka halaman transaksi.
  * Memberikan penjelasan strategi refaktorisasi struktur komponen pada antarmuka *layout* aplikasi.
  * Memetakan implementasi materi tutorial ke dalam arsitektur kebutuhan proyek Bakara.
  * Menyusun daftar bagian berkas yang perlu disesuaikan beserta hierarki tata letak visualnya.
* **Keterbatasan AI & Perbaikan Manual:** Rekomendasi tata letak dan struktur antarmuka dari AI disaring dan disesuaikan kembali secara manual agar tetap konsisten dengan sistem token desain bersama kelompok.
---

### Darrel Rifathir Arwa — Modul Katalog
* **Tools yang Digunakan:** Gemini 3.8 Flash & Claude 3.5 Sonnet / Opus
* **Bagian yang Dibantu AI:**
  * Penelusuran masalah intersepsi *event click* pada modal formulir asinkron ("Upload Barang Cepat") agar tidak memicu pengalihan halaman penuh (*app redirection*).
  * Formulasi validasi berkas pada formulir barang (pembatasan ukuran berkas gambar maksimal 5 MB dan verifikasi integritas biner via library gambar).
  * Proteksi privasi informasi kontak WhatsApp penjual pada halaman detail barang bagi pengguna yang belum terotentikasi.
  * Penyusunan pesan *commit* atomik sesuai konvensi *Conventional Commits* dan panduan alur kerja Git (`git stash` & sinkronisasi *branch*).
* **Keterbatasan AI & Perbaikan Manual:**
  * *Kesalahan Struktur Template:* AI berasumsi bahwa komponen utama memiliki blok skrip spesifik. Karena blok tersebut tidak tersedia, skrip disesuaikan secara manual dengan parameter *cache-busting* (`?v=1.1`).
  * *Selektor Elemen Terbatas:* Rekomendasi selektor ID tunggal dari AI tidak menangkap tombol unggah di banner bawah; dirombak manual menggunakan *class* bersama (`.btn-open-modal-tambah`) dan fungsi global *window scope*.
  * *Hak Akses Terlalu Restriktif:* AI sempat mengunci tampilan barang orang lain hanya untuk aksi hapus moderator; diperbaiki manual agar hak moderasi staf dapat berjalan berdampingan dengan alur pembeli biasa.

---

### Kesya Clara Dania — Modul Autentikasi & Profil
* **Tools yang Digunakan:** Claude (Claude Code)
* **Bagian yang Dibantu AI:**
  * Perumusan logika validasi email civitas akademik (`@ui.ac.id`), normalisasi nomor WhatsApp, dan sanitasi parameter `next` untuk mencegah celah *open redirect*.
  * Penyusunan kerangka pengujian *unit test* (model, form, view, dan *mocking* respon SSO UI) hingga mencapai 100% *code coverage*.
  * Penyesuaian skrip pengujian otomatis setelah proses penggabungan (*merge*) dengan *branch main* terbaru.
  * Penulisan endpoint API mobile (token, SSO UI, nonaktifkan akun) serta pemeriksaan dan perbaikan celah keamanan modul.
  * Penulisan kode mobile: halaman Masuk (versi awal dan logika login), Daftar, Profil, dan Edit Profil, serta `BakaraRequest`.
* **Keterbatasan AI & Perbaikan Manual:** Meninjau dan memverifikasi ulang setiap kode rekomendasi agar sesuai dengan model kustom *User UUID* dan *Profile signals*, serta menguji langsung alur autentikasi dan validasi hak akses secara mandiri.

---

### Faatir Wibowo Rachmad — Modul Minat
* **Tools yang Digunakan:** ChatGPT
* **Bagian yang Dibantu AI:**
  * Eksplorasi konsep dan pemetaan logika dasar alur penandaan serta pembatalan minat barang.
  * Saran awal struktur alur data untuk menampilkan daftar barang yang diminati serta daftar peminat dari listing pribadi.
  * Pemahaman alur transisi data saat minat disetujui dan dialihkan menjadi transaksi resmi.
* **Keterbatasan AI & Perbaikan Manual:** Saran logika awal dari AI disesuaikan dan ditulis ulang secara manual agar cocok dengan arsitektur model database Bakara serta memastikan aturan otorisasi antar-pengguna berjalan aman.

---

### Nurul Zakyah Ovi — Modul Review & Rating
* **Tools yang Digunakan:** Claude 3.5 Sonnet / Opus, ChatGPT (GPT-4o), & Gemini 3.1 Pro
* **Strategi Prompting:** *Targeted contextual troubleshooting* bergantian lintas model (Claude untuk bedah logika basis data dan kasus rumit, ChatGPT untuk sintaks spesifik dan alur asinkron, serta Gemini untuk validasi galat pengujian akhir dan laporan).
* **Bagian yang Dibantu AI:**
  * Formulasi logika proteksi backend pada fungsi ulasan agar penjual tidak dapat mengulas transaksinya sendiri.
  * Penyusunan struktur serialisasi respons bertingkat untuk kebutuhan data tab dinamis di antarmuka mobile.
  * Panduan penulisan asersi kode status HTTP (seperti 403 Forbidden) pada *unit tests* serta penyelesaian konflik penggabungan berkas pengujian.
* **Keterbatasan AI & Perbaikan Manual:**
  * *Celah Otorisasi Sisi Frontend:* Rekomendasi awal AI hanya mengandalkan penyembunyian elemen tombol di antarmuka peramban; diperbaiki manual dengan menyematkan validasi server-side tegas (`transaksi.penjual == request.user`) pada fungsi view agar endpoint aman dari tembakan HTTP langsung.
  * *Inkonsistensi Skema Data JSON (KeyError):* Skrip pengujian otomatis rujukan AI mengasumsikan atribut gambar yang tidak ada di model; diperbaiki manual dengan merestrukturisasi kamus view dan menyelaraskan parameter asersi uji sesuai skema aktual.
  * *Konflik Berkas Pengujian (Merge Conflicts):* Terjadi bentrok kode pada berkas pengujian akibat perbedaan konfigurasi basis data uji dari anggota lain; ditangani dengan peninjauan manual baris demi baris (*manual diff*) hingga seluruh rangkaian tes modul ulasan lolos dengan cakupan di atas 95%.

---

## API Autentikasi & Profil

Web memakai sesi Django (`sessionid`), aplikasi mobile memakai header
`Authorization: Token <token>` tanpa cookie dan CSRF. Semua URL
berawalan `/api/v1/auth/` dan respons data memakai JSON.

| Method | Endpoint | Kegunaan |
| --- | --- | --- |
| GET | `csrf/` | Mendapatkan `csrfToken` dan cookie CSRF sebelum registrasi/login. |
| POST | `register/` | Membuat akun dengan email `@ui.ac.id`; tidak otomatis login. |
| POST | `login/` | Login melalui `username` atau `email`, beserta `password`. |
| POST | `logout/` | Mengakhiri sesi pengguna yang sedang login. |
| GET | `profile/` | Membaca profil pengguna yang sedang login. |
| PUT | `profile/` | Memperbarui profil dengan seluruh field wajib. |
| PATCH | `profile/` | Memperbarui sebagian field profil. |
| DELETE | `profile/` | Menonaktifkan akun sendiri; kirim `confirm` berisi username. 409 jika masih ada barang di katalog atau transaksi berjalan. |
| POST | `token/` | Login mobile, mengembalikan `token`. |
| POST | `token/register/` | Registrasi dari mobile. |
| GET | `sso/login/` | Memulai login SSO UI dari mobile (PKCE). |
| POST | `sso/token/` | Menukar kode SSO sekali pakai dengan `token`. |

Login dengan password dibatasi 10 kegagalan per akun dalam 5 menit (respons 429
di API). Di server, isi environment variable `SECRET_KEY` dengan nilai rahasia.

Registrasi menerima `username`, `email`, `password`, `password_confirm`, dan
`full_name` opsional. Nama field form web `password1`/`password2` juga diterima.
Jika konfirmasi tidak dikirim, API memakai nilai password. Validasi password
mengikuti pengaturan Django, termasuk minimum delapan karakter.

Profil menerima `full_name`, `faculty`, `angkatan`, `whatsapp`, `line_id`, dan
`photo`. Field wajib pada PUT adalah nama lengkap, fakultas, angkatan, dan
WhatsApp. PATCH bisa mengisi profil bertahap. Aturan validasi sama dengan form
web: angkatan 1950 hingga tahun berjalan, normalisasi WhatsApp menjadi `08…`,
serta ID LINE 4–20 karakter. Foto menggunakan multipart, format JPG/PNG/WEBP,
maksimal 2 MB. Identitas akun dan field hasil perhitungan hanya dapat dibaca.

Untuk klien yang memakai sesi: simpan cookie dari setiap respons, kirim cookie sesi pada
request berikutnya, serta kirim header `X-CSRFToken` pada POST/PUT/PATCH.
Ambil token awal dari `GET /api/v1/auth/csrf/`. Setelah login berhasil, gunakan
`csrfToken` baru dari respons login karena token dirotasi. Pada browser lintas
origin, gunakan `credentials: 'include'`; origin juga harus diizinkan oleh
konfigurasi deployment. Pengguna tanpa sesi mendapat 403 pada profil/logout,
kredensial salah mendapat 401, dan data tidak valid mendapat 400.

Jalankan pengujian dengan virtual environment proyek:

```bash
env/bin/python manage.py test authentication.tests_api authentication.tests
env/bin/python manage.py makemigrations --check --dry-run
```

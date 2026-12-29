# Ujian Soal di KevInside

Akses melalui **Dashboard → Fitur → Ujian Soal** setelah login. Jalankan `make dev` atau `make up` dari repo KevInside yang berada di sebelah repo ini. Gunakan satu mode saja. KevInside menjalankan layanan ini di Docker dan menyimpan kunci database lokal pada .ujian.key miliknya. Gunakan `make dev-stop` atau `make down` dari direktori yang sama.

- `frontend/portal` berisi Beranda, Ujian, Bank soal, Peserta dan Hasil. Peserta hanya melihat Beranda, Ujian dan Hasil sendiri.
- `backend/portal` menangani soal, penugasan, waktu, pengumpulan, dan nilai. Gateway KevInside memverifikasi sesi, role serta CSRF. Port 8016 dan header identitas internal tidak untuk akses publik.
- `python -m portal.migrate` dijalankan otomatis oleh ujian-init. Tabel sumber di database kevinside dipertahankan sebagai arsip hanya-baca. Setelah pemindahan, cadangkan kevinside dan ujian_soal bersama. Bila pemeriksaan pasangan gagal, pulihkan dari satu set backup yang sesuai.
- Dockerfile membangun UI dan FastAPI dengan user non-root. Bank CCNA, SQLite dan akun lokal tidak disertakan dalam image GHCR.

## Membuat bank baru

Admin dapat menulis soal langsung di **Bank soal → Buat soal**. Isi nama mata pelajaran dan kunci. Untuk impor, pilih folder berisi satu berkas JSON, misalnya linux.json. Diagram opsional diletakkan di images/ dalam folder tersebut. Contoh isi berkas untuk latihan Linux berikut memakai indeks jawaban mulai dari nol.

```json
[
  {"id":"1","kind":"choice","active":true,"prompt":"Perintah untuk menampilkan direktori aktif?","items":["pwd","cd"],"key":[0],"images":[]},
  {"id":"2","kind":"essay","active":true,"prompt":"Jelaskan fungsi direktori /etc.","images":[]}
]
```

Nama file menjadi mata pelajaran bawaan. Gunakan nama berkas unik berupa huruf, angka, strip atau garis bawah. Selain CCNA, ID impor diberi awalan nama bank agar nomor yang sama bisa dipakai di bank lain. Impor ulang melewati ID lama. Gunakan editor untuk memperbaruinya.

## Uji dan rilis

Jalankan `make portal-test` di sini untuk membangun image dan menguji migrasi PostgreSQL dua kali di container sementara. Kemudian jalankan `TEST_UJIAN=1 sh scripts/test-security.sh` dari KevInside. Workflow push.yml menjalankan tes dan pemindaian sebelum publikasi GHCR pada main. Perintah deployment dijelaskan di codespace-infra/UJIAN.md.

## Mode latihan SQLite lama

Perintah di bawah ini hanya untuk latihan mandiri di direktori ujian-soal. Database SQLite terpisah dari ujian dalam KevInside. Hentikan mode ini dahulu jika akan memakai port 8016 untuk integrasi development.


Aplikasi latihan lokal dengan Vue 3, TypeScript, Vite, FastAPI, dan SQLite. Gunakan satu proses API. Tidak memerlukan database eksternal atau akun KevInside.

## Menjalankan

Gunakan Python 3.9+ dan Node 22.12+. Jalankan `make setup` sekali untuk memasang dependensi, lalu `make start` untuk build dan menjalankan aplikasi di http://127.0.0.1:8016. Hentikan dengan Ctrl+C. Untuk pengembangan gunakan `make dev` lalu buka http://127.0.0.1:5186. Tes API dengan `make test`.

Alternatif Docker memakai `make up`, `make logs`, dan `make down`. Gunakan satu mode saja pada satu waktu. Semua mode menyimpan data di folder data. Untuk backup, hentikan layanan dan salin folder tersebut ke lokasi privat.

## Akun dan ujian pertama

1. Masuk sebagai **admin**. Saat pertama membuat database, aplikasi menghasilkan sandi acak di `data/admin.txt` (atau menggunakan ADMIN_PASSWORD jika diatur pada proses API). Klik nama akun untuk mengubah sandi. Hapus berkas sandi awal setelah sandi diganti.
2. Buka **Bank soal** untuk memeriksa isi, kunci dan status aktif. ID 13.2 berarti bagian 13 nomor 2. Soal baru perlu dipilih di pengaturan ujian.
3. Buka **Ujian** untuk memilih soal, menit, jumlah, nilai lulus, jumlah kesempatan, pengacakan dan tampilan kunci. Jika jumlah melebihi soal aktif terpilih, semua soal aktif terpilih dipakai. Pengacakan berlaku pada urutan soal. Opsi tetap mengikuti sumber.
4. Buka **Peserta**, tambahkan akun, dan centang ujian yang dapat diikuti tiap akun. Mencabut akses mencegah percobaan baru. Peserta tetap bisa melanjutkan percobaan yang sudah dimulai melalui Hasil.
5. Peserta dapat menandai nomor dan melanjutkan setelah menutup halaman. Gunakan satu tab per percobaan. Tunggu indikator Tersimpan sebelum menutup tab. Server menolak perubahan setelah tenggat dan menutup percobaan kedaluwarsa saat permintaan berikutnya.
6. Setiap soal bernilai satu. Pilihan jamak dan pencocokan harus tepat seluruhnya. Untuk memindahkan kartu, seret atau pilih kartu lalu klik judul kelompok. Kembalikan pengecoh ke Belum dipasangkan. Admin menilai semua esai benar atau salah melalui **Hasil → Detail**, lalu menyimpan nilai. Nilai akhir berupa persentase.

## Sumber latihan

Cisco CCNA 200-301 · 2026 memakai 407 soal bernomor di bagian 13–16 dari PDF pengguna, 369 pilihan ganda termasuk pilihan jamak dan 38 pencocokan. Tersedia 76 cuplikan diagram. Fragmen sebelum bagian 13 tidak dimasukkan. Soal berlabel repeated (27) dan kunci bertanda tanya (16.42 dan 16.69) disimpan nonaktif. Tersisa 378 soal aktif, termasuk 35 pencocokan. Instruksi 14.54 diselaraskan dengan gambar perangkat nirkabel. Kunci mengikuti dokumen dan perlu ditinjau secara teknis sebelum digunakan untuk penilaian penting. Label 2026 dan pengaturan awal adalah label dan parameter simulasi lokal. Materi mencakup soal dari tahun sebelumnya.

Bank awal di backend/bank/ccna.json dibaca saat membuat database pertama. Untuk mereproduksi ekstraksi PDF yang sama, pasang PyMuPDF 1.26.5 dan jalankan `python3 scripts/import_pdf.py "/lokasi/file.pdf"` dari root proyek. Ini menulis ulang bank awal dan gambar, tanpa memperbarui database yang sudah ada. Skrip khusus struktur PDF ini. Untuk ujian lain gunakan editor admin.

Gunakan di localhost. Gambar diagram dilayani sebagai aset statis. Jangan mengekspos aplikasi langsung ke internet. Untuk penggunaan bersama, siapkan HTTPS, pembatasan login, pengelolaan akses aset, backup serta tinjauan hak penggunaan materi.
# yukiii-bank-soal

## Menyalin bank SQLite ke KevInside lokal

Jika portal lokal masih kosong, jalankan `make dev` dari KevInside lalu `make portal-import-local` dari repo ujian-soal. Perintah membaca data/exam.db dan diagram lokal, lalu menyimpan bank dan pengaturan ujian dalam satu transaksi PostgreSQL. Perintah berhenti jika sudah ada soal atau ujian. Akun, sesi, penugasan, dan hasil SQLite tidak dipindahkan. Muat ulang dashboard admin dan periksa **Bank soal** serta **Ujian**. Berikan akses akun KevInside melalui **Peserta**.

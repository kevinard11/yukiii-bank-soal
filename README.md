# Ruang Uji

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

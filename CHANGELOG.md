# Changelog

## Belum dirilis
- Memperbaiki pengaman CSV Formula Injection: tab dan baris baru di awal sel kini diabaikan dengan benar.
- Memperbaiki lint, format, dan path data pada workflow CI.
- Menambahkan pemetaan ke SPKN (`docs/SPKN_MAPPING.md`).
- Merapikan urutan CHANGELOG serta struktur dan susunan README.
- Mengunci akhir baris CSV contoh (CRLF) agar hash bukti sama di semua sistem operasi.

## 1.7.0 - Portfolio Validation and Documentation

- Menghapus badge CI dengan placeholder repository dan memperbaiki tautan ke proyek pendamping.
- Menambahkan panduan rujukan peraturan resmi serta penjelasan bahwa kriteria/config adalah parameter simulasi.
- Menambahkan pengujian negatif/batas P-05 (89% tidak ditandai; 90% ditandai).
- Menjelaskan batas validasi ground truth sintetis dan menambahkan panduan demo end-to-end.
- Memperjelas bahwa laporan dan PDF adalah draf portofolio, bukan format atau kesimpulan resmi BPK.

## 1.6.0 - Draft PDF Working Papers

- Menambahkan unduhan kertas kerja PDF per pengecualian dari dashboard.
- PDF merangkum hasil prosedur, pengecualian, status dan catatan verifikasi, serta referensi dan hash bukti.
- PDF selalu diberi label draf; dokumen tidak dianggap sebagai temuan final atau dokumen pemeriksaan resmi.
- Menambahkan pengujian untuk pembuatan PDF dan validasi pasangan kasus/prosedur.
- Menyertakan contoh kertas kerja PDF dari dataset sintetis utama.
- Menutup koneksi SQLite register secara eksplisit setelah setiap transaksi.

## 1.5.0 - Audit Evidence Management & Verification Workflow

- Menambahkan register kasus pengecualian persisten berbasis SQLite lokal.
- Menambahkan status verifikasi, catatan pemeriksa, tanggapan entitas, kesimpulan, dan aktor pemeriksa.
- Menambahkan unggah dan penyimpanan dokumen bukti berdasarkan SHA-256.
- Menambahkan deduplikasi bukti, pemeriksaan integritas file, dan riwayat aktivitas kasus.
- Menambahkan delapan pengujian regresi untuk register, status, bukti, dan integritas.
- Mendokumentasikan batasan prototipe lokal dan makna SHA-256.

## 1.4.0 - Vendor Relationship Analysis

- Menambahkan analisis relasi vendor berdasarkan NPWP, nomor rekening, dan alamat yang sama.
- Menambahkan visualisasi graf interaktif dan ekspor register relasi.
- Menyamarkan nilai NPWP dan rekening pada tampilan hasil.
- Membedakan indikator kuat (NPWP/rekening) dan indikator rendah (alamat).
- Mengecualikan vendor nonaktif dan vendor yang terdaftar setelah tanggal posisi pemeriksaan.
- Menambahkan enam pengujian regresi khusus relasi vendor.

## 1.3.0 - Dashboard interaktif

- Menambahkan dashboard Streamlit untuk ringkasan prosedur, pengecualian, tingkat risiko, kualitas data, dan register bukti.
- Menambahkan filter pengecualian dan ekspor CSV.
- Mendukung dataset contoh, dataset kualitas data, serta unggahan CSV.
- Menjadikan Streamlit dan pandas dependensi opsional agar CLI tetap ringan.

## v1.2.0 - 2026-12-08
- Baris dengan paket_id duplikat, vendor_id duplikat, atau referensi vendor ambigu dikarantina dari analitik.
- Seluruh prosedur membatasi kontrak berdasarkan tanggal posisi pemeriksaan; uji pembayaran juga membatasi tanggal bayar.
- P-02/P-03 menggunakan status pembayaran dan nilai dibayar; ekspor lama tetap didukung dengan inferensi status terbatas dari tanggal_bayar.
- P-04 mendukung pengujian lintas-vendor bila RUP ID yang sama tersedia.
- Ekspor kertas kerja CSV menetralkan sel yang berpotensi menjalankan formula spreadsheet.
- Konfigurasi bawaan dipaketkan dan dibaca melalui importlib.resources; CLI terinstal dapat dijalankan dari direktori lain.
- CI membangun wheel dan menguji CLI terinstal di luar direktori repositori.
- Dataset contoh diperbarui dengan status pembayaran, nilai dibayar, RUP ID opsional, dan tanggal bayar yang tidak melewati tanggal posisi.
- 28 unit test, termasuk karantina kunci duplikat, cutoff, status pembayaran, formula injection, dan RUP ID lintas-vendor.

## v1.1.0 - 2026-12-08
- P-03 memakai tanggal pembayaran (tanggal kontrak sebagai pengganti bila tidak tersedia).
- P-04 mencatat kemiripan deskripsi paket sebagai indikator penguat (perhatian khusus) tanpa membuang paket berdeskripsi berbeda.
- P-07 menampilkan NPWP dan nomor rekening secara tersamar (empat digit terakhir).
- P-08 menampilkan porsi nilai sebagai informasi tambahan.
- Laporan memisahkan tahap hasil analitik, exception, verifikasi, dan temuan; rumusan di laporan diberi status temuan sementara.
- Kertas kerja menambah kolom perhatian_khusus, status_verifikasi, hasil_verifikasi, dan kesimpulan_pemeriksa.
- Generator memastikan nilai paket yang disisipkan tidak bertabrakan; diuji pada 600 seed.
- 22 unit test, termasuk uji end-to-end CLI.

## v1.0.0 - 2026-12-08

### Pengujian
- Delapan uji analitik pengadaan (P-01 s.d. P-08): Benford per unit, invoice ganda, nilai dan vendor sama, pemecahan paket, nilai tepat di bawah batas, pengadaan langsung melebihi batas, vendor berbagi identitas, dan konsentrasi vendor.

### Kualitas data dan bukti
- Register bukti SHA-256, validasi kolom wajib, kunci unik, format tanggal, nilai, referensi vendor, dan jenis paket.
- Pengecualian yang terdampak isu kualitas data ditandai **perlu verifikasi**.

### Pelaporan
- Laporan Markdown/HTML berformat Kondisi–Kriteria–Sebab–Akibat–Rekomendasi, matriks prosedur, dan dasar penilaian risiko dari config.
- Kertas kerja CSV dengan kolom tanggapan entitas dan status tindak lanjut.

### Kualitas kode
- Validasi config di awal dengan pesan error yang jelas.
- 16 unit test, termasuk ground truth pada 5 seed dan dataset demo isu kualitas data.
- Lint dan format dengan ruff; tes otomatis melalui GitHub Actions.

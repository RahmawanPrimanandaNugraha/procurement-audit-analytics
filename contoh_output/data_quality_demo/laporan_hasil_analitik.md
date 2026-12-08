# Laporan Hasil Analitik Audit Pengadaan

**Entitas:** Dinas Contoh Kabupaten Fiktif (data sintetis)  
**Posisi data:** 30 November 2026  
**Tanggal pengujian:** 08-12-2026 02:26  

> Dokumen ini adalah simulasi untuk keperluan portofolio. Seluruh data bersifat sintetis/fiktif.

## 1. Ringkasan Hasil

Dari 8 pengujian, **8 pengujian** menghasilkan pengecualian dengan total **40 pengecualian**.

| ID | Pengujian | Risiko | Populasi | Pengecualian | Hasil |
|---|---|---|---:|---:|---|
| P-01 | Nilai paket pengadaan pada setiap unit kerja tidak menunjukkan indikasi rekayasa angka. | Sedang | 6 | 1 | **Perlu ditelusuri** |
| P-02 | Setiap invoice vendor hanya dibayar satu kali. | Tinggi | 720 | 6 | **Perlu ditelusuri** (1 perlu verifikasi) |
| P-03 | Tidak ada pembayaran ganda yang disamarkan dengan nomor invoice berbeda. | Sedang | 720 | 6 | **Perlu ditelusuri** |
| P-04 | Paket pengadaan tidak dipecah untuk menghindari metode pengadaan yang lebih ketat. | Tinggi | 450 | 11 | **Perlu ditelusuri** |
| P-05 | Nilai paket tidak diatur agar berada tepat di bawah batas pengadaan langsung. | Sedang | 450 | 6 | **Perlu ditelusuri** (1 perlu verifikasi) |
| P-06 | Pengadaan langsung hanya dipakai untuk paket dalam batas nilai yang ditetapkan. | Tinggi | 450 | 3 | **Perlu ditelusuri** |
| P-07 | Setiap vendor memiliki identitas yang berbeda dan dapat ditelusuri. | Tinggi | 60 | 6 | **Perlu ditelusuri** |
| P-08 | Pengadaan langsung tidak terkonsentrasi pada satu vendor tanpa alasan yang jelas. | Sedang | 248 | 1 | **Perlu ditelusuri** |

> **Perhatian:** terdapat 2 isu kualitas data (lihat bagian 6). 2 pengecualian ditandai *perlu verifikasi*.

## 2. Ruang Lingkup dan Metodologi

Pengujian dilakukan secara *data-driven* atas data ekspor yang diterima dari entitas, tanpa akses langsung ke sistem. Prosedur:

1. Mencatat integritas file bukti dengan hash SHA-256.
2. Memvalidasi kualitas data (kolom wajib, kunci unik, tanggal, nilai, referensi vendor).
3. Menjalankan analitik atas nilai, vendor, dan waktu paket pengadaan.
4. Menyusun pengecualian ke dalam kertas kerja dan merumuskan temuan.

**Tahapan dari analitik ke temuan:**

| Tahap | Isi | Status pada dokumen ini |
|---|---|---|
| 1. Hasil analitik | Hasil hitung tool atas data | Selesai |
| 2. Exception | Data yang menyimpang dari harapan pengujian | Selesai (bagian 5, rincian pengecualian) |
| 3. Verifikasi | Penelusuran ke dokumen sumber dan tanggapan entitas | Belum dilakukan (kolom kertas kerja kosong) |
| 4. Temuan | Kesimpulan pemeriksa setelah verifikasi | Belum; rumusan di bagian 5 bersifat sementara |

**Register bukti:**

| File | Jumlah baris | Ukuran (byte) | SHA-256 |
|---|---:|---:|---|
| vendor_master.csv | 60 | 6504 | `91d0049552e96109c31418800c60d9610e4e4c8cd8abef27fff8437c8fb32094` |
| pengadaan.csv | 720 | 112772 | `9e8d443b8ac2ea124885c62ddd3c02e3ac0d21017d1f9445870821e47f3a9937` |

**Parameter pengujian:** batas PL Barang/Jasa Lainnya 200.000.000; batas PL Konstruksi 400.000.000; batas PL Konsultansi 100.000.000.

## 3. Matriks Prosedur Pengujian

| ID | Tujuan | Populasi | Prosedur | Hasil yang diharapkan | Bukti utama |
|---|---|---|---|---|---|
| P-01 | Nilai paket pengadaan pada setiap unit kerja tidak menunjukkan indikasi rekayasa angka. | Paket dengan nilai valid, dikelompokkan per unit kerja (minimal 100 paket per unit) | Hitung proporsi digit pertama nilai paket per unit kerja, bandingkan dengan distribusi Benford memakai Mean Absolute Deviation (MAD); unit dengan MAD di atas 0.015 dilaporkan. | Distribusi digit pertama sesuai Hukum Benford atau penyimpangannya dapat dijelaskan. | pengadaan.csv |
| P-02 | Setiap invoice vendor hanya dibayar satu kali. | Paket dengan nomor invoice terisi | Kelompokkan paket per vendor dan nomor invoice; laporkan kelompok dengan lebih dari satu paket. | Tidak ada nomor invoice yang sama pada paket berbeda untuk vendor yang sama. | pengadaan.csv |
| P-03 | Tidak ada pembayaran ganda yang disamarkan dengan nomor invoice berbeda. | Paket dengan nilai valid dan tanggal pembayaran atau tanggal kontrak | Kelompokkan per vendor dan nilai; laporkan pasangan dengan nomor invoice berbeda dan selisih tanggal pembayaran (tanggal kontrak bila tanggal pembayaran tidak tersedia) paling lama 14 hari. | Tidak ada dua paket bernilai sama untuk vendor yang sama dalam jangka pendek tanpa alasan yang jelas. | pengadaan.csv |
| P-04 | Paket pengadaan tidak dipecah untuk menghindari metode pengadaan yang lebih ketat. | Paket pengadaan langsung dengan nilai valid | Kelompokkan paket PL per unit kerja, vendor, dan jenis; jika dua paket atau lebih dalam 30 hari berjumlah di atas batas nilai PL, laporkan seluruh paket dalam kelompok itu. Kemiripan deskripsi paket (Jaccard minimal 0.6) dicatat sebagai indikator penguat dan ditandai perhatian khusus; paket dengan deskripsi berbeda tetap dilaporkan. | Total paket sejenis untuk vendor yang sama dalam waktu berdekatan tidak melampaui batas pengadaan langsung. | pengadaan.csv; config/audit_config.json |
| P-05 | Nilai paket tidak diatur agar berada tepat di bawah batas pengadaan langsung. | Paket pengadaan langsung dengan nilai valid | Laporkan paket PL dengan nilai antara 0.9 kali batas dan batas nilai per jenis. | Nilai paket PL tersebar wajar dan tidak menggerombol tepat di bawah batas. | pengadaan.csv; config/audit_config.json |
| P-06 | Pengadaan langsung hanya dipakai untuk paket dalam batas nilai yang ditetapkan. | Paket pengadaan langsung dengan nilai valid | Bandingkan nilai paket PL dengan batas per jenis pada config. | Tidak ada paket PL yang nilainya melebihi batas. | pengadaan.csv; config/audit_config.json |
| P-07 | Setiap vendor memiliki identitas yang berbeda dan dapat ditelusuri. | Vendor pada vendor master | Normalisasi NPWP, nomor rekening, dan alamat; laporkan vendor berbeda yang berbagi nilai yang sama. | Tidak ada dua vendor yang berbagi NPWP, nomor rekening, atau alamat. | vendor_master.csv |
| P-08 | Pengadaan langsung tidak terkonsentrasi pada satu vendor tanpa alasan yang jelas. | Paket pengadaan langsung dengan nilai valid, per unit kerja | Hitung porsi paket PL per vendor pada setiap unit kerja; laporkan vendor dengan minimal 10 paket dan porsi minimal 30%. | Paket PL tersebar pada beberapa vendor. | pengadaan.csv |

## 4. Dasar Penilaian Risiko

Penilaian risiko menggunakan Likelihood × Impact skala 1–3 dengan mapping dari config. Ini metodologi simulasi portofolio, bukan pengganti penetapan risiko dalam pemeriksaan nyata.

| ID | Likelihood | Impact | Skor | Risiko | Dasar penilaian |
|---|---:|---:|---:|---|---|
| P-01 | 2 | 2 | 4 | Sedang | Penyimpangan distribusi digit hanya indikator statistik; perlu ditelusuri ke dokumen sumber sebelum disimpulkan. |
| P-02 | 2 | 3 | 6 | Tinggi | Invoice yang sama dibayar lebih dari sekali dapat menyebabkan pembayaran ganda dan kerugian keuangan. |
| P-03 | 2 | 2 | 4 | Sedang | Nilai yang sama pada vendor yang sama dengan nomor invoice berbeda dapat mengindikasikan pembayaran ganda yang disamarkan. |
| P-04 | 2 | 3 | 6 | Tinggi | Pemecahan paket dapat menghindari tender dan membatasi persaingan usaha yang sehat. |
| P-05 | 2 | 2 | 4 | Sedang | Nilai yang menggerombol tepat di bawah ambang dapat mengindikasikan pengaturan nilai untuk menghindari metode pengadaan yang lebih ketat. |
| P-06 | 3 | 2 | 6 | Tinggi | Pengadaan langsung di atas batas nilai merupakan pelanggaran langsung terhadap ketentuan metode pengadaan. |
| P-07 | 2 | 3 | 6 | Tinggi | Vendor yang berbagi identitas dapat mengindikasikan perusahaan boneka atau persekongkolan dalam pengadaan. |
| P-08 | 2 | 2 | 4 | Sedang | Konsentrasi pengadaan langsung pada satu vendor dapat mengindikasikan penunjukan yang tidak kompetitif. |

## 5. Temuan Sementara

### 5.1 [P-02] Nomor invoice yang sama muncul pada lebih dari satu paket

**Tingkat risiko:** Tinggi  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 720 paket dengan nomor invoice terisi per 30 November 2026 menunjukkan 6 paket (0,8%) menyimpang dari harapan pengujian: setiap invoice vendor hanya dibayar satu kali. Sebanyak 1 pengecualian (PKT-0433) kemungkinan dipengaruhi isu kualitas data, sehingga perlu diverifikasi kepada entitas sebelum disimpulkan.

**Kriteria**

- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa pencatatan yang akurat dan tepat waktu serta reviu atas transaksi.
- Prinsip pengelolaan keuangan negara yang tertib, efisien, dan bertanggung jawab.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Tidak ada pengecekan nomor invoice sebelum pembayaran diproses.
- Invoice yang sama diajukan ulang melalui paket atau unit yang berbeda.

**Akibat**

Pembayaran ganda menyebabkan kerugian keuangan negara dan sulit terdeteksi tanpa analisis data.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Memverifikasi dan menarik kembali pembayaran ganda yang terbukti.
2. Menerapkan validasi otomatis yang menolak nomor invoice yang sudah pernah dibayar untuk vendor yang sama.

**Traceability pengujian**

- Bukti utama: pengadaan.csv
- Prosedur: Kelompokkan paket per vendor dan nomor invoice; laporkan kelompok dengan lebih dari satu paket.
- Hasil yang diharapkan: Tidak ada nomor invoice yang sama pada paket berbeda untuk vendor yang sama.
- Exception yang dihasilkan: 6

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `PKT-0113` | PT Bumi Utama | Perencanaan | Invoice INV/0001/00268 muncul pada 2 paket (PKT-0113, PKT-0136); nilai Rp5.464.000 |
| 2 | `PKT-0136` | PT Bumi Utama | Perencanaan | Invoice INV/0001/00268 muncul pada 2 paket (PKT-0113, PKT-0136); nilai Rp5.464.000 |
| 3 | `PKT-0408` | PT Bumi Persada | Keuangan | Invoice INV/0045/00361 muncul pada 2 paket (PKT-0408, PKT-0433); nilai Rp205.353.000 |
| 4 | `PKT-0433` | PT Bumi Persada | Keuangan | Invoice INV/0045/00361 muncul pada 2 paket (PKT-0408, PKT-0433); nilai Rp205.353.000<br>⚠ *Perlu verifikasi: data terkait memiliki isu kualitas data (Format tanggal); hasil uji dapat terpengaruh* |
| 5 | `PKT-0679` | PT Bumi Persada | Teknologi Informasi | Invoice INV/0045/00530 muncul pada 2 paket (PKT-0679, PKT-0702); nilai Rp273.842.000 |
| 6 | `PKT-0702` | PT Bumi Persada | Teknologi Informasi | Invoice INV/0045/00530 muncul pada 2 paket (PKT-0679, PKT-0702); nilai Rp273.842.000 |

### 5.2 [P-04] Indikasi pemecahan paket pengadaan langsung

**Tingkat risiko:** Tinggi  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 450 paket pengadaan langsung dengan nilai valid per 30 November 2026 menunjukkan 11 paket (2,4%) menyimpang dari harapan pengujian: paket pengadaan tidak dipecah untuk menghindari metode pengadaan yang lebih ketat. Sebanyak 11 paket memiliki deskripsi yang mirip dengan paket lain dalam kelompoknya sehingga ditandai perhatian khusus (indikator penguat).

**Kriteria**

- Perpres Nomor 16 Tahun 2018 tentang Pengadaan Barang/Jasa Pemerintah sebagaimana telah diubah terakhir dengan Perpres Nomor 46 Tahun 2025: larangan memecah pengadaan menjadi beberapa paket dengan maksud menghindari tender atau seleksi (nomor pasal dan nominal batas perlu diverifikasi ke teks resmi terbaru sebelum dipakai sebagai kriteria).
- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa reviu atas kinerja dan pemisahan fungsi.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Perencanaan kebutuhan tidak dikonsolidasikan sehingga kebutuhan yang sama diadakan berulang.
- Paket sengaja dipecah agar nilainya berada di bawah batas pengadaan langsung.

**Akibat**

Pemecahan paket menghindari tender, mengurangi persaingan, dan dapat merugikan keuangan negara karena harga tidak diuji pasar.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Meminta dokumen perencanaan dan alasan pemisahan paket pada kelompok yang dilaporkan.
2. Mengonsolidasikan perencanaan kebutuhan dan memantau akumulasi nilai per vendor setiap bulan.

**Catatan interpretasi:** Pemecahan paket tidak selalu disengaja. Kebutuhan yang berbeda untuk vendor yang sama bisa sah; hasil perlu dikonfirmasi.

**Traceability pengujian**

- Bukti utama: pengadaan.csv; config/audit_config.json
- Prosedur: Kelompokkan paket PL per unit kerja, vendor, dan jenis; jika dua paket atau lebih dalam 30 hari berjumlah di atas batas nilai PL, laporkan seluruh paket dalam kelompok itu. Kemiripan deskripsi paket (Jaccard minimal 0.6) dicatat sebagai indikator penguat dan ditandai perhatian khusus; paket dengan deskripsi berbeda tetap dilaporkan.
- Hasil yang diharapkan: Total paket sejenis untuk vendor yang sama dalam waktu berdekatan tidak melampaui batas pengadaan langsung.
- Exception yang dihasilkan: 11

**Rincian pengecualian**

Teks tebal menandai paket dengan deskripsi mirip (perhatian khusus).

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `PKT-0015` | CV Graha Sejahtera | Teknologi Informasi | **3 paket PL (Konsultansi) ke vendor yang sama dalam 30 hari berjumlah Rp167.260.000, melebihi batas Rp100.000.000; nilai paket ini Rp53.894.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 2 | `PKT-0020` | CV Graha Sejahtera | Teknologi Informasi | **3 paket PL (Konsultansi) ke vendor yang sama dalam 30 hari berjumlah Rp167.260.000, melebihi batas Rp100.000.000; nilai paket ini Rp59.295.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 3 | `PKT-0030` | CV Graha Sejahtera | Teknologi Informasi | **3 paket PL (Konsultansi) ke vendor yang sama dalam 30 hari berjumlah Rp167.260.000, melebihi batas Rp100.000.000; nilai paket ini Rp54.071.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 4 | `PKT-0103` | PT Mitra Abadi | Perencanaan | **4 paket PL (Barang/Jasa Lainnya) ke vendor yang sama dalam 30 hari berjumlah Rp251.715.000, melebihi batas Rp200.000.000; nilai paket ini Rp67.696.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 5 | `PKT-0114` | PT Mitra Abadi | Perencanaan | **4 paket PL (Barang/Jasa Lainnya) ke vendor yang sama dalam 30 hari berjumlah Rp251.715.000, melebihi batas Rp200.000.000; nilai paket ini Rp61.831.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 6 | `PKT-0120` | PT Mitra Abadi | Perencanaan | **4 paket PL (Barang/Jasa Lainnya) ke vendor yang sama dalam 30 hari berjumlah Rp251.715.000, melebihi batas Rp200.000.000; nilai paket ini Rp60.909.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 7 | `PKT-0121` | PT Mitra Abadi | Perencanaan | **4 paket PL (Barang/Jasa Lainnya) ke vendor yang sama dalam 30 hari berjumlah Rp251.715.000, melebihi batas Rp200.000.000; nilai paket ini Rp61.279.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 8 | `PKT-0506` | CV Daya Sentosa | Sarana dan Prasarana | **4 paket PL (Konstruksi) ke vendor yang sama dalam 30 hari berjumlah Rp599.922.000, melebihi batas Rp400.000.000; nilai paket ini Rp150.278.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 9 | `PKT-0517` | CV Daya Sentosa | Sarana dan Prasarana | **4 paket PL (Konstruksi) ke vendor yang sama dalam 30 hari berjumlah Rp599.922.000, melebihi batas Rp400.000.000; nilai paket ini Rp138.142.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 10 | `PKT-0518` | CV Daya Sentosa | Sarana dan Prasarana | **4 paket PL (Konstruksi) ke vendor yang sama dalam 30 hari berjumlah Rp599.922.000, melebihi batas Rp400.000.000; nilai paket ini Rp152.707.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |
| 11 | `PKT-0523` | CV Daya Sentosa | Sarana dan Prasarana | **4 paket PL (Konstruksi) ke vendor yang sama dalam 30 hari berjumlah Rp599.922.000, melebihi batas Rp400.000.000; nilai paket ini Rp158.795.000; deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)** |

### 5.3 [P-06] Pengadaan langsung melebihi batas nilai

**Tingkat risiko:** Tinggi  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 450 paket pengadaan langsung dengan nilai valid per 30 November 2026 menunjukkan 3 paket (0,7%) menyimpang dari harapan pengujian: pengadaan langsung hanya dipakai untuk paket dalam batas nilai yang ditetapkan.

**Kriteria**

- Perpres Nomor 16 Tahun 2018 tentang Pengadaan Barang/Jasa Pemerintah sebagaimana telah diubah terakhir dengan Perpres Nomor 46 Tahun 2025: batas nilai pengadaan langsung (nomor pasal dan nominal batas perlu diverifikasi ke teks resmi terbaru sebelum dipakai sebagai kriteria).

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Pemilihan metode tidak diverifikasi terhadap nilai paket.
- Metode yang tercatat pada data tidak sesuai dengan metode yang sebenarnya digunakan.

**Akibat**

Paket bernilai besar tidak melalui kompetisi sehingga harga tidak teruji dan risiko penyimpangan meningkat.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Menelusuri dokumen pemilihan penyedia pada paket yang dilaporkan dan mengoreksi pencatatan metode bila salah.
2. Menambahkan validasi nilai terhadap metode pada sistem pencatatan.

**Traceability pengujian**

- Bukti utama: pengadaan.csv; config/audit_config.json
- Prosedur: Bandingkan nilai paket PL dengan batas per jenis pada config.
- Hasil yang diharapkan: Tidak ada paket PL yang nilainya melebihi batas.
- Exception yang dihasilkan: 3

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `PKT-0074` | PT Bumi Sentosa | Sarana dan Prasarana | Nilai Rp158.991.000 melebihi batas Rp100.000.000 untuk Konsultansi (selisih Rp58.991.000) |
| 2 | `PKT-0126` | PT Sinar Lestari | Perencanaan | Nilai Rp231.151.000 melebihi batas Rp200.000.000 untuk Barang/Jasa Lainnya (selisih Rp31.151.000) |
| 3 | `PKT-0171` | PT Cipta Jaya | Sarana dan Prasarana | Nilai Rp578.539.000 melebihi batas Rp400.000.000 untuk Konstruksi (selisih Rp178.539.000) |

### 5.4 [P-07] Vendor berbeda dengan identitas yang sama

**Tingkat risiko:** Tinggi  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 60 vendor pada vendor master per 30 November 2026 menunjukkan 6 vendor (10,0%) menyimpang dari harapan pengujian: setiap vendor memiliki identitas yang berbeda dan dapat ditelusuri.

**Kriteria**

- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa pembatasan akses dan pencatatan yang akurat.
- Perpres Nomor 16 Tahun 2018 tentang Pengadaan Barang/Jasa Pemerintah sebagaimana telah diubah terakhir dengan Perpres Nomor 46 Tahun 2025: larangan persekongkolan dan benturan kepentingan dalam pengadaan (nomor pasal dan nominal batas perlu diverifikasi ke teks resmi terbaru sebelum dipakai sebagai kriteria).

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Verifikasi identitas penyedia tidak mencakup pengecekan duplikasi atribut.
- Vendor satu grup usaha yang sah menggunakan alamat atau rekening bersama.

**Akibat**

Vendor boneka atau afiliasi dapat dipakai untuk memecah paket atau menciptakan persaingan semu.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Memverifikasi hubungan kepemilikan dan pengurus vendor yang dilaporkan.
2. Menambahkan pengecekan duplikasi NPWP, rekening, dan alamat pada proses registrasi penyedia.

**Catatan interpretasi:** Alamat yang sama dapat sah (gedung perkantoran atau satu grup usaha); NPWP atau rekening yang sama lebih kuat sebagai indikator.

**Traceability pengujian**

- Bukti utama: vendor_master.csv
- Prosedur: Normalisasi NPWP, nomor rekening, dan alamat; laporkan vendor berbeda yang berbagi nilai yang sama.
- Hasil yang diharapkan: Tidak ada dua vendor yang berbagi NPWP, nomor rekening, atau alamat.
- Exception yang dihasilkan: 6

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `VND-0017` | PT Graha Persada | - | nomor rekening (***8467) sama dengan VND-0026 |
| 2 | `VND-0026` | CV Tirta Jaya | - | nomor rekening (***8467) sama dengan VND-0017 |
| 3 | `VND-0030` | CV Prima Lestari | - | NPWP (***2221) sama dengan VND-0043 |
| 4 | `VND-0033` | CV Adhi Mandiri | - | alamat sama dengan VND-0040 |
| 5 | `VND-0040` | PT Nusa Sejahtera | - | alamat sama dengan VND-0033 |
| 6 | `VND-0043` | PT Mitra Sejahtera | - | NPWP (***2221) sama dengan VND-0030 |

### 5.5 [P-01] Distribusi digit pertama nilai paket menyimpang dari Hukum Benford

**Tingkat risiko:** Sedang  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 6 unit kerja dengan jumlah paket memenuhi syarat uji per 30 November 2026 menunjukkan 1 unit kerja (16,7%) menyimpang dari harapan pengujian: nilai paket pengadaan pada setiap unit kerja tidak menunjukkan indikasi rekayasa angka.

**Kriteria**

- Nigrini, M. J. (2012), Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection - batas MAD untuk uji digit pertama.
- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa pencatatan yang akurat dan tepat waktu atas transaksi.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Nilai paket ditetapkan atau disesuaikan agar berada di bawah ambang tertentu.
- Nilai disusun dari dokumen yang tidak berasal dari transaksi nyata.
- Karakteristik data yang memang tidak sesuai dengan asumsi Benford (misalnya rentang nilai sempit atau tarif tetap).

**Akibat**

Nilai yang direkayasa dapat menyembunyikan pengeluaran fiktif, pemecahan paket, atau pembayaran yang tidak sesuai kontrak.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Menelusuri paket pada unit kerja yang dilaporkan ke dokumen sumber (kontrak, BAST, dan bukti bayar).
2. Meminta penjelasan atas pola nilai yang dominan pada unit kerja tersebut.

**Catatan interpretasi:** Hukum Benford adalah indikator statistik, bukan bukti kecurangan. Uji ini cocok untuk data yang mencakup beberapa orde besaran dan tidak dibatasi ambang buatan; hasilnya harus ditelusuri ke dokumen sumber.

**Traceability pengujian**

- Bukti utama: pengadaan.csv
- Prosedur: Hitung proporsi digit pertama nilai paket per unit kerja, bandingkan dengan distribusi Benford memakai Mean Absolute Deviation (MAD); unit dengan MAD di atas 0.015 dilaporkan.
- Hasil yang diharapkan: Distribusi digit pertama sesuai Hukum Benford atau penyimpangannya dapat dijelaskan.
- Exception yang dihasilkan: 1

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `Umum dan Kepegawaian` | Umum dan Kepegawaian | Umum dan Kepegawaian | 120 paket; MAD 0.0560 (batas 0.015); selisih terbesar pada digit 1: teramati 11.7% vs harapan 30.1% |

### 5.6 [P-03] Nilai dan vendor sama dengan nomor invoice berbeda dalam waktu berdekatan

**Tingkat risiko:** Sedang  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 720 paket dengan nilai valid dan tanggal pembayaran atau kontrak per 30 November 2026 menunjukkan 6 paket (0,8%) menyimpang dari harapan pengujian: tidak ada pembayaran ganda yang disamarkan dengan nomor invoice berbeda.

**Kriteria**

- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa reviu atas transaksi.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Pembayaran diajukan ulang dengan nomor invoice yang diubah.
- Kemungkinan pesanan berulang yang sah (misalnya langganan atau pembelian rutin dengan nilai tetap).

**Akibat**

Pembayaran ganda yang disamarkan menyebabkan kerugian keuangan negara.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Mengonfirmasi kepada pengelola paket apakah kedua paket merupakan transaksi yang berbeda dan terdokumentasi.
2. Menambahkan pengecekan kombinasi vendor, nilai, dan tanggal pada proses pembayaran.

**Catatan interpretasi:** Nilai yang sama dapat sah, misalnya pembelian rutin dengan harga tetap. Pengecualian harus dikonfirmasi.

**Traceability pengujian**

- Bukti utama: pengadaan.csv
- Prosedur: Kelompokkan per vendor dan nilai; laporkan pasangan dengan nomor invoice berbeda dan selisih tanggal pembayaran (tanggal kontrak bila tanggal pembayaran tidak tersedia) paling lama 14 hari.
- Hasil yang diharapkan: Tidak ada dua paket bernilai sama untuk vendor yang sama dalam jangka pendek tanpa alasan yang jelas.
- Exception yang dihasilkan: 6

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `PKT-0062` | CV Daya Persada | Perencanaan | Nilai Rp13.725.000 sama dengan PKT-0072 (invoice INV/0022/00743, selisih tanggal pembayaran 8 hari) pada vendor yang sama |
| 2 | `PKT-0072` | CV Daya Persada | Perencanaan | Nilai Rp13.725.000 sama dengan PKT-0062 (invoice INV/0022/00287, selisih tanggal pembayaran 8 hari) pada vendor yang sama |
| 3 | `PKT-0241` | CV Adhi Jaya | Keuangan | Nilai Rp244.062.000 sama dengan PKT-0250 (invoice INV/0007/00741, selisih tanggal pembayaran 3 hari) pada vendor yang sama |
| 4 | `PKT-0250` | CV Adhi Jaya | Keuangan | Nilai Rp244.062.000 sama dengan PKT-0241 (invoice INV/0007/00399, selisih tanggal pembayaran 3 hari) pada vendor yang sama |
| 5 | `PKT-0272` | CV Mitra Persada | Sekretariat | Nilai Rp307.256.000 sama dengan PKT-0289 (invoice INV/0015/00742, selisih tanggal pembayaran 2 hari) pada vendor yang sama |
| 6 | `PKT-0289` | CV Mitra Persada | Sekretariat | Nilai Rp307.256.000 sama dengan PKT-0272 (invoice INV/0015/00095, selisih tanggal pembayaran 2 hari) pada vendor yang sama |

### 5.7 [P-05] Nilai pengadaan langsung tepat di bawah batas

**Tingkat risiko:** Sedang  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 450 paket pengadaan langsung dengan nilai valid per 30 November 2026 menunjukkan 6 paket (1,3%) menyimpang dari harapan pengujian: nilai paket tidak diatur agar berada tepat di bawah batas pengadaan langsung. Sebanyak 1 pengecualian (PKT-0654) kemungkinan dipengaruhi isu kualitas data, sehingga perlu diverifikasi kepada entitas sebelum disimpulkan.

**Kriteria**

- Perpres Nomor 16 Tahun 2018 tentang Pengadaan Barang/Jasa Pemerintah sebagaimana telah diubah terakhir dengan Perpres Nomor 46 Tahun 2025: batas nilai pengadaan langsung (nomor pasal dan nominal batas perlu diverifikasi ke teks resmi terbaru sebelum dipakai sebagai kriteria).

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Harga perkiraan atau penawaran disesuaikan agar tetap memenuhi syarat pengadaan langsung.
- Nilai kebutuhan memang mendekati batas tanpa maksud menghindari metode lain.

**Akibat**

Pengaturan nilai agar lolos dari batas dapat menghindari tender dan mengurangi persaingan.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Meminta rincian harga perkiraan sendiri (HPS) dan dasar penetapannya pada paket yang dilaporkan.
2. Membandingkan penawaran dengan harga pasar atau e-katalog.

**Catatan interpretasi:** Satu paket di dekat batas belum tentu menyimpang. Perhatian khusus diberikan bila banyak paket mengelompok.

**Traceability pengujian**

- Bukti utama: pengadaan.csv; config/audit_config.json
- Prosedur: Laporkan paket PL dengan nilai antara 0.9 kali batas dan batas nilai per jenis.
- Hasil yang diharapkan: Nilai paket PL tersebar wajar dan tidak menggerombol tepat di bawah batas.
- Exception yang dihasilkan: 6

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `PKT-0047` | PT Cipta Jaya | Sarana dan Prasarana | Nilai Rp96.477.000 (96.5% dari batas Rp100.000.000 untuk Konsultansi) |
| 2 | `PKT-0464` | PT Karya Abadi | Teknologi Informasi | Nilai Rp194.628.000 (97.3% dari batas Rp200.000.000 untuk Barang/Jasa Lainnya) |
| 3 | `PKT-0466` | PT Bumi Jaya | Keuangan | Nilai Rp98.855.000 (98.9% dari batas Rp100.000.000 untuk Konsultansi) |
| 4 | `PKT-0500` | CV Adhi Lestari | Sekretariat | Nilai Rp389.355.000 (97.3% dari batas Rp400.000.000 untuk Konstruksi) |
| 5 | `PKT-0654` | (vendor tidak ada di master) | Keuangan | Nilai Rp196.062.000 (98.0% dari batas Rp200.000.000 untuk Barang/Jasa Lainnya)<br>⚠ *Perlu verifikasi: data terkait memiliki isu kualitas data (Referensi vendor); hasil uji dapat terpengaruh* |
| 6 | `PKT-0672` | PT Bumi Sentosa | Teknologi Informasi | Nilai Rp192.808.000 (96.4% dari batas Rp200.000.000 untuk Barang/Jasa Lainnya) |

### 5.8 [P-08] Konsentrasi pengadaan langsung pada satu vendor

**Tingkat risiko:** Sedang  
**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)

**Kondisi**

Hasil pengujian atas 248 pasangan unit kerja dan vendor pada pengadaan langsung per 30 November 2026 menunjukkan 1 pasangan unit kerja dan vendor (0,4%) menyimpang dari harapan pengujian: pengadaan langsung tidak terkonsentrasi pada satu vendor tanpa alasan yang jelas.

**Kriteria**

- Perpres Nomor 16 Tahun 2018 tentang Pengadaan Barang/Jasa Pemerintah sebagaimana telah diubah terakhir dengan Perpres Nomor 46 Tahun 2025: prinsip persaingan sehat dan adil dalam pengadaan (nomor pasal dan nominal batas perlu diverifikasi ke teks resmi terbaru sebelum dipakai sebagai kriteria).
- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa pemisahan fungsi dan reviu atas kinerja.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Penunjukan vendor tidak dirotasi dan tidak dibandingkan dengan penyedia lain.
- Hanya sedikit vendor yang dapat memenuhi kebutuhan khusus unit tersebut.

**Akibat**

Konsentrasi pada satu vendor meningkatkan risiko harga tidak wajar, ketergantungan, dan persekongkolan.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Meminta justifikasi pemilihan vendor dan perbandingan harga pada paket yang dilaporkan.
2. Menetapkan rotasi atau pembandingan minimal tiga penyedia untuk paket sejenis.

**Traceability pengujian**

- Bukti utama: pengadaan.csv
- Prosedur: Hitung porsi paket PL per vendor pada setiap unit kerja; laporkan vendor dengan minimal 10 paket dan porsi minimal 30%.
- Hasil yang diharapkan: Paket PL tersebar pada beberapa vendor.
- Exception yang dihasilkan: 1

**Rincian pengecualian**

| No | Kunci | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `Sarana dan Prasarana / VND-0032` | CV Adhi Sejahtera | Sarana dan Prasarana | 34 dari 88 paket PL unit ini (39%), total Rp564.044.000 (17% dari nilai PL unit; porsi nilai bersifat informasi tambahan karena sangat dipengaruhi paket bernilai besar) |

## 6. Kualitas Data dan Integritas Bukti

Integritas file diperiksa dengan SHA-256. Validasi mencakup kolom wajib, kunci unik, format tanggal, nilai, dan referensi vendor.

| Severity | Dataset | Rule | Detail |
|---|---|---|---|
| Kritis | pengadaan.csv | Format tanggal | PKT-0433 (baris 434): tanggal_kontrak bernilai '2026-99-99' tidak valid; paket dikecualikan dari uji berbasis tanggal (P-03, P-04) |
| Kritis | pengadaan.csv | Referensi vendor | 1 paket memiliki vendor_id kosong, tidak ditemukan, atau ambigu pada vendor master: PKT-0654. Seluruh paket tersebut dikecualikan dari analitik. |

Paket dengan tanggal atau nilai tidak valid dikecualikan dari uji yang membutuhkannya, sehingga pengecualian pada paket tersebut dapat tidak terdeteksi.

## 7. Pengujian Tanpa Pengecualian

Seluruh pengujian menghasilkan pengecualian.

## 8. Batasan Pengujian

- Pengujian bergantung pada kelengkapan dan keakuratan data yang diserahkan entitas.
- Unsur sebab merupakan dugaan dan harus dikonfirmasi melalui permintaan keterangan.
- Hasil analitik adalah indikator yang harus ditelusuri ke dokumen sumber (kontrak, BAST, bukti bayar); tool ini tidak menyimpulkan adanya kecurangan.
- Batas nilai pengadaan langsung pada config perlu diverifikasi ke ketentuan yang berlaku pada tanggal kontrak.

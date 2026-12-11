# Procurement Audit Analytics: Analitik Pengujian Data Pengadaan

[![tests](https://github.com/RahmawanPrimanandaNugraha/procurement-audit-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/RahmawanPrimanandaNugraha/procurement-audit-analytics/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![CLI dependencies](https://img.shields.io/badge/CLI%20dependencies-none-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

Prototype alat bantu pemeriksaan **pengadaan barang/jasa** yang menjalankan delapan uji analitik atas data ekspor entitas (daftar paket pengadaan dan master vendor), lalu menyusun **draf rumusan** berformat Kondisi, Kriteria, Sebab, Akibat, dan Rekomendasi untuk ditinjau pemeriksa. Proyek ini pasangan dari [`itgc-access-audit-automation`](https://github.com/RahmawanPrimanandaNugraha/itgc-access-audit-automation): proyek itu menguji pengendalian sistem, proyek ini menguji data transaksinya.

> Seluruh data di repositori ini **sintetis/fiktif**. Tidak ada data milik organisasi mana pun.

**Sorotan**

- **Analitik sebagai alat bantu pemeriksaan, bukan penentu kecurangan.** Hasil dipisahkan menjadi exception, verifikasi, dan temuan; laporan menyebut tegas bahwa rumusan temuan masih sementara.
- **Divalidasi terhadap ground truth.** Anomali disisipkan oleh generator dan tidak dibaca tool; tes memeriksa false negative dan false positive pada banyak seed.
- **Sadar kualitas data.** Pengecualian yang terdampak data tidak valid ditandai *perlu verifikasi*, dan laporan menyebut apa yang mungkin terlewat.
- **Dapat ditelusuri.** Register bukti SHA-256, matriks prosedur, dan kertas kerja CSV dengan kolom verifikasi, tanggapan entitas, dan tindak lanjut.
- **CLI tanpa dependensi eksternal.** Dashboard memakai dependensi opsional; 46 unit test regresi, lint, dan CI.

**Lihat langsung hasilnya:** [`contoh_output/laporan_hasil_analitik.md`](contoh_output/laporan_hasil_analitik.md), [`kertas kerja PDF draf`](contoh_output/kertas_kerja_draf_demo.pdf), atau versi siap cetak [`laporan_hasil_analitik.html`](contoh_output/laporan_hasil_analitik.html).

![Ringkasan laporan hasil analitik](docs/img/laporan_ringkasan.png)

---

## Latar belakang

Dalam pemeriksaan, auditor sering menerima ribuan baris transaksi pengadaan. Memeriksa semuanya secara manual tidak mungkin, sehingga analitik data dipakai untuk **mempersempit area yang perlu ditelusuri ke dokumen sumber**. Proyek ini mensimulasikan alur tersebut:

```
Data ekspor entitas ──► Register bukti (SHA-256) ──► Validasi data ──► 8 uji analitik ──► Kertas kerja ──► Laporan temuan
(paket + master vendor)
```

## Uji yang dijalankan

| ID | Uji | Risiko |
|---|---|---|
| P-01 | Distribusi digit pertama nilai paket per unit kerja menyimpang dari Hukum Benford (MAD) | Sedang |
| P-02 | Nomor invoice yang sama muncul pada lebih dari satu paket (pembayaran ganda) | Tinggi |
| P-03 | Vendor dan nilai sama, nomor invoice berbeda, tanggal bayar dalam 14 hari (pembayaran ganda tersamar) | Sedang |
| P-04 | Pemecahan paket: beberapa paket PL ke vendor yang sama dalam 30 hari berjumlah di atas batas; deskripsi paket yang mirip menjadi indikator penguat; RUP ID yang sama mendukung pengujian lintas-vendor | Tinggi |
| P-05 | Nilai paket PL tepat di bawah batas (90–100% dari batas) | Sedang |
| P-06 | Paket PL dengan nilai melebihi batas | Tinggi |
| P-07 | Vendor berbeda dengan NPWP, nomor rekening, atau alamat yang sama (NPWP dan rekening ditampilkan tersamar) | Tinggi |
| P-08 | Satu vendor menguasai ≥30% paket PL pada satu unit (minimal 10 paket) | Sedang |

Batas nilai pengadaan langsung (PL), jendela waktu, dan ambang uji diatur di [`config/audit_config.json`](config/audit_config.json). **Verifikasi nominal batas ke ketentuan yang berlaku pada tanggal kontrak** sebelum dipakai sebagai kriteria; nomor pasal sengaja tidak dikutip di laporan karena harus dicocokkan dengan teks resmi terbaru.

## Rujukan ketentuan

Kriteria dalam katalog adalah referensi awal untuk simulasi, bukan tafsir hukum resmi. Sebelum memakai hasil sebagai dasar pemeriksaan, cocokkan judul, perubahan terakhir, masa berlaku, pasal, dan batas nilai dengan tanggal kontrak. Portal pencarian resmi yang dapat digunakan:

- [JDIH LKPP](https://jdih.lkpp.go.id/) untuk peraturan pengadaan barang/jasa.
- [Portal Peraturan BPK RI](https://peraturan.bpk.go.id/) untuk pencarian peraturan dan status perubahannya.

Lihat [`docs/LEGAL_REFERENCE_GUIDE.md`](docs/LEGAL_REFERENCE_GUIDE.md) untuk panduan verifikasi. Tautan di atas menuju portal pencarian, bukan tautan ke naskah pasal tertentu; aplikasi tidak mengklaim telah memverifikasi ketentuan terbaru secara otomatis.

## Cara membaca hasil

Laporan memisahkan empat tahap yang sering tercampur dalam analitik data:

| Tahap | Isi | Status di laporan |
|---|---|---|
| 1. Hasil analitik | Hasil hitung tool atas data | Selesai |
| 2. Exception | Data yang menyimpang dari harapan pengujian | Selesai |
| 3. Verifikasi | Penelusuran ke dokumen sumber dan tanggapan entitas | Diisi pemeriksa di kertas kerja |
| 4. Temuan | Kesimpulan pemeriksa setelah verifikasi | Rumusan di laporan bersifat sementara |

Tool berhenti di tahap 2. Kolom `status_verifikasi`, `hasil_verifikasi`, `tanggapan_entitas`, `kesimpulan_pemeriksa`, dan `status_tindak_lanjut` pada kertas kerja sengaja dibiarkan kosong untuk diisi pemeriksa.

## Keputusan desain

- **Benford per unit kerja, bukan global.** Anomali sering terkonsentrasi pada satu unit; uji global mengencerkannya. Unit dengan kurang dari 100 paket tidak diuji karena MAD tidak stabil.
- **P-02/P-03 memakai status dan tanggal pembayaran.** Hanya transaksi berstatus lunas/dibayar dengan tanggal pembayaran pada atau sebelum tanggal posisi yang masuk populasi. Ekspor lama tanpa kolom status tetap didukung dengan inferensi terbatas: tanggal_bayar terisi dianggap lunas. Untuk penggunaan nyata, status harus berasal dari sumber pembayaran resmi.
- **P-04 mendukung pengujian lintas-vendor bila RUP ID tersedia.** Paket lintas-vendor hanya dikelompokkan bila unit, jenis, jendela waktu, dan RUP ID sama. Deskripsi yang mirip tetap indikator penguat untuk grup vendor yang sama, bukan bukti tunggal kebutuhan identik. Tanpa RUP ID, analisis lintas-vendor tidak dilakukan.
- **P-08 berbasis jumlah paket.** Porsi nilai hanya ditampilkan sebagai informasi, karena satu paket besar dapat membuat vendor tampak dominan tanpa pola apa pun.
- **Pengecualian tidak pernah disimpulkan sebagai kecurangan.** Setiap uji memuat catatan interpretasi tentang kasus sah yang dapat menghasilkan pola yang sama.


## Dashboard interaktif

Versi 1.3.0 menambahkan dashboard Streamlit sebagai antarmuka visual untuk hasil delapan prosedur analitik. Dashboard mendukung dataset contoh, dataset demonstrasi isu kualitas data, dan unggahan dua file CSV milik pengguna.

Dashboard menampilkan:
- Vendor Relationship Analysis untuk memetakan pasangan vendor dengan NPWP, rekening, atau alamat identik. Identitas sensitif disamarkan dan kekuatan indikator dibedakan.
- Ringkasan jumlah pengecualian dan tingkat risiko.
- Grafik pengecualian per prosedur.
- Register pengecualian dengan filter prosedur, risiko, dan kebutuhan verifikasi.
- Unduhan kertas kerja PDF draf untuk pengecualian terpilih.
- Ringkasan isu kualitas data dan jumlah data yang dikarantina.
- Register bukti dengan ukuran file dan hash SHA-256.
- Ekspor register pengecualian dan isu kualitas data ke CSV.

Instalasi dan menjalankan dashboard dari root repository:

```bash
python -m pip install -e ".[dashboard]"
streamlit run dashboard/app.py
```

Dependensi dashboard bersifat opsional. Pengguna yang hanya menjalankan CLI tetap dapat memakai Python standar tanpa memasang Streamlit atau pandas.

Untuk unggahan data sendiri, sediakan dua file:
- `pengadaan.csv`, dengan kolom wajib yang dijelaskan pada bagian format data.
- `vendor_master.csv`, dengan kolom wajib yang dijelaskan pada bagian format data.

Dashboard menggunakan konfigurasi `procurement_audit/audit_config.json`. Pastikan batas dan parameter disesuaikan serta diverifikasi sebelum penggunaan pada konteks pemeriksaan nyata. Dashboard tidak menyimpan atau mengirim file unggahan ke layanan eksternal; file diproses dalam direktori sementara selama sesi aplikasi.


## Audit Evidence Management & Verification Workflow

Versi 1.5.0 menambahkan register tindak lanjut pengecualian dan dokumen bukti pada dashboard:
- Status verifikasi: Belum Diverifikasi, Sedang Diverifikasi, Terverifikasi, dan Tidak Terbukti.
- Catatan pemeriksa, tanggapan entitas, kesimpulan, nama pemeriksa, dan riwayat aktivitas.
- Unggah dokumen bukti dengan referensi, deskripsi, metadata, dan SHA-256.
- Penyimpanan SQLite dan berkas secara lokal di `user_data/`, terpisah dari source code.
- Pemeriksaan hash ulang untuk membantu mendeteksi perubahan file.

Jalankan dashboard seperti biasa:

```bash
python -m pip install -e ".[dashboard]"
streamlit run dashboard/app.py
```

Versi 1.6.0 menambahkan unduhan kertas kerja PDF per pengecualian. PDF mencakup ringkasan prosedur, hasil analitik, catatan verifikasi, serta referensi dan hash bukti yang tercatat. PDF selalu berstatus draf untuk reviu; dokumen pendukung tidak disematkan ke PDF dan pengecualian tidak otomatis menjadi temuan final.

Penyimpanan default: `user_data/evidence_register.sqlite3` dan `user_data/evidence_files/`. Data pada `user_data/` tidak disertakan dalam ZIP. SHA-256 tidak membuktikan keaslian atau kebenaran isi dokumen. Prototipe ini belum menyediakan autentikasi, enkripsi at-rest, atau penyimpanan WORM. Baca `dashboard/README.md` untuk batasan dan panduan penggunaan.

## Dokumentasi pemeriksaan

- [`docs/SPKN_MAPPING.md`](docs/SPKN_MAPPING.md): pemetaan keluaran prototipe ke Standar Pemeriksaan Keuangan Negara.
- [`docs/AUDIT_PROCEDURE_TEST_MATRIX.md`](docs/AUDIT_PROCEDURE_TEST_MATRIX.md): prosedur, expected result, bukti, dan traceability (dihasilkan dari katalog).
- [`docs/PORTFOLIO_CASE_STUDY.md`](docs/PORTFOLIO_CASE_STUDY.md): ringkasan proyek dari perspektif portofolio pemeriksaan.
- [`docs/LEGAL_REFERENCE_GUIDE.md`](docs/LEGAL_REFERENCE_GUIDE.md): panduan memeriksa rujukan peraturan dan batas kriteria.

## Keluaran

| File | Isi |
|---|---|
| `laporan_hasil_analitik.md` / `.html` | Ringkasan, ruang lingkup, register bukti, matriks prosedur, dan temuan per uji |
| `kertas_kerja_pengecualian.csv` | Kertas kerja seluruh pengecualian, dengan kolom tanggapan entitas dan status tindak lanjut |

Unsur *Sebab* sengaja diberi label **dugaan**, karena dalam pemeriksaan sebenarnya sebab harus dikonfirmasi kepada entitas.

## Cara menjalankan

Hanya membutuhkan Python 3.10+ dan pustaka standar.

```bash
# 1. Buat data sintetis (opsional; contoh data sudah ada di folder data/)
python scripts/generate_data.py --as-of 2026-11-30 --out data

# 2. Jalankan analitik
python -m procurement_audit --data data --as-of 2026-11-30 --out output
# Jalankan dari direktori mana pun setelah instalasi package:
pip install .
procurement-audit --data /path/ke/data --as-of 2026-11-30 --out /path/ke/output

# 3. Jalankan unit test
python -m unittest -v
```

Format data yang dibaca:

- `vendor_master.csv`: `vendor_id, nama_vendor, npwp, alamat, no_rekening, tanggal_terdaftar, status`
- `pengadaan.csv`: `paket_id, tanggal_kontrak, unit_kerja, vendor_id, deskripsi, jenis, metode, nilai, nomor_invoice, tanggal_bayar`; kolom tambahan `status_pembayaran` dan `nilai_dibayar` didukung untuk analisis pembayaran. Jika kolom tambahan tidak tersedia, status lunas diinferensikan dari tanggal_bayar yang terisi.

Nilai boleh ditulis `150000000`, `Rp 150.000.000`, atau `150,000,000`. Tanggal boleh `YYYY-MM-DD` atau `DD/MM/YYYY`.

## Validasi akurasi

Generator menyisipkan anomali yang diketahui dan mencatatnya di `_ground_truth.json`. File ini **tidak dibaca oleh tool audit**. Sebanyak 46 unit test regresi (dijalankan otomatis oleh GitHub Actions) membuat data dengan 5 seed dan memastikan:

- setiap anomali terdeteksi (tidak ada *false negative*) dan tidak ada paket normal yang ikut ditandai (tidak ada *false positive*);
- pada dataset demo isu kualitas data, hanya pengecualian yang benar-benar terdampak yang ditandai *perlu verifikasi*;
- P-03 mengikuti tanggal pembayaran, dan P-04 melaporkan paket berdeskripsi berbeda tanpa menandainya sebagai perhatian khusus;
- nilai tidak valid, ID duplikat, dan jenis paket tidak dikenal dilaporkan sebagai isu data; baris dengan kunci paket/vendor ambigu dikarantina dari analitik;
- CLI berjalan end-to-end pada kedua dataset contoh dan menolak input yang salah dengan kode error 2;
- config yang tidak valid ditolak dengan pesan yang jelas, dan perubahan pada file bukti mengubah hash SHA-256-nya.

Pada lima seed CI tersebut, hasil setiap prosedur harus sama persis dengan ground truth yang dibuat generator: tidak ada false positive maupun false negative **pada fixture sintetis ini**. Tes batas P-05 juga memastikan nilai 89% dari ambang tidak ditandai, sedangkan nilai tepat 90% ditandai. Ini bukan estimasi akurasi pada data pemeriksaan nyata; generator sengaja menyisipkan pola tertentu, sehingga pengujian lapangan dan variasi data lebih realistis masih diperlukan.

Ringkasan kecocokan ground truth untuk lima seed CI:

| Prosedur | Anomali sintetis yang diuji |
|---|---:|
| P-01 | 5 |
| P-02 | 30 |
| P-03 | 30 |
| P-04 | 52 |
| P-05 | 30 |
| P-06 | 15 |
| P-07 | 30 |
| P-08 | 5 |
| **Total** | **197** |

Semua 197 anomali pada fixture tersebut terdeteksi dan tidak ada baris normal yang ikut ditandai (197 true positive, 0 false positive, 0 false negative; precision dan recall 100% pada fixture CI). Angka ini hanya menggambarkan data sintetis yang dirancang untuk pengujian, bukan performa pada data nyata.

Generator juga pernah dieksplorasi pada 600 seed tanpa ketidakcocokan terhadap ground truth. Eksplorasi ini bukan bagian dari CI dan bukan bukti performa pada data nyata.

**Catatan desain data sintetis.** Nilai paket pada unit "bersih" dibuat berstrata sehingga mengikuti Hukum Benford, dan setiap anomali menggantikan satu paket dengan digit pertama yang sama. Dengan begitu satu-satunya penyimpangan Benford berasal dari unit yang memang sengaja dibuat menyimpang. Data nyata akan lebih berisik.

## Kualitas data dan dampaknya terhadap temuan

Loader memeriksa kolom wajib, kunci unik, format tanggal, nilai, referensi vendor, dan jenis paket. Seluruh baris dengan paket_id duplikat, vendor_id duplikat, atau referensi ke vendor ambigu dikarantina dari analitik agar tidak menghasilkan kesimpulan berbasis kunci yang tidak unik. Pengecualian pada paket atau vendor yang memiliki isu data diberi tanda **perlu verifikasi**. Paket dengan tanggal atau nilai tidak valid dikecualikan dari uji yang membutuhkannya, dan laporan menyebut bahwa pengecualian pada paket itu dapat tidak terdeteksi.

Untuk melihatnya, jalankan dataset demo:

```bash
python scripts/generate_data.py --as-of 2026-11-30 --out data_quality_demo --quality-issues
python -m procurement_audit --data data_quality_demo --as-of 2026-11-30 --out output/demo
```

![Pengecualian yang ditandai perlu verifikasi](docs/img/temuan_perlu_verifikasi.png)

## Struktur repositori

```
├── .github/workflows/tests.yml  # lint + unit test otomatis setiap push
├── config/audit_config.json     # batas PL, jendela waktu, ambang, profil risiko
├── dashboard/                   # antarmuka Streamlit (app.py) dan panduannya
├── data/                        # contoh data sintetis (bersih)
├── data_quality_demo/           # contoh data sintetis dengan isu kualitas data
├── contoh_output/               # contoh laporan dan kertas kerja (termasuk data_quality_demo/)
├── docs/                        # matriks prosedur, studi kasus, pemetaan SPKN, screenshot
├── procurement_audit/
│   ├── loader.py                # memuat & memvalidasi data, register bukti SHA-256
│   ├── checks.py                # 8 uji analitik + penandaan perlu verifikasi
│   ├── catalog.py               # kriteria, sebab, akibat, rekomendasi per uji
│   ├── report.py                # laporan Markdown/HTML dan kertas kerja CSV
│   ├── vendor_network.py        # analisis relasi antar-vendor
│   ├── evidence.py              # register tindak lanjut dan dokumen bukti (SQLite)
│   ├── working_paper_pdf.py     # kertas kerja PDF draf
│   └── audit_config.json        # konfigurasi bawaan paket (salinan config/)
├── scripts/generate_data.py     # generator data sintetis + ground truth
├── tests/                       # akurasi vs ground truth, bukti, relasi vendor, PDF
└── CHANGELOG.md
```

## Pengamanan ekspor

Kertas kerja CSV menetralkan nilai teks yang diawali karakter formula spreadsheet (`=`, `+`, `-`, atau `@`) untuk mengurangi risiko CSV Formula Injection. Tetap perlakukan file hasil ekspor sebagai bukti kerja dan tinjau sebelum dibagikan.

## Tanggal posisi pemeriksaan

Parameter `--as-of` membatasi populasi kontrak pada tanggal posisi. Prosedur pembayaran juga mensyaratkan tanggal bayar tidak melewati tanggal posisi. Vendor yang baru terdaftar setelah tanggal posisi tidak masuk analisis identitas vendor. Tanggal kontrak kosong tetap dapat masuk prosedur yang tidak bergantung pada tanggal, tetapi tidak masuk prosedur berbasis tanggal.

## Batasan

- Hukum Benford cocok untuk data yang mencakup beberapa orde besaran dan tidak dibatasi ambang buatan. Nilai pengadaan yang dibatasi ambang dapat menyimpang secara sah, sehingga P-01 hanya indikator.
- P-03 dan P-07 dapat menghasilkan kasus yang sah (pembelian rutin bernilai tetap, vendor satu grup usaha atau satu gedung).
- Hasil uji adalah indikator untuk ditelusuri ke dokumen sumber, bukan kesimpulan adanya kecurangan.
- Uji tidak mencakup kemiripan nama vendor (*fuzzy matching*), hubungan vendor dengan pegawai, atau harga pembanding.
- Kemiripan deskripsi paket memakai token sederhana (Jaccard); sinonim dan salah ketik tidak ditangani.

## Rencana pengembangan

- Pencocokan kemiripan nama vendor dan hubungan vendor dengan pegawai.
- Pembandingan harga satuan antarpaket sejenis.
- Pembandingan dua periode untuk memantau tindak lanjut rekomendasi.

## Lisensi

MIT

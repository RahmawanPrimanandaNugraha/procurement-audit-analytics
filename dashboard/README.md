# Panduan Dashboard

## Tujuan
Dashboard menyajikan hasil delapan prosedur analitik pengadaan dalam bentuk ringkasan dan register yang dapat difilter. Dashboard merupakan lapisan presentasi di atas modul analitik yang sama dengan CLI.

## Menjalankan
Dari direktori root repository:

```bash
python -m pip install -e ".[dashboard]"
streamlit run dashboard/app.py
```

Pada setiap kasus pengecualian, dashboard menyediakan unduhan **kertas kerja PDF draf**. PDF merangkum prosedur, hasil analitik, pengecualian yang dipilih, status dan catatan verifikasi, serta referensi/hash bukti dan bukti sumber analisis. Dokumen bukti tidak disematkan ke PDF.

## Sumber data
Pilih dataset utama atau dataset isu kualitas data yang disertakan. Untuk data lain, unggah `pengadaan.csv` dan `vendor_master.csv` secara bersamaan. Struktur kolom wajib mengikuti `procurement_audit/loader.py`.

## Komponen
1. KPI pengecualian, jumlah prosedur yang menghasilkan pengecualian, risiko tinggi, dan item yang perlu verifikasi.
2. Grafik pengecualian per prosedur dan komposisi risiko.
3. Ringkasan populasi dan hasil setiap prosedur.
4. Register pengecualian dengan filter.
5. Ringkasan isu kualitas data dan jumlah record yang dikarantina.
6. Register bukti yang menampilkan SHA-256.
7. Unduhan CSV untuk register hasil filter dan isu kualitas data.
8. Unduhan PDF kertas kerja draf per pengecualian dengan status verifikasi dan referensi bukti.

## Batasan
- Dashboard tidak mengubah hasil analitik atau menetapkan temuan audit final.
- Tingkat risiko mengikuti konfigurasi simulasi di `audit_config.json`.
- File unggahan diproses dalam direktori sementara selama proses analisis. Tetap gunakan lingkungan lokal/terkendali untuk data sensitif.
- Data contoh di repository sepenuhnya sintetis.

## Vendor Relationship Analysis

Fitur ini membentuk pasangan vendor apabila memiliki NPWP, nomor rekening, atau alamat yang identik. NPWP/rekening diklasifikasikan sebagai indikator kuat, sedangkan alamat saja diklasifikasikan sebagai indikator rendah. Nilai NPWP dan rekening mentah tidak pernah ditampilkan, hanya empat digit terakhir.

Relasi hanya menjadi petunjuk pemeriksaan. Kesamaan atribut tidak membuktikan afiliasi atau persekongkolan. Periksa dokumen legal, pengurus, pemilik manfaat, dan rekening melalui sumber yang berwenang.


## Audit Evidence Management & Verification Workflow

Dashboard versi 1.5.0 menyediakan register kasus pengecualian dan tindak lanjut verifikasi.

### Status kasus
- `Belum Diverifikasi`: belum ada prosedur verifikasi yang dicatat.
- `Sedang Diverifikasi`: pemeriksa sedang menelusuri dokumen atau meminta klarifikasi.
- `Terverifikasi`: pemeriksa telah mencatat bukti dan kesimpulan yang mendukung indikasi.
- `Tidak Terbukti`: prosedur verifikasi tidak mendukung indikasi awal.

Status akhir `Terverifikasi` dan `Tidak Terbukti` mewajibkan kesimpulan verifikasi. Nama pemeriksa juga wajib diisi.

### Dokumen bukti
Dokumen diunggah untuk satu kasus pengecualian. Aplikasi:
- Menghitung SHA-256 dari bytes file yang diterima.
- Menyimpan file dengan nama berbasis hash di `user_data/evidence_files/`.
- Menyimpan metadata, referensi bukti, deskripsi, pengumpul, waktu, ukuran, dan hash di SQLite.
- Menghindari duplikasi file dengan hash dan referensi yang sama.
- Memeriksa ulang hash saat register ditampilkan.

Batas ukuran unggahan adalah 50 MB per file. Format unggahan yang tersedia melalui dashboard: PDF, DOC/DOCX, XLS/XLSX, CSV, TXT, PNG, JPG/JPEG.

### Penyimpanan lokal
Secara default, database disimpan pada `user_data/evidence_register.sqlite3` dan file pada `user_data/evidence_files/`. Folder `user_data` tidak disertakan dalam distribusi ZIP. Untuk mengubah lokasi database, atur environment variable `PROCUREMENT_AUDIT_STORE` sebelum menjalankan Streamlit. Folder bukti mengikuti folder induk database tersebut.

### Batasan dan pengendalian
- Aplikasi ini merupakan prototipe lokal satu pengguna. Belum menyediakan autentikasi, otorisasi berbasis peran, enkripsi at-rest, tanda tangan digital, atau penyimpanan WORM.
- SHA-256 membantu mendeteksi perubahan file, tetapi tidak membuktikan keaslian, kelengkapan, atau kebenaran isi dokumen.
- Riwayat aktivitas merupakan audit trail aplikasi lokal dan tidak boleh dianggap sebagai log yang tidak dapat diubah.
- Pengguna harus menjaga backup database dan folder bukti secara bersamaan.
- Jangan unggah dokumen rahasia ke lingkungan yang tidak disetujui organisasi.
- Status verifikasi adalah catatan pemeriksa, bukan penetapan temuan audit otomatis.
- Kriteria dan batas pada konfigurasi adalah parameter simulasi. Verifikasi peraturan yang berlaku melalui portal resmi sebelum menggunakannya sebagai kriteria; lihat [`../docs/LEGAL_REFERENCE_GUIDE.md`](../docs/LEGAL_REFERENCE_GUIDE.md).

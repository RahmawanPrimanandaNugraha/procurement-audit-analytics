# Procurement Audit Analytics

## Ringkasan

Prototype alat bantu pemeriksaan pengadaan barang/jasa yang menjalankan delapan uji analitik atas data ekspor entitas: daftar paket pengadaan dan master vendor. Tool menghasilkan exception, kertas kerja, dan laporan temuan berformat Kondisi–Kriteria–Sebab–Akibat–Rekomendasi.

## Tujuan Pemeriksaan

Mengidentifikasi indikasi pembayaran ganda, penghindaran metode pengadaan (pemecahan paket, nilai tepat di bawah ambang), vendor yang tidak independen, dan pola angka yang tidak wajar, sebagai dasar menentukan sampel dan area uji substantif.

## Ruang Lingkup

P-01 Benford per unit kerja, P-02 invoice ganda, P-03 nilai dan vendor sama dengan invoice berbeda, P-04 pemecahan paket, P-05 nilai tepat di bawah batas, P-06 pengadaan langsung melebihi batas, P-07 vendor berbagi identitas, P-08 konsentrasi vendor.

## Alur Pemeriksaan

```text
Data paket + master vendor
          ↓
 Register bukti SHA-256
          ↓
 Validasi kualitas data
          ↓
 8 uji analitik
          ↓
 Exception → Penilaian risiko
          ↓
 Kondisi-Kriteria-Sebab-Akibat-Rekomendasi
          ↓
 Working Paper + Report
```

## Pendekatan Analisis

- **Data sintetis dengan ground truth.** Generator menyisipkan anomali yang diketahui dan mencatatnya dalam file yang tidak dibaca tool. Unit test membandingkan hasil tool dengan ground truth pada lima seed CI untuk memeriksa false negative dan false positive. Eksplorasi manual pada 600 seed bukan bagian dari CI dan bukan ukuran performa pada data nyata.
- **Benford per unit, bukan global.** Anomali sering terkonsentrasi pada satu unit; uji global mengencerkannya. Unit diuji hanya bila memiliki minimal 100 paket, dan ukuran yang dipakai adalah Mean Absolute Deviation (MAD) dengan batas dari config.
- **Empat tahap dipisahkan.** Hasil analitik, exception, verifikasi, dan temuan dibedakan; tool berhenti di exception dan rumusan temuan diberi status sementara.
- **P-03 mengikuti tanggal pembayaran dan P-04 memakai kemiripan deskripsi** sebagai indikator penguat tanpa mengorbankan sensitivitas.
- **Pengecualian ditulis sebagai indikator.** Setiap temuan memuat catatan interpretasi bila hasilnya dapat sah (pembelian rutin, vendor satu grup).

## Kualitas Data

Dataset `data_quality_demo/` memuat dua isu: tanggal kontrak tidak valid pada salah satu paket duplikat, dan vendor_id yang tidak ada di master pada salah satu paket bernilai tepat di bawah batas. Kedua pengecualian tetap dilaporkan tetapi ditandai *perlu verifikasi*. Paket dengan tanggal tidak valid dikecualikan dari uji berbasis tanggal (P-03, P-04), sehingga laporan menyebut bahwa pengecualian pada paket itu dapat tidak terdeteksi.

## Batasan

Hukum Benford cocok untuk data yang mencakup beberapa orde besaran dan tidak dibatasi ambang buatan; nilai pengadaan yang dibatasi ambang dapat menyimpang secara sah. Batas pengadaan langsung perlu diverifikasi ke ketentuan yang berlaku pada tanggal kontrak. Hasil uji adalah indikator, bukan kesimpulan adanya kecurangan.

## Output

- laporan_hasil_analitik.md
- laporan_hasil_analitik.html
- kertas_kerja_pengecualian.csv (termasuk catatan verifikasi kualitas data)
- contoh_output/kertas_kerja_draf_demo.pdf (contoh PDF dengan status belum diverifikasi)
- docs/AUDIT_PROCEDURE_TEST_MATRIX.md

## Demo end-to-end

1. Instal dependensi dashboard dengan `python -m pip install -e ".[dashboard]"`.
2. Jalankan `streamlit run dashboard/app.py`, lalu pilih dataset sintetis utama.
3. Pilih satu pengecualian, tinjau prosedur dan detail analitik, lalu catat verifikasi hanya jika ada dasar dokumen.
4. Unduh **kertas kerja PDF draf** dan telusuri ringkasan prosedur, status/catatan verifikasi, serta hash berkas sumber.

PDF contoh yang disertakan menggunakan pengecualian sintetis dan tetap berstatus belum diverifikasi. Dokumen pendukung tidak disematkan ke dalam PDF. Format ini adalah demonstrasi portofolio, bukan template resmi BPK atau kesimpulan pemeriksaan.

## Batas validasi dan rujukan

Unit test membandingkan hasil dengan ground truth generator pada lima seed CI. Kecocokan sempurna hanya berlaku untuk fixture sintetis yang diuji; bukan ukuran akurasi pada populasi nyata. Satu uji batas tambahan memastikan P-05 tidak menandai nilai 89% dari ambang, tetapi menandai nilai tepat pada ambang 90%. Data lapangan masih dapat memiliki karakteristik dan kasus sah yang berbeda.

Pada lima seed itu, 197 anomali yang disisipkan (P-01: 5; P-02: 30; P-03: 30; P-04: 52; P-05: 30; P-06: 15; P-07: 30; P-08: 5) cocok dengan hasil uji: 197 true positive, 0 false positive, dan 0 false negative pada fixture. Precision/recall 100% di sini bukan estimasi akurasi data nyata.

Kriteria dan batas nominal pada konfigurasi harus dicocokkan dengan naskah resmi yang berlaku pada tanggal kontrak. Lihat [`LEGAL_REFERENCE_GUIDE.md`](LEGAL_REFERENCE_GUIDE.md). Prototipe tidak mengambil atau memvalidasi peraturan secara otomatis.

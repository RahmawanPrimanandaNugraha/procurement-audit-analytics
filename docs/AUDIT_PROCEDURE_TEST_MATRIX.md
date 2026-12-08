# Audit Procedure & Test Matrix

## Tujuan

Dokumen ini menghubungkan tujuan pengujian, populasi, prosedur, expected result, dan bukti. Tabel di bawah dihasilkan dari `procurement_audit/catalog.py` sehingga selalu sama dengan isi laporan.

| ID | Tujuan | Populasi | Prosedur | Hasil yang diharapkan | Bukti |
|---|---|---|---|---|---|
| P-01 | Nilai paket pengadaan pada setiap unit kerja tidak menunjukkan indikasi rekayasa angka. | Paket dengan nilai valid, dikelompokkan per unit kerja (minimal 100 paket per unit) | Hitung proporsi digit pertama nilai paket per unit kerja, bandingkan dengan distribusi Benford memakai Mean Absolute Deviation (MAD); unit dengan MAD di atas 0.015 dilaporkan. | Distribusi digit pertama sesuai Hukum Benford atau penyimpangannya dapat dijelaskan. | pengadaan.csv |
| P-02 | Setiap invoice vendor hanya dibayar satu kali. | Paket dengan nomor invoice terisi | Kelompokkan paket per vendor dan nomor invoice; laporkan kelompok dengan lebih dari satu paket. | Tidak ada nomor invoice yang sama pada paket berbeda untuk vendor yang sama. | pengadaan.csv |
| P-03 | Tidak ada pembayaran ganda yang disamarkan dengan nomor invoice berbeda. | Paket dengan nilai valid dan tanggal pembayaran atau tanggal kontrak | Kelompokkan per vendor dan nilai; laporkan pasangan dengan nomor invoice berbeda dan selisih tanggal pembayaran (tanggal kontrak bila tanggal pembayaran tidak tersedia) paling lama 14 hari. | Tidak ada dua paket bernilai sama untuk vendor yang sama dalam jangka pendek tanpa alasan yang jelas. | pengadaan.csv |
| P-04 | Paket pengadaan tidak dipecah untuk menghindari metode pengadaan yang lebih ketat. | Paket pengadaan langsung dengan nilai valid | Kelompokkan paket PL per unit kerja, vendor, dan jenis; jika dua paket atau lebih dalam 30 hari berjumlah di atas batas nilai PL, laporkan seluruh paket dalam kelompok itu. Kemiripan deskripsi paket (Jaccard minimal 0.6) dicatat sebagai indikator penguat dan ditandai perhatian khusus; paket dengan deskripsi berbeda tetap dilaporkan. | Total paket sejenis untuk vendor yang sama dalam waktu berdekatan tidak melampaui batas pengadaan langsung. | pengadaan.csv; config/audit_config.json |
| P-05 | Nilai paket tidak diatur agar berada tepat di bawah batas pengadaan langsung. | Paket pengadaan langsung dengan nilai valid | Laporkan paket PL dengan nilai antara 0.9 kali batas dan batas nilai per jenis. | Nilai paket PL tersebar wajar dan tidak menggerombol tepat di bawah batas. | pengadaan.csv; config/audit_config.json |
| P-06 | Pengadaan langsung hanya dipakai untuk paket dalam batas nilai yang ditetapkan. | Paket pengadaan langsung dengan nilai valid | Bandingkan nilai paket PL dengan batas per jenis pada config. | Tidak ada paket PL yang nilainya melebihi batas. | pengadaan.csv; config/audit_config.json |
| P-07 | Setiap vendor memiliki identitas yang berbeda dan dapat ditelusuri. | Vendor pada vendor master | Normalisasi NPWP, nomor rekening, dan alamat; laporkan vendor berbeda yang berbagi nilai yang sama. | Tidak ada dua vendor yang berbagi NPWP, nomor rekening, atau alamat. | vendor_master.csv |
| P-08 | Pengadaan langsung tidak terkonsentrasi pada satu vendor tanpa alasan yang jelas. | Paket pengadaan langsung dengan nilai valid, per unit kerja | Hitung porsi paket PL per vendor pada setiap unit kerja; laporkan vendor dengan minimal 10 paket dan porsi minimal 30%. | Paket PL tersebar pada beberapa vendor. | pengadaan.csv |

## Traceability

Setiap exception dapat ditelusuri dengan urutan:

Evidence → Procedure → Test Result → Exception → Finding → Recommendation

## Catatan interpretasi

- P-01 (Benford) adalah indikator statistik pada tingkat unit kerja. Penyimpangan tidak membuktikan kecurangan; hasilnya ditelusuri ke dokumen sumber.
- P-03 dan P-07 dapat menghasilkan kasus yang sah (pembelian rutin bernilai tetap, vendor satu grup usaha). Pengecualian harus dikonfirmasi.
- Batas nilai pengadaan langsung di `config/audit_config.json` perlu diverifikasi ke ketentuan yang berlaku pada tanggal kontrak.

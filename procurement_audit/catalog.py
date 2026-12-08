"""Katalog pengujian: tujuan, prosedur, kriteria, sebab, akibat, dan rekomendasi."""

from __future__ import annotations

from dataclasses import dataclass

SPIP = "PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP)"
PBJ = (
    "Perpres Nomor 16 Tahun 2018 tentang Pengadaan Barang/Jasa Pemerintah sebagaimana telah diubah terakhir "
    "dengan Perpres Nomor 46 Tahun 2025"
)
PBJ_NOTE = " (nomor pasal dan nominal batas perlu diverifikasi ke teks resmi terbaru sebelum dipakai sebagai kriteria)"
NIGRINI = "Nigrini, M. J. (2012), Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection - batas MAD untuk uji digit pertama."


@dataclass(frozen=True)
class ControlSpec:
    check_id: str
    title: str
    objective: str
    population: str
    procedure: str
    expected: str
    evidence: str
    unit_label: str  # satuan pengecualian pada kalimat kondisi
    criteria: tuple[str, ...]
    cause: tuple[str, ...]
    effect: str
    recommendation: tuple[str, ...]
    caveat: str = ""


CATALOG: dict[str, ControlSpec] = {
    "P-01": ControlSpec(
        "P-01",
        "Distribusi digit pertama nilai paket menyimpang dari Hukum Benford",
        "Nilai paket pengadaan pada setiap unit kerja tidak menunjukkan indikasi rekayasa angka.",
        "Paket dengan nilai valid, dikelompokkan per unit kerja (minimal {benford[min_records]} paket per unit)",
        "Hitung proporsi digit pertama nilai paket per unit kerja, bandingkan dengan distribusi Benford memakai "
        "Mean Absolute Deviation (MAD); unit dengan MAD di atas {benford[mad_nonconformity]} dilaporkan.",
        "Distribusi digit pertama sesuai Hukum Benford atau penyimpangannya dapat dijelaskan.",
        "pengadaan.csv",
        "unit kerja",
        (
            NIGRINI,
            f"{SPIP}: kegiatan pengendalian berupa pencatatan yang akurat dan tepat waktu atas transaksi.",
        ),
        (
            "Nilai paket ditetapkan atau disesuaikan agar berada di bawah ambang tertentu.",
            "Nilai disusun dari dokumen yang tidak berasal dari transaksi nyata.",
            "Karakteristik data yang memang tidak sesuai dengan asumsi Benford (misalnya rentang nilai sempit atau tarif tetap).",
        ),
        "Nilai yang direkayasa dapat menyembunyikan pengeluaran fiktif, pemecahan paket, atau pembayaran yang tidak sesuai kontrak.",
        (
            "Menelusuri paket pada unit kerja yang dilaporkan ke dokumen sumber (kontrak, BAST, dan bukti bayar).",
            "Meminta penjelasan atas pola nilai yang dominan pada unit kerja tersebut.",
        ),
        "Hukum Benford adalah indikator statistik, bukan bukti kecurangan. Uji ini cocok untuk data yang mencakup "
        "beberapa orde besaran dan tidak dibatasi ambang buatan; hasilnya harus ditelusuri ke dokumen sumber.",
    ),
    "P-02": ControlSpec(
        "P-02",
        "Nomor invoice yang sama muncul pada lebih dari satu paket",
        "Setiap invoice vendor hanya dibayar satu kali.",
        "Paket dengan nomor invoice terisi",
        "Kelompokkan paket per vendor dan nomor invoice; laporkan kelompok dengan lebih dari satu paket.",
        "Tidak ada nomor invoice yang sama pada paket berbeda untuk vendor yang sama.",
        "pengadaan.csv",
        "paket",
        (
            f"{SPIP}: kegiatan pengendalian berupa pencatatan yang akurat dan tepat waktu serta reviu atas transaksi.",
            "Prinsip pengelolaan keuangan negara yang tertib, efisien, dan bertanggung jawab.",
        ),
        (
            "Tidak ada pengecekan nomor invoice sebelum pembayaran diproses.",
            "Invoice yang sama diajukan ulang melalui paket atau unit yang berbeda.",
        ),
        "Pembayaran ganda menyebabkan kerugian keuangan negara dan sulit terdeteksi tanpa analisis data.",
        (
            "Memverifikasi dan menarik kembali pembayaran ganda yang terbukti.",
            "Menerapkan validasi otomatis yang menolak nomor invoice yang sudah pernah dibayar untuk vendor yang sama.",
        ),
    ),
    "P-03": ControlSpec(
        "P-03",
        "Nilai dan vendor sama dengan nomor invoice berbeda dalam waktu berdekatan",
        "Tidak ada pembayaran ganda yang disamarkan dengan nomor invoice berbeda.",
        "Paket dengan nilai valid dan tanggal pembayaran atau tanggal kontrak",
        "Kelompokkan per vendor dan nilai; laporkan pasangan dengan nomor invoice berbeda dan selisih tanggal "
        "pembayaran (tanggal kontrak bila tanggal pembayaran tidak tersedia) paling lama {duplicate_window_days} hari.",
        "Tidak ada dua paket bernilai sama untuk vendor yang sama dalam jangka pendek tanpa alasan yang jelas.",
        "pengadaan.csv",
        "paket",
        (f"{SPIP}: kegiatan pengendalian berupa reviu atas transaksi.",),
        (
            "Pembayaran diajukan ulang dengan nomor invoice yang diubah.",
            "Kemungkinan pesanan berulang yang sah (misalnya langganan atau pembelian rutin dengan nilai tetap).",
        ),
        "Pembayaran ganda yang disamarkan menyebabkan kerugian keuangan negara.",
        (
            "Mengonfirmasi kepada pengelola paket apakah kedua paket merupakan transaksi yang berbeda dan terdokumentasi.",
            "Menambahkan pengecekan kombinasi vendor, nilai, dan tanggal pada proses pembayaran.",
        ),
        "Nilai yang sama dapat sah, misalnya pembelian rutin dengan harga tetap. Pengecualian harus dikonfirmasi.",
    ),
    "P-04": ControlSpec(
        "P-04",
        "Indikasi pemecahan paket pengadaan langsung",
        "Paket pengadaan tidak dipecah untuk menghindari metode pengadaan yang lebih ketat.",
        "Paket pengadaan langsung dengan nilai valid",
        "Kelompokkan paket PL per unit kerja, vendor, dan jenis; jika dua paket atau lebih dalam "
        "{split_window_days} hari berjumlah di atas batas nilai PL, laporkan seluruh paket dalam kelompok itu. "
        "Kemiripan deskripsi paket (Jaccard minimal {split_description_similarity}) dicatat sebagai indikator "
        "penguat dan ditandai perhatian khusus; paket dengan deskripsi berbeda tetap dilaporkan.",
        "Total paket sejenis untuk vendor yang sama dalam waktu berdekatan tidak melampaui batas pengadaan langsung.",
        "pengadaan.csv; config/audit_config.json",
        "paket",
        (
            PBJ
            + ": larangan memecah pengadaan menjadi beberapa paket dengan maksud menghindari tender atau seleksi"
            + PBJ_NOTE
            + ".",
            f"{SPIP}: kegiatan pengendalian berupa reviu atas kinerja dan pemisahan fungsi.",
        ),
        (
            "Perencanaan kebutuhan tidak dikonsolidasikan sehingga kebutuhan yang sama diadakan berulang.",
            "Paket sengaja dipecah agar nilainya berada di bawah batas pengadaan langsung.",
        ),
        "Pemecahan paket menghindari tender, mengurangi persaingan, dan dapat merugikan keuangan negara karena harga tidak diuji pasar.",
        (
            "Meminta dokumen perencanaan dan alasan pemisahan paket pada kelompok yang dilaporkan.",
            "Mengonsolidasikan perencanaan kebutuhan dan memantau akumulasi nilai per vendor setiap bulan.",
        ),
        "Pemecahan paket tidak selalu disengaja. Kebutuhan yang berbeda untuk vendor yang sama bisa sah; hasil perlu dikonfirmasi.",
    ),
    "P-05": ControlSpec(
        "P-05",
        "Nilai pengadaan langsung tepat di bawah batas",
        "Nilai paket tidak diatur agar berada tepat di bawah batas pengadaan langsung.",
        "Paket pengadaan langsung dengan nilai valid",
        "Laporkan paket PL dengan nilai antara {near_threshold_ratio} kali batas dan batas nilai per jenis.",
        "Nilai paket PL tersebar wajar dan tidak menggerombol tepat di bawah batas.",
        "pengadaan.csv; config/audit_config.json",
        "paket",
        (PBJ + ": batas nilai pengadaan langsung" + PBJ_NOTE + ".",),
        (
            "Harga perkiraan atau penawaran disesuaikan agar tetap memenuhi syarat pengadaan langsung.",
            "Nilai kebutuhan memang mendekati batas tanpa maksud menghindari metode lain.",
        ),
        "Pengaturan nilai agar lolos dari batas dapat menghindari tender dan mengurangi persaingan.",
        (
            "Meminta rincian harga perkiraan sendiri (HPS) dan dasar penetapannya pada paket yang dilaporkan.",
            "Membandingkan penawaran dengan harga pasar atau e-katalog.",
        ),
        "Satu paket di dekat batas belum tentu menyimpang. Perhatian khusus diberikan bila banyak paket mengelompok.",
    ),
    "P-06": ControlSpec(
        "P-06",
        "Pengadaan langsung melebihi batas nilai",
        "Pengadaan langsung hanya dipakai untuk paket dalam batas nilai yang ditetapkan.",
        "Paket pengadaan langsung dengan nilai valid",
        "Bandingkan nilai paket PL dengan batas per jenis pada config.",
        "Tidak ada paket PL yang nilainya melebihi batas.",
        "pengadaan.csv; config/audit_config.json",
        "paket",
        (PBJ + ": batas nilai pengadaan langsung" + PBJ_NOTE + ".",),
        (
            "Pemilihan metode tidak diverifikasi terhadap nilai paket.",
            "Metode yang tercatat pada data tidak sesuai dengan metode yang sebenarnya digunakan.",
        ),
        "Paket bernilai besar tidak melalui kompetisi sehingga harga tidak teruji dan risiko penyimpangan meningkat.",
        (
            "Menelusuri dokumen pemilihan penyedia pada paket yang dilaporkan dan mengoreksi pencatatan metode bila salah.",
            "Menambahkan validasi nilai terhadap metode pada sistem pencatatan.",
        ),
    ),
    "P-07": ControlSpec(
        "P-07",
        "Vendor berbeda dengan identitas yang sama",
        "Setiap vendor memiliki identitas yang berbeda dan dapat ditelusuri.",
        "Vendor pada vendor master",
        "Normalisasi NPWP, nomor rekening, dan alamat; laporkan vendor berbeda yang berbagi nilai yang sama.",
        "Tidak ada dua vendor yang berbagi NPWP, nomor rekening, atau alamat.",
        "vendor_master.csv",
        "vendor",
        (
            f"{SPIP}: kegiatan pengendalian berupa pembatasan akses dan pencatatan yang akurat.",
            PBJ + ": larangan persekongkolan dan benturan kepentingan dalam pengadaan" + PBJ_NOTE + ".",
        ),
        (
            "Verifikasi identitas penyedia tidak mencakup pengecekan duplikasi atribut.",
            "Vendor satu grup usaha yang sah menggunakan alamat atau rekening bersama.",
        ),
        "Vendor boneka atau afiliasi dapat dipakai untuk memecah paket atau menciptakan persaingan semu.",
        (
            "Memverifikasi hubungan kepemilikan dan pengurus vendor yang dilaporkan.",
            "Menambahkan pengecekan duplikasi NPWP, rekening, dan alamat pada proses registrasi penyedia.",
        ),
        "Alamat yang sama dapat sah (gedung perkantoran atau satu grup usaha); NPWP atau rekening yang sama lebih kuat sebagai indikator.",
    ),
    "P-08": ControlSpec(
        "P-08",
        "Konsentrasi pengadaan langsung pada satu vendor",
        "Pengadaan langsung tidak terkonsentrasi pada satu vendor tanpa alasan yang jelas.",
        "Paket pengadaan langsung dengan nilai valid, per unit kerja",
        "Hitung porsi paket PL per vendor pada setiap unit kerja; laporkan vendor dengan minimal "
        "{concentration[min_contracts]} paket dan porsi minimal {concentration[min_share]:.0%}.",
        "Paket PL tersebar pada beberapa vendor.",
        "pengadaan.csv",
        "pasangan unit kerja dan vendor",
        (
            PBJ + ": prinsip persaingan sehat dan adil dalam pengadaan" + PBJ_NOTE + ".",
            f"{SPIP}: kegiatan pengendalian berupa pemisahan fungsi dan reviu atas kinerja.",
        ),
        (
            "Penunjukan vendor tidak dirotasi dan tidak dibandingkan dengan penyedia lain.",
            "Hanya sedikit vendor yang dapat memenuhi kebutuhan khusus unit tersebut.",
        ),
        "Konsentrasi pada satu vendor meningkatkan risiko harga tidak wajar, ketergantungan, dan persekongkolan.",
        (
            "Meminta justifikasi pemilihan vendor dan perbandingan harga pada paket yang dilaporkan.",
            "Menetapkan rotasi atau pembandingan minimal tiga penyedia untuk paket sejenis.",
        ),
    ),
}

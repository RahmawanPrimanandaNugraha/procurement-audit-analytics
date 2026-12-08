"""
Generator data sintetis untuk simulasi analitik audit pengadaan.

Menghasilkan dua file yang meniru data yang biasa diminta auditor dari entitas:
  - vendor_master.csv : master data penyedia
  - pengadaan.csv     : daftar paket pengadaan dan pembayarannya

Selain itu dibuat `_ground_truth.json` berisi anomali yang sengaja disisipkan.
File ini TIDAK dipakai oleh tool audit; hanya dipakai unit test untuk memeriksa
false negative dan false positive. Semua nama, ID, dan nilai bersifat fiktif.

Catatan desain: nilai paket pada setiap unit dibuat berstrata (kuantil dari
distribusi log-uniform) sehingga unit yang "bersih" mengikuti Hukum Benford.
Setiap anomali yang disisipkan menggantikan satu paket dengan digit pertama
yang sama, sehingga distribusi digit unit bersih tidak berubah.

Contoh:
    python scripts/generate_data.py --as-of 2026-11-30 --out data
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

UNITS = [
    "Sekretariat",
    "Umum dan Kepegawaian",
    "Perencanaan",
    "Keuangan",
    "Teknologi Informasi",
    "Sarana dan Prasarana",
]
BENFORD_UNIT = "Umum dan Kepegawaian"  # nilai paket sengaja tidak mengikuti Hukum Benford
CONCENTRATION_UNIT = "Sarana dan Prasarana"
RECORDS_PER_UNIT = 120

LIMITS = {"Barang/Jasa Lainnya": 200_000_000, "Konstruksi": 400_000_000, "Konsultansi": 100_000_000}
JENIS = list(LIMITS)
JENIS_WEIGHTS = [0.7, 0.15, 0.15]
PL = "Pengadaan Langsung"
NEAR_RATIO = 0.9
WINDOW = 30
DESCRIPTIONS = {
    "Barang/Jasa Lainnya": [
        "Pengadaan alat tulis kantor",
        "Pemeliharaan kendaraan dinas",
        "Pengadaan perangkat komputer",
        "Jasa kebersihan gedung",
        "Pengadaan konsumsi rapat",
    ],
    "Konstruksi": [
        "Rehabilitasi ruang kerja",
        "Pemeliharaan jalan lingkungan kantor",
        "Pembangunan pagar kantor",
    ],
    "Konsultansi": [
        "Jasa konsultansi perencanaan",
        "Jasa pengawasan pekerjaan",
        "Kajian kebutuhan sistem informasi",
    ],
}
WORD_A = [
    "Karya",
    "Mitra",
    "Sinar",
    "Cipta",
    "Bumi",
    "Graha",
    "Tirta",
    "Surya",
    "Adhi",
    "Nusa",
    "Daya",
    "Prima",
]
WORD_B = [
    "Mandiri",
    "Abadi",
    "Sejahtera",
    "Perkasa",
    "Utama",
    "Jaya",
    "Lestari",
    "Makmur",
    "Sentosa",
    "Persada",
]
STREETS = [
    "Merdeka",
    "Sudirman",
    "Pahlawan",
    "Diponegoro",
    "Gatot Subroto",
    "Ahmad Yani",
    "Veteran",
    "Kartini",
]
CITIES = ["Kota Fiktif", "Kabupaten Contoh", "Kota Sampel"]


def first_digit(value: int) -> int:
    return int(str(abs(int(value)))[0])


def generate(as_of: date, seed: int = 42, include_quality_issues: bool = False) -> dict:
    rng = random.Random(seed)

    # ---------------- vendor master ----------------
    names = [f"{rng.choice(['PT', 'CV'])} {a} {b}" for a in WORD_A for b in WORD_B]
    rng.shuffle(names)
    vendors = []
    used_npwp: set[str] = set()
    used_rek: set[str] = set()
    for i in range(60):
        npwp = rek = ""
        while not npwp or npwp in used_npwp:
            npwp = "".join(str(rng.randint(0, 9)) for _ in range(15))
        while not rek or rek in used_rek:
            rek = "".join(str(rng.randint(0, 9)) for _ in range(10))
        used_npwp.add(npwp)
        used_rek.add(rek)
        vendors.append(
            {
                "vendor_id": f"VND-{i + 1:04d}",
                "nama_vendor": names[i],
                "npwp": npwp,
                "alamat": f"Jl. {rng.choice(STREETS)} No. {i + 1}, {rng.choice(CITIES)}",
                "no_rekening": rek,
                "tanggal_terdaftar": (date(2018, 1, 1) + timedelta(days=rng.randint(0, 2400))).isoformat(),
                "status": "Aktif",
            }
        )
    vendor_ids = [v["vendor_id"] for v in vendors]
    vendor_by_id = {v["vendor_id"]: v for v in vendors}

    # ---------------- nilai paket ----------------
    def stratified(n: int) -> list[int]:
        values = [round(10 ** (6 + 3 * (i + 0.5) / n), -3) for i in range(n)]
        rng.shuffle(values)
        return [int(v) for v in values]

    def uniform_digits(n: int) -> list[int]:
        values = []
        for i in range(n):
            digit, exponent = 1 + i % 9, rng.randint(6, 8)
            values.append(int(round(rng.uniform(digit, digit + 1) * 10**exponent, -3)))
        rng.shuffle(values)
        return values

    start = as_of - timedelta(days=330)
    counter = {"n": 0}

    def new_invoice(vendor_id: str) -> str:
        counter["n"] += 1
        return f"INV/{vendor_id[-4:]}/{counter['n']:05d}"

    records: list[dict] = []

    def add(unit, jenis, value, metode, vendor_id, when, tag="", invoice=None, desc=None, bayar=None) -> dict:
        rec = {
            "tag": tag,
            "tanggal": when,
            "unit": unit,
            "vendor_id": vendor_id,
            "deskripsi": desc or rng.choice(DESCRIPTIONS[jenis]),
            "jenis": jenis,
            "metode": metode,
            "nilai": int(value),
            "invoice": invoice or new_invoice(vendor_id),
            "bayar": bayar or min(when + timedelta(days=rng.randint(14, 45)), as_of),
        }
        records.append(rec)
        return rec

    def pl_in_group(unit, vendor_id, jenis):
        return [
            r
            for r in records
            if r["metode"] == PL
            and r["unit"] == unit
            and r["vendor_id"] == vendor_id
            and r["jenis"] == jenis
            and r["nilai"] <= LIMITS[jenis]
        ]

    def window_sum(unit, vendor_id, jenis, lo, hi, gap=WINDOW):
        return sum(
            r["nilai"]
            for r in pl_in_group(unit, vendor_id, jenis)
            if lo - timedelta(days=gap) <= r["tanggal"] <= hi + timedelta(days=gap)
        )

    used_pairs: set[tuple[str, int]] = set()

    def random_date() -> date:
        return start + timedelta(days=rng.randint(0, 329))

    # --- paket dasar (bersih) ---
    for unit in UNITS:
        values = uniform_digits(RECORDS_PER_UNIT) if unit == BENFORD_UNIT else stratified(RECORDS_PER_UNIT)
        for value in values:
            jenis = rng.choices(JENIS, JENIS_WEIGHTS)[0]
            limit = LIMITS[jenis]
            when = random_date()
            if value <= NEAR_RATIO * limit and rng.random() < 0.8:
                metode = PL
                for _ in range(200):
                    vendor_id = rng.choice(vendor_ids)
                    if (vendor_id, value) in used_pairs:
                        continue
                    if window_sum(unit, vendor_id, jenis, when, when) + value <= limit:
                        break
                else:
                    metode = "E-Purchasing"
                    vendor_id = rng.choice(vendor_ids)
            else:
                metode = "Tender" if value > limit and rng.random() < 0.7 else "E-Purchasing"
                if value <= limit and rng.random() < 0.3:
                    metode = "Tender"
                vendor_id = rng.choice(vendor_ids)
                while (vendor_id, value) in used_pairs:
                    vendor_id = rng.choice(vendor_ids)
            used_pairs.add((vendor_id, value))
            add(unit, jenis, value, metode, vendor_id, when)

    clean_units = [u for u in UNITS if u != BENFORD_UNIT]

    def make_room(unit: str, value: int) -> None:
        """Hapus satu paket dasar dengan digit pertama sama agar distribusi digit unit tidak berubah."""
        digit = first_digit(value)
        candidates = [
            r for r in records if r["unit"] == unit and not r["tag"] and first_digit(r["nilai"]) == digit
        ]
        if not candidates:
            candidates = [r for r in records if r["unit"] == unit and not r["tag"]]
        records.remove(rng.choice(candidates))

    def free_vendor(unit, jenis, lo, hi, gap=WINDOW + 15):
        for _ in range(500):
            vendor_id = rng.choice(vendor_ids)
            if not any(
                lo - timedelta(days=gap) <= r["tanggal"] <= hi + timedelta(days=gap)
                for r in pl_in_group(unit, vendor_id, jenis)
            ):
                return vendor_id
        raise RuntimeError("tidak ada vendor yang bebas")

    truth_expected: dict[str, list[str]] = {f"P-0{i}": [] for i in range(1, 9)}

    # --- P-04: pemecahan paket ---
    for jenis in ("Barang/Jasa Lainnya", "Konsultansi", "Konstruksi"):
        unit = rng.choice(clean_units)
        limit = LIMITS[jenis]
        pieces_n = rng.choice([3, 4])
        total = limit * rng.uniform(1.3, 1.8)
        when = random_date() - timedelta(days=15)
        vendor_id = free_vendor(unit, jenis, when, when + timedelta(days=12))
        group_desc = rng.choice(DESCRIPTIONS[jenis])
        for k in range(pieces_n):
            value = int(round(total / pieces_n * rng.uniform(0.92, 1.08), -3))
            value = min(value, int(NEAR_RATIO * limit) - 1000)
            while (vendor_id, value) in used_pairs:
                value -= 1000
            used_pairs.add((vendor_id, value))
            make_room(unit, value)
            rec = add(
                unit,
                jenis,
                value,
                PL,
                vendor_id,
                when + timedelta(days=k * rng.randint(2, 4)),
                tag="split",
                desc=group_desc,
            )
            truth_expected["P-04"].append(rec)
        assert sum(r["nilai"] for r in records if r["tag"] == "split" and r["vendor_id"] == vendor_id) > limit

    # --- P-05: nilai tepat di bawah ambang ---
    for jenis in (
        "Barang/Jasa Lainnya",
        "Barang/Jasa Lainnya",
        "Konstruksi",
        "Konsultansi",
        "Barang/Jasa Lainnya",
        "Konsultansi",
    ):
        unit = rng.choice(clean_units)
        limit = LIMITS[jenis]
        when = random_date()
        vendor_id = free_vendor(unit, jenis, when, when)
        value = int(round(limit * rng.uniform(0.95, 0.995), -3))
        while (vendor_id, value) in used_pairs:
            value -= 1000
        used_pairs.add((vendor_id, value))
        make_room(unit, value)
        truth_expected["P-05"].append(add(unit, jenis, value, PL, vendor_id, when, tag="near"))

    # --- P-06: pengadaan langsung melebihi batas ---
    for jenis in ("Barang/Jasa Lainnya", "Konstruksi", "Konsultansi"):
        unit = rng.choice(clean_units)
        limit = LIMITS[jenis]
        value = int(round(limit * rng.uniform(1.15, 1.6), -3))
        vendor_id = rng.choice(vendor_ids)
        while (vendor_id, value) in used_pairs:
            value += 1000
        used_pairs.add((vendor_id, value))
        make_room(unit, value)
        truth_expected["P-06"].append(add(unit, jenis, value, PL, vendor_id, random_date(), tag="over"))

    # --- P-02 dan P-03: pembayaran ganda ---
    originals = [r for r in records if not r["tag"] and r["metode"] != PL and r["unit"] in clean_units]
    chosen = rng.sample(originals, 6)
    for orig in chosen:
        orig["tag"] = "orig"
    for index, orig in enumerate(chosen):
        make_room(orig["unit"], orig["nilai"])
        same_invoice = index < 3
        copy = add(
            orig["unit"],
            orig["jenis"],
            orig["nilai"],
            orig["metode"],
            orig["vendor_id"],
            orig["tanggal"] + timedelta(days=rng.randint(2, 10)),
            tag="dup",
            invoice=orig["invoice"] if same_invoice else None,
            desc=orig["deskripsi"],
            bayar=min(orig["bayar"] + timedelta(days=rng.randint(1, 10)), as_of),
        )
        truth_expected["P-02" if same_invoice else "P-03"].extend([orig, copy])

    # --- P-08: konsentrasi vendor ---
    favored = rng.choice(vendor_ids)
    placed = 0
    while placed < 32:
        value = int(round(rng.uniform(10_000_000, 19_900_000), -3))
        when = random_date()
        jenis = "Barang/Jasa Lainnya"
        if (favored, value) in used_pairs:
            continue
        if window_sum(CONCENTRATION_UNIT, favored, jenis, when, when) + value > LIMITS[jenis]:
            continue
        make_room(CONCENTRATION_UNIT, value)
        used_pairs.add((favored, value))
        add(CONCENTRATION_UNIT, jenis, value, PL, favored, when, tag="conc")
        placed += 1

    # ---------------- vendor berbagi identitas (P-07) ----------------
    shared = rng.sample(vendors, 6)
    shared[1]["no_rekening"] = shared[0]["no_rekening"]
    shared[3]["alamat"] = shared[2]["alamat"]
    shared[5]["npwp"] = shared[4]["npwp"]
    truth_expected["P-07"] = [v["vendor_id"] for v in shared]
    truth_expected["P-08"] = [f"{CONCENTRATION_UNIT} / {favored}"]
    truth_expected["P-01"] = [BENFORD_UNIT]

    # ---------------- penomoran paket ----------------
    records.sort(key=lambda r: (r["tanggal"], r["unit"], r["nilai"]))
    for i, rec in enumerate(records, 1):
        rec["paket_id"] = f"PKT-{i:04d}"

    expected = {
        key: sorted(x["paket_id"] if isinstance(x, dict) else x for x in value)
        for key, value in truth_expected.items()
    }
    needs_verification: dict[str, list[str]] = {}
    quality_truth: list[dict] = []

    rows = [
        {
            "paket_id": r["paket_id"],
            "tanggal_kontrak": r["tanggal"].isoformat(),
            "unit_kerja": r["unit"],
            "vendor_id": r["vendor_id"],
            "deskripsi": r["deskripsi"],
            "jenis": r["jenis"],
            "metode": r["metode"],
            "nilai": r["nilai"],
            "nomor_invoice": r["invoice"],
            "tanggal_bayar": r["bayar"].isoformat(),
            "rup_id": "",
            "status_pembayaran": "lunas",
            "nilai_dibayar": r["nilai"],
        }
        for r in records
    ]

    if include_quality_issues:
        by_id = {row["paket_id"]: row for row in rows}
        dup_copy = next(r for r in truth_expected["P-02"] if r["tag"] == "dup")
        by_id[dup_copy["paket_id"]]["tanggal_kontrak"] = "2026-99-99"
        near = truth_expected["P-05"][0]
        by_id[near["paket_id"]]["vendor_id"] = "VND-9999"
        needs_verification = {"P-02": [dup_copy["paket_id"]], "P-05": [near["paket_id"]]}
        quality_truth = [
            {"rule": "Format tanggal", "dataset": "pengadaan.csv"},
            {"rule": "Referensi vendor", "dataset": "pengadaan.csv"},
        ]

    truth = {
        "as_of": as_of.isoformat(),
        "seed": seed,
        "benford_unit": BENFORD_UNIT,
        "expected_exceptions": expected,
        "needs_verification": needs_verification,
        "data_quality_issues": quality_truth,
    }
    return {"vendors": vendors, "packages": rows, "truth": truth, "vendor_by_id": vendor_by_id}


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generator data sintetis pengadaan")
    parser.add_argument("--as-of", default="2026-11-30")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data")
    parser.add_argument("--quality-issues", action="store_true", help="sisipkan isu kualitas data untuk demo")
    args = parser.parse_args()

    result = generate(date.fromisoformat(args.as_of), args.seed, args.quality_issues)
    out = Path(args.out)
    write_csv(out / "vendor_master.csv", result["vendors"])
    write_csv(out / "pengadaan.csv", result["packages"])
    (out / "_ground_truth.json").write_text(
        json.dumps(result["truth"], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Data sintetis ditulis ke {out}: {len(result['vendors'])} vendor, {len(result['packages'])} paket")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Memuat data ekspor pengadaan, memvalidasi kualitas data, dan mencatat register bukti SHA-256."""

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

REQUIRED_COLUMNS = {
    "vendor_master.csv": {
        "vendor_id",
        "nama_vendor",
        "npwp",
        "alamat",
        "no_rekening",
        "tanggal_terdaftar",
        "status",
    },
    "pengadaan.csv": {
        "paket_id",
        "tanggal_kontrak",
        "unit_kerja",
        "vendor_id",
        "deskripsi",
        "jenis",
        "metode",
        "nilai",
        "nomor_invoice",
        "tanggal_bayar",
        # Kolom pembayaran tambahan bersifat opsional untuk kompatibilitas ekspor lama.
    },
}


@dataclass
class EvidenceFile:
    name: str
    sha256: str
    rows: int
    size_bytes: int


@dataclass(frozen=True)
class DataQualityIssue:
    severity: str
    dataset: str
    rule: str
    detail: str
    # Kunci data terdampak: "pkt:PKT-0001", "vnd:VND-0001", atau "unit:<nama>".
    subjects: tuple[str, ...] = ()


@dataclass
class AuditData:
    vendors: list[dict]
    packages: list[dict]
    evidence: list[EvidenceFile] = field(default_factory=list)
    quality_issues: list[DataQualityIssue] = field(default_factory=list)
    quarantined_package_ids: set[str] = field(default_factory=set)
    quarantined_vendor_ids: set[str] = field(default_factory=set)

    @property
    def vendors_by_id(self) -> dict[str, dict]:
        return {
            v["vendor_id"]: v
            for v in self.vendors
            if v.get("vendor_id") and v["vendor_id"] not in self.quarantined_vendor_ids
        }

    @property
    def analytics_packages(self) -> list[dict]:
        """Paket yang kunci paket/vendor-nya tidak ambigu."""
        return [
            p
            for p in self.packages
            if not p.get("_quarantined")
            and p.get("paket_id") not in self.quarantined_package_ids
            and p.get("vendor_id") not in self.quarantined_vendor_ids
        ]

    @property
    def valid_packages(self) -> list[dict]:
        """Paket analitik dengan nilai valid (bilangan bulat positif)."""
        return [p for p in self.analytics_packages if p["nilai"] is not None and p["nilai"] > 0]


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_date(value: str) -> date | None:
    """Nilai kosong menghasilkan None; format tidak dikenali melempar ValueError."""
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Format tanggal tidak dikenali: {value!r}")


def parse_rupiah(value: str) -> int:
    """Menerima '150000000', 'Rp 150.000.000', atau '150,000,000'. Selain itu ValueError."""
    text = re.sub(r"^\s*rp\.?\s*", "", (value or "").strip(), flags=re.IGNORECASE)
    if re.fullmatch(r"\d+", text):
        return int(text)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", text):
        return int(re.sub(r"[.,]", "", text))
    raise ValueError(f"Nilai rupiah tidak valid: {value!r}")


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"File bukti tidak ditemukan: {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS[path.name] - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name} tidak memiliki kolom wajib: {sorted(missing)}")
        return [{k: (v or "").strip() for k, v in row.items()} for row in reader]


def _duplicates(rows: list[dict], key: str) -> list[str]:
    seen: set[str] = set()
    dup: set[str] = set()
    for row in rows:
        value = row.get(key, "")
        if not value:
            continue
        if value in seen:
            dup.add(value)
        seen.add(value)
    return sorted(dup)


def load(data_dir: str | Path, known_types: set[str] | None = None) -> AuditData:
    """Memuat data. `known_types` (opsional) adalah jenis paket yang dikenali config."""
    data_dir = Path(data_dir)
    files = {name: data_dir / name for name in REQUIRED_COLUMNS}
    raw = {name: _read_csv(path) for name, path in files.items()}
    issues: list[DataQualityIssue] = []
    vendors, packages = raw["vendor_master.csv"], raw["pengadaan.csv"]

    for number, row in enumerate(packages, 2):
        key = row["paket_id"]
        for field_name in ("tanggal_kontrak", "tanggal_bayar"):
            try:
                row[field_name] = parse_date(row[field_name])
            except ValueError:
                issues.append(
                    DataQualityIssue(
                        "Kritis",
                        "pengadaan.csv",
                        "Format tanggal",
                        f"{key} (baris {number}): {field_name} bernilai {row[field_name]!r} tidak valid; "
                        "paket dikecualikan dari uji berbasis tanggal (P-03, P-04)",
                        (f"pkt:{key}",),
                    )
                )
                row[field_name] = None
        try:
            row["nilai"] = parse_rupiah(row["nilai"])
            if row["nilai"] <= 0:
                raise ValueError("nilai harus positif")
        except ValueError:
            issues.append(
                DataQualityIssue(
                    "Kritis",
                    "pengadaan.csv",
                    "Nilai tidak valid",
                    f"{key} (baris {number}): nilai {row['nilai']!r} tidak valid; paket dikecualikan dari "
                    "uji berbasis nilai",
                    (f"pkt:{key}", f"unit:{row['unit_kerja']}"),
                )
            )
            row["nilai"] = None

    # Kolom pembayaran tambahan opsional agar ekspor lama tetap dapat dibaca.
    for row in packages:
        row["status_pembayaran"] = row.get("status_pembayaran", "").strip().lower() or (
            "lunas" if row.get("tanggal_bayar") else "belum dibayar"
        )
        raw_paid = row.get("nilai_dibayar", "").strip()
        if raw_paid:
            try:
                row["nilai_dibayar"] = parse_rupiah(raw_paid)
                if row["nilai_dibayar"] < 0:
                    raise ValueError("nilai_dibayar negatif")
            except ValueError:
                issues.append(
                    DataQualityIssue(
                        "Kritis",
                        "pengadaan.csv",
                        "Nilai pembayaran tidak valid",
                        f"{row['paket_id']}: nilai_dibayar {raw_paid!r} tidak valid",
                        (f"pkt:{row['paket_id']}",),
                    )
                )
                row["nilai_dibayar"] = None
        else:
            row["nilai_dibayar"] = (
                row["nilai"] if row["status_pembayaran"] in {"lunas", "dibayar", "paid"} else None
            )

    quarantined_packages: set[str] = set()
    quarantined_vendors: set[str] = set()
    for dataset, rows, key, prefix in (
        ("pengadaan.csv", packages, "paket_id", "pkt"),
        ("vendor_master.csv", vendors, "vendor_id", "vnd"),
    ):
        dup = _duplicates(rows, key)
        blank = [str(i) for i, row in enumerate(rows, 2) if not row.get(key)]
        if dup or blank:
            subjects = tuple(f"{prefix}:{v}" for v in dup)
            issues.append(
                DataQualityIssue(
                    "Kritis",
                    dataset,
                    "Unique key",
                    f"Nilai duplikat pada {key}: {', '.join(dup[:10]) or '-'}; "
                    f"kunci kosong pada baris: {', '.join(blank[:10]) or '-'}. "
                    "Seluruh baris dengan kunci ambigu dikecualikan dari analitik.",
                    subjects,
                )
            )
        if prefix == "pkt":
            quarantined_packages.update(dup)
            for row in rows:
                if not row.get(key) or row.get(key) in dup:
                    row["_quarantined"] = True
        else:
            quarantined_vendors.update(dup)

    master_ids = {v["vendor_id"] for v in vendors}
    orphans = [
        p
        for p in packages
        if not p["vendor_id"] or p["vendor_id"] not in master_ids or p["vendor_id"] in quarantined_vendors
    ]
    if orphans:
        ids = [p["paket_id"] for p in orphans]
        issues.append(
            DataQualityIssue(
                "Kritis",
                "pengadaan.csv",
                "Referensi vendor",
                f"{len(ids)} paket memiliki vendor_id kosong, tidak ditemukan, atau ambigu pada vendor master: "
                f"{', '.join(ids[:10])}. Seluruh paket tersebut dikecualikan dari analitik.",
                tuple(f"pkt:{i}" for i in ids),
            )
        )

    reversed_dates = [
        p["paket_id"]
        for p in packages
        if p["tanggal_kontrak"] and p["tanggal_bayar"] and p["tanggal_bayar"] < p["tanggal_kontrak"]
    ]
    if reversed_dates:
        issues.append(
            DataQualityIssue(
                "Sedang",
                "pengadaan.csv",
                "Tanggal konsisten",
                f"tanggal_bayar sebelum tanggal_kontrak: {', '.join(reversed_dates[:10])}",
                tuple(f"pkt:{i}" for i in reversed_dates),
            )
        )

    if known_types is not None:
        unknown = [p["paket_id"] for p in packages if p["jenis"] not in known_types]
        if unknown:
            issues.append(
                DataQualityIssue(
                    "Sedang",
                    "pengadaan.csv",
                    "Jenis tidak dikenal",
                    f"{len(unknown)} paket memiliki jenis di luar config; dikecualikan dari uji batas nilai "
                    f"(P-04, P-05, P-06): {', '.join(unknown[:10])}",
                    tuple(f"pkt:{i}" for i in unknown),
                )
            )

    evidence = [
        EvidenceFile(name, sha256_of(path), len(raw[name]), path.stat().st_size)
        for name, path in files.items()
    ]
    return AuditData(
        [v for v in vendors if v["vendor_id"] not in quarantined_vendors],
        packages,
        evidence,
        issues,
        quarantined_packages,
        quarantined_vendors,
    )

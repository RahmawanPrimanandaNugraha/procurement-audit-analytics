"""
Prosedur pengujian analitik atas data pengadaan (P-01 s.d. P-08).

Setiap fungsi uji menerima data dan konfigurasi, lalu mengembalikan CheckResult
berisi populasi dan daftar pengecualian. Seluruh uji hanya membaca data.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from .loader import AuditData


@dataclass
class ExceptionItem:
    account: str  # kunci pengecualian: paket_id, vendor_id, unit, atau "unit / vendor_id"
    name: str
    unit: str
    detail: str
    subjects: tuple[str, ...] = ()
    escalate: bool = False
    verify_note: str = ""


@dataclass
class CheckResult:
    check_id: str
    population: int
    population_desc: str
    exceptions: list[ExceptionItem] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.exceptions


def rupiah(value: int | float) -> str:
    return "Rp" + f"{int(round(value)):,}".replace(",", ".")


def _in_scope(pkg: dict, as_of: date) -> bool:
    """Keluarkan kontrak setelah tanggal posisi pemeriksaan."""
    return pkg["tanggal_kontrak"] is None or pkg["tanggal_kontrak"] <= as_of


def _is_paid(pkg: dict, as_of: date) -> bool:
    status = pkg.get("status_pembayaran", "").strip().lower()
    paid_date = pkg.get("tanggal_bayar")
    return status in {"lunas", "dibayar", "paid", "partially_paid", "dibayar sebagian"} and bool(
        paid_date and paid_date <= as_of
    )


def _is_pl(pkg: dict, cfg: dict) -> bool:
    return pkg["metode"].strip().lower() == cfg["pl_method_name"].lower()


def _limit(pkg: dict, cfg: dict) -> int | None:
    return cfg["pl_limits"].get(pkg["jenis"])


def _vendor_name(data: AuditData, vendor_id: str) -> str:
    return data.vendors_by_id.get(vendor_id, {}).get("nama_vendor", "(vendor tidak ada di master)")


def _item(data: AuditData, pkg: dict, detail: str) -> ExceptionItem:
    return ExceptionItem(
        pkg["paket_id"],
        _vendor_name(data, pkg["vendor_id"]),
        pkg["unit_kerja"],
        detail,
        (f"pkt:{pkg['paket_id']}", f"vnd:{pkg['vendor_id']}"),
    )


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


STOPWORDS = {"dan", "untuk", "dari", "pada", "yang", "di", "ke", "dengan"}


def _tokens(text: str) -> set[str]:
    return {w for w in _norm(text).split() if len(w) > 2 and w not in STOPWORDS}


def similarity(a: str, b: str) -> float:
    """Kemiripan Jaccard antar token deskripsi paket (0 sampai 1)."""
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta | tb else 0.0


def mask(value: str) -> str:
    """Menyamarkan identitas sensitif; hanya empat digit terakhir yang ditampilkan."""
    digits = re.sub(r"\D", "", value)
    return "***" + digits[-4:] if len(digits) > 4 else "***"


def _by_id(items: list[ExceptionItem]) -> list[ExceptionItem]:
    return sorted(items, key=lambda i: i.account)


# ----------------------------------------------------------------------
# P-01 Benford (digit pertama) per unit kerja
# ----------------------------------------------------------------------


def benford_expected(digit: int) -> float:
    return math.log10(1 + 1 / digit)


def benford_stats(values: list[int]) -> tuple[float, int, float, float]:
    """Mengembalikan (MAD, digit dengan selisih terbesar, proporsi teramati, proporsi harapan)."""
    n = len(values)
    counts = defaultdict(int)
    for value in values:
        counts[int(str(value)[0])] += 1
    deviations = {d: counts[d] / n - benford_expected(d) for d in range(1, 10)}
    mad = sum(abs(x) for x in deviations.values()) / 9
    worst = max(deviations, key=lambda d: abs(deviations[d]))
    return mad, worst, counts[worst] / n, benford_expected(worst)


def check_benford(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-01: distribusi digit pertama nilai paket per unit kerja menyimpang dari Hukum Benford."""
    settings = cfg["benford"]
    by_unit: dict[str, list[int]] = defaultdict(list)
    for pkg in data.valid_packages:
        by_unit[pkg["unit_kerja"]].append(pkg["nilai"])
    tested = {u: v for u, v in by_unit.items() if len(v) >= settings["min_records"]}
    result = CheckResult("P-01", len(tested), "unit kerja dengan jumlah paket memenuhi syarat uji")
    for unit in sorted(tested):
        values = tested[unit]
        mad, digit, observed, expected = benford_stats(values)
        if mad > settings["mad_nonconformity"]:
            result.exceptions.append(
                ExceptionItem(
                    unit,
                    unit,
                    unit,
                    f"{len(values)} paket; MAD {mad:.4f} (batas {settings['mad_nonconformity']}); selisih "
                    f"terbesar pada digit {digit}: teramati {observed:.1%} vs harapan {expected:.1%}",
                    (f"unit:{unit}",),
                )
            )
    return result


# ----------------------------------------------------------------------
# P-02 / P-03 duplikasi pembayaran
# ----------------------------------------------------------------------


def check_duplicate_invoice(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-02: invoice dengan status pembayaran lunas yang sama muncul pada beberapa paket."""
    population = [
        p
        for p in data.analytics_packages
        if p["nomor_invoice"] and _in_scope(p, as_of) and _is_paid(p, as_of)
    ]
    result = CheckResult("P-02", len(population), "paket dengan nomor invoice terisi")
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for pkg in population:
        groups[(pkg["vendor_id"], _norm(pkg["nomor_invoice"]))].append(pkg)
    for members in groups.values():
        if len(members) < 2:
            continue
        ids = ", ".join(m["paket_id"] for m in members)
        for pkg in members:
            nilai = rupiah(pkg["nilai"]) if pkg["nilai"] else "nilai tidak valid"
            result.exceptions.append(
                _item(
                    data,
                    pkg,
                    f"Invoice {pkg['nomor_invoice']} muncul pada {len(members)} paket ({ids}); nilai {nilai}",
                )
            )
    result.exceptions = _by_id(result.exceptions)
    return result


def _payment_date(pkg: dict):
    """Tanggal pembayaran bila ada; bila tidak, tanggal kontrak sebagai pengganti."""
    return pkg["tanggal_bayar"] or pkg["tanggal_kontrak"], "pembayaran" if pkg["tanggal_bayar"] else "kontrak"


def check_duplicate_amount(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-03: vendor dan nilai sama, nomor invoice berbeda, tanggal bayar (atau kontrak) berdekatan."""
    window = cfg["duplicate_window_days"]
    population = [
        p for p in data.valid_packages if _in_scope(p, as_of) and _is_paid(p, as_of) and _payment_date(p)[0]
    ]
    result = CheckResult(
        "P-03", len(population), "paket dengan nilai valid dan tanggal pembayaran atau kontrak"
    )
    groups: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for pkg in population:
        groups[(pkg["vendor_id"], pkg.get("nilai_dibayar") or pkg["nilai"])].append(pkg)
    partners: dict[str, list[tuple[dict, int, str]]] = defaultdict(list)
    by_id = {}
    for members in groups.values():
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                date_a, basis_a = _payment_date(a)
                date_b, basis_b = _payment_date(b)
                # Bandingkan jenis tanggal yang sama; bila berbeda, gunakan tanggal kontrak keduanya.
                if basis_a != basis_b:
                    date_a, date_b, basis = a["tanggal_kontrak"], b["tanggal_kontrak"], "kontrak"
                    if not (date_a and date_b):
                        continue
                else:
                    basis = basis_a
                gap = abs((date_b - date_a).days)
                if gap <= window and _norm(a["nomor_invoice"]) != _norm(b["nomor_invoice"]):
                    partners[a["paket_id"]].append((b, gap, basis))
                    partners[b["paket_id"]].append((a, gap, basis))
                    by_id[a["paket_id"]], by_id[b["paket_id"]] = a, b
    for pkg_id, pairs in partners.items():
        pkg = by_id[pkg_id]
        text = "; ".join(
            f"{o['paket_id']} (invoice {o['nomor_invoice']}, selisih tanggal {basis} {g} hari)"
            for o, g, basis in pairs
        )
        result.exceptions.append(
            _item(data, pkg, f"Nilai {rupiah(pkg['nilai'])} sama dengan {text} pada vendor yang sama")
        )
    result.exceptions = _by_id(result.exceptions)
    return result


# ----------------------------------------------------------------------
# P-04 s.d. P-06 batas nilai pengadaan langsung
# ----------------------------------------------------------------------


def _pl_packages(data: AuditData, cfg: dict) -> list[dict]:
    return [p for p in data.valid_packages if _is_pl(p, cfg) and _limit(p, cfg)]


def check_split_purchases(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-04: beberapa paket PL ke vendor/unit/jenis sama dalam jendela waktu yang jumlahnya melebihi batas."""
    window = cfg["split_window_days"]
    pl = _pl_packages(data, cfg)
    result = CheckResult("P-04", len(pl), "paket pengadaan langsung dengan nilai valid")
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for pkg in pl:
        if pkg["tanggal_kontrak"] and pkg["nilai"] <= _limit(pkg, cfg):
            groups[(pkg["unit_kerja"], pkg["vendor_id"], pkg["jenis"])].append(pkg)
    best: dict[str, tuple[int, int, dict, float]] = {}
    for (_unit, _vendor, jenis), items in groups.items():
        items.sort(key=lambda p: (p["tanggal_kontrak"], p["paket_id"]))
        limit = cfg["pl_limits"][jenis]
        for i, first in enumerate(items):
            members = [
                x for x in items[i:] if (x["tanggal_kontrak"] - first["tanggal_kontrak"]).days <= window
            ]
            total = sum(x["nilai"] for x in members)
            if len(members) >= 2 and total > limit:
                sim = min(similarity(first["deskripsi"], x["deskripsi"]) for x in members)
                for x in members:
                    if x["paket_id"] not in best or total > best[x["paket_id"]][1]:
                        best[x["paket_id"]] = (len(members), total, x, sim)
    # Cakupan lintas-vendor: hanya gunakan pengenal kebutuhan/perencanaan (RUP ID)
    # yang sama. Deskripsi teks saja tidak cukup kuat untuk mengelompokkan vendor berbeda.
    cross_vendor: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for pkg in pl:
        rup_id = str(pkg.get("rup_id", "")).strip()
        if rup_id and pkg["tanggal_kontrak"] and pkg["nilai"] <= _limit(pkg, cfg):
            cross_vendor[(pkg["unit_kerja"], pkg["jenis"], rup_id)].append(pkg)
    already_flagged = set(best)
    for (_unit, jenis, rup_id), items in cross_vendor.items():
        items.sort(key=lambda p: (p["tanggal_kontrak"], p["paket_id"]))
        limit = cfg["pl_limits"][jenis]
        for i, first in enumerate(items):
            members = [
                x for x in items[i:] if (x["tanggal_kontrak"] - first["tanggal_kontrak"]).days <= window
            ]
            if len(members) < 2 or len({x["vendor_id"] for x in members}) < 2:
                continue
            total = sum(x["nilai"] for x in members)
            if total <= limit:
                continue
            for pkg in members:
                if pkg["paket_id"] in already_flagged:
                    continue
                result.exceptions.append(
                    _item(
                        data,
                        pkg,
                        f"{len(members)} paket PL ({jenis}) pada unit yang sama, lintas "
                        f"{len({x['vendor_id'] for x in members})} vendor, dengan RUP ID {rup_id} "
                        f"dalam {window} hari berjumlah {rupiah(total)}, melebihi batas {rupiah(limit)}. "
                        "Keterkaitan kebutuhan perlu dikonfirmasi ke dokumen perencanaan.",
                    )
                )
                already_flagged.add(pkg["paket_id"])

    threshold = cfg["split_description_similarity"]
    for count, total, pkg, sim in best.values():
        limit = cfg["pl_limits"][pkg["jenis"]]
        similar = sim >= threshold
        basis = (
            "deskripsi paket mirip (indikator penguat: kebutuhan kemungkinan sama)"
            if similar
            else "deskripsi paket berbeda (perlu dikonfirmasi apakah kebutuhannya terpisah)"
        )
        item = _item(
            data,
            pkg,
            f"{count} paket PL ({pkg['jenis']}) ke vendor yang sama dalam {window} hari berjumlah "
            f"{rupiah(total)}, melebihi batas {rupiah(limit)}; nilai paket ini {rupiah(pkg['nilai'])}; {basis}",
        )
        item.escalate = similar
        result.exceptions.append(item)
    result.exceptions = _by_id(result.exceptions)
    return result


def check_near_threshold(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-05: paket PL dengan nilai tepat di bawah batas (di atas rasio ambang, tidak melebihi batas)."""
    ratio = cfg["near_threshold_ratio"]
    pl = _pl_packages(data, cfg)
    result = CheckResult("P-05", len(pl), "paket pengadaan langsung dengan nilai valid")
    for pkg in pl:
        limit = _limit(pkg, cfg)
        if ratio * limit <= pkg["nilai"] <= limit:
            result.exceptions.append(
                _item(
                    data,
                    pkg,
                    f"Nilai {rupiah(pkg['nilai'])} ({pkg['nilai'] / limit:.1%} dari batas {rupiah(limit)} "
                    f"untuk {pkg['jenis']})",
                )
            )
    result.exceptions = _by_id(result.exceptions)
    return result


def check_over_limit(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-06: paket PL dengan nilai melebihi batas."""
    pl = _pl_packages(data, cfg)
    result = CheckResult("P-06", len(pl), "paket pengadaan langsung dengan nilai valid")
    for pkg in pl:
        limit = _limit(pkg, cfg)
        if pkg["nilai"] > limit:
            result.exceptions.append(
                _item(
                    data,
                    pkg,
                    f"Nilai {rupiah(pkg['nilai'])} melebihi batas {rupiah(limit)} untuk {pkg['jenis']} "
                    f"(selisih {rupiah(pkg['nilai'] - limit)})",
                )
            )
    result.exceptions = _by_id(result.exceptions)
    return result


# ----------------------------------------------------------------------
# P-07 identitas vendor, P-08 konsentrasi
# ----------------------------------------------------------------------


def check_shared_vendor_identity(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-07: vendor berbeda dengan NPWP, nomor rekening, atau alamat yang sama."""
    vendors = [
        v
        for v in data.vendors
        if v["vendor_id"] and (not v.get("tanggal_terdaftar") or v["tanggal_terdaftar"] <= as_of.isoformat())
    ]
    result = CheckResult("P-07", len(vendors), "vendor pada vendor master")
    attributes = (
        ("NPWP", "npwp", lambda s: re.sub(r"\D", "", s)),
        ("nomor rekening", "no_rekening", lambda s: re.sub(r"\D", "", s)),
        ("alamat", "alamat", _norm),
    )
    notes: dict[str, list[str]] = defaultdict(list)
    for label, column, normalise in attributes:
        groups: dict[str, set[str]] = defaultdict(set)
        for vendor in vendors:
            value = normalise(vendor[column])
            if value:
                groups[value].add(vendor["vendor_id"])
        for value, ids in groups.items():
            if len(ids) > 1:
                for vendor_id in ids:
                    others = ", ".join(sorted(ids - {vendor_id}))
                    shown = f" ({mask(value)})" if column in ("npwp", "no_rekening") else ""
                    notes[vendor_id].append(f"{label}{shown} sama dengan {others}")
    names = {v["vendor_id"]: v["nama_vendor"] for v in vendors}
    for vendor_id in sorted(notes):
        result.exceptions.append(
            ExceptionItem(
                vendor_id, names[vendor_id], "-", "; ".join(notes[vendor_id]), (f"vnd:{vendor_id}",)
            )
        )
    return result


def check_vendor_concentration(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """P-08: satu vendor menguasai porsi besar paket PL pada satu unit kerja."""
    settings = cfg["concentration"]
    pl = _pl_packages(data, cfg)
    per_unit: dict[str, list[dict]] = defaultdict(list)
    for pkg in pl:
        per_unit[pkg["unit_kerja"]].append(pkg)
    pairs = {(p["unit_kerja"], p["vendor_id"]) for p in pl}
    result = CheckResult("P-08", len(pairs), "pasangan unit kerja dan vendor pada pengadaan langsung")
    for unit in sorted(per_unit):
        total = len(per_unit[unit])
        by_vendor: dict[str, list[dict]] = defaultdict(list)
        for pkg in per_unit[unit]:
            by_vendor[pkg["vendor_id"]].append(pkg)
        for vendor_id in sorted(by_vendor):
            items = by_vendor[vendor_id]
            share = len(items) / total
            unit_value = sum(p["nilai"] for p in per_unit[unit])
            value_share = sum(i["nilai"] for i in items) / unit_value
            if len(items) >= settings["min_contracts"] and share >= settings["min_share"]:
                result.exceptions.append(
                    ExceptionItem(
                        f"{unit} / {vendor_id}",
                        _vendor_name(data, vendor_id),
                        unit,
                        f"{len(items)} dari {total} paket PL unit ini ({share:.0%}), total "
                        f"{rupiah(sum(i['nilai'] for i in items))} ({value_share:.0%} dari nilai PL unit; "
                        "porsi nilai bersifat informasi tambahan karena sangat dipengaruhi paket bernilai besar)",
                        (f"vnd:{vendor_id}", f"unit:{unit}"),
                    )
                )
    return result


ALL_CHECKS = [
    check_benford,
    check_duplicate_invoice,
    check_duplicate_amount,
    check_split_purchases,
    check_near_threshold,
    check_over_limit,
    check_shared_vendor_identity,
    check_vendor_concentration,
]


def annotate_data_quality(results: list[CheckResult], data: AuditData) -> None:
    """Tandai pengecualian yang kuncinya terdampak isu kualitas data sebagai 'perlu verifikasi'."""
    affected: dict[str, set[str]] = defaultdict(set)
    for issue in data.quality_issues:
        for subject in issue.subjects:
            affected[subject].add(issue.rule)
    for result in results:
        for item in result.exceptions:
            rules = sorted({r for s in item.subjects for r in affected.get(s, ())})
            if rules:
                item.verify_note = f"data terkait memiliki isu kualitas data ({', '.join(rules)}); hasil uji dapat terpengaruh"


def run_all(data: AuditData, cfg: dict, as_of: date) -> list[CheckResult]:
    results = [check(data, cfg, as_of) for check in ALL_CHECKS]
    annotate_data_quality(results, data)
    return results

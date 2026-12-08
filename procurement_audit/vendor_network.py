"""Analisis relasi vendor berdasarkan atribut identitas yang sama.

Modul ini menghasilkan indikator hubungan untuk ditelaah pemeriksa. Nilai identitas
mentah tidak pernah dikembalikan; hanya nilai yang sudah disamarkan yang disajikan.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import combinations


@dataclass(frozen=True)
class VendorRelationship:
    vendor_a: str
    name_a: str
    vendor_b: str
    name_b: str
    shared_attributes: tuple[str, ...]
    masked_identifiers: tuple[str, ...]
    strength: str
    explanation: str


def _digits(value: str) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _normalise_address(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def _usable(value: str) -> bool:
    text = str(value or "").strip().lower()
    return text not in {"", "-", "n/a", "na", "null", "none", "tidak ada", "0"}


def _mask(value: str) -> str:
    digits = _digits(value)
    if len(digits) <= 4:
        return "***"
    return "***" + digits[-4:]


def _eligible(vendor: dict, as_of: date) -> bool:
    registered = str(vendor.get("tanggal_terdaftar", "")).strip()
    if registered and registered > as_of.isoformat():
        return False
    status = str(vendor.get("status", "")).strip().lower()
    return status not in {"nonaktif", "tidak aktif", "inactive", "dihapus"}


def analyze_vendor_relationships(vendors: list[dict], as_of: date) -> list[VendorRelationship]:
    """Temukan pasangan vendor dengan NPWP, rekening, atau alamat identik.

    NPWP dan rekening diperlakukan sebagai indikator kuat. Alamat identik merupakan
    indikator lemah karena beberapa vendor sah dapat memakai alamat kantor yang sama.
    """
    eligible = [
        v for v in vendors
        if _usable(v.get("vendor_id")) and _eligible(v, as_of)
    ]
    indexes: dict[str, dict[str, set[str]]] = {
        "NPWP": defaultdict(set),
        "Rekening": defaultdict(set),
        "Alamat": defaultdict(set),
    }
    raw_values: dict[tuple[str, str], str] = {}
    by_id = {str(v["vendor_id"]): v for v in eligible}

    for vendor in eligible:
        vendor_id = str(vendor["vendor_id"])
        for label, field, normaliser in (
            ("NPWP", "npwp", _digits),
            ("Rekening", "no_rekening", _digits),
            ("Alamat", "alamat", _normalise_address),
        ):
            raw = str(vendor.get(field, "") or "").strip()
            value = normaliser(raw)
            if not _usable(raw) or not value or (label != "Alamat" and len(value) < 6):
                continue
            indexes[label][value].add(vendor_id)
            raw_values[(label, value)] = raw

    pair_attributes: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for label, groups in indexes.items():
        for value, ids in groups.items():
            if len(ids) < 2:
                continue
            for a, b in combinations(sorted(ids), 2):
                pair_attributes[(a, b)].append((label, value))

    output = []
    for (a, b), matches in sorted(pair_attributes.items()):
        labels = tuple(sorted({label for label, _ in matches}))
        masked = tuple(
            f"{label}: {_mask(raw_values[(label, value)]) if label != 'Alamat' else 'alamat identik'}"
            for label, value in sorted(matches)
        )
        strong = bool({"NPWP", "Rekening"} & set(labels))
        strength = "Tinggi" if strong else "Rendah"
        name_a = str(by_id[a].get("nama_vendor", a))
        name_b = str(by_id[b].get("nama_vendor", b))
        explanation = (
            "Terdapat kesamaan NPWP dan/atau rekening. Periksa legalitas, kepemilikan, "
            "dokumen registrasi, dan validitas data sumber."
            if strong
            else "Hanya alamat yang sama. Indikator ini lemah dan dapat terjadi secara sah, "
            "misalnya beberapa vendor berada di gedung atau kawasan yang sama."
        )
        output.append(
            VendorRelationship(
                a, name_a, b, name_b, labels, masked, strength, explanation
            )
        )
    return output


def relationship_summary(relationships: list[VendorRelationship]) -> dict[str, int]:
    return {
        "pasangan": len(relationships),
        "indikator_tinggi": sum(r.strength == "Tinggi" for r in relationships),
        "indikator_rendah": sum(r.strength == "Rendah" for r in relationships),
        "vendor_terkait": len({
            vendor_id
            for r in relationships
            for vendor_id in (r.vendor_a, r.vendor_b)
        }),
    }

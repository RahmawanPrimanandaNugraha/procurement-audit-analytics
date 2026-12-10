"""Pengujian analisis relasi vendor dan perlindungan identitas."""

import unittest
from datetime import date

from procurement_audit.vendor_network import (
    analyze_vendor_relationships,
    relationship_summary,
)


class TestVendorNetwork(unittest.TestCase):
    def setUp(self):
        self.vendors = [
            {
                "vendor_id": "V1",
                "nama_vendor": "PT Alpha",
                "npwp": "12.345.678.9-012.000",
                "no_rekening": "001234567890",
                "alamat": "Jl. Mawar No. 1",
                "tanggal_terdaftar": "2020-01-01",
                "status": "Aktif",
            },
            {
                "vendor_id": "V2",
                "nama_vendor": "CV Beta",
                "npwp": "123456789012000",
                "no_rekening": "998877665544",
                "alamat": "Jl. Mawar No. 1",
                "tanggal_terdaftar": "2021-01-01",
                "status": "Aktif",
            },
            {
                "vendor_id": "V3",
                "nama_vendor": "PT Gamma",
                "npwp": "999999999999999",
                "no_rekening": "777777777777",
                "alamat": "Jl. Kenanga No. 9",
                "tanggal_terdaftar": "2027-01-01",
                "status": "Aktif",
            },
            {
                "vendor_id": "V4",
                "nama_vendor": "PT Delta",
                "npwp": "",
                "no_rekening": "-",
                "alamat": "Jl. Mawar No. 1",
                "tanggal_terdaftar": "2019-01-01",
                "status": "Nonaktif",
            },
        ]

    def test_detects_shared_npwp_and_address(self):
        relationships = analyze_vendor_relationships(self.vendors, date(2026, 11, 30))
        pair = next(r for r in relationships if {r.vendor_a, r.vendor_b} == {"V1", "V2"})
        self.assertEqual(set(pair.shared_attributes), {"NPWP", "Alamat"})
        self.assertEqual(pair.strength, "Tinggi")

    def test_masks_sensitive_identifiers(self):
        relationships = analyze_vendor_relationships(self.vendors, date(2026, 11, 30))
        pair = next(r for r in relationships if {r.vendor_a, r.vendor_b} == {"V1", "V2"})
        rendered = " ".join(pair.masked_identifiers)
        self.assertNotIn("123456789012000", rendered)
        self.assertIn("***2000", rendered)

    def test_address_only_is_low_strength(self):
        vendors = [dict(v) for v in self.vendors[:2]]
        vendors[0]["npwp"] = "111111111111111"
        vendors[1]["npwp"] = "222222222222222"
        vendors[0]["no_rekening"] = "111111111111"
        vendors[1]["no_rekening"] = "222222222222"
        relationships = analyze_vendor_relationships(vendors, date(2026, 11, 30))
        self.assertEqual(len(relationships), 1)
        self.assertEqual(relationships[0].strength, "Rendah")

    def test_excludes_future_and_inactive_vendors(self):
        relationships = analyze_vendor_relationships(self.vendors, date(2026, 11, 30))
        ids = {r.vendor_a for r in relationships} | {r.vendor_b for r in relationships}
        self.assertNotIn("V3", ids)
        self.assertNotIn("V4", ids)

    def test_ignores_empty_and_placeholder_values(self):
        vendors = [
            {"vendor_id": "A", "npwp": "-", "no_rekening": "", "alamat": ""},
            {"vendor_id": "B", "npwp": "-", "no_rekening": "", "alamat": ""},
        ]
        self.assertEqual(analyze_vendor_relationships(vendors, date(2026, 11, 30)), [])

    def test_summary_counts_unique_vendors(self):
        relationships = analyze_vendor_relationships(self.vendors, date(2026, 11, 30))
        summary = relationship_summary(relationships)
        self.assertEqual(summary["pasangan"], 1)
        self.assertEqual(summary["indikator_tinggi"], 1)
        self.assertEqual(summary["vendor_terkait"], 2)


if __name__ == "__main__":
    unittest.main()

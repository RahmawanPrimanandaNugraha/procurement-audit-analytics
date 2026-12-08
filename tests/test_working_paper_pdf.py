"""Tests for draft PDF working paper generation."""

import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from procurement_audit.checks import CheckResult, ExceptionItem
from procurement_audit.working_paper_pdf import generate_working_paper_pdf

ROOT = Path(__file__).resolve().parents[1]


class TestWorkingPaperPdf(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / "procurement_audit" / "audit_config.json").read_text(encoding="utf-8"))
        self.exception = ExceptionItem(
            account="PKT-001",
            name="Vendor A",
            unit="Unit A",
            detail="Invoice yang sama ditemukan pada dua paket.",
        )
        self.result = CheckResult(
            check_id="P-02",
            population=20,
            population_desc="paket dengan nomor invoice terisi",
            exceptions=[self.exception],
        )
        self.case = {
            "case_id": "EXC-123",
            "procedure_id": "P-02",
            "object_id": "PKT-001",
            "status": "Belum Diverifikasi",
            "verified_by": "",
            "verified_at": None,
            "auditor_note": "",
            "entity_response": "",
            "verification_conclusion": "",
        }

    def test_generates_draft_pdf_with_evidence_and_verification(self):
        pdf = generate_working_paper_pdf(
            case=self.case,
            result=self.result,
            cfg=self.cfg,
            entity_name="Entitas Contoh",
            as_of=date(2026, 11, 30),
            source_evidence=[
                SimpleNamespace(
                    name="pengadaan.csv",
                    rows=20,
                    size_bytes=1234,
                    sha256="a" * 64,
                )
            ],
            evidence_items=[
                {
                    "evidence_id": 1,
                    "evidence_ref": "B-001",
                    "original_filename": "invoice.pdf",
                    "description": "Invoice paket",
                    "collected_by": "Pemeriksa",
                    "collected_at": "2026-12-01T10:00:00+00:00",
                    "size_bytes": 100,
                    "sha256": "b" * 64,
                }
            ],
            evidence_integrity={1: {"valid": True}},
            generated_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )

        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertGreater(len(pdf), 1000)

    def test_rejects_case_without_matching_exception(self):
        self.case["object_id"] = "PKT-404"
        with self.assertRaisesRegex(ValueError, "Pengecualian tidak ditemukan"):
            generate_working_paper_pdf(
                case=self.case,
                result=self.result,
                cfg=self.cfg,
                entity_name="Entitas Contoh",
                as_of=date(2026, 11, 30),
            )

    def test_rejects_mismatched_procedure(self):
        self.case["procedure_id"] = "P-03"
        with self.assertRaisesRegex(ValueError, "tidak cocok"):
            generate_working_paper_pdf(
                case=self.case,
                result=self.result,
                cfg=self.cfg,
                entity_name="Entitas Contoh",
                as_of=date(2026, 11, 30),
            )


if __name__ == "__main__":
    unittest.main()

"""Pengujian register bukti dan alur verifikasi lokal."""

import tempfile
import unittest
from pathlib import Path

from procurement_audit.evidence import (
    STATUSES,
    add_evidence,
    get_case,
    list_cases,
    list_events,
    list_evidence,
    make_case_id,
    sync_exception_cases,
    update_verification,
    verify_evidence_integrity,
)


class TestEvidenceWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "register.sqlite3"
        self.evidence_root = self.root / "evidence"
        self.case_id = make_case_id("P-02", "PKT-001", "Vendor A", "Invoice duplikat")
        sync_exception_cases(
            self.db,
            [
                {
                    "case_id": self.case_id,
                    "procedure_id": "P-02",
                    "object_id": "PKT-001",
                    "object_name": "Vendor A",
                    "unit_name": "Unit A",
                    "detail": "Invoice duplikat",
                    "risk_level": "Tinggi",
                }
            ],
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_sync_is_idempotent_and_preserves_verification(self):
        update_verification(
            self.db,
            self.case_id,
            "Sedang Diverifikasi",
            "Catatan awal",
            "Menunggu jawaban",
            "",
            "Auditor A",
        )
        sync_exception_cases(
            self.db,
            [
                {
                    "case_id": self.case_id,
                    "procedure_id": "P-02",
                    "object_id": "PKT-001",
                    "object_name": "Vendor A",
                    "detail": "Invoice duplikat",
                    "risk_level": "Sedang",
                }
            ],
        )
        case = get_case(self.db, self.case_id)
        self.assertEqual(case["status"], "Sedang Diverifikasi")
        self.assertEqual(case["auditor_note"], "Catatan awal")
        self.assertEqual(case["risk_level"], "Sedang")
        self.assertEqual(len(list_cases(self.db)), 1)

    def test_verification_status_validation(self):
        with self.assertRaises(ValueError):
            update_verification(self.db, self.case_id, "Selesai", "", "", "", "")
        self.assertEqual(len(STATUSES), 4)

    def test_update_verification_records_event(self):
        update_verification(
            self.db,
            self.case_id,
            "Terverifikasi",
            "Dokumen sesuai",
            "Entitas mengonfirmasi",
            "Sesuai bukti",
            "Auditor B",
        )
        case = get_case(self.db, self.case_id)
        self.assertIsNotNone(case["verified_at"])
        self.assertEqual(case["verified_by"], "Auditor B")
        self.assertEqual(list_events(self.db, self.case_id)[0]["event_type"], "VERIFICATION_UPDATED")

    def test_evidence_hash_and_integrity(self):
        item = add_evidence(
            self.db,
            self.evidence_root,
            self.case_id,
            "../kontrak.pdf",
            b"contoh isi dokumen",
            "application/pdf",
            "Kontrak paket",
            "Auditor A",
            "B-001",
        )
        self.assertEqual(len(item["sha256"]), 64)
        self.assertNotIn("/", item["original_filename"])
        self.assertTrue(verify_evidence_integrity(self.evidence_root, item)["valid"])
        self.assertEqual(len(list_evidence(self.db, self.case_id)), 1)

    def test_duplicate_evidence_upload_is_deduplicated(self):
        first = add_evidence(
            self.db,
            self.evidence_root,
            self.case_id,
            "file.txt",
            b"same content",
            collected_by="Auditor",
        )
        second = add_evidence(
            self.db,
            self.evidence_root,
            self.case_id,
            "renamed.txt",
            b"same content",
            collected_by="Auditor",
        )
        self.assertEqual(first["evidence_id"], second["evidence_id"])
        self.assertEqual(len(list_evidence(self.db, self.case_id)), 1)

    def test_modified_file_fails_integrity_check(self):
        item = add_evidence(
            self.db,
            self.evidence_root,
            self.case_id,
            "bukti.txt",
            b"original",
            collected_by="Auditor",
        )
        path = self.evidence_root / item["relative_path"]
        path.write_bytes(b"modified")
        result = verify_evidence_integrity(self.evidence_root, item)
        self.assertFalse(result["valid"])

    def test_rejects_empty_and_oversized_evidence(self):
        with self.assertRaises(ValueError):
            add_evidence(self.db, self.evidence_root, self.case_id, "empty.txt", b"")
        with self.assertRaises(ValueError):
            add_evidence(
                self.db,
                self.evidence_root,
                self.case_id,
                "large.bin",
                b"x" * (50 * 1024 * 1024 + 1),
            )

    def test_unknown_case_cannot_receive_evidence(self):
        with self.assertRaises(KeyError):
            add_evidence(self.db, self.evidence_root, "UNKNOWN", "file.txt", b"data")


if __name__ == "__main__":
    unittest.main()

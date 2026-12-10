"""Pengujian akurasi analitik terhadap ground truth, kualitas data, config, dan laporan."""

from __future__ import annotations

import contextlib
import copy
import csv
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from generate_data import generate, write_csv  # noqa: E402

from procurement_audit.__main__ import main as cli_main  # noqa: E402
from procurement_audit.checks import benford_stats, mask, run_all, rupiah, similarity  # noqa: E402
from procurement_audit.loader import load, parse_rupiah  # noqa: E402
from procurement_audit.report import (  # noqa: E402
    _safe_csv_cell,
    md_cell,
    risk_for,
    validate_config,
    write_reports,
)

CONFIG_PATH = str(ROOT / "config" / "audit_config.json")
CONFIG = json.loads(Path(CONFIG_PATH).read_text(encoding="utf-8"))
AS_OF = date(2026, 11, 30)
SEEDS = [1, 7, 42, 2024, 99999]


def build_dataset(folder: Path, seed: int, quality_issues: bool = False) -> dict:
    result = generate(AS_OF, seed, include_quality_issues=quality_issues)
    write_csv(folder / "vendor_master.csv", result["vendors"])
    write_csv(folder / "pengadaan.csv", result["packages"])
    return result["truth"]


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_folder(folder: Path):
    return load(folder, set(CONFIG["pl_limits"]))


class TestDetectionAccuracy(unittest.TestCase):
    def test_matches_ground_truth_for_multiple_seeds(self):
        for seed in SEEDS:
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                truth = build_dataset(folder, seed)
                data = load_folder(folder)
                self.assertEqual(data.quality_issues, [])
                for result in run_all(data, CONFIG, AS_OF):
                    got = sorted(item.account for item in result.exceptions)
                    self.assertEqual(
                        got, truth["expected_exceptions"][result.check_id], f"{result.check_id} seed={seed}"
                    )
                    self.assertFalse(any(item.verify_note for item in result.exceptions))

    def test_demo_fixture_flags_only_affected_exceptions(self):
        for seed in SEEDS:
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                truth = build_dataset(folder, seed, quality_issues=True)
                data = load_folder(folder)
                found = {(i.rule, i.dataset) for i in data.quality_issues}
                self.assertEqual(found, {(i["rule"], i["dataset"]) for i in truth["data_quality_issues"]})
                for result in run_all(data, CONFIG, AS_OF):
                    got = sorted(item.account for item in result.exceptions)
                    self.assertEqual(got, truth["expected_exceptions"][result.check_id], result.check_id)
                    flagged = sorted(item.account for item in result.exceptions if item.verify_note)
                    self.assertEqual(
                        flagged, truth["needs_verification"].get(result.check_id, []), result.check_id
                    )


class TestRules(unittest.TestCase):
    def test_benford_conforming_and_uniform_digits(self):
        conforming = [round(10 ** (6 + 3 * (i + 0.5) / 900), -3) for i in range(900)]
        self.assertLess(benford_stats([int(v) for v in conforming])[0], 0.005)
        uniform = [int(d * 10**7) for d in range(1, 10) for _ in range(20)]
        self.assertGreater(benford_stats(uniform)[0], 0.05)

    def test_parse_rupiah(self):
        self.assertEqual(parse_rupiah("150000000"), 150_000_000)
        self.assertEqual(parse_rupiah("Rp 150.000.000"), 150_000_000)
        self.assertEqual(parse_rupiah("150,000,000"), 150_000_000)
        for bad in ("", "abc", "1.5e8", "150.00"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_rupiah(bad)
        self.assertEqual(rupiah(1234567), "Rp1.234.567")

    def test_package_exactly_at_limit_is_near_threshold_not_over_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            target = next(
                r for r in rows if r["metode"] == "Pengadaan Langsung" and r["jenis"] == "Konsultansi"
            )
            target["nilai"] = "100000000"
            write_csv(folder / "pengadaan.csv", rows)
            results = {r.check_id: r for r in run_all(load_folder(folder), CONFIG, AS_OF)}
            self.assertIn(target["paket_id"], [i.account for i in results["P-05"].exceptions])
            self.assertNotIn(target["paket_id"], [i.account for i in results["P-06"].exceptions])

    def test_near_threshold_lower_boundary_and_benign_below_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            truth = build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            known_near = set(truth["expected_exceptions"]["P-05"])
            candidates = [
                row
                for row in rows
                if row["metode"] == CONFIG["pl_method_name"]
                and row["jenis"] == "Barang/Jasa Lainnya"
                and row["paket_id"] not in known_near
            ]
            below_boundary, at_boundary = candidates[:2]
            limit = CONFIG["pl_limits"]["Barang/Jasa Lainnya"]
            below_boundary["nilai"] = str(int(limit * 0.89))
            at_boundary["nilai"] = str(int(limit * CONFIG["near_threshold_ratio"]))
            write_csv(folder / "pengadaan.csv", rows)

            result = next(
                item for item in run_all(load_folder(folder), CONFIG, AS_OF) if item.check_id == "P-05"
            )
            flagged = {item.account for item in result.exceptions}
            self.assertNotIn(below_boundary["paket_id"], flagged)
            self.assertIn(at_boundary["paket_id"], flagged)

    def test_similarity_and_mask(self):
        self.assertEqual(similarity("Pengadaan alat tulis kantor", "pengadaan alat tulis kantor"), 1.0)
        self.assertLess(similarity("Pengadaan alat tulis kantor", "Jasa kebersihan gedung"), 0.2)
        self.assertEqual(mask("1234567890"), "***7890")
        self.assertEqual(mask("12"), "***")

    def test_duplicate_amount_uses_payment_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            truth = build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            ids = set(truth["expected_exceptions"]["P-03"])
            pair = [r for r in rows if r["paket_id"] in ids]
            first = next(
                r for r in pair if r["vendor_id"] == pair[0]["vendor_id"] and r["nilai"] == pair[0]["nilai"]
            )
            twin = next(
                r
                for r in pair
                if r is not first and (r["vendor_id"], r["nilai"]) == (first["vendor_id"], first["nilai"])
            )
            twin["tanggal_bayar"] = (
                date.fromisoformat(first["tanggal_bayar"]).replace(year=2027)
            ).isoformat()
            write_csv(folder / "pengadaan.csv", rows)
            flagged = {
                i.account
                for i in {r.check_id: r for r in run_all(load_folder(folder), CONFIG, AS_OF)}[
                    "P-03"
                ].exceptions
            }
            self.assertNotIn(first["paket_id"], flagged)
            self.assertNotIn(twin["paket_id"], flagged)

    def test_split_with_different_descriptions_is_reported_but_not_escalated(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            truth = build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            split_ids = set(truth["expected_exceptions"]["P-04"])
            for index, row in enumerate(r for r in rows if r["paket_id"] in split_ids):
                row["deskripsi"] = f"kebutuhan{index}x unikum{index}y"
            write_csv(folder / "pengadaan.csv", rows)
            result = {r.check_id: r for r in run_all(load_folder(folder), CONFIG, AS_OF)}["P-04"]
            self.assertEqual(
                sorted(i.account for i in result.exceptions), truth["expected_exceptions"]["P-04"]
            )
            self.assertFalse(any(i.escalate for i in result.exceptions))

    def test_split_across_vendors_uses_shared_rup_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            candidates = [
                r for r in rows if r["metode"] == "Pengadaan Langsung" and r["jenis"] == "Barang/Jasa Lainnya"
            ]
            first, second = (
                candidates[0],
                next(
                    r
                    for r in candidates[1:]
                    if r["unit_kerja"] == candidates[0]["unit_kerja"]
                    and r["vendor_id"] != candidates[0]["vendor_id"]
                ),
            )
            first["nilai"] = "120000000"
            second["nilai"] = "120000000"
            first["rup_id"] = second["rup_id"] = "RUP-TEST-001"
            second["tanggal_kontrak"] = first["tanggal_kontrak"]
            write_csv(folder / "pengadaan.csv", rows)
            result = next(r for r in run_all(load_folder(folder), CONFIG, AS_OF) if r.check_id == "P-04")
            flagged = {item.account for item in result.exceptions}
            self.assertTrue({first["paket_id"], second["paket_id"]} <= flagged)
            self.assertTrue(
                any("lintas" in item.detail and "RUP ID" in item.detail for item in result.exceptions)
            )

    def test_split_with_same_description_is_escalated(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            result = {r.check_id: r for r in run_all(load_folder(folder), CONFIG, AS_OF)}["P-04"]
            self.assertTrue(all(i.escalate for i in result.exceptions))

    def test_risk_is_derived_from_config(self):
        expected = {
            "P-01": "Sedang",
            "P-02": "Tinggi",
            "P-03": "Sedang",
            "P-04": "Tinggi",
            "P-05": "Sedang",
            "P-06": "Tinggi",
            "P-07": "Tinggi",
            "P-08": "Sedang",
        }
        for check_id, risk in expected.items():
            self.assertEqual(risk_for(check_id, CONFIG), risk)


class TestDataQuality(unittest.TestCase):
    def _mutate(self, folder: Path, change) -> None:
        rows = read_rows(folder / "pengadaan.csv")
        change(rows)
        write_csv(folder / "pengadaan.csv", rows)

    def test_invalid_value_is_excluded_and_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            target_id = {}

            def change(rows):
                target = next(r for r in rows if r["metode"] == "Pengadaan Langsung")
                target["nilai"] = "-5"
                target_id["id"] = target["paket_id"]

            self._mutate(folder, change)
            data = load_folder(folder)
            rules = {i.rule for i in data.quality_issues}
            self.assertIn("Nilai tidak valid", rules)
            self.assertNotIn(target_id["id"], [p["paket_id"] for p in data.valid_packages])
            for result in run_all(data, CONFIG, AS_OF):
                self.assertNotIn(
                    target_id["id"], [i.account for i in result.exceptions if result.check_id != "P-02"]
                )

    def test_duplicate_package_id_and_unknown_type_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)

            def change(rows):
                rows.append(dict(rows[0]))
                rows[1]["jenis"] = "Jenis Aneh"

            self._mutate(folder, change)
            rules = {i.rule for i in load_folder(folder).quality_issues}
            self.assertTrue({"Unique key", "Jenis tidak dikenal"} <= rules)

    def test_duplicate_package_keys_are_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            duplicate = dict(rows[0])
            rows.append(duplicate)
            write_csv(folder / "pengadaan.csv", rows)
            data = load_folder(folder)
            self.assertIn(duplicate["paket_id"], data.quarantined_package_ids)
            self.assertFalse(any(p["paket_id"] == duplicate["paket_id"] for p in data.analytics_packages))
            self.assertTrue(any(i.rule == "Unique key" for i in data.quality_issues))

    def test_duplicate_vendor_keys_quarantine_linked_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            vendors = read_rows(folder / "vendor_master.csv")
            duplicated_vendor = dict(vendors[0])
            vendors.append(duplicated_vendor)
            write_csv(folder / "vendor_master.csv", vendors)
            data = load_folder(folder)
            vendor_id = duplicated_vendor["vendor_id"]
            self.assertIn(vendor_id, data.quarantined_vendor_ids)
            self.assertNotIn(vendor_id, data.vendors_by_id)
            self.assertFalse(any(p["vendor_id"] == vendor_id for p in data.analytics_packages))

    def test_payment_status_and_cutoff_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            paid = next(r for r in rows if r["nomor_invoice"])
            paid["status_pembayaran"] = "belum dibayar"
            paid["tanggal_bayar"] = ""
            write_csv(folder / "pengadaan.csv", rows)
            data = load_folder(folder)
            p02 = next(r for r in run_all(data, CONFIG, AS_OF) if r.check_id == "P-02")
            self.assertNotIn(paid["paket_id"], [i.account for i in p02.exceptions])

    def test_contract_after_as_of_is_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            rows = read_rows(folder / "pengadaan.csv")
            target = next(r for r in rows if r["metode"] == "Pengadaan Langsung")
            target["tanggal_kontrak"] = "2026-12-01"
            write_csv(folder / "pengadaan.csv", rows)
            results = {r.check_id: r for r in run_all(load_folder(folder), CONFIG, AS_OF)}
            self.assertNotIn(target["paket_id"], [i.account for i in results["P-05"].exceptions])

    def test_missing_column_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            (folder / "vendor_master.csv").write_text("id,nama\n1,x\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_folder(folder)

    def test_hash_changes_when_evidence_is_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            before = {i.name: i.sha256 for i in load_folder(folder).evidence}
            with (folder / "pengadaan.csv").open("a", encoding="utf-8") as f:
                f.write("\n")
            after = {i.name: i.sha256 for i in load_folder(folder).evidence}
            self.assertNotEqual(before["pengadaan.csv"], after["pengadaan.csv"])
            self.assertEqual(before["vendor_master.csv"], after["vendor_master.csv"])


class TestReport(unittest.TestCase):
    def test_reports_are_written_and_sections_numbered(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42, quality_issues=True)
            data = load_folder(folder)
            results = run_all(data, CONFIG, AS_OF)
            paths = write_reports(folder / "out", results, data.evidence, CONFIG, AS_OF, data.quality_issues)
            md = paths["markdown"].read_text(encoding="utf-8")
            html = paths["html"].read_text(encoding="utf-8")
            for section in ("Kondisi", "Kriteria", "Sebab", "Akibat", "Rekomendasi"):
                self.assertIn(section, md)
            numbers = [line.split(".")[0][3:] for line in md.splitlines() if line.startswith("## ")]
            self.assertEqual(numbers, [str(i) for i in range(1, 9)])
            self.assertEqual(html.count("<h2>6. Kualitas Data dan Integritas Bukti</h2>"), 1)
            self.assertIn("2 pengecualian ditandai *perlu verifikasi*", md)
            self.assertNotIn("{", md.split("## 3.")[1].split("## 4.")[0])
            with paths["csv"].open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), sum(len(r.exceptions) for r in results))
            self.assertEqual(sum(1 for r in rows if r["catatan_verifikasi_kualitas_data"]), 2)
            self.assertEqual(
                {r["status_verifikasi"] for r in rows}, {"Belum diverifikasi", "Perlu verifikasi data"}
            )
            self.assertIn("Temuan Sementara", md)
            self.assertIn("Tahapan dari analitik ke temuan", md)

    def test_csv_formula_injection_is_neutralized(self):
        for value in ("=1+1", "+SUM(A1:A2)", "-1+2", "@cmd"):
            with self.subTest(value=value):
                self.assertTrue(_safe_csv_cell(value).startswith("'"))
        self.assertEqual(_safe_csv_cell("Vendor normal"), "Vendor normal")
        for value in ("\t=1+1", "\r\n=1+1"):
            self.assertTrue(_safe_csv_cell(value).startswith("'"))
        self.assertEqual(_safe_csv_cell("tn=bukan formula"), "tn=bukan formula")

    def test_markdown_cell_escapes_pipe(self):
        self.assertEqual(md_cell("a|b\nc"), "a\\|b c")


class TestEndToEnd(unittest.TestCase):
    def test_cli_on_shipped_datasets_matches_ground_truth_counts(self):
        for folder in ("data", "data_quality_demo"):
            with self.subTest(folder=folder), tempfile.TemporaryDirectory() as tmp:
                truth = json.loads((ROOT / folder / "_ground_truth.json").read_text(encoding="utf-8"))
                expected = sum(len(v) for v in truth["expected_exceptions"].values())
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli_main(
                        [
                            "--config",
                            CONFIG_PATH,
                            "--data",
                            str(ROOT / folder),
                            "--as-of",
                            "2026-11-30",
                            "--out",
                            tmp,
                        ]
                    )
                self.assertEqual(code, 0)
                self.assertIn(f"Total pengecualian: {expected}", stdout.getvalue())
                for name in (
                    "laporan_hasil_analitik.md",
                    "laporan_hasil_analitik.html",
                    "kertas_kerja_pengecualian.csv",
                ):
                    self.assertTrue((Path(tmp) / name).exists())

    def test_cli_rejects_bad_as_of_and_missing_data(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(
                cli_main(["--config", CONFIG_PATH, "--as-of", "30-11-2026", "--data", str(ROOT / "data")]), 2
            )
            self.assertEqual(cli_main(["--config", CONFIG_PATH, "--data", str(ROOT / "tidak_ada")]), 2)
        self.assertIn("Format --as-of tidak valid", stderr.getvalue())
        self.assertIn("Gagal memuat data", stderr.getvalue())


class TestConfigValidation(unittest.TestCase):
    def test_shipped_config_is_valid(self):
        validate_config(CONFIG)

    def test_invalid_values_are_rejected(self):
        cases = [
            ("pl_limits", {"Barang/Jasa Lainnya": -1}),
            ("near_threshold_ratio", 1.5),
            ("split_window_days", 0),
            ("split_description_similarity", 2),
            ("benford", {"min_records": 0, "mad_nonconformity": 0.015}),
            ("concentration", {"min_contracts": 10}),
        ]
        for key, value in cases:
            cfg = copy.deepcopy(CONFIG)
            cfg[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_config(cfg)

    def test_missing_risk_profile_is_rejected(self):
        cfg = copy.deepcopy(CONFIG)
        del cfg["risk_profiles"]["P-05"]
        with self.assertRaisesRegex(ValueError, "P-05"):
            validate_config(cfg)

    def test_cli_returns_error_code_instead_of_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "config.json"
            cfg = copy.deepcopy(CONFIG)
            del cfg["risk_profiles"]
            bad.write_text(json.dumps(cfg), encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = cli_main(["--config", str(bad), "--data", str(ROOT / "data")])
            self.assertEqual(code, 2)
            self.assertIn("Konfigurasi tidak valid", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()

"""Penyusunan laporan hasil pengujian analitik pengadaan."""

from __future__ import annotations

import csv
import html
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .catalog import CATALOG, ControlSpec
from .checks import CheckResult
from .loader import EvidenceFile

RISK_ORDER = {"Tinggi": 0, "Sedang": 1, "Rendah": 2}
MONTHS = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]
LIMITATIONS = [
    "Pengujian bergantung pada kelengkapan dan keakuratan data yang diserahkan entitas.",
    "Unsur sebab merupakan dugaan dan harus dikonfirmasi melalui permintaan keterangan.",
    "Hasil analitik adalah indikator yang harus ditelusuri ke dokumen sumber (kontrak, BAST, bukti bayar); tool ini tidak menyimpulkan adanya kecurangan.",
    "Batas nilai pengadaan langsung pada config perlu diverifikasi ke ketentuan yang berlaku pada tanggal kontrak.",
]


@dataclass
class Finding:
    spec: ControlSpec
    result: CheckResult
    risk: str
    condition: str
    criteria: list[str]


def risk_for(check_id: str, cfg: dict) -> str:
    profile = cfg["risk_profiles"][check_id]
    score = profile["likelihood"] * profile["impact"]
    try:
        return cfg["risk_methodology"]["matrix"][str(score)]
    except KeyError as exc:
        raise ValueError(
            f"Skor risiko {score} untuk {check_id} tidak memiliki mapping di risk_methodology.matrix"
        ) from exc


def validate_config(cfg: dict) -> None:
    """Validasi config di awal agar kesalahan konfigurasi menghasilkan pesan yang jelas."""
    required = [
        "entity_name",
        "pl_method_name",
        "pl_limits",
        "near_threshold_ratio",
        "split_window_days",
        "duplicate_window_days",
        "benford",
        "concentration",
        "risk_methodology",
        "risk_profiles",
    ]
    missing = [key for key in required if key not in cfg]
    if missing:
        raise ValueError(f"Kunci wajib tidak ada di config: {', '.join(missing)}")
    limits = cfg["pl_limits"]
    if (
        not isinstance(limits, dict)
        or not limits
        or not all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in limits.values())
    ):
        raise ValueError("pl_limits harus berisi jenis paket dengan batas nilai bilangan bulat positif")
    ratio = cfg["near_threshold_ratio"]
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not 0 < ratio < 1:
        raise ValueError("near_threshold_ratio harus bernilai di antara 0 dan 1")
    sim = cfg["split_description_similarity"]
    if not isinstance(sim, (int, float)) or isinstance(sim, bool) or not 0 <= sim <= 1:
        raise ValueError("split_description_similarity harus bernilai di antara 0 dan 1")
    for key in ("split_window_days", "duplicate_window_days"):
        if not isinstance(cfg[key], int) or isinstance(cfg[key], bool) or cfg[key] <= 0:
            raise ValueError(f"{key} harus berupa bilangan bulat positif")
    try:
        if cfg["benford"]["min_records"] < 1 or not 0 < cfg["benford"]["mad_nonconformity"] < 1:
            raise ValueError("benford.min_records harus >= 1 dan benford.mad_nonconformity di antara 0 dan 1")
        if cfg["concentration"]["min_contracts"] < 1 or not 0 < cfg["concentration"]["min_share"] <= 1:
            raise ValueError(
                "concentration.min_contracts harus >= 1 dan concentration.min_share di antara 0 dan 1"
            )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Parameter benford/concentration tidak lengkap atau bertipe salah: {exc}") from exc
    if "matrix" not in cfg["risk_methodology"]:
        raise ValueError("risk_methodology.matrix tidak ada di config")
    for check_id in CATALOG:
        profile = cfg["risk_profiles"].get(check_id)
        if profile is None:
            raise ValueError(f"risk_profiles tidak memuat {check_id}")
        for key in ("likelihood", "impact"):
            if profile.get(key) not in (1, 2, 3):
                raise ValueError(f"risk_profiles.{check_id}.{key} harus bernilai 1, 2, atau 3")
        risk_for(check_id, cfg)


def tanggal(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def md_cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def verify_count(result: CheckResult) -> int:
    return sum(1 for item in result.exceptions if item.verify_note)


def build_findings(results: list[CheckResult], cfg: dict, as_of: date) -> list[Finding]:
    findings = []
    for result in results:
        if result.passed:
            continue
        spec = CATALOG[result.check_id]
        n = len(result.exceptions)
        pct = f"{n / result.population * 100:.1f}".replace(".", ",") if result.population else "0,0"
        condition = (
            f"Hasil pengujian atas {result.population} {result.population_desc} per {tanggal(as_of)} "
            f"menunjukkan {n} {spec.unit_label} ({pct}%) menyimpang dari harapan pengujian: "
            f"{spec.objective[0].lower() + spec.objective[1:]}"
        )
        strong = [item.account for item in result.exceptions if item.escalate]
        if result.check_id == "P-04" and strong:
            condition += (
                f" Sebanyak {len(strong)} paket memiliki deskripsi yang mirip dengan paket lain dalam kelompoknya "
                "sehingga ditandai perhatian khusus (indikator penguat)."
            )
        flagged = [item.account for item in result.exceptions if item.verify_note]
        if flagged:
            condition += (
                f" Sebanyak {len(flagged)} pengecualian ({', '.join(flagged)}) kemungkinan dipengaruhi isu kualitas "
                "data, sehingga perlu diverifikasi kepada entitas sebelum disimpulkan."
            )
        criteria = [c.format(**cfg) if "{" in c else c for c in spec.criteria]
        findings.append(Finding(spec, result, risk_for(result.check_id, cfg), condition, criteria))
    findings.sort(key=lambda f: (RISK_ORDER[f.risk], f.spec.check_id))
    return findings


def _render(spec: ControlSpec, cfg: dict) -> dict[str, str]:
    return {
        "population": spec.population.format(**cfg),
        "procedure": spec.procedure.format(**cfg),
    }


def render_markdown(results, findings, evidence, cfg, as_of, generated_at, quality_issues=None) -> str:
    total = sum(len(r.exceptions) for r in results)
    out: list[str] = []
    w = out.append
    w("# Laporan Hasil Analitik Audit Pengadaan")
    w("")
    w(f"**Entitas:** {cfg['entity_name']}  ")
    w(f"**Posisi data:** {tanggal(as_of)}  ")
    w(f"**Tanggal pengujian:** {generated_at:%d-%m-%Y %H:%M}  ")
    w("")
    w("> Dokumen ini adalah simulasi untuk keperluan portofolio. Seluruh data bersifat sintetis/fiktif.")
    w("")
    w("## 1. Ringkasan Hasil")
    w("")
    w(
        f"Dari {len(results)} pengujian, **{len(findings)} pengujian** menghasilkan pengecualian dengan total **{total} pengecualian**."
    )
    w("")
    w("| ID | Pengujian | Risiko | Populasi | Pengecualian | Hasil |")
    w("|---|---|---|---:|---:|---|")
    for r in results:
        status = "Tidak ada pengecualian" if r.passed else "**Perlu ditelusuri**"
        if verify_count(r):
            status += f" ({verify_count(r)} perlu verifikasi)"
        w(
            f"| {r.check_id} | {CATALOG[r.check_id].objective} | {risk_for(r.check_id, cfg)} | {r.population} | {len(r.exceptions)} | {status} |"
        )
    w("")
    if quality_issues:
        w(
            f"> **Perhatian:** terdapat {len(quality_issues)} isu kualitas data (lihat bagian 6). "
            f"{sum(verify_count(r) for r in results)} pengecualian ditandai *perlu verifikasi*."
        )
        w("")
    w("## 2. Ruang Lingkup dan Metodologi")
    w("")
    w(
        "Pengujian dilakukan secara *data-driven* atas data ekspor yang diterima dari entitas, tanpa akses langsung ke sistem. Prosedur:"
    )
    w("")
    w("1. Mencatat integritas file bukti dengan hash SHA-256.")
    w("2. Memvalidasi kualitas data (kolom wajib, kunci unik, tanggal, nilai, referensi vendor).")
    w("3. Menjalankan analitik atas nilai, vendor, dan waktu paket pengadaan.")
    w("4. Menyusun pengecualian ke dalam kertas kerja dan merumuskan temuan.")
    w("")
    w("**Tahapan dari analitik ke temuan:**")
    w("")
    w("| Tahap | Isi | Status pada dokumen ini |")
    w("|---|---|---|")
    w("| 1. Hasil analitik | Hasil hitung tool atas data | Selesai |")
    w(
        "| 2. Exception | Data yang menyimpang dari harapan pengujian | Selesai (bagian 5, rincian pengecualian) |"
    )
    w(
        "| 3. Verifikasi | Penelusuran ke dokumen sumber dan tanggapan entitas | Belum dilakukan (kolom kertas kerja kosong) |"
    )
    w(
        "| 4. Temuan | Kesimpulan pemeriksa setelah verifikasi | Belum; rumusan di bagian 5 bersifat sementara |"
    )
    w("")
    w("**Register bukti:**")
    w("")
    w("| File | Jumlah baris | Ukuran (byte) | SHA-256 |")
    w("|---|---:|---:|---|")
    for item in evidence:
        w(f"| {item.name} | {item.rows} | {item.size_bytes} | `{item.sha256}` |")
    w("")
    w(
        "**Parameter pengujian:** "
        + "; ".join(f"batas PL {k} {v:,}".replace(",", ".") for k, v in cfg["pl_limits"].items())
        + "."
    )
    w("")
    w("## 3. Matriks Prosedur Pengujian")
    w("")
    w("| ID | Tujuan | Populasi | Prosedur | Hasil yang diharapkan | Bukti utama |")
    w("|---|---|---|---|---|---|")
    for spec in CATALOG.values():
        t = _render(spec, cfg)
        w(
            f"| {spec.check_id} | {spec.objective} | {t['population']} | {t['procedure']} | {spec.expected} | {spec.evidence} |"
        )
    w("")
    w("## 4. Dasar Penilaian Risiko")
    w("")
    w(
        "Penilaian risiko menggunakan Likelihood × Impact skala 1–3 dengan mapping dari config. Ini metodologi simulasi portofolio, bukan pengganti penetapan risiko dalam pemeriksaan nyata."
    )
    w("")
    w("| ID | Likelihood | Impact | Skor | Risiko | Dasar penilaian |")
    w("|---|---:|---:|---:|---|---|")
    for cid, profile in cfg["risk_profiles"].items():
        w(
            f"| {cid} | {profile['likelihood']} | {profile['impact']} | {profile['likelihood'] * profile['impact']} | {risk_for(cid, cfg)} | {md_cell(profile['rationale'])} |"
        )
    w("")
    w("## 5. Temuan Sementara")
    w("")
    for index, f in enumerate(findings, 1):
        spec = f.spec
        t = _render(spec, cfg)
        w(f"### 5.{index} [{spec.check_id}] {spec.title}")
        w("")
        w(f"**Tingkat risiko:** {f.risk}  ")
        w("**Status:** temuan sementara (exception analitik, belum diverifikasi kepada entitas)")
        w("")
        w("**Kondisi**")
        w("")
        w(f.condition)
        w("")
        w("**Kriteria**")
        w("")
        for c in f.criteria:
            w(f"- {c}")
        w("")
        w("**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*")
        w("")
        for c in spec.cause:
            w(f"- {c}")
        w("")
        w("**Akibat**")
        w("")
        w(spec.effect)
        w("")
        w("**Rekomendasi**")
        w("")
        w("Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:")
        w("")
        for n, rec in enumerate(spec.recommendation, 1):
            w(f"{n}. {rec}")
        w("")
        if spec.caveat:
            w(f"**Catatan interpretasi:** {spec.caveat}")
            w("")
        w("**Traceability pengujian**")
        w("")
        w(f"- Bukti utama: {spec.evidence}")
        w(f"- Prosedur: {t['procedure']}")
        w(f"- Hasil yang diharapkan: {spec.expected}")
        w(f"- Exception yang dihasilkan: {len(f.result.exceptions)}")
        w("")
        w("**Rincian pengecualian**")
        w("")
        if f.result.check_id == "P-04":
            w("Teks tebal menandai paket dengan deskripsi mirip (perhatian khusus).")
            w("")
        w("| No | Kunci | Nama | Unit | Keterangan |")
        w("|---:|---|---|---|---|")
        for n, e in enumerate(f.result.exceptions, 1):
            detail = md_cell(e.detail)
            if e.escalate:
                detail = f"**{detail}**"
            if e.verify_note:
                detail += f"<br>⚠ *Perlu verifikasi: {md_cell(e.verify_note)}*"
            w(f"| {n} | `{md_cell(e.account)}` | {md_cell(e.name)} | {md_cell(e.unit)} | {detail} |")
        w("")
    w("## 6. Kualitas Data dan Integritas Bukti")
    w("")
    w(
        "Integritas file diperiksa dengan SHA-256. Validasi mencakup kolom wajib, kunci unik, format tanggal, nilai, dan referensi vendor."
    )
    w("")
    if quality_issues:
        w("| Severity | Dataset | Rule | Detail |")
        w("|---|---|---|---|")
        for q in quality_issues:
            w(f"| {q.severity} | {q.dataset} | {q.rule} | {md_cell(q.detail)} |")
        w("")
        w(
            "Paket dengan tanggal atau nilai tidak valid dikecualikan dari uji yang membutuhkannya, sehingga pengecualian pada paket tersebut dapat tidak terdeteksi."
        )
    else:
        w("Tidak ada isu kualitas data struktural yang terdeteksi.")
    w("")
    passed = [r for r in results if r.passed]
    w("## 7. Pengujian Tanpa Pengecualian")
    w("")
    if passed:
        for r in passed:
            w(f"- [{r.check_id}] {CATALOG[r.check_id].objective}")
    else:
        w("Seluruh pengujian menghasilkan pengecualian.")
    w("")
    w("## 8. Batasan Pengujian")
    w("")
    for text in LIMITATIONS:
        w(f"- {text}")
    return "\n".join(out) + "\n"


def render_html(results, findings, evidence, cfg, as_of, generated_at, quality_issues=None) -> str:
    def e(v) -> str:
        return html.escape(str(v))

    total = sum(len(r.exceptions) for r in results)
    high = sum(1 for f in findings if f.risk == "Tinggi")
    css = (
        "body{font-family:Arial,sans-serif;margin:0;background:#f4f6f8;color:#1f2933}"
        ".page{max-width:1100px;margin:32px auto;background:#fff;padding:32px;border:1px solid #d8dee4}"
        "h1{font-size:26px;margin-top:0}h2{font-size:19px;margin-top:30px}h3{font-size:16px}"
        ".meta{color:#5b6573;font-size:13px}.note{padding:10px 12px;border-left:4px solid #7a8794;background:#f7f8fa;margin:18px 0}"
        ".kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}.kpi{border:1px solid #d8dee4;padding:12px 14px}"
        ".kpi b{display:block;font-size:26px;line-height:1.2}.kpi span{font-size:12px;color:#667085;text-transform:uppercase;letter-spacing:.04em}"
        "table{width:100%;border-collapse:collapse;margin:8px 0 16px;font-size:13px}th,td{border:1px solid #d8dee4;padding:7px 8px;text-align:left;vertical-align:top}"
        "th{background:#f2f4f7;font-weight:600}td.num{text-align:right;font-variant-numeric:tabular-nums}"
        "code{font-family:Consolas,'Courier New',monospace;font-size:12px;word-break:break-all}.tag{display:inline-block;padding:1px 8px;font-size:12px;font-weight:600;border-radius:3px}"
        ".tag.Tinggi{color:#9b1c1c;background:#fde8e8}.tag.Sedang{color:#8a4b00;background:#fff4d6}.tag.Rendah{color:#1f5d3a;background:#e9f7ef}.tag.ok{color:#1f5d3a;background:#e9f7ef}"
        ".finding{border:1px solid #d8dee4;padding:4px 20px 12px;margin:16px 0;break-inside:avoid-page}.label{font-weight:600;margin:14px 0 4px}"
        ".label em{font-weight:400;color:#667085}tr.verify td{background:#fff4dc}tr.strong td{background:#fde8e8}.vnote{display:block;margin-top:4px;font-size:12.5px;color:#8a5a00}"
        "@media(max-width:700px){.page{padding:20px 16px;margin:0;border:0}.kpis{grid-template-columns:1fr 1fr}table{display:block;overflow-x:auto}}"
        "@media print{body{background:#fff}.page{border:0;margin:0;padding:0;max-width:none}}"
    )
    p = []
    a = p.append
    a(
        f"<!doctype html><html lang='id'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><title>Laporan Analitik Audit Pengadaan</title><style>{css}</style></head><body><div class='page'>"
    )
    a(
        f"<h1>Laporan Hasil Analitik Audit Pengadaan</h1><p class='meta'>Entitas: <b>{e(cfg['entity_name'])}</b> &middot; Posisi data: <b>{e(tanggal(as_of))}</b> &middot; Diuji: {e(generated_at.strftime('%d-%m-%Y %H:%M'))}</p>"
    )
    a(
        "<div class='note'>Dokumen ini adalah simulasi untuk keperluan portofolio. Seluruh data bersifat sintetis/fiktif.</div>"
    )
    a("<h2>1. Ringkasan Hasil</h2><div class='kpis'>")
    a(
        f"<div class='kpi'><span>Pengujian</span><b>{len(results)}</b></div><div class='kpi'><span>Perlu ditelusuri</span><b>{len(findings)}</b></div>"
    )
    a(
        f"<div class='kpi'><span>Risiko tinggi</span><b>{high}</b></div><div class='kpi'><span>Total pengecualian</span><b>{total}</b></div></div>"
    )
    a(
        "<table><tr><th>ID</th><th>Pengujian</th><th>Risiko</th><th>Populasi</th><th>Pengecualian</th><th>Hasil</th></tr>"
    )
    for r in results:
        status = "<span class='tag ok'>Tidak ada pengecualian</span>" if r.passed else "Perlu ditelusuri"
        if verify_count(r):
            status += f" ({verify_count(r)} perlu verifikasi)"
        risk = risk_for(r.check_id, cfg)
        a(
            f"<tr><td>{r.check_id}</td><td>{e(CATALOG[r.check_id].objective)}</td><td><span class='tag {e(risk)}'>{e(risk)}</span></td><td class='num'>{r.population}</td><td class='num'>{len(r.exceptions)}</td><td>{status}</td></tr>"
        )
    a("</table>")
    if quality_issues:
        a(
            f"<div class='note'><b>Perhatian:</b> terdapat {len(quality_issues)} isu kualitas data (lihat bagian 6). {sum(verify_count(r) for r in results)} pengecualian ditandai <i>perlu verifikasi</i>.</div>"
        )
    a(
        "<h2>2. Ruang Lingkup dan Metodologi</h2><p>Pengujian dilakukan secara <i>data-driven</i> atas data ekspor entitas tanpa akses langsung ke sistem: mencatat integritas file (SHA-256), memvalidasi kualitas data, menjalankan analitik nilai, vendor, dan waktu paket pengadaan, lalu menyusun pengecualian ke dalam kertas kerja.</p>"
    )
    a(
        "<p class='label'>Tahapan dari analitik ke temuan</p><table><tr><th>Tahap</th><th>Isi</th><th>Status pada dokumen ini</th></tr><tr><td>1. Hasil analitik</td><td>Hasil hitung tool atas data</td><td>Selesai</td></tr><tr><td>2. Exception</td><td>Data yang menyimpang dari harapan pengujian</td><td>Selesai (bagian 5)</td></tr><tr><td>3. Verifikasi</td><td>Penelusuran ke dokumen sumber dan tanggapan entitas</td><td>Belum dilakukan</td></tr><tr><td>4. Temuan</td><td>Kesimpulan pemeriksa setelah verifikasi</td><td>Belum; rumusan di bagian 5 sementara</td></tr></table>"
    )
    a(
        "<p class='label'>Register bukti</p><table><tr><th>File</th><th>Baris</th><th>Ukuran (byte)</th><th>SHA-256</th></tr>"
    )
    for item in evidence:
        a(
            f"<tr><td>{e(item.name)}</td><td class='num'>{item.rows}</td><td class='num'>{item.size_bytes}</td><td><code>{e(item.sha256)}</code></td></tr>"
        )
    a("</table>")
    a(
        "<h2>3. Matriks Prosedur Pengujian</h2><table><tr><th>ID</th><th>Tujuan</th><th>Populasi</th><th>Prosedur</th><th>Hasil yang diharapkan</th><th>Bukti utama</th></tr>"
    )
    for spec in CATALOG.values():
        t = _render(spec, cfg)
        a(
            f"<tr><td>{spec.check_id}</td><td>{e(spec.objective)}</td><td>{e(t['population'])}</td><td>{e(t['procedure'])}</td><td>{e(spec.expected)}</td><td>{e(spec.evidence)}</td></tr>"
        )
    a("</table>")
    a(
        "<h2>4. Dasar Penilaian Risiko</h2><p>Likelihood × Impact skala 1–3 dengan mapping dari config. Metodologi simulasi portofolio.</p><table><tr><th>ID</th><th>Likelihood</th><th>Impact</th><th>Skor</th><th>Risiko</th><th>Dasar penilaian</th></tr>"
    )
    for cid, pr in cfg["risk_profiles"].items():
        a(
            f"<tr><td>{e(cid)}</td><td class='num'>{pr['likelihood']}</td><td class='num'>{pr['impact']}</td><td class='num'>{pr['likelihood'] * pr['impact']}</td><td>{e(risk_for(cid, cfg))}</td><td>{e(pr['rationale'])}</td></tr>"
        )
    a("</table><h2>5. Temuan Sementara</h2>")
    for index, f in enumerate(findings, 1):
        spec = f.spec
        t = _render(spec, cfg)
        a("<div class='finding'>")
        a(
            f"<h3>5.{index} [{e(spec.check_id)}] {e(spec.title)} <span class='tag {e(f.risk)}'>Risiko {e(f.risk)}</span></h3>"
        )
        a(
            "<p class='label'>Status</p><p>Temuan sementara (exception analitik, belum diverifikasi kepada entitas)</p>"
        )
        a(f"<p class='label'>Kondisi</p><p>{e(f.condition)}</p>")
        a("<p class='label'>Kriteria</p><ul>" + "".join(f"<li>{e(c)}</li>" for c in f.criteria) + "</ul>")
        a(
            "<p class='label'>Sebab <em>(dugaan, perlu dikonfirmasi kepada entitas)</em></p><ul>"
            + "".join(f"<li>{e(c)}</li>" for c in spec.cause)
            + "</ul>"
        )
        a(f"<p class='label'>Akibat</p><p>{e(spec.effect)}</p>")
        a(
            "<p class='label'>Rekomendasi</p><p>Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:</p><ol>"
            + "".join(f"<li>{e(c)}</li>" for c in spec.recommendation)
            + "</ol>"
        )
        if spec.caveat:
            a(f"<p class='label'>Catatan interpretasi</p><p>{e(spec.caveat)}</p>")
        a(
            f"<p class='label'>Traceability pengujian</p><ul><li>Bukti utama: {e(spec.evidence)}</li><li>Prosedur: {e(t['procedure'])}</li><li>Hasil yang diharapkan: {e(spec.expected)}</li><li>Exception yang dihasilkan: {len(f.result.exceptions)}</li></ul>"
        )
        a(
            "<p class='label'>Rincian pengecualian</p><table><tr><th>No</th><th>Kunci</th><th>Nama</th><th>Unit</th><th>Keterangan</th></tr>"
        )
        for n, ex in enumerate(f.result.exceptions, 1):
            cls = " class='verify'" if ex.verify_note else (" class='strong'" if ex.escalate else "")
            note = (
                f"<span class='vnote'>⚠ Perlu verifikasi: {e(ex.verify_note)}</span>"
                if ex.verify_note
                else ""
            )
            a(
                f"<tr{cls}><td class='num'>{n}</td><td><code>{e(ex.account)}</code></td><td>{e(ex.name)}</td><td>{e(ex.unit)}</td><td>{e(ex.detail)}{note}</td></tr>"
            )
        a("</table></div>")
    a(
        "<h2>6. Kualitas Data dan Integritas Bukti</h2><p>Integritas file diperiksa dengan SHA-256. Validasi mencakup kolom wajib, kunci unik, format tanggal, nilai, dan referensi vendor.</p>"
    )
    if quality_issues:
        a("<table><tr><th>Severity</th><th>Dataset</th><th>Rule</th><th>Detail</th></tr>")
        for q in quality_issues:
            a(
                f"<tr><td>{e(q.severity)}</td><td>{e(q.dataset)}</td><td>{e(q.rule)}</td><td>{e(q.detail)}</td></tr>"
            )
        a(
            "</table><p>Paket dengan tanggal atau nilai tidak valid dikecualikan dari uji yang membutuhkannya, sehingga pengecualian pada paket tersebut dapat tidak terdeteksi.</p>"
        )
    else:
        a("<p>Tidak ada isu kualitas data struktural yang terdeteksi.</p>")
    passed = [r for r in results if r.passed]
    a("<h2>7. Pengujian Tanpa Pengecualian</h2>")
    a(
        "<ul>"
        + "".join(f"<li>[{e(r.check_id)}] {e(CATALOG[r.check_id].objective)}</li>" for r in passed)
        + "</ul>"
        if passed
        else "<p>Seluruh pengujian menghasilkan pengecualian.</p>"
    )
    a(
        "<h2>8. Batasan Pengujian</h2><ul>"
        + "".join(f"<li>{e(t)}</li>" for t in LIMITATIONS)
        + "</ul></div></body></html>"
    )
    return "".join(p)


def _safe_csv_cell(value):
    """Cegah CSV/Formula Injection saat kertas kerja dibuka di spreadsheet."""
    if not isinstance(value, str):
        return value
    candidate = value.lstrip(" \t\r\n")
    if candidate.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_working_paper(path: Path, results: list[CheckResult], cfg: dict) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "id_uji",
                "pengujian",
                "risiko",
                "likelihood",
                "impact",
                "skor_risiko",
                "kunci",
                "nama",
                "unit",
                "keterangan",
                "bukti_utama",
                "prosedur_pengujian",
                "hasil_diharapkan",
                "perhatian_khusus",
                "catatan_verifikasi_kualitas_data",
                "status_verifikasi",
                "hasil_verifikasi",
                "tanggapan_entitas",
                "kesimpulan_pemeriksa",
                "status_tindak_lanjut",
            ]
        )
        for r in results:
            spec = CATALOG[r.check_id]
            profile = cfg["risk_profiles"][r.check_id]
            for ex in r.exceptions:
                writer.writerow(
                    [
                        _safe_csv_cell(value)
                        for value in [
                            r.check_id,
                            spec.title,
                            risk_for(r.check_id, cfg),
                            profile["likelihood"],
                            profile["impact"],
                            profile["likelihood"] * profile["impact"],
                            ex.account,
                            ex.name,
                            ex.unit,
                            ex.detail,
                            spec.evidence,
                            _render(spec, cfg)["procedure"],
                            spec.expected,
                            "Ya" if ex.escalate else "",
                            ex.verify_note,
                            "Perlu verifikasi data" if ex.verify_note else "Belum diverifikasi",
                            "",
                            "",
                            "",
                            "Belum ditindaklanjuti",
                        ]
                    ]
                )


def write_reports(
    out_dir: Path, results, evidence: list[EvidenceFile], cfg: dict, as_of: date, quality_issues=None
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now()
    findings = build_findings(results, cfg, as_of)
    paths = {
        "markdown": out_dir / "laporan_hasil_analitik.md",
        "html": out_dir / "laporan_hasil_analitik.html",
        "csv": out_dir / "kertas_kerja_pengecualian.csv",
    }
    paths["markdown"].write_text(
        render_markdown(results, findings, evidence, cfg, as_of, generated_at, quality_issues),
        encoding="utf-8",
    )
    paths["html"].write_text(
        render_html(results, findings, evidence, cfg, as_of, generated_at, quality_issues), encoding="utf-8"
    )
    write_working_paper(paths["csv"], results, cfg)
    return paths

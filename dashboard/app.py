"""Dashboard interaktif Procurement Audit Analytics.

Jalankan dari root repository:
    pip install -e ".[dashboard]"
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from procurement_audit.checks import run_all  # noqa: E402
from procurement_audit.evidence import (  # noqa: E402
    STATUSES,
    add_evidence,
    default_store_path,
    list_cases,
    list_events,
    list_evidence,
    make_case_id,
    sync_exception_cases,
    update_verification,
    verify_evidence_integrity,
)
from procurement_audit.loader import load  # noqa: E402
from procurement_audit.report import risk_for, validate_config  # noqa: E402
from procurement_audit.vendor_network import analyze_vendor_relationships, relationship_summary  # noqa: E402
from procurement_audit.working_paper_pdf import generate_working_paper_pdf  # noqa: E402

st.set_page_config(
    page_title="Procurement Audit Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

RISK_ORDER = {"Tinggi": 0, "Sedang": 1, "Rendah": 2}


@st.cache_data(show_spinner=False)
def read_config() -> dict:
    config_path = ROOT / "procurement_audit" / "audit_config.json"
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    validate_config(cfg)
    return cfg


def run_analysis(data_dir: str, as_of: date, cfg: dict):
    data = load(data_dir, set(cfg["pl_limits"]))
    results = run_all(data, cfg, as_of)
    return data, results


def result_frame(results: list, cfg: dict) -> pd.DataFrame:
    rows = []
    for result in results:
        for item in result.exceptions:
            rows.append(
                {
                    "Prosedur": result.check_id,
                    "Risiko": risk_for(result.check_id, cfg),
                    "ID / Objek": item.account,
                    "Nama": item.name,
                    "Unit Kerja": item.unit,
                    "Rincian": item.detail,
                    "Perhatian Khusus": "Ya" if item.escalate else "Tidak",
                    "Perlu Verifikasi": "Ya" if item.verify_note else "Tidak",
                    "Catatan Verifikasi": item.verify_note,
                }
            )
    columns = [
        "Prosedur",
        "Risiko",
        "ID / Objek",
        "Nama",
        "Unit Kerja",
        "Rincian",
        "Perhatian Khusus",
        "Perlu Verifikasi",
        "Catatan Verifikasi",
    ]
    return pd.DataFrame(rows, columns=columns)


def quality_frame(issues: list) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Severity": issue.severity,
                "Dataset": issue.dataset,
                "Aturan": issue.rule,
                "Detail": issue.detail,
            }
            for issue in issues
        ],
        columns=["Severity", "Dataset", "Aturan", "Detail"],
    )


def make_csv_download(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


st.title("Procurement Audit Analytics")
st.caption(
    "Dashboard analitik untuk membantu pemeriksa memprioritaskan data yang perlu ditelusuri. "
    "Pengecualian analitik bukan bukti kecurangan dan bukan kesimpulan audit."
)

cfg = read_config()

with st.sidebar:
    st.header("Pengaturan Analisis")
    data_mode = st.radio(
        "Sumber data",
        ["Dataset contoh", "Unggah data sendiri"],
        help="Data contoh bersifat sintetis. Unggah dua CSV dengan struktur kolom yang didukung untuk analisis data lain.",
    )
    demo_name = "data"
    uploaded_procurement = None
    uploaded_vendor = None
    if data_mode == "Dataset contoh":
        demo_name = st.selectbox(
            "Pilih dataset",
            ["data", "data_quality_demo"],
            format_func=lambda x: "Dataset utama" if x == "data" else "Dataset isu kualitas data",
        )
    else:
        uploaded_procurement = st.file_uploader("pengadaan.csv", type=["csv"], key="procurement")
        uploaded_vendor = st.file_uploader("vendor_master.csv", type=["csv"], key="vendors")
    as_of = st.date_input(
        "Tanggal posisi pemeriksaan",
        value=date(2026, 11, 30),
        help="Transaksi setelah tanggal ini dikeluarkan sesuai aturan masing-masing prosedur.",
    )
    st.divider()
    st.caption("Konfigurasi batas, jendela waktu, dan parameter risiko mengikuti audit_config.json.")

if data_mode == "Unggah data sendiri" and not (uploaded_procurement and uploaded_vendor):
    st.info("Unggah kedua file CSV, yaitu pengadaan.csv dan vendor_master.csv, untuk menjalankan analisis.")
    st.stop()

try:
    if data_mode == "Dataset contoh":
        data_dir = str(ROOT / demo_name)
        audit_data, results = run_analysis(data_dir, as_of, cfg)
    else:
        with tempfile.TemporaryDirectory(prefix="procurement_audit_") as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "pengadaan.csv").write_bytes(uploaded_procurement.getvalue())
            (tmp_path / "vendor_master.csv").write_bytes(uploaded_vendor.getvalue())
            audit_data, results = run_analysis(str(tmp_path), as_of, cfg)
except Exception as exc:
    st.error(f"Analisis tidak dapat dijalankan: {exc}")
    st.stop()

exceptions = result_frame(results, cfg)
quality = quality_frame(audit_data.quality_issues)
total_exceptions = len(exceptions)
total_population = sum(result.population for result in results)
high_risk = int((exceptions["Risiko"] == "Tinggi").sum()) if not exceptions.empty else 0
needs_verification = int((exceptions["Perlu Verifikasi"] == "Ya").sum()) if not exceptions.empty else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Pengecualian", f"{total_exceptions:,}")
m2.metric("Prosedur dengan Pengecualian", f"{sum(bool(r.exceptions) for r in results)} / {len(results)}")
m3.metric("Risiko Tinggi", f"{high_risk:,}")
m4.metric("Perlu Verifikasi Data", f"{needs_verification:,}")

st.caption(
    f"Entitas simulasi: {cfg['entity_name']} · Posisi pemeriksaan: {as_of:%d %B %Y} · "
    f"Populasi pengujian: {total_population:,}"
)

left, right = st.columns([1.25, 1])
with left:
    st.subheader("Pengecualian per Prosedur")
    procedure_summary = pd.DataFrame(
        [{"Prosedur": r.check_id, "Jumlah": len(r.exceptions)} for r in results]
    ).set_index("Prosedur")
    st.bar_chart(procedure_summary, horizontal=True, height=300)
with right:
    st.subheader("Komposisi Risiko")
    if exceptions.empty:
        st.success("Tidak ada pengecualian pada tanggal posisi yang dipilih.")
    else:
        risk_summary = (
            exceptions["Risiko"]
            .value_counts()
            .reindex(["Tinggi", "Sedang", "Rendah"], fill_value=0)
            .rename_axis("Tingkat Risiko")
            .to_frame("Jumlah")
        )
        st.bar_chart(risk_summary, height=300)

st.subheader("Ringkasan Prosedur")
summary_rows = []
for result in results:
    summary_rows.append(
        {
            "Prosedur": result.check_id,
            "Populasi": result.population,
            "Pengecualian": len(result.exceptions),
            "Hasil": "Perlu ditelaah" if result.exceptions else "Tidak ada pengecualian",
            "Risiko": risk_for(result.check_id, cfg),
        }
    )
st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

st.subheader("Register Pengecualian")
if exceptions.empty:
    st.success("Tidak ada pengecualian untuk ditampilkan.")
else:
    f1, f2, f3 = st.columns(3)
    procedure_options = ["Semua"] + sorted(exceptions["Prosedur"].unique().tolist())
    selected_procedure = f1.selectbox("Filter prosedur", procedure_options)
    risk_options = ["Semua", "Tinggi", "Sedang", "Rendah"]
    selected_risk = f2.selectbox("Filter risiko", risk_options)
    verification_options = ["Semua", "Ya", "Tidak"]
    selected_verification = f3.selectbox("Perlu verifikasi", verification_options)

    filtered = exceptions.copy()
    if selected_procedure != "Semua":
        filtered = filtered[filtered["Prosedur"] == selected_procedure]
    if selected_risk != "Semua":
        filtered = filtered[filtered["Risiko"] == selected_risk]
    if selected_verification != "Semua":
        filtered = filtered[filtered["Perlu Verifikasi"] == selected_verification]

    st.caption(f"Menampilkan {len(filtered):,} dari {len(exceptions):,} pengecualian.")
    st.dataframe(filtered, use_container_width=True, hide_index=True)
    st.download_button(
        "Unduh register pengecualian (CSV)",
        data=make_csv_download(filtered),
        file_name=f"register_pengecualian_{as_of.isoformat()}.csv",
        mime="text/csv",
    )

st.subheader("Kualitas Data")
q1, q2, q3 = st.columns(3)
q1.metric("Isu Kualitas Data", len(audit_data.quality_issues))
q2.metric("Paket Dikarantina", len(audit_data.quarantined_package_ids))
q3.metric("Vendor Dikarantina", len(audit_data.quarantined_vendor_ids))
if quality.empty:
    st.success("Tidak ditemukan isu kualitas data oleh validasi yang tersedia.")
else:
    st.dataframe(quality, use_container_width=True, hide_index=True)
    st.download_button(
        "Unduh isu kualitas data (CSV)",
        data=make_csv_download(quality),
        file_name=f"isu_kualitas_data_{as_of.isoformat()}.csv",
        mime="text/csv",
    )


st.subheader("Vendor Relationship Analysis")
st.caption(
    "Mengidentifikasi pasangan vendor dengan atribut identitas yang sama. "
    "Hubungan ini merupakan petunjuk untuk verifikasi, bukan bukti afiliasi atau persekongkolan."
)

relationships = analyze_vendor_relationships(audit_data.vendors, as_of)
rel_summary = relationship_summary(relationships)
v1, v2, v3, v4 = st.columns(4)
v1.metric("Pasangan Terhubung", rel_summary["pasangan"])
v2.metric("Indikator Kuat", rel_summary["indikator_tinggi"])
v3.metric("Indikator Alamat", rel_summary["indikator_rendah"])
v4.metric("Vendor Terhubung", rel_summary["vendor_terkait"])

if not relationships:
    st.success("Tidak ditemukan pasangan vendor dengan atribut identitas sama pada tanggal posisi ini.")
else:
    import plotly.graph_objects as go

    # Susun graf hanya dari vendor yang memiliki relasi. Koordinat melingkar stabil,
    # sehingga visualisasi tetap dapat dibaca tanpa komputasi layout eksternal.
    connected_ids = sorted({vendor_id for rel in relationships for vendor_id in (rel.vendor_a, rel.vendor_b)})
    angle_step = (2 * math.pi) / max(len(connected_ids), 1)
    positions = {
        vendor_id: (
            math.cos(index * angle_step),
            math.sin(index * angle_step),
        )
        for index, vendor_id in enumerate(connected_ids)
    }
    edge_x, edge_y = [], []
    edge_hover = []
    for rel in relationships:
        x0, y0 = positions[rel.vendor_a]
        x1, y1 = positions[rel.vendor_b]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
        edge_hover.append(
            f"{rel.vendor_a} ↔ {rel.vendor_b}<br>"
            f"{', '.join(rel.shared_attributes)}<br>"
            f"Kekuatan indikator: {rel.strength}"
        )
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=edge_x,
            y=edge_y,
            mode="lines",
            line={"width": 2, "color": "#9CA3AF"},
            hoverinfo="skip",
            name="Relasi",
        )
    )
    edge_mid_x, edge_mid_y, edge_mid_text = [], [], []
    for rel in relationships:
        x0, y0 = positions[rel.vendor_a]
        x1, y1 = positions[rel.vendor_b]
        edge_mid_x.append((x0 + x1) / 2)
        edge_mid_y.append((y0 + y1) / 2)
        edge_mid_text.append(f"{rel.vendor_a} ↔ {rel.vendor_b}<br>{', '.join(rel.shared_attributes)}")
    fig.add_trace(
        go.Scatter(
            x=edge_mid_x,
            y=edge_mid_y,
            mode="markers",
            marker={"size": 10, "opacity": 0.01},
            text=edge_mid_text,
            hovertemplate="%{text}<extra></extra>",
            showlegend=False,
        )
    )
    node_x = [positions[v][0] for v in connected_ids]
    node_y = [positions[v][1] for v in connected_ids]
    names = {rel.vendor_a: rel.name_a for rel in relationships}
    names.update({rel.vendor_b: rel.name_b for rel in relationships})
    degree = {v: 0 for v in connected_ids}
    for rel in relationships:
        degree[rel.vendor_a] += 1
        degree[rel.vendor_b] += 1
    fig.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=connected_ids,
            textposition="top center",
            customdata=[[names[v], degree[v]] for v in connected_ids],
            hovertemplate="<b>%{customdata[0]}</b><br>ID: %{text}<br>Relasi: %{customdata[1]}<extra></extra>",
            marker={
                "size": [22 + 5 * degree[v] for v in connected_ids],
                "color": [degree[v] for v in connected_ids],
                "colorscale": "Blues",
                "showscale": True,
                "colorbar": {"title": "Jumlah relasi"},
            },
            name="Vendor",
        )
    )
    fig.update_layout(
        height=440,
        margin={"l": 10, "r": 10, "t": 20, "b": 10},
        showlegend=False,
        xaxis={"visible": False},
        yaxis={"visible": False},
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, use_container_width=True)
    relationship_rows = [
        {
            "Vendor A": f"{r.vendor_a} | {r.name_a}",
            "Vendor B": f"{r.vendor_b} | {r.name_b}",
            "Atribut Sama": ", ".join(r.shared_attributes),
            "Identitas Disamarkan": "; ".join(r.masked_identifiers),
            "Kekuatan Indikator": r.strength,
            "Catatan": r.explanation,
        }
        for r in relationships
    ]
    relationship_df = pd.DataFrame(relationship_rows)
    st.dataframe(relationship_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Unduh relasi vendor (CSV)",
        data=make_csv_download(relationship_df),
        file_name=f"relasi_vendor_{as_of.isoformat()}.csv",
        mime="text/csv",
    )

with st.expander("Metodologi dan batasan Vendor Relationship Analysis"):
    st.markdown(
        "- NPWP dan nomor rekening identik dikategorikan sebagai indikator kuat untuk ditelusuri.\n"
        "- Alamat identik dikategorikan sebagai indikator rendah karena dapat digunakan bersama secara sah.\n"
        "- Nilai NPWP dan rekening mentah tidak ditampilkan. Dashboard hanya menampilkan empat digit terakhir.\n"
        "- Vendor nonaktif dan vendor yang terdaftar setelah tanggal posisi dikecualikan.\n"
        "- Relasi tidak membuktikan kepemilikan, afiliasi, konflik kepentingan, atau persekongkolan. "
        "Pemeriksa perlu mengonfirmasi dokumen legal, pengurus, pemilik manfaat, dan rekening kepada sumber berwenang."
    )


st.subheader("Audit Evidence Management & Verification Workflow")
st.caption(
    "Kelola tindak lanjut setiap pengecualian, dokumentasikan konfirmasi entitas, "
    "dan simpan bukti secara lokal dengan pemeriksaan SHA-256."
)

store_path = default_store_path(ROOT)
evidence_root = store_path.parent / "evidence_files"

case_records = []
for result in results:
    for item in result.exceptions:
        case_records.append(
            {
                "case_id": make_case_id(result.check_id, item.account, item.name, item.detail),
                "procedure_id": result.check_id,
                "object_id": item.account,
                "object_name": item.name,
                "unit_name": item.unit,
                "detail": item.detail,
                "risk_level": risk_for(result.check_id, cfg),
            }
        )
sync_exception_cases(store_path, case_records)
case_rows = list_cases(store_path)

if not case_rows:
    st.info("Belum ada pengecualian yang dapat dikelola pada tanggal posisi ini.")
else:
    status_counts = {status: sum(row["status"] == status for row in case_rows) for status in STATUSES}
    s_cols = st.columns(4)
    for col, status in zip(s_cols, STATUSES, strict=True):
        col.metric(status, status_counts[status])

    case_options = {
        f"{row['procedure_id']} | {row['object_id']} | {row['object_name']} | {row['status']}": row["case_id"]
        for row in case_rows
    }
    selected_case_label = st.selectbox(
        "Pilih pengecualian untuk diverifikasi",
        list(case_options),
        key="evidence_selected_case",
    )
    selected_case_id = case_options[selected_case_label]
    selected_case = next(row for row in case_rows if row["case_id"] == selected_case_id)

    with st.container(border=True):
        st.markdown(
            f"**{selected_case['procedure_id']} · {selected_case['object_id']} · "
            f"{selected_case['object_name']}**  \n"
            f"Risiko: {selected_case['risk_level']} · Unit: {selected_case['unit_name']}"
        )
        st.write(selected_case["detail"])

    with st.form("verification_form"):
        vcol1, vcol2 = st.columns(2)
        current_status = selected_case["status"]
        status_default = STATUSES.index(current_status) if current_status in STATUSES else 0
        new_status = vcol1.selectbox("Status verifikasi", STATUSES, index=status_default)
        verified_by = vcol2.text_input("Nama pemeriksa", value=selected_case["verified_by"])
        auditor_note = st.text_area(
            "Catatan pemeriksa",
            value=selected_case["auditor_note"],
            placeholder="Tuliskan prosedur yang dilakukan, dokumen yang diperiksa, dan hasil penelusuran.",
        )
        entity_response = st.text_area(
            "Tanggapan entitas",
            value=selected_case["entity_response"],
            placeholder="Catat jawaban atau klarifikasi dari pihak entitas.",
        )
        verification_conclusion = st.text_area(
            "Kesimpulan verifikasi",
            value=selected_case["verification_conclusion"],
            placeholder="Tuliskan apakah indikasi terkonfirmasi, tidak terbukti, atau masih memerlukan prosedur lanjutan.",
        )
        submitted = st.form_submit_button("Simpan hasil verifikasi", type="primary")
        if submitted:
            if new_status in {"Terverifikasi", "Tidak Terbukti"} and not verification_conclusion.strip():
                st.error("Kesimpulan verifikasi wajib diisi untuk status akhir.")
            elif not verified_by.strip():
                st.error("Nama pemeriksa wajib diisi.")
            else:
                update_verification(
                    store_path,
                    selected_case_id,
                    new_status,
                    auditor_note,
                    entity_response,
                    verification_conclusion,
                    verified_by,
                )
                st.success("Hasil verifikasi berhasil disimpan pada register lokal.")
                st.rerun()

    st.markdown("#### Tambahkan dokumen bukti")
    with st.form("evidence_upload_form", clear_on_submit=True):
        evidence_file = st.file_uploader(
            "Pilih dokumen pendukung",
            type=["pdf", "doc", "docx", "xls", "xlsx", "csv", "txt", "png", "jpg", "jpeg"],
            help="Maksimal 50 MB per file. Berkas disimpan secara lokal di user_data/evidence_files.",
        )
        ecol1, ecol2 = st.columns(2)
        evidence_ref = ecol1.text_input("Referensi bukti", placeholder="Contoh: B-001 / Kontrak-01")
        collected_by = ecol2.text_input("Dikumpulkan oleh", placeholder="Nama pemeriksa")
        evidence_description = st.text_area(
            "Deskripsi bukti",
            placeholder="Contoh: Kontrak pengadaan dan halaman tanda tangan.",
        )
        evidence_submitted = st.form_submit_button("Simpan bukti")
        if evidence_submitted:
            if evidence_file is None:
                st.error("Pilih file bukti terlebih dahulu.")
            elif not collected_by.strip():
                st.error("Nama pengumpul bukti wajib diisi.")
            else:
                try:
                    saved = add_evidence(
                        store_path,
                        evidence_root,
                        selected_case_id,
                        evidence_file.name,
                        evidence_file.getvalue(),
                        evidence_file.type or "",
                        evidence_description,
                        collected_by,
                        evidence_ref,
                    )
                    st.success(f"Bukti tersimpan. SHA-256: {saved['sha256']}")
                    st.rerun()
                except (ValueError, KeyError, OSError) as exc:
                    st.error(f"Bukti gagal disimpan: {exc}")

    evidence_items = list_evidence(store_path, selected_case_id)
    st.markdown("#### Register bukti")
    evidence_integrity = {}
    if not evidence_items:
        st.info("Belum ada dokumen bukti yang tercatat untuk pengecualian ini.")
    else:
        evidence_display = []
        for evidence_item in evidence_items:
            integrity = verify_evidence_integrity(evidence_root, evidence_item)
            evidence_integrity[evidence_item["evidence_id"]] = integrity
            evidence_display.append(
                {
                    "Referensi": evidence_item["evidence_ref"],
                    "Nama File": evidence_item["original_filename"],
                    "Deskripsi": evidence_item["description"],
                    "Ukuran (byte)": evidence_item["size_bytes"],
                    "SHA-256": evidence_item["sha256"],
                    "Integritas": "Cocok" if integrity["valid"] else "Gagal",
                    "Dikumpulkan Oleh": evidence_item["collected_by"],
                    "Waktu UTC": evidence_item["collected_at"],
                }
            )
        st.dataframe(pd.DataFrame(evidence_display), use_container_width=True, hide_index=True)
        st.download_button(
            "Unduh register bukti (CSV)",
            data=make_csv_download(pd.DataFrame(evidence_display)),
            file_name=f"register_bukti_{selected_case_id}.csv",
            mime="text/csv",
        )

    check_result = next(result for result in results if result.check_id == selected_case["procedure_id"])
    try:
        working_paper = generate_working_paper_pdf(
            case=selected_case,
            result=check_result,
            cfg=cfg,
            entity_name=cfg["entity_name"],
            as_of=as_of,
            source_evidence=audit_data.evidence,
            evidence_items=evidence_items,
            evidence_integrity=evidence_integrity,
        )
    except (ValueError, KeyError, OSError) as exc:
        st.error(f"Kertas kerja PDF gagal dibuat: {exc}")
    else:
        st.download_button(
            "Unduh kertas kerja PDF (draf)",
            data=working_paper,
            file_name=f"kertas_kerja_{selected_case_id}_{as_of.isoformat()}.pdf",
            mime="application/pdf",
            help="PDF ini adalah draf untuk reviu, bukan temuan final atau dokumen pemeriksaan resmi.",
        )

    with st.expander("Riwayat perubahan kasus"):
        event_rows = list_events(store_path, selected_case_id)
        if event_rows:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Waktu UTC": event["event_at"],
                            "Aktivitas": event["event_type"],
                            "Aktor": event["actor"],
                            "Detail": event["event_detail"],
                        }
                        for event in event_rows
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption("Belum ada aktivitas.")

    st.caption(
        f"Register lokal: {store_path.relative_to(ROOT) if ROOT in store_path.parents else store_path}. "
        "Database dan dokumen bukti tidak dimasukkan ke ZIP proyek."
    )


with st.expander("Register bukti dan integritas file"):
    evidence_rows = [
        {
            "File": item.name,
            "Jumlah Baris": item.rows,
            "Ukuran (byte)": item.size_bytes,
            "SHA-256": item.sha256,
        }
        for item in audit_data.evidence
    ]
    st.dataframe(pd.DataFrame(evidence_rows), use_container_width=True, hide_index=True)

st.info(
    "Interpretasi: dashboard menampilkan hasil uji analitik dan indikator risiko berdasarkan konfigurasi. "
    "Pemeriksa tetap perlu memverifikasi dokumen sumber, memperoleh tanggapan entitas, dan menyusun kesimpulan "
    "secara profesional. Data sintetis pada repository hanya untuk demonstrasi."
)

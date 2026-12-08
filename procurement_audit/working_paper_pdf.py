"""Generate draft PDF working papers for individual analytical exceptions."""

from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .catalog import CATALOG
from .checks import CheckResult
from .report import risk_for

_FONT_NAME = "ProcurementVera"
_BOLD_FONT_NAME = "ProcurementVeraBold"


def _register_fonts() -> tuple[str, str]:
    if _FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return _FONT_NAME, _BOLD_FONT_NAME

    fonts_dir = Path(reportlab.__file__).parent / "fonts"
    regular = fonts_dir / "Vera.ttf"
    bold = fonts_dir / "VeraBd.ttf"
    if regular.is_file() and bold.is_file():
        pdfmetrics.registerFont(TTFont(_FONT_NAME, str(regular)))
        pdfmetrics.registerFont(TTFont(_BOLD_FONT_NAME, str(bold)))
        return _FONT_NAME, _BOLD_FONT_NAME
    return "Helvetica", "Helvetica-Bold"


def _text(value: object, fallback: str = "Belum dicatat") -> str:
    if value is None or str(value).strip() == "":
        return fallback
    return str(value)


def _paragraph(value: object, style: ParagraphStyle, fallback: str = "Belum dicatat") -> Paragraph:
    return Paragraph(escape(_text(value, fallback)).replace("\n", "<br/>"), style)


def _field_table(rows: Sequence[tuple[str, object]], styles: dict, width: float) -> Table:
    data = [
        [
            _paragraph(label, styles["field_label"]),
            _paragraph(value, styles["body"]),
        ]
        for label, value in rows
    ]
    table = Table(data, colWidths=[38 * mm, width - 38 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d1d5db")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def generate_working_paper_pdf(
    *,
    case: Mapping[str, object],
    result: CheckResult,
    cfg: dict,
    entity_name: str,
    as_of: date,
    source_evidence: Sequence[object] = (),
    evidence_items: Sequence[Mapping[str, object]] = (),
    evidence_integrity: Mapping[int, Mapping[str, object]] | None = None,
    generated_at: datetime | None = None,
) -> bytes:
    """Return a reviewable, clearly marked draft PDF for one exception case."""
    check_id = str(case.get("procedure_id", ""))
    if check_id not in CATALOG or result.check_id != check_id:
        raise ValueError(f"Hasil prosedur tidak cocok untuk kasus: {check_id or '(kosong)'}")

    exception = next(
        (item for item in result.exceptions if item.account == case.get("object_id")),
        None,
    )
    if exception is None:
        raise ValueError(f"Pengecualian tidak ditemukan pada hasil {check_id}.")

    regular_font, bold_font = _register_fonts()
    generated = generated_at or datetime.now(timezone.utc)
    if generated.tzinfo is None:
        generated = generated.replace(tzinfo=timezone.utc)
    generated_label = generated.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="WorkingTitle",
            parent=styles["Title"],
            fontName=bold_font,
            fontSize=17,
            leading=21,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
            spaceAfter=5 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="DraftNotice",
            parent=styles["Normal"],
            fontName=bold_font,
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#9a3412"),
            backColor=colors.HexColor("#ffedd5"),
            borderColor=colors.HexColor("#fdba74"),
            borderWidth=0.6,
            borderPadding=7,
            spaceAfter=5 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontName=bold_font,
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#1f2937"),
            spaceBefore=4 * mm,
            spaceAfter=2 * mm,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyTextLocal",
            parent=styles["BodyText"],
            fontName=regular_font,
            fontSize=8.5,
            leading=11,
            spaceAfter=1,
        )
    )
    styles.add(
        ParagraphStyle(
            name="FieldLabel",
            parent=styles["BodyText"],
            fontName=bold_font,
            fontSize=8,
            leading=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SmallNote",
            parent=styles["BodyText"],
            fontName=regular_font,
            fontSize=7.5,
            leading=10,
            textColor=colors.HexColor("#4b5563"),
        )
    )
    local_styles = {
        "body": styles["BodyTextLocal"],
        "field_label": styles["FieldLabel"],
    }

    spec = CATALOG[check_id]
    width = A4[0] - 36 * mm
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=18 * mm,
        title=f"Kertas Kerja Draf {check_id} - {_text(case.get('object_id'))}",
        author="Procurement Audit Analytics",
    )

    def draw_footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont(regular_font, 7)
        canvas.setFillColor(colors.HexColor("#6b7280"))
        canvas.drawString(18 * mm, 10 * mm, "DRAF - Untuk reviu pemeriksa; bukan dokumen pemeriksaan resmi")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Halaman {_doc.page}")
        canvas.restoreState()

    story = [
        Paragraph("Kertas Kerja Pemeriksaan", styles["WorkingTitle"]),
        Paragraph(
            "DRAF UNTUK REVIU - Bukan temuan final dan bukan dokumen pemeriksaan resmi",
            styles["DraftNotice"],
        ),
        _field_table(
            [
                ("Entitas", entity_name),
                ("Tanggal posisi", as_of.strftime("%d-%m-%Y")),
                ("Waktu pembuatan", generated_label),
                ("ID kasus", case.get("case_id")),
                ("Status verifikasi", case.get("status")),
            ],
            local_styles,
            width,
        ),
        Paragraph("1. Prosedur dan hasil analitik", styles["SectionHeading"]),
        _field_table(
            [
                ("Prosedur", f"{check_id} - {spec.title}"),
                ("Tujuan", spec.objective),
                ("Populasi", f"{result.population} {result.population_desc}"),
                (
                    "Hasil prosedur",
                    f"{len(result.exceptions)} pengecualian dari {result.population} populasi",
                ),
                ("Risiko indikatif", risk_for(check_id, cfg)),
                ("Prosedur pengujian", spec.procedure.format(**cfg)),
                (
                    "Kriteria awal (perlu reviu)",
                    "\n".join(item.format(**cfg) if "{" in item else item for item in spec.criteria),
                ),
                ("Hasil yang diharapkan", spec.expected),
                ("Tindak lanjut yang disarankan", "\n".join(spec.recommendation)),
                ("Bukti sumber yang digunakan", spec.evidence),
            ],
            local_styles,
            width,
        ),
        Paragraph("2. Rincian pengecualian", styles["SectionHeading"]),
        _field_table(
            [
                ("ID / objek", exception.account),
                ("Nama", exception.name),
                ("Unit kerja", exception.unit),
                ("Rincian analitik", exception.detail),
                ("Perhatian khusus", "Ya" if exception.escalate else "Tidak"),
                (
                    "Catatan kualitas data",
                    exception.verify_note or "Tidak ada catatan verifikasi kualitas data.",
                ),
            ],
            local_styles,
            width,
        ),
        Paragraph("3. Dokumentasi verifikasi pemeriksa", styles["SectionHeading"]),
        _field_table(
            [
                ("Nama pemeriksa", case.get("verified_by")),
                ("Status verifikasi", case.get("status")),
                ("Waktu verifikasi", case.get("verified_at")),
                ("Catatan pemeriksa", case.get("auditor_note")),
                ("Tanggapan entitas", case.get("entity_response")),
                ("Kesimpulan verifikasi", case.get("verification_conclusion")),
            ],
            local_styles,
            width,
        ),
        Paragraph("4. Register bukti pendukung", styles["SectionHeading"]),
    ]

    if evidence_items:
        integrity_by_id = evidence_integrity or {}
        for evidence in evidence_items:
            evidence_id = int(evidence.get("evidence_id", 0))
            integrity = integrity_by_id.get(evidence_id, {})
            valid = integrity.get("valid")
            integrity_label = (
                "Cocok"
                if valid is True
                else "Gagal / tidak tersedia"
                if valid is False
                else "Belum diperiksa"
            )
            story.append(
                KeepTogether(
                    [
                        _field_table(
                            [
                                ("Referensi bukti", evidence.get("evidence_ref")),
                                ("Nama berkas", evidence.get("original_filename")),
                                ("Deskripsi", evidence.get("description")),
                                ("Dikumpulkan oleh", evidence.get("collected_by")),
                                ("Waktu pengumpulan UTC", evidence.get("collected_at")),
                                ("Ukuran (byte)", evidence.get("size_bytes")),
                                ("SHA-256 tersimpan", evidence.get("sha256")),
                                ("Pemeriksaan integritas", integrity_label),
                            ],
                            local_styles,
                            width,
                        ),
                        Spacer(1, 2 * mm),
                    ]
                )
            )
    else:
        story.append(
            _paragraph("Belum ada dokumen bukti yang tercatat untuk kasus ini.", styles["BodyTextLocal"])
        )

    story.extend(
        [
            Paragraph("5. Bukti sumber analisis", styles["SectionHeading"]),
            _paragraph(
                "Hash berikut mengidentifikasi berkas sumber yang dianalisis. Berkas bukti pendukung tidak "
                "disematkan ke dalam PDF; gunakan register lokal untuk mengaksesnya.",
                styles["SmallNote"],
            ),
            Spacer(1, 2 * mm),
        ]
    )
    if source_evidence:
        for source in source_evidence:
            source_name = getattr(source, "name", "")
            source_rows = getattr(source, "rows", "")
            source_size = getattr(source, "size_bytes", "")
            source_hash = getattr(source, "sha256", "")
            story.append(
                _field_table(
                    [
                        ("Nama berkas sumber", source_name),
                        ("Jumlah baris", source_rows),
                        ("Ukuran (byte)", source_size),
                        ("SHA-256", source_hash),
                    ],
                    local_styles,
                    width,
                )
            )
            story.append(Spacer(1, 2 * mm))
    else:
        story.append(_paragraph("Register bukti sumber tidak tersedia.", styles["BodyTextLocal"]))

    story.extend(
        [
            Paragraph("6. Catatan penggunaan", styles["SectionHeading"]),
            _paragraph(
                "Pengecualian analitik adalah indikator untuk ditelusuri, bukan bukti kecurangan atau temuan "
                "pemeriksaan final. Tinjau kriteria dan kesimpulan dengan dokumen sumber serta ketentuan yang "
                "berlaku; cocokkan naskah resmi melalui JDIH LKPP atau Portal Peraturan BPK RI. SHA-256 "
                "membantu mendeteksi perubahan berkas, tetapi tidak membuktikan keaslian, kelengkapan, atau "
                "kebenaran isi bukti.",
                styles["SmallNote"],
            ),
        ]
    )

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()

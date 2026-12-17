"""Stage 4: Export adapted sections to a court-ready .docx (and optional PDF)."""

from __future__ import annotations

import shutil
import re
import tempfile
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor, Mm

from .section_adapter import AdaptedSection
from .skeletons import DocumentSkeleton

_CENTERED_SECTION_IDS = frozenset(
    {
        "header_title",
        "court_and_case_header",
        "mode_of_dispatch",
    }
)


def _add_page_number_footer(doc: Document) -> None:
    """Add a centered 'Page X of Y' style page number in the document footer."""
    for section in doc.sections:
        footer = section.footer
        para = footer.paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run("Page ")
        run.font.name = "Times New Roman"
        run.font.size = Pt(10)

        fld_simple = OxmlElement("w:fldSimple")
        fld_simple.set(qn("w:instr"), "PAGE")
        para._p.append(fld_simple)
        para.add_run(" of ")
        total = OxmlElement("w:fldSimple")
        total.set(qn("w:instr"), "NUMPAGES")
        para._p.append(total)


def export_to_docx(
    skeleton: DocumentSkeleton,
    sections: list[AdaptedSection],
    out_path: Path,
) -> Path:
    """Render ordered adapted sections into a formatted court-ready .docx file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()

    # Standard court-pleading margins (1 inch)
    for sec in doc.sections:
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.top_margin = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(12)
    normal_style.font.color.rgb = RGBColor(0x11, 0x11, 0x11)
    normal_style.paragraph_format.line_spacing = 1.3 if skeleton.doc_type == "legal_notice" else 1.5
    normal_style.paragraph_format.space_after = Pt(6)

    # Subtle top-right document type tag in header
    hdr = doc.sections[0].header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hdr_run = hdr.add_run("DRAFT FOR REVIEW" if any("[" in a.content for a in sections) else skeleton.display_name.upper())
    hdr_run.font.name = "Times New Roman"
    hdr_run.font.size = Pt(8.5)
    hdr_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    _add_page_number_footer(doc)

    number = 0
    for adapted in sections:
        text = adapted.content.strip()
        if not text:
            continue

        sec_id = adapted.section_id

        if sec_id in {"prayer", "verification_affidavit", "verification_or_affidavit"}:
            heading = doc.add_paragraph("PRAYER" if sec_id == "prayer" else "VERIFICATION", "Heading 1")
            heading.paragraph_format.keep_with_next = True
            heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = heading.runs[0]
            run.font.name = "Times New Roman"
            run.font.size = Pt(13)
            run.font.color.rgb = RGBColor(0, 0, 0)
        if sec_id.startswith("para_"):
            number += 1
            text = re.sub(r"^\d+[.)]\s+", "", text)
            text = f"{number}.  {text}"
        centered = sec_id in _CENTERED_SECTION_IDS or sec_id.startswith(
            ("advocate_letterhead", "application_heading", "complaint_heading")
        )
        for block in text.split("\n\n"):
            p = doc.add_paragraph()
            fmt = p.paragraph_format
            fmt.widow_control = True
            fmt.keep_together = len(block) < 420
            fmt.keep_with_next = centered or sec_id in {
                "subject_line", "prayer", "signature_and_counsel_block",
                "para_4_statutory_undertakings", "para_5_bond_and_surety_readiness",
                "para_8_limitation", "para_9_presumptions_and_non_duplication",
            }
            if sec_id in {"signature_and_counsel_block", "verification_or_affidavit", "verification_affidavit"}:
                fmt.space_before = Pt(14)
            if centered or "\n" in block:
                fmt.line_spacing = 1.12
            if centered:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif sec_id.startswith("para_") and "\n" not in block:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            run = p.add_run(block)
            run.bold = centered or sec_id == "subject_line"
            if centered:
                run.font.size = Pt(13)

    doc.save(str(out_path))
    return out_path


def convert_docx_to_pdf(docx_path: Path) -> Path | None:
    """Optionally convert a .docx file to PDF using LibreOffice if installed."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [soffice, "-env:UserInstallation=" + Path(profile).as_uri(), "--headless",
             "--convert-to", "pdf", "--outdir", profile, str(docx_path.resolve())],
            check=True, capture_output=True, timeout=90,
        )
        generated = Path(profile) / docx_path.with_suffix(".pdf").name
        if not generated.exists():
            raise RuntimeError("LibreOffice did not create a PDF")
        return Path(shutil.copyfile(generated, docx_path.with_suffix(".pdf")))

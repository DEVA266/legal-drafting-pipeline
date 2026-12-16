"""Stage 4: Export adapted sections to a court-ready .docx (and optional PDF)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

from .section_adapter import AdaptedSection
from .skeletons import DocumentSkeleton

_CENTERED_SECTION_IDS = frozenset(
    {
        "header_title",
        "court_and_case_header",
        "mode_of_dispatch",
    }
)
_RIGHT_ALIGNED_SECTION_IDS = frozenset({"date"})
_NO_HEADING_PREFIX_IDS = frozenset(
    {
        "header_title",
        "date",
        "mode_of_dispatch",
        "sender_block",
        "addressee_block",
        "court_and_case_header",
        "memo_of_parties",
        "memo_of_parties_and_fir_particulars",
        "salutation",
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
        sec.top_margin = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(12)
    normal_style.font.color.rgb = RGBColor(0x11, 0x11, 0x11)
    normal_style.paragraph_format.line_spacing = 1.5
    normal_style.paragraph_format.space_after = Pt(6)

    # Subtle top-right document type tag in header
    hdr = doc.sections[0].header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hdr_run = hdr.add_run(skeleton.display_name.upper())
    hdr_run.font.name = "Times New Roman"
    hdr_run.font.size = Pt(8.5)
    hdr_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    _add_page_number_footer(doc)

    for adapted in sections:
        text = adapted.content.strip()
        if not text:
            continue

        sec_id = adapted.section_id

        # Add section heading for substantive body sections
        if sec_id not in _NO_HEADING_PREFIX_IDS:
            heading_para = doc.add_paragraph()
            heading_para.paragraph_format.space_before = Pt(10)
            heading_para.paragraph_format.space_after = Pt(4)
            heading_para.paragraph_format.keep_with_next = True
            h_run = heading_para.add_run(adapted.title.upper())
            h_run.bold = True
            h_run.font.name = "Times New Roman"
            h_run.font.size = Pt(12)

            # Subtle bottom border under section headings for clean visual hierarchy
            p_pr = heading_para._p.get_or_add_pPr()
            p_bdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="2" w:color="CCCCCC"/></w:pBdr>')
            p_pr.append(p_bdr)

        # Render paragraphs within the section
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if not paragraphs:
            paragraphs = [text]

        for block in paragraphs:
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_after = Pt(6)

            if sec_id in _CENTERED_SECTION_IDS:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = p.add_run(block)
                run.bold = True
                if sec_id == "header_title":
                    run.font.size = Pt(14)
                    run.underline = True
            elif sec_id in _RIGHT_ALIGNED_SECTION_IDS:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p.add_run(block)
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.add_run(block)

    doc.save(str(out_path))
    return out_path


def convert_docx_to_pdf(docx_path: Path) -> Path | None:
    """Optionally convert a .docx file to PDF using LibreOffice if installed."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    pdf_path = docx_path.with_suffix(".pdf")
    return pdf_path if pdf_path.is_file() else None

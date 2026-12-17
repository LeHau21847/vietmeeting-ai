r"""
scripts/build_defense_handbook_docx.py

Biên dịch Cẩm nang Bảo vệ Đồ án / Khóa luận Tốt nghiệp (VietMeeting AI)
từ 2 tài liệu Markdown đã được kiểm định:
  1. KICH_BAN_THUYET_TRINH_14_SLIDE_VIETMEETING_AI.md
  2. BO_CAU_HOI_PHAN_BIEN_HOI_DONG_VIETMEETING_AI.md

Đầu ra đồng bộ:
  - BaoCao_PTUD_VietMeetingAI\2_Slide_ThuyetTrinh\CAM_NANG_BAO_VE_THUYET_TRINH_VA_PHAN_BIEN_VIETMEETING_AI.docx
  - CAM_NANG_BAO_VE_THUYET_TRINH_VA_PHAN_BIEN_VIETMEETING_AI.docx
  - BaoCao_PTUD_VietMeetingAI\2_Slide_ThuyetTrinh\CAM_NANG_BAO_VE_THUYET_TRINH_VA_PHAN_BIEN_VIETMEETING_AI.md
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

# =============================================================================
# ĐƯỜNG DẪN TÀI NGUYÊN & ĐẦU RA
# =============================================================================
ROOT_DIR = Path(__file__).resolve().parent.parent
SLIDE_DIR = ROOT_DIR / "BaoCao_PTUD_VietMeetingAI" / "2_Slide_ThuyetTrinh"

SRC_SCRIPT_MD = SLIDE_DIR / "KICH_BAN_THUYET_TRINH_14_SLIDE_VIETMEETING_AI.md"
SRC_QA_MD = SLIDE_DIR / "BO_CAU_HOI_PHAN_BIEN_HOI_DONG_VIETMEETING_AI.md"

OUT_DOCX_PRIMARY = SLIDE_DIR / "CAM_NANG_BAO_VE_THUYET_TRINH_VA_PHAN_BIEN_VIETMEETING_AI.docx"
OUT_DOCX_ROOT = ROOT_DIR / "CAM_NANG_BAO_VE_THUYET_TRINH_VA_PHAN_BIEN_VIETMEETING_AI.docx"
OUT_MD_UNIFIED = SLIDE_DIR / "CAM_NANG_BAO_VE_THUYET_TRINH_VA_PHAN_BIEN_VIETMEETING_AI.md"

# =============================================================================
# BẢNG MÀU & PHÔNG CHỮ CHUẨN LHU (HUMAN-CRAFTED, STUDY-FRIENDLY)
# =============================================================================
FONT_NAME = "Times New Roman"

HEX_NAVY = "1E3A8A"        # LHU Royal Blue
HEX_BLUE_SOFT = "2563EB"   # Blue Accent
HEX_GOLD = "B45309"        # Amber / Gold đậm dễ đọc
HEX_GREEN = "057A55"       # Emerald trầm
HEX_SLATE = "334155"       # Slate đậm
HEX_SUB = "475569"         # Chữ phụ
HEX_BORDER = "CBD5E1"      # Đường kẻ nhạt

HEX_BG_BLUE = "EFF6FF"     # Nền callout Câu trả lời 10/10
HEX_BG_GOLD = "FFFBEB"     # Nền callout Mẹo nhớ nhanh
HEX_BG_GREEN = "ECFDF5"    # Nền callout Câu chuyển slide
HEX_BG_SLATE = "F8FAFC"    # Nền callout Lời văn / Dẫn chứng code
HEX_BG_Q = "F1F5F9"        # Nền callout Câu hỏi Hội đồng

RGB_NAVY = RGBColor(0x1E, 0x3A, 0x8A)
RGB_GOLD = RGBColor(0xB4, 0x53, 0x09)
RGB_GREEN = RGBColor(0x05, 0x7A, 0x55)
RGB_TEXT = RGBColor(0x0F, 0x17, 0x2A)
RGB_SUB = RGBColor(0x47, 0x55, 0x69)
RGB_CODE = RGBColor(0x1E, 0x3A, 0x8A)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

INLINE_TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*(?!\s)[^*]+(?<!\s)\*)")


def _strip_outer_italic(text: str) -> tuple[str, bool]:
    """Nếu cả đoạn được bọc *...* (chứa **bold** hoặc `code` bên trong), gỡ lớp bọc để phân tích lồng nhau."""
    s = text.strip()
    if len(s) >= 2 and s.startswith("*") and s.endswith("*") and not s.startswith("**"):
        return s[1:-1], True
    return text, False


# =============================================================================
# TIỆN ÍCH XML CHO PYTHON-DOCX
# =============================================================================
def set_run_font(
    run,
    *,
    size_pt: float = 13.0,
    bold: bool | None = None,
    italic: bool | None = None,
    color: RGBColor | None = RGB_TEXT,
) -> None:
    run.font.name = FONT_NAME
    run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), FONT_NAME)
    rFonts.set(qn("w:hAnsi"), FONT_NAME)
    rFonts.set(qn("w:cs"), FONT_NAME)
    rFonts.set(qn("w:eastAsia"), FONT_NAME)


def add_formatted_runs(
    paragraph,
    text: str,
    *,
    size_pt: float = 13.0,
    base_bold: bool = False,
    base_italic: bool = False,
    base_color: RGBColor = RGB_TEXT,
) -> None:
    """Phân tích **bold**, *italic*, `code` inline và áp phông Times New Roman chuẩn."""
    text, wrapped_italic = _strip_outer_italic(text)
    if wrapped_italic:
        base_italic = True

    pos = 0
    for m in INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos : m.start()])
            set_run_font(r, size_pt=size_pt, bold=base_bold, italic=base_italic, color=base_color)
        tok = m.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            inner = tok[2:-2]
            if "`" in inner:
                add_formatted_runs(
                    paragraph,
                    inner,
                    size_pt=size_pt,
                    base_bold=True,
                    base_italic=base_italic,
                    base_color=base_color,
                )
            else:
                r = paragraph.add_run(inner)
                set_run_font(r, size_pt=size_pt, bold=True, italic=base_italic, color=base_color)
        elif tok.startswith("`") and tok.endswith("`"):
            r = paragraph.add_run(tok[1:-1])
            set_run_font(
                r,
                size_pt=max(10.5, size_pt - 0.5),
                bold=base_bold or True,
                italic=False,
                color=RGB_CODE,
            )
        elif tok.startswith("*") and tok.endswith("*"):
            inner = tok[1:-1]
            if "`" in inner:
                add_formatted_runs(
                    paragraph,
                    inner,
                    size_pt=size_pt,
                    base_bold=base_bold,
                    base_italic=True,
                    base_color=base_color,
                )
            else:
                r = paragraph.add_run(inner)
                set_run_font(r, size_pt=size_pt, bold=base_bold, italic=True, color=base_color)
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        set_run_font(r, size_pt=size_pt, bold=base_bold, italic=base_italic, color=base_color)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top_twips: int = 110, bottom_twips: int = 110, left_twips: int = 170, right_twips: int = 150) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top_twips}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom_twips}" w:type="dxa"/>'
        f'<w:left w:w="{left_twips}" w:type="dxa"/>'
        f'<w:right w:w="{right_twips}" w:type="dxa"/>'
        f"</w:tcMar>"
    )
    tcPr.append(tcMar)


def set_cell_borders(
    cell,
    *,
    top: tuple[str, int, str] | None = None,
    bottom: tuple[str, int, str] | None = None,
    left: tuple[str, int, str] | None = None,
    right: tuple[str, int, str] | None = None,
) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side, spec in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{side}")
        if spec is None:
            el.set(qn("w:val"), "none")
        else:
            val, sz, color = spec
            el.set(qn("w:val"), val)
            el.set(qn("w:sz"), str(sz))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_table_borders(table, color_hex: str = HEX_BORDER, sz: int = 4) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def set_paragraph_bottom_border(paragraph, color_hex: str = HEX_NAVY, sz: int = 12) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/>'
        f"</w:pBdr>"
    )
    pPr.append(pBdr)


def set_row_repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def add_field(paragraph, field_name: str, *, size_pt: float = 11.0, color: RGBColor = RGB_SUB) -> None:
    run = paragraph.add_run()
    set_run_font(run, size_pt=size_pt, color=color)
    fldChar1 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instrText = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> {field_name} </w:instrText>')
    fldChar2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fldChar3 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def configure_section_a4(section) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(1.0)


def add_callout_box(
    doc: Document,
    title: str,
    paragraphs_text: list[str],
    *,
    fill_hex: str = HEX_BG_BLUE,
    accent_hex: str = HEX_NAVY,
    title_color: RGBColor = RGB_NAVY,
    body_size_pt: float = 13.0,
    body_italic: bool = False,
    bullet_items: bool = False,
    cant_split: bool = False,
) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, fill_hex)
    set_cell_margins(cell, top_twips=115, bottom_twips=115, left_twips=210, right_twips=170)
    set_cell_borders(
        cell,
        top=("single", 4, HEX_BORDER),
        bottom=("single", 4, HEX_BORDER),
        right=("single", 4, HEX_BORDER),
        left=("single", 24, accent_hex),
    )
    if cant_split:
        set_row_cant_split(tbl.rows[0])

    first_p = cell.paragraphs[0]
    first_p.paragraph_format.space_before = Pt(0)
    first_p.paragraph_format.space_after = Pt(4)
    first_p.paragraph_format.line_spacing = 1.2
    first_p.paragraph_format.keep_with_next = True
    r_title = first_p.add_run(title)
    set_run_font(r_title, size_pt=12.0, bold=True, color=title_color)

    for idx, line in enumerate(paragraphs_text):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3 if idx < len(paragraphs_text) - 1 else 0)
        p.paragraph_format.line_spacing = 1.24
        if bullet_items:
            p.paragraph_format.left_indent = Cm(0.45)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_formatted_runs(p, line, size_pt=body_size_pt, base_italic=body_italic, base_color=RGB_TEXT)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(5)
    spacer.paragraph_format.line_spacing = 1.0


def add_part_banner(doc: Document, part_kicker: str, part_title: str, subtitle: str, *, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, HEX_NAVY)
    set_cell_margins(cell, top_twips=160, bottom_twips=160, left_twips=220, right_twips=220)
    set_cell_borders(cell, bottom=("single", 24, "D97706"))
    set_row_cant_split(tbl.rows[0])

    p1 = cell.paragraphs[0]
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(3)
    p1.paragraph_format.line_spacing = 1.15
    r1 = p1.add_run(part_kicker.upper())
    set_run_font(r1, size_pt=11.0, bold=True, color=RGBColor(0xFD, 0xE6, 0x8A))

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(4)
    p2.paragraph_format.line_spacing = 1.18
    r2 = p2.add_run(part_title)
    set_run_font(r2, size_pt=16.5, bold=True, color=RGB_WHITE)

    p3 = cell.add_paragraph()
    p3.paragraph_format.space_before = Pt(0)
    p3.paragraph_format.space_after = Pt(0)
    p3.paragraph_format.line_spacing = 1.15
    r3 = p3.add_run(subtitle)
    set_run_font(r3, size_pt=11.5, italic=True, color=RGBColor(0xE2, 0xE8, 0xF0))

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)


def add_section_heading(doc: Document, text: str, *, level: int = 1) -> None:
    clean_text = text.replace("`", "")
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    if level == 1:
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(clean_text)
        set_run_font(r, size_pt=14.5, bold=True, color=RGB_NAVY)
        set_paragraph_bottom_border(p, HEX_NAVY, sz=10)
    elif level == 2:
        p.paragraph_format.space_before = Pt(11)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(clean_text)
        set_run_font(r, size_pt=13.5, bold=True, color=RGB_NAVY)
        set_paragraph_bottom_border(p, HEX_BORDER, sz=6)
    else:
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(clean_text)
        set_run_font(r, size_pt=13.0, bold=True, color=RGB_GOLD)


def add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float],
    *,
    center_cols: set[int] | None = None,
    font_size_pt: float = 11.5,
) -> None:
    center_cols = center_cols or set()
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, HEX_BORDER, sz=4)

    hdr_row = tbl.rows[0]
    set_row_repeat_header(hdr_row)
    set_row_cant_split(hdr_row)
    for ci, htext in enumerate(headers):
        cell = hdr_row.cells[ci]
        cell.width = Cm(col_widths_cm[ci])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top_twips=90, bottom_twips=90, left_twips=100, right_twips=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in center_cols or ci == 0 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(htext)
        set_run_font(r, size_pt=font_size_pt, bold=True, color=RGB_WHITE)

    for ri, rdata in enumerate(rows):
        row = tbl.rows[ri + 1]
        set_row_cant_split(row)
        bg = "FFFFFF" if ri % 2 == 0 else HEX_BG_SLATE
        for ci, val in enumerate(rdata):
            cell = row.cells[ci]
            cell.width = Cm(col_widths_cm[ci])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top_twips=80, bottom_twips=80, left_twips=100, right_twips=100)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.18
            add_formatted_runs(p, val, size_pt=font_size_pt, base_bold=(ci == 0), base_color=RGB_TEXT)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)


def parse_md_table(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    cleaned = [ln.strip() for ln in lines if ln.strip().startswith("|")]
    if len(cleaned) < 2:
        return [], []
    headers = [c.strip() for c in cleaned[0].strip("|").split("|")]
    rows = []
    for ln in cleaned[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if len(cells) == len(headers):
            rows.append(cells)
    return headers, rows


# =============================================================================
# TRANG BÌA & TỔNG QUAN TRA CỨU NHANH
# =============================================================================
def build_cover_page(doc: Document) -> None:
    p_org = doc.add_paragraph()
    p_org.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_org.paragraph_format.space_before = Pt(12)
    p_org.paragraph_format.space_after = Pt(2)
    r1 = p_org.add_run("TRƯỜNG ĐẠI HỌC LẠC HỒNG\n")
    set_run_font(r1, size_pt=14.0, bold=True, color=RGB_NAVY)
    r2 = p_org.add_run("KHOA CÔNG NGHỆ THÔNG TIN")
    set_run_font(r2, size_pt=13.5, bold=True, color=RGB_SUB)

    p_line = doc.add_paragraph()
    p_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_line.paragraph_format.space_before = Pt(4)
    p_line.paragraph_format.space_after = Pt(28)
    set_paragraph_bottom_border(p_line, "D97706", sz=18)

    p_tag = doc.add_paragraph()
    p_tag.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_tag.paragraph_format.space_before = Pt(6)
    p_tag.paragraph_format.space_after = Pt(8)
    rt = p_tag.add_run("TÀI LIỆU ÔN TẬP & BẢO VỆ HỘI ĐỒNG")
    set_run_font(rt, size_pt=12.5, bold=True, color=RGB_GOLD)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(10)
    p_title.paragraph_format.line_spacing = 1.25
    rm = p_title.add_run("CẨM NANG THUYẾT TRÌNH 14 SLIDE\nVÀ PHẢN BIỆN HỘI ĐỒNG")
    set_run_font(rm, size_pt=22.0, bold=True, color=RGB_NAVY)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(22)
    rs = p_sub.add_run("Báo cáo Tốt nghiệp / Đồ án Học phần Phát triển Ứng dụng")
    set_run_font(rs, size_pt=13.5, italic=True, color=RGB_SUB)

    # Khung tên đề tài nổi bật
    tbl_topic = doc.add_table(rows=1, cols=1)
    tbl_topic.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_topic.autofit = False
    c_topic = tbl_topic.cell(0, 0)
    c_topic.width = Cm(16.6)
    set_cell_shading(c_topic, HEX_BG_BLUE)
    set_cell_margins(c_topic, top_twips=180, bottom_twips=180, left_twips=220, right_twips=220)
    set_cell_borders(
        c_topic,
        top=("single", 6, HEX_NAVY),
        bottom=("single", 6, HEX_NAVY),
        left=("single", 28, HEX_NAVY),
        right=("single", 6, HEX_NAVY),
    )
    pt1 = c_topic.paragraphs[0]
    pt1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt1.paragraph_format.space_after = Pt(6)
    r_lbl = pt1.add_run("ĐỀ TÀI NGHIÊN CỨU")
    set_run_font(r_lbl, size_pt=11.5, bold=True, color=RGB_GOLD)

    pt2 = c_topic.add_paragraph()
    pt2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt2.paragraph_format.line_spacing = 1.3
    pt2.paragraph_format.space_after = Pt(6)
    r_name = pt2.add_run(
        "XÂY DỰNG ỨNG DỤNG TẠO VÀ QUẢN LÝ BIÊN BẢN\nCUỘC HỌP TỰ ĐỘNG ỨNG DỤNG MÔ HÌNH NGÔN NGỮ LỚN"
    )
    set_run_font(r_name, size_pt=15.0, bold=True, color=RGB_NAVY)

    pt3 = c_topic.add_paragraph()
    pt3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt3.paragraph_format.space_after = Pt(0)
    r_sub2 = pt3.add_run("AI Online & Offline  •  Chuẩn Nghị định 30/2020/NĐ-CP  •  Học biểu mẫu .DOCX")
    set_run_font(r_sub2, size_pt=12.0, italic=True, color=RGB_SUB)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(18)

    # Bảng thông tin nhóm & cấu trúc cẩm nang
    meta_rows = [
        ["Sinh viên thực hiện", "Lê Trọng Phúc Hậu (123000926 – Nhóm trưởng)\nLê Trần Tiến Luật (123001237 – Thành viên)"],
        ["Lớp / Đơn vị", "23CT112  –  Khoa Công nghệ Thông tin, Trường Đại học Lạc Hồng"],
        ["Giảng viên hướng dẫn", "ThS. Hồ Ngọc Hoàng Long"],
        ["Slide đồng bộ 100%", "Slide_BaoCao_TotNghiep_VietMeetingAI_LHU_Chuan.pptx (14 Slide chuẩn LHU)"],
        ["Phần I: Kịch bản nói", "14 Slide + Live Demo 4 bước (Tổng thời lượng: 11 phút 45 giây)"],
        ["Phần II: Phản biện Q&A", "24 câu hỏi chuyên sâu / 5 nhóm chủ đề + 5 nguyên tắc vàng trước Hội đồng"],
        ["Trạng thái kiểm định", "Đã đối chiếu 100% với mã nguồn e:\\PTUD và số liệu thực nghiệm (0 lỗi)"],
    ]
    add_styled_table(
        doc,
        ["Hạng mục", "Thông tin chi tiết"],
        meta_rows,
        [4.8, 11.8],
        font_size_pt=12.0,
    )

    p_foot = doc.add_paragraph()
    p_foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_foot.paragraph_format.space_before = Pt(36)
    rf = p_foot.add_run("ĐỒNG NAI – NĂM 2026")
    set_run_font(rf, size_pt=13.0, bold=True, color=RGB_NAVY)


def setup_main_section_header_footer(section) -> None:
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_after = Pt(4)
    hr = hp.add_run("Cẩm nang Bảo vệ VietMeeting AI  |  Khoa CNTT – Trường Đại học Lạc Hồng (23CT112)")
    set_run_font(hr, size_pt=10.0, italic=True, color=RGB_SUB)
    set_paragraph_bottom_border(hp, HEX_BORDER, sz=4)

    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(4)
    fr1 = fp.add_run("Trang ")
    set_run_font(fr1, size_pt=10.5, color=RGB_SUB)
    add_field(fp, "PAGE", size_pt=10.5, color=RGB_NAVY)
    fr2 = fp.add_run(" / ")
    set_run_font(fr2, size_pt=10.5, color=RGB_SUB)
    add_field(fp, "NUMPAGES", size_pt=10.5, color=RGB_NAVY)

    # Đặt lại số trang bắt đầu từ 1 cho phần nội dung chính
    sectPr = section._sectPr
    pgNumType = parse_xml(f'<w:pgNumType {nsdecls("w")} w:start="1"/>')
    sectPr.append(pgNumType)


# =============================================================================
# RENDER PHẦN I: KỊCH BẢN THUYẾT TRÌNH 14 SLIDE
# =============================================================================
def render_part1_script(doc: Document, md_text: str) -> None:
    add_part_banner(
        doc,
        "PHẦN I — KỊCH BẢN THUYẾT TRÌNH CHI TIẾT (14 SLIDE)",
        "KỊCH BẢN NÓI NGUYÊN VĂN & ĐIỀU PHỐI LIVE DEMO",
        "Tổng thời lượng: 11 phút 45 giây (9p15s thuyết trình + 2p30s Demo)  •  Khớp 100% Slide 01–14",
        page_break=False,
    )

    lines = md_text.splitlines()
    i = 0
    n = len(lines)

    # Bỏ phần tiêu đề đầu file (đã đưa vào trang bìa), bắt đầu từ "## TỔNG QUAN..."
    while i < n and not lines[i].startswith("## TỔNG QUAN"):
        i += 1

    while i < n:
        ln = lines[i].strip()

        if not ln or ln == "---":
            i += 1
            continue

        # Bảng Markdown
        if ln.startswith("|"):
            tbl_lines = []
            while i < n and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i])
                i += 1
            headers, rows = parse_md_table(tbl_lines)
            if headers:
                if len(headers) == 6:
                    widths = [1.0, 3.1, 4.9, 3.3, 2.5, 1.8]
                    center = {0, 4, 5}
                elif len(headers) == 4:
                    widths = [1.2, 2.0, 6.2, 7.2]
                    center = {0, 1}
                else:
                    widths = [16.6 / len(headers)] * len(headers)
                    center = {0}
                add_styled_table(doc, headers, rows, widths, center_cols=center, font_size_pt=11.0)
            continue

        # H2
        if ln.startswith("## "):
            add_section_heading(doc, ln[3:].strip(), level=1)
            i += 1
            continue

        # H3 (Slide 01..14 hoặc mục con)
        if ln.startswith("### "):
            add_section_heading(doc, ln[4:].strip(), level=2)
            i += 1
            continue

        # H4 (Kịch bản Live Demo / Dự phòng)
        if ln.startswith("#### "):
            add_section_heading(doc, ln[5:].strip(), level=3)
            i += 1
            continue

        # Callout: 3 Từ khóa nhớ nhanh (Mẹo học thuộc trong 3 giây)
        if ln.startswith("**3 Từ khóa nhớ nhanh"):
            title = ln.strip("*").rstrip(":")
            i += 1
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(lines[i].strip())
                i += 1
            add_callout_box(
                doc,
                f"MẸO NHỚ NHANH — {title.upper()}",
                items,
                fill_hex=HEX_BG_GOLD,
                accent_hex=HEX_GOLD,
                title_color=RGB_GOLD,
                body_size_pt=12.5,
                bullet_items=True,
                cant_split=True,
            )
            continue

        # Callout: Lời văn thuyết trình nguyên văn / Câu mở đầu
        if ln.startswith("**Lời văn thuyết trình") or ln.startswith("**Câu mở đầu"):
            title = ln.strip("*").rstrip(":")
            i += 1
            quote_paras = []
            while i < n and lines[i].strip().startswith(">"):
                content = lines[i].strip()[1:].strip()
                if content:
                    quote_paras.append(content)
                i += 1
            add_callout_box(
                doc,
                title.upper(),
                quote_paras,
                fill_hex=HEX_BG_SLATE,
                accent_hex=HEX_NAVY,
                title_color=RGB_NAVY,
                body_size_pt=13.0,
                cant_split=False,
            )
            continue

        # Callout: Câu chuyển slide mượt mà / Nghi thức kết thúc
        if ln.startswith("**Câu chuyển slide") or ln.startswith("**Nghi thức kết thúc"):
            title = re.sub(r"\*", "", ln).rstrip(":")
            i += 1
            quote_paras = []
            while i < n and lines[i].strip().startswith(">"):
                content = lines[i].strip()[1:].strip()
                if content:
                    quote_paras.append(content)
                i += 1
            add_callout_box(
                doc,
                title.upper(),
                quote_paras,
                fill_hex=HEX_BG_GREEN,
                accent_hex=HEX_GREEN,
                title_color=RGB_GREEN,
                body_size_pt=12.5,
                body_italic=True,
                cant_split=True,
            )
            continue

        # Tình huống dự phòng kèm trích dẫn >
        if ln.startswith("- **Tình huống "):
            title = re.sub(r"^- \*\*(.+?)\*\*:?$", r"\1", ln).rstrip(":")
            i += 1
            quote_paras = []
            while i < n and lines[i].strip().startswith(">"):
                content = lines[i].strip()[1:].strip()
                if content:
                    quote_paras.append(content)
                i += 1
            add_callout_box(
                doc,
                f"KỊCH BẢN DỰ PHÒNG — {title}",
                quote_paras,
                fill_hex=HEX_BG_GOLD,
                accent_hex=HEX_GOLD,
                title_color=RGB_GOLD,
                body_size_pt=12.5,
                body_italic=True,
                cant_split=True,
            )
            continue

        # Gạch đầu dòng metadata / nguyên tắc
        if ln.startswith("- ") or ln.startswith("  - "):
            is_sub = lines[i].startswith("  -")
            txt = ln.lstrip("- ").strip()
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(1.05 if is_sub else 0.55)
            p.paragraph_format.first_line_indent = Cm(-0.30)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.22
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            bullet_prefix = "+  " if is_sub else "–  "
            rb = p.add_run(bullet_prefix)
            set_run_font(rb, size_pt=12.5, bold=True, color=RGB_NAVY)
            add_formatted_runs(p, txt, size_pt=12.5, base_color=RGB_TEXT)
            i += 1
            continue

        # Đoạn văn thông thường
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.25
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_formatted_runs(p, ln, size_pt=13.0, base_color=RGB_TEXT)
        i += 1


# =============================================================================
# RENDER PHẦN II: BỘ 24 CÂU HỎI PHẢN BIỆN HỘI ĐỒNG
# =============================================================================
def render_part2_qa(doc: Document, md_text: str) -> None:
    add_part_banner(
        doc,
        "PHẦN II — NGÂN HÀNG PHẢN BIỆN HỘI ĐỒNG (24 CÂU HỎI)",
        "BỘ CÂU HỎI PHẢN BIỆN CHUYÊN SÂU & DẪN CHỨNG MÃ NGUỒN",
        "5 Nhóm chủ đề trọng tâm (4 + 5 + 6 + 5 + 4 = 24 câu)  •  Đối chiếu 100% mã nguồn e:\\PTUD",
        page_break=True,
    )

    lines = md_text.splitlines()
    i = 0
    n = len(lines)

    # Bỏ phần tiêu đề đầu file, bắt đầu từ "## MỤC LỤC TRA CỨU NHANH"
    while i < n and not lines[i].startswith("## MỤC LỤC"):
        i += 1

    while i < n:
        ln = lines[i].strip()

        if not ln or ln == "---":
            i += 1
            continue

        # H2: Mục lục, Nhóm 1..5, 5 Nguyên tắc vàng
        if ln.startswith("## "):
            heading_txt = ln[3:].strip()
            if heading_txt.startswith("5 NGUYÊN TẮC VÀNG"):
                add_section_heading(doc, heading_txt, level=1)
                i += 1
                principles = []
                while i < n:
                    cur = lines[i].strip()
                    if re.match(r"^\d+\.\s+", cur):
                        principles.append(cur)
                    elif cur.startswith("## "):
                        break
                    i += 1
                add_callout_box(
                    doc,
                    "5 NGUYÊN TẮC VÀNG KHI TRẢ LỜI HỘI ĐỒNG (ĐỌC LẠI TRƯỚC GIỜ VÀO PHÒNG)",
                    principles,
                    fill_hex=HEX_BG_GOLD,
                    accent_hex=HEX_GOLD,
                    title_color=RGB_GOLD,
                    body_size_pt=12.5,
                    bullet_items=True,
                    cant_split=False,
                )
                continue
            add_section_heading(doc, heading_txt, level=1)
            i += 1
            continue

        # H3: Câu 01..24
        if ln.startswith("### "):
            add_section_heading(doc, ln[4:].strip(), level=2)
            i += 1
            continue

        # Block: Câu hỏi của Hội đồng
        if ln.startswith("- **Câu hỏi của Hội đồng:**"):
            i += 1
            q_paras = []
            while i < n and lines[i].strip().startswith(">"):
                content = lines[i].strip()[1:].strip()
                if content:
                    q_paras.append(content)
                i += 1
            add_callout_box(
                doc,
                "CÂU HỎI CỦA HỘI ĐỒNG",
                q_paras,
                fill_hex=HEX_BG_Q,
                accent_hex=HEX_SLATE,
                title_color=RGB_SUB,
                body_size_pt=12.5,
                body_italic=True,
                cant_split=True,
            )
            continue

        # Block: Mục đích / Ý đồ kiểm tra của Thầy Cô
        if ln.startswith("- **Mục đích / Ý đồ kiểm tra của Thầy Cô:**"):
            i += 1
            intent_lines = []
            while i < n and lines[i].strip() and not lines[i].strip().startswith("- **"):
                intent_lines.append(lines[i].strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.line_spacing = 1.22
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r_lbl = p.add_run("Ý đồ kiểm tra của Thầy Cô: ")
            set_run_font(r_lbl, size_pt=12.5, bold=True, color=RGB_GOLD)
            add_formatted_runs(p, " ".join(intent_lines), size_pt=12.5, base_italic=True, base_color=RGB_SUB)
            continue

        # Block: Câu trả lời chuẩn điểm 10/10
        if ln.startswith("- **Câu trả lời chuẩn điểm 10/10"):
            title = re.sub(r"^- \*\*(.+?)\*\*:?$", r"\1", ln).rstrip(":")
            i += 1
            ans_paras = []
            while i < n and lines[i].strip().startswith(">"):
                content = lines[i].strip()[1:].strip()
                if content:
                    ans_paras.append(content)
                i += 1
            add_callout_box(
                doc,
                title.upper(),
                ans_paras,
                fill_hex=HEX_BG_BLUE,
                accent_hex=HEX_NAVY,
                title_color=RGB_NAVY,
                body_size_pt=13.0,
                cant_split=False,
            )
            continue

        # Block: Dẫn chứng mã nguồn thực tế
        if ln.startswith("- **Dẫn chứng mã nguồn thực tế:**"):
            i += 1
            ev_items = []
            while i < n and lines[i].startswith("  - "):
                ev_items.append("–  " + lines[i].strip()[2:].strip())
                i += 1
            add_callout_box(
                doc,
                "DẪN CHỨNG MÃ NGUỒN THỰC TẾ (ĐỐI CHIẾU TRỰC TIẾP TRONG VS CODE)",
                ev_items,
                fill_hex=HEX_BG_SLATE,
                accent_hex="64748B",
                title_color=RGB_SUB,
                body_size_pt=11.5,
                bullet_items=True,
                cant_split=True,
            )
            continue

        # Mục lục tra cứu nhanh bullet
        if ln.startswith("- "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.55)
            p.paragraph_format.first_line_indent = Cm(-0.30)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.22
            rb = p.add_run("–  ")
            set_run_font(rb, size_pt=12.5, bold=True, color=RGB_NAVY)
            add_formatted_runs(p, ln[2:].strip(), size_pt=12.5, base_color=RGB_TEXT)
            i += 1
            continue

        # Đoạn văn thông thường
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.25
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_formatted_runs(p, ln, size_pt=13.0, base_color=RGB_TEXT)
        i += 1


# =============================================================================
# XUẤT FILE MARKDOWN HỢP NHẤT & FILE DOCX
# =============================================================================
def build_unified_markdown(script_md: str, qa_md: str) -> str:
    # Cắt bỏ dòng tiêu đề đầu lặp lại của từng file để ghép thành 1 tài liệu mạch lạc
    script_body = script_md.split("## TỔNG QUAN PHÂN BỔ THỜI GIAN", 1)[1]
    script_body = "## TỔNG QUAN PHÂN BỔ THỜI GIAN" + script_body

    qa_body = qa_md.split("## MỤC LỤC TRA CỨU NHANH", 1)[1]
    qa_body = "## MỤC LỤC TRA CỨU NHANH" + qa_body

    header = """# CẨM NANG BẢO VỆ ĐỒ ÁN / KHÓA LUẬN TỐT NGHIỆP (THUYẾT TRÌNH 14 SLIDE & 24 CÂU HỎI PHẢN BIỆN)
## Đề tài: Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn

- **Đơn vị:** Khoa Công nghệ Thông tin – Trường Đại học Lạc Hồng (LHU)
- **Sinh viên thực hiện (Lớp 23CT112):**
  - **Lê Trọng Phúc Hậu** (MSSV: `123000926`) – Nhóm trưởng
  - **Lê Trần Tiến Luật** (MSSV: `123001237`) – Thành viên
- **Giảng viên hướng dẫn:** ThS. Hồ Ngọc Hoàng Long
- **Slide đồng bộ:** `Slide_BaoCao_TotNghiep_VietMeetingAI_LHU_Chuan.pptx` (14 Slide chuẩn cấu trúc LHU)
- **Cấu trúc Cẩm nang:**
  - **PHẦN I:** Kịch bản thuyết trình chi tiết 14 Slide + Điều phối Live Demo 4 bước (**11 phút 45 giây**)
  - **PHẦN II:** Bộ **24 câu hỏi phản biện Hội đồng** chia 5 nhóm chủ đề + **5 Nguyên tắc vàng** ứng xử trước Hội đồng

---

# PHẦN I: KỊCH BẢN THUYẾT TRÌNH 14 SLIDE & LIVE DEMO

"""
    part2_header = """

---

# PHẦN II: BỘ 24 CÂU HỎI PHẢN BIỆN HỘI ĐỒNG & DẪN CHỨNG MÃ NGUỒN

"""
    return header + script_body.strip() + part2_header + qa_body.strip() + "\n"


def build_handbook() -> None:
    if not SRC_SCRIPT_MD.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp kịch bản: {SRC_SCRIPT_MD}")
    if not SRC_QA_MD.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp phản biện: {SRC_QA_MD}")

    script_md = SRC_SCRIPT_MD.read_text(encoding="utf-8")
    qa_md = SRC_QA_MD.read_text(encoding="utf-8")

    # 1. Xuất bản Markdown hợp nhất
    unified_md = build_unified_markdown(script_md, qa_md)
    OUT_MD_UNIFIED.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD_UNIFIED.write_text(unified_md, encoding="utf-8")

    # 2. Tạo tài liệu Word (.docx)
    doc = Document()

    # Thiết lập style Normal mặc định sang Times New Roman 13pt
    normal_style = doc.styles["Normal"]
    normal_style.font.name = FONT_NAME
    normal_style.font.size = Pt(13)
    normal_style.font.color.rgb = RGB_TEXT
    rPr = normal_style.element.get_or_add_rPr()
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), FONT_NAME)
    rFonts.set(qn("w:hAnsi"), FONT_NAME)
    rFonts.set(qn("w:cs"), FONT_NAME)
    rFonts.set(qn("w:eastAsia"), FONT_NAME)
    rPr.insert(0, rFonts)

    # Section 1: Trang bìa (không đánh số trang)
    configure_section_a4(doc.sections[0])
    build_cover_page(doc)

    # Section 2: Nội dung chính (đánh số trang bắt đầu từ 1 ở Footer)
    main_section = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_a4(main_section)
    setup_main_section_header_footer(main_section)

    render_part1_script(doc, script_md)
    render_part2_qa(doc, qa_md)

    # Lưu bản chính & bản sao thư mục gốc
    doc.save(str(OUT_DOCX_PRIMARY))
    shutil.copy2(OUT_DOCX_PRIMARY, OUT_DOCX_ROOT)

    print(f"[OK] Unified MD  : {OUT_MD_UNIFIED} ({OUT_MD_UNIFIED.stat().st_size:,} bytes)")
    print(f"[OK] Primary DOCX: {OUT_DOCX_PRIMARY} ({OUT_DOCX_PRIMARY.stat().st_size:,} bytes)")
    print(f"[OK] Root DOCX   : {OUT_DOCX_ROOT} ({OUT_DOCX_ROOT.stat().st_size:,} bytes)")
    print(f"[STATS] Sections: {len(doc.sections)}, Paragraphs: {len(doc.paragraphs)}, Tables: {len(doc.tables)}")


if __name__ == "__main__":
    build_handbook()

r"""
scripts/build_high_prob_qa_docx.py

Biên dịch tài liệu "Danh sách 15 Câu hỏi & Câu trả lời Phản biện Xác suất Cao"
(VietMeeting AI — Khoa CNTT, Trường Đại học Lạc Hồng) sang Microsoft Word (.docx)
tối ưu để in học tủ ôn nhanh trước giờ bảo vệ.

Nguồn đầu vào đã kiểm định:
  - BaoCao_PTUD_VietMeetingAI\2_Slide_ThuyetTrinh\CAU_HOI_PHAN_BIEN_XAC_SUAT_CAO_VIETMEETING_AI.md

Đầu ra đồng bộ:
  - BaoCao_PTUD_VietMeetingAI\2_Slide_ThuyetTrinh\CAU_HOI_VA_TRA_LOI_PHAN_BIEN_XAC_SUAT_CAO_VIETMEETING_AI.docx
  - CAU_HOI_VA_TRA_LOI_PHAN_BIEN_XAC_SUAT_CAO_VIETMEETING_AI.docx
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

# =============================================================================
# ĐƯỜNG DẪN ĐẦU VÀO & ĐẦU RA
# =============================================================================
ROOT_DIR = Path(__file__).resolve().parent.parent
SLIDE_DIR = ROOT_DIR / "BaoCao_PTUD_VietMeetingAI" / "2_Slide_ThuyetTrinh"

SRC_MD = SLIDE_DIR / "CAU_HOI_PHAN_BIEN_XAC_SUAT_CAO_VIETMEETING_AI.md"
OUT_DOCX_PRIMARY = SLIDE_DIR / "CAU_HOI_VA_TRA_LOI_PHAN_BIEN_XAC_SUAT_CAO_VIETMEETING_AI.docx"
OUT_DOCX_ROOT = ROOT_DIR / "CAU_HOI_VA_TRA_LOI_PHAN_BIEN_XAC_SUAT_CAO_VIETMEETING_AI.docx"

# =============================================================================
# BẢNG MÀU PHÂN CẤP XÁC SUẤT & PHÔNG CHỮ CHUẨN LHU
# =============================================================================
FONT_NAME = "Times New Roman"

HEX_RED = "B91C1C"        # Nhóm A: 90–95% (Đỏ sẫm)
HEX_AMBER = "B45309"      # Nhóm B: 75–85% (Vàng cam)
HEX_NAVY = "1E3A8A"       # Nhóm C: 65–75% & Tiêu đề chính (Xanh Navy LHU)
HEX_GOLD_LINE = "D97706"  # Đường kẻ nhấn vàng

HEX_BG_RED = "FEF2F2"     # Nền đỏ rất nhạt cho nhãn Nhóm A trong Cheat Sheet
HEX_BG_AMBER = "FFFBEB"   # Nền vàng nhạt cho 3 Ý chốt nhớ nhanh & Nhóm B
HEX_BG_BLUE = "EFF6FF"    # Nền xanh nhạt cho Câu trả lời 10/10 & Nhóm C
HEX_BG_SLATE = "F8FAFC"   # Nền xám rất nhạt cho Câu hỏi Hội đồng
HEX_BG_CODE = "F1F5F9"    # Nền xám tinh tế cho Mở code chứng minh nhanh
HEX_BORDER = "CBD5E1"     # Viền mảnh trung tính
HEX_SLATE = "475569"      # Nhấn xám đậm

RGB_RED = RGBColor(0xB9, 0x1C, 0x1C)
RGB_AMBER = RGBColor(0xB4, 0x53, 0x09)
RGB_NAVY = RGBColor(0x1E, 0x3A, 0x8A)
RGB_TEXT = RGBColor(0x0F, 0x17, 0x2A)
RGB_SUB = RGBColor(0x47, 0x55, 0x69)
RGB_CODE = RGBColor(0x1E, 0x3A, 0x8A)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

GROUP_THEME = {
    "A": (HEX_RED, RGB_RED, HEX_BG_RED),
    "B": (HEX_AMBER, RGB_AMBER, HEX_BG_AMBER),
    "C": (HEX_NAVY, RGB_NAVY, HEX_BG_BLUE),
}

INLINE_TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*(?!\s)[^*]+(?<!\s)\*)")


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


def _strip_outer_italic(text: str) -> tuple[str, bool]:
    s = text.strip()
    if len(s) >= 2 and s.startswith("*") and s.endswith("*") and not s.startswith("**"):
        return s[1:-1], True
    return text, False


def add_formatted_runs(
    paragraph,
    text: str,
    *,
    size_pt: float = 13.0,
    base_bold: bool = False,
    base_italic: bool = False,
    base_color: RGBColor = RGB_TEXT,
) -> None:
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
                bold=True,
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
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top: int = 100, bottom: int = 100, left: int = 160, right: int = 150) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcMar {nsdecls("w")}>'
            f'<w:top w:w="{top}" w:type="dxa"/>'
            f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
            f'<w:left w:w="{left}" w:type="dxa"/>'
            f'<w:right w:w="{right}" w:type="dxa"/>'
            f"</w:tcMar>"
        )
    )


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
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f"</w:tblBorders>"
        )
    )


def set_paragraph_bottom_border(paragraph, color_hex: str = HEX_BORDER, sz: int = 6) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pPr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/>'
            f"</w:pBdr>"
        )
    )


def set_row_repeat_header(row) -> None:
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def set_row_cant_split(row) -> None:
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def add_field(paragraph, field_name: str, *, size_pt: float = 10.5, color: RGBColor = RGB_NAVY) -> None:
    run = paragraph.add_run()
    set_run_font(run, size_pt=size_pt, bold=True, color=color)
    run._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
    run._r.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> {field_name} </w:instrText>'))
    run._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
    run._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))


def add_spacer(doc: Document, after_pt: float = 5.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after_pt)
    p.paragraph_format.line_spacing = 1.0


# =============================================================================
# CẤU HÌNH TRANG A4, HEADER & FOOTER
# =============================================================================
def configure_page(section) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.3)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(0.9)
    section.footer_distance = Cm(0.9)

    hp = section.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_after = Pt(3)
    hr = hp.add_run("15 Câu Hỏi Phản Biện Xác Suất Cao – VietMeeting AI  |  Khoa CNTT – ĐH Lạc Hồng (23CT112)")
    set_run_font(hr, size_pt=9.5, italic=True, color=RGB_SUB)
    set_paragraph_bottom_border(hp, HEX_BORDER, sz=4)

    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(3)
    fr1 = fp.add_run("Trang ")
    set_run_font(fr1, size_pt=10.5, color=RGB_SUB)
    add_field(fp, "PAGE", size_pt=10.5, color=RGB_NAVY)
    fr2 = fp.add_run(" / ")
    set_run_font(fr2, size_pt=10.5, color=RGB_SUB)
    add_field(fp, "NUMPAGES", size_pt=10.5, color=RGB_NAVY)


# =============================================================================
# KHỐI ĐẦU TRANG 1 & BẢNG CHEAT SHEET 1 TRANG
# =============================================================================
def build_front_header_and_cheatsheet(doc: Document, cheat_headers: list[str], cheat_rows: list[list[str]]) -> None:
    # 1. Banner tiêu đề gọn sang trọng để Cheat Sheet nằm trọn Trang 1
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    c = banner.cell(0, 0)
    c.width = Cm(16.7)
    set_cell_shading(c, HEX_NAVY)
    set_cell_margins(c, top=120, bottom=120, left=180, right=180)
    set_cell_borders(c, bottom=("single", 22, HEX_GOLD_LINE))
    set_row_cant_split(banner.rows[0])

    p1 = c.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_after = Pt(2)
    p1.paragraph_format.line_spacing = 1.1
    r1 = p1.add_run("TRƯỜNG ĐẠI HỌC LẠC HỒNG  •  KHOA CÔNG NGHỆ THÔNG TIN  •  LỚP 23CT112")
    set_run_font(r1, size_pt=9.5, bold=True, color=RGBColor(0xFD, 0xE6, 0x8A))

    p2 = c.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(3)
    p2.paragraph_format.line_spacing = 1.15
    r2 = p2.add_run("DANH SÁCH 15 CÂU HỎI & CÂU TRẢ LỜI PHẢN BIỆN XÁC SUẤT CAO")
    set_run_font(r2, size_pt=15.0, bold=True, color=RGB_WHITE)

    p3 = c.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p3.paragraph_format.space_after = Pt(0)
    p3.paragraph_format.line_spacing = 1.15
    r3 = p3.add_run(
        "Đề tài: Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn\n"
        "SVTH: Lê Trọng Phúc Hậu (123000926) & Lê Trần Tiến Luật (123001237)  |  GVHD: ThS. Hồ Ngọc Hoàng Long"
    )
    set_run_font(r3, size_pt=10.5, italic=True, color=RGBColor(0xE2, 0xE8, 0xF0))

    add_spacer(doc, after_pt=5.0)

    # 2. Thanh chú giải 3 mức màu xác suất
    legend = doc.add_table(rows=1, cols=3)
    legend.alignment = WD_TABLE_ALIGNMENT.CENTER
    legend.autofit = False
    set_row_cant_split(legend.rows[0])
    legend_specs = [
        ("NHÓM A  •  90% – 95%", "5 câu bắt buộc thuộc lòng", HEX_RED, HEX_BG_RED, RGB_RED),
        ("NHÓM B  •  75% – 85%", "6 câu kỹ thuật trọng tâm", HEX_AMBER, HEX_BG_AMBER, RGB_AMBER),
        ("NHÓM C  •  65% – 75%", "4 câu xoáy phân loại 9–10", HEX_NAVY, HEX_BG_BLUE, RGB_NAVY),
    ]
    for ci, (lbl, sub, acc_hex, bg_hex, col_rgb) in enumerate(legend_specs):
        cell = legend.cell(0, ci)
        cell.width = Cm(5.56)
        set_cell_shading(cell, bg_hex)
        set_cell_margins(cell, top=65, bottom=65, left=100, right=80)
        set_cell_borders(
            cell,
            top=("single", 4, HEX_BORDER),
            bottom=("single", 4, HEX_BORDER),
            right=("single", 4, HEX_BORDER),
            left=("single", 20, acc_hex),
        )
        pl = cell.paragraphs[0]
        pl.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pl.paragraph_format.space_after = Pt(1)
        pl.paragraph_format.line_spacing = 1.1
        rl = pl.add_run(lbl + "\n")
        set_run_font(rl, size_pt=10.0, bold=True, color=col_rgb)
        rs = pl.add_run(sub)
        set_run_font(rs, size_pt=9.5, italic=True, color=RGB_SUB)

    add_spacer(doc, after_pt=5.0)

    # 3. Tiêu đề Cheat Sheet
    ph = doc.add_paragraph()
    ph.paragraph_format.space_before = Pt(2)
    ph.paragraph_format.space_after = Pt(4)
    ph.paragraph_format.keep_with_next = True
    rh = ph.add_run("BẢNG TÓM TẮT ÔN NHANH TRƯỚC GIỜ BẢO VỆ (CHEAT SHEET 1 TRANG)")
    set_run_font(rh, size_pt=12.5, bold=True, color=RGB_NAVY)

    # 4. Bảng 15 câu ôn nhanh (cỡ chữ 9.8pt gọn gàng nằm trọn Trang 1)
    tbl = doc.add_table(rows=1 + len(cheat_rows), cols=4)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, HEX_BORDER, sz=4)
    widths = [1.0, 2.7, 5.5, 7.5]

    hdr = tbl.rows[0]
    set_row_repeat_header(hdr)
    set_row_cant_split(hdr)
    for ci, htext in enumerate(cheat_headers):
        cell = hdr.cells[ci]
        cell.width = Cm(widths[ci])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=60, bottom=60, left=75, right=75)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in (0, 1) else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(htext)
        set_run_font(r, size_pt=10.0, bold=True, color=RGB_WHITE)

    for ri, rdata in enumerate(cheat_rows):
        row = tbl.rows[ri + 1]
        set_row_cant_split(row)
        prob_str = rdata[1]
        if "Nhóm A" in prob_str:
            p_bg, p_rgb = HEX_BG_RED, RGB_RED
        elif "Nhóm B" in prob_str:
            p_bg, p_rgb = HEX_BG_AMBER, RGB_AMBER
        else:
            p_bg, p_rgb = HEX_BG_BLUE, RGB_NAVY

        row_bg = "FFFFFF" if ri % 2 == 0 else HEX_BG_SLATE
        for ci, val in enumerate(rdata):
            cell = row.cells[ci]
            cell.width = Cm(widths[ci])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, p_bg if ci == 1 else row_bg)
            set_cell_margins(cell, top=48, bottom=48, left=70, right=70)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in (0, 1) else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.12
            if ci == 1:
                clean_prob = val.replace("**", "")
                r = p.add_run(clean_prob)
                set_run_font(r, size_pt=9.5, bold=True, color=p_rgb)
            else:
                add_formatted_runs(p, val, size_pt=9.8, base_bold=(ci == 0), base_color=RGB_TEXT)


# =============================================================================
# BANNER NHÓM & THẺ CÂU HỎI HỌC TỦ
# =============================================================================
def add_group_banner(doc: Document, group_key: str, heading_text: str, *, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    acc_hex, _, _ = GROUP_THEME[group_key]
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.7)
    set_cell_shading(cell, acc_hex)
    set_cell_margins(cell, top=115, bottom=115, left=180, right=180)
    set_cell_borders(cell, bottom=("single", 18, HEX_GOLD_LINE))
    set_row_cant_split(tbl.rows[0])

    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = True
    r = p.add_run(heading_text.replace("`", ""))
    set_run_font(r, size_pt=13.5, bold=True, color=RGB_WHITE)

    add_spacer(doc, after_pt=6.0)


def add_question_header_badge(doc: Document, group_key: str, q_num: str, prob_pct: str, q_title: str) -> None:
    acc_hex, acc_rgb, bg_hex = GROUP_THEME[group_key]
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_row_cant_split(tbl.rows[0])

    c_left = tbl.cell(0, 0)
    c_right = tbl.cell(0, 1)
    c_left.width = Cm(13.2)
    c_right.width = Cm(3.5)
    c_left.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    c_right.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    set_cell_shading(c_left, bg_hex)
    set_cell_margins(c_left, top=80, bottom=80, left=130, right=100)
    set_cell_borders(
        c_left,
        top=("single", 6, acc_hex),
        bottom=("single", 6, acc_hex),
        left=("single", 24, acc_hex),
        right=None,
    )

    set_cell_shading(c_right, acc_hex)
    set_cell_margins(c_right, top=80, bottom=80, left=80, right=80)
    set_cell_borders(
        c_right,
        top=("single", 6, acc_hex),
        bottom=("single", 6, acc_hex),
        left=None,
        right=("single", 6, acc_hex),
    )

    pl = c_left.paragraphs[0]
    pl.paragraph_format.space_after = Pt(0)
    pl.paragraph_format.line_spacing = 1.18
    pl.paragraph_format.keep_with_next = True
    r_num = pl.add_run(f"CÂU {q_num}: ")
    set_run_font(r_num, size_pt=13.0, bold=True, color=acc_rgb)
    add_formatted_runs(pl, q_title.replace("`", ""), size_pt=13.0, base_bold=True, base_color=RGB_TEXT)

    pr = c_right.paragraphs[0]
    pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr.paragraph_format.space_after = Pt(0)
    pr.paragraph_format.line_spacing = 1.1
    pr.paragraph_format.keep_with_next = True
    r_pct = pr.add_run(f"XÁC SUẤT: {prob_pct}")
    set_run_font(r_pct, size_pt=10.5, bold=True, color=RGB_WHITE)


def add_box(
    doc: Document,
    label: str,
    lines: list[str],
    *,
    fill_hex: str,
    accent_hex: str,
    label_color: RGBColor,
    body_size_pt: float = 13.0,
    body_italic: bool = False,
    bullet_mode: bool = False,
    cant_split: bool = False,
    after_pt: float = 4.5,
) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.7)
    set_cell_shading(cell, fill_hex)
    set_cell_margins(cell, top=90, bottom=90, left=180, right=150)
    set_cell_borders(
        cell,
        top=("single", 4, HEX_BORDER),
        bottom=("single", 4, HEX_BORDER),
        right=("single", 4, HEX_BORDER),
        left=("single", 24, accent_hex),
    )
    if cant_split:
        set_row_cant_split(tbl.rows[0])

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(3)
    p0.paragraph_format.line_spacing = 1.15
    p0.paragraph_format.keep_with_next = True
    r0 = p0.add_run(label)
    set_run_font(r0, size_pt=11.0, bold=True, color=label_color)

    for idx, txt in enumerate(lines):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3 if idx < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.3
        if bullet_mode:
            p.paragraph_format.left_indent = Cm(0.45)
            p.paragraph_format.first_line_indent = Cm(-0.32)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            rb = p.add_run("–  ")
            set_run_font(rb, size_pt=body_size_pt, bold=True, color=label_color)
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_formatted_runs(p, txt, size_pt=body_size_pt, base_italic=body_italic, base_color=RGB_TEXT)

    add_spacer(doc, after_pt=after_pt)


def add_code_proof_strip(doc: Document, code_line: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.7)
    set_cell_shading(cell, HEX_BG_CODE)
    set_cell_margins(cell, top=70, bottom=70, left=160, right=140)
    set_cell_borders(
        cell,
        top=("single", 4, HEX_BORDER),
        bottom=("single", 4, HEX_BORDER),
        right=("single", 4, HEX_BORDER),
        left=("single", 18, "64748B"),
    )
    set_row_cant_split(tbl.rows[0])

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.25
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    rl = p.add_run("Mở code chứng minh nhanh: ")
    set_run_font(rl, size_pt=11.5, bold=True, color=RGB_SUB)
    add_formatted_runs(p, code_line, size_pt=11.5, base_color=RGB_TEXT)

    add_spacer(doc, after_pt=9.0)


# =============================================================================
# PARSE MARKDOWN & BIÊN DỊCH TOÀN VĂN
# =============================================================================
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


def build_high_prob_docx() -> None:
    if not SRC_MD.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp nguồn: {SRC_MD}")

    md_text = SRC_MD.read_text(encoding="utf-8")
    lines = md_text.splitlines()
    n = len(lines)

    # Tách bảng Cheat Sheet
    tbl_lines = []
    i = 0
    while i < n and not lines[i].strip().startswith("|"):
        i += 1
    while i < n and lines[i].strip().startswith("|"):
        tbl_lines.append(lines[i])
        i += 1
    cheat_headers, cheat_rows = parse_md_table(tbl_lines)

    doc = Document()

    # Thiết lập style Normal mặc định: Times New Roman 13pt, giãn dòng 1.3
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(13)
    normal.font.color.rgb = RGB_TEXT
    normal.paragraph_format.line_spacing = 1.3
    rPr = normal.element.get_or_add_rPr()
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), FONT_NAME)
    rFonts.set(qn("w:hAnsi"), FONT_NAME)
    rFonts.set(qn("w:cs"), FONT_NAME)
    rFonts.set(qn("w:eastAsia"), FONT_NAME)
    rPr.insert(0, rFonts)

    configure_page(doc.sections[0])
    build_front_header_and_cheatsheet(doc, cheat_headers, cheat_rows)

    current_group = "A"
    first_group = True

    while i < n:
        ln = lines[i].strip()
        if not ln or ln == "---":
            i += 1
            continue

        # Nhóm A / B / C
        if ln.startswith("## NHÓM "):
            m_g = re.match(r"^##\s+NHÓM\s+([ABC])\b", ln)
            if m_g:
                current_group = m_g.group(1)
            add_group_banner(doc, current_group, ln[3:].strip(), page_break=first_group)
            first_group = False
            i += 1
            continue

        # Câu 01..15
        if ln.startswith("### Câu "):
            m_q = re.match(r"^###\s+Câu\s+(\d{2})\s*\(Xác suất:\s*([^)]+)\):\s*(.+)$", ln)
            if m_q:
                q_num, prob_pct, q_title = m_q.group(1), m_q.group(2).strip(), m_q.group(3).strip()
                add_question_header_badge(doc, current_group, q_num, prob_pct, q_title)
            else:
                p = doc.add_paragraph()
                r = p.add_run(ln[4:].strip().replace("`", ""))
                set_run_font(r, size_pt=13.5, bold=True, color=RGB_NAVY)
            i += 1
            continue

        # Lý do Hội đồng hay hỏi
        if ln.startswith("- **Xác suất ra:**"):
            m_reason = re.search(r"\*\*Lý do Hội đồng hay hỏi:\*\*\s*(.+)$", ln)
            reason_txt = m_reason.group(1).strip() if m_reason else ln[2:].strip()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.keep_with_next = True
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r_lbl = p.add_run("Lý do Hội đồng hay hỏi: ")
            set_run_font(r_lbl, size_pt=11.5, bold=True, italic=True, color=RGB_SUB)
            add_formatted_runs(p, reason_txt, size_pt=11.5, base_italic=True, base_color=RGB_SUB)
            i += 1
            continue

        # Câu hỏi của Hội đồng
        if ln.startswith("- **Câu hỏi của Hội đồng:**"):
            q_txt = ln.split("**Câu hỏi của Hội đồng:**", 1)[1].strip()
            add_box(
                doc,
                "CÂU HỎI CỦA HỘI ĐỒNG",
                [q_txt],
                fill_hex=HEX_BG_SLATE,
                accent_hex=HEX_SLATE,
                label_color=RGB_SUB,
                body_size_pt=13.0,
                body_italic=True,
                cant_split=True,
                after_pt=4.0,
            )
            i += 1
            continue

        # 3 Ý chốt nhớ trong 5 giây
        if ln.startswith("- **3 Ý chốt nhớ trong 5 giây:**"):
            i += 1
            bullets = []
            while i < n and lines[i].startswith("  - "):
                bullets.append(lines[i].strip()[2:].strip())
                i += 1
            add_box(
                doc,
                "3 Ý CHỐT NHỚ NHANH TRONG 5 GIÂY",
                bullets,
                fill_hex=HEX_BG_AMBER,
                accent_hex=HEX_AMBER,
                label_color=RGB_AMBER,
                body_size_pt=12.5,
                bullet_mode=True,
                cant_split=True,
                after_pt=4.0,
            )
            continue

        # Câu trả lời mẫu chuẩn 10/10
        if ln.startswith("- **Câu trả lời mẫu chuẩn 10/10"):
            title = re.sub(r"^- \*\*(.+?)\*\*:?$", r"\1", ln).rstrip(":").upper()
            i += 1
            ans_paras = []
            while i < n and lines[i].strip().startswith(">"):
                content = lines[i].strip()[1:].strip()
                if content:
                    ans_paras.append(content)
                i += 1
            add_box(
                doc,
                title,
                ans_paras,
                fill_hex=HEX_BG_BLUE,
                accent_hex=HEX_NAVY,
                label_color=RGB_NAVY,
                body_size_pt=13.0,
                cant_split=False,
                after_pt=4.0,
            )
            continue

        # Mở code chứng minh nhanh
        if ln.startswith("- **Mở code chứng minh nhanh:**"):
            code_txt = ln.split("**Mở code chứng minh nhanh:**", 1)[1].strip()
            add_code_proof_strip(doc, code_txt)
            i += 1
            continue

        # Fallback đoạn văn thường
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.3
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_formatted_runs(p, ln, size_pt=13.0, base_color=RGB_TEXT)
        i += 1

    OUT_DOCX_PRIMARY.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX_PRIMARY))
    shutil.copy2(OUT_DOCX_PRIMARY, OUT_DOCX_ROOT)

    print(f"[OK] Primary DOCX: {OUT_DOCX_PRIMARY} ({OUT_DOCX_PRIMARY.stat().st_size:,} bytes)")
    print(f"[OK] Root DOCX   : {OUT_DOCX_ROOT} ({OUT_DOCX_ROOT.stat().st_size:,} bytes)")
    print(f"[STATS] Sections: {len(doc.sections)}, Paragraphs: {len(doc.paragraphs)}, Tables: {len(doc.tables)}")


if __name__ == "__main__":
    build_high_prob_docx()

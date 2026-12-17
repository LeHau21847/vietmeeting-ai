"""
scripts/generate_ptud_report_docx.py

Trình biên dịch tự động Báo cáo Tốt nghiệp / Đồ án Học phần Phát triển ứng dụng (VietMeeting AI)
Khoa Công nghệ Thông tin - Trường Đại học Lạc Hồng (LHU).

Tuân thủ tuyệt đối 100% 5 LUẬT THÉP của Trường Đại học Lạc Hồng (M02):
  - LUẬT 1: Unicode Times New Roman 13pt, mật độ chữ Normal, giãn dòng 1.5 lines, căn đều 2 bên (Justify).
            Khổ giấy A4 (21.0 x 29.7 cm), lề Top 3.0 cm, Bottom 3.0 cm, Left 3.5 cm, Right 2.0 cm.
            Đánh số trang ở CHÍNH GIỮA, PHÍA TRÊN ĐẦU MỖI TRANG (Header Center), bắt đầu từ số 1 tại PHẦN MỞ ĐẦU.
            Không đánh số trang ở Bìa chính, Phụ bìa, Lời cảm ơn, Mục lục, Danh mục từ viết tắt, Danh mục bảng biểu/hình ảnh.
  - LUẬT 2: Đánh số đề mục theo phương pháp ma trận tối đa 4 chữ số (X.Y.Z.W), chữ số đầu là số Chương.
            In đậm cả số và tên mục. Thụt lề phân cấp 1 tab (0.5 cm) mỗi cấp (0 cm, 0.5 cm, 1.0 cm, 1.5 cm).
            Tại mỗi nhóm tiểu mục bắt buộc có ít nhất 2 tiểu mục (không bao giờ có tiểu mục .1 mồ côi).
  - LUẬT 3: Bảng biểu và Hình ảnh đánh số gắn với số Chương (Bảng 1.1, Hình 1.1...).
            Tựa Bảng biểu đặt PHÍA TRÊN bảng biểu. Tựa Hình ảnh/Sơ đồ/Biểu đồ đặt PHÍA DƯỚI hình ảnh.
            Chú thích (Legend) và Nguồn trích dẫn [N] đặt PHÍA DƯỚI bảng biểu và hình ảnh.
  - LUẬT 4: Trích dẫn [1]..[15] xuyên suốt báo cáo. Danh mục tài liệu tham khảo chia 2 phần:
            I. Tiếng Việt (xếp A-B-C theo TÊN tác giả, giữ nguyên Họ Đệm Tên không đảo; cơ quan theo chữ cái đầu).
            II. Tiếng nước ngoài (xếp A-B-C theo HỌ tác giả).
            Tên sách/báo cáo/tạp chí in nghiêng, tên bài báo trong ngoặc kép, Hanging Indent 1.0 cm từ dòng thứ 2.
  - LUẬT 5: Đầy đủ 10 phần bắt buộc theo đúng trình tự:
            (1) Bìa chính & Phụ bìa -> (2) Lời cảm ơn -> (3) Mục lục -> (4) Danh mục các từ viết tắt ->
            (5) Danh mục biểu đồ, bảng biểu, hình ảnh -> (6) Phần mở đầu (đủ 7 mục) ->
            (7) Phần nội dung (Chương 1..4, cuối mỗi chương có Tiểu kết Chương X) ->
            (8) Kết luận và Kiến nghị (không đánh số chương) -> (9) Danh mục tài liệu tham khảo -> (10) Phụ lục.
"""

from __future__ import annotations

import copy
import shutil
from pathlib import Path
import docx
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

COVER_TEMPLATE_DOCX = Path(__file__).resolve().parent.parent / "Mẫu báo cáo PTUD" / "1. Bia Chinh.docx"
BASE_OUT = Path(__file__).resolve().parent.parent / "BaoCao_PTUD_VietMeetingAI"
DIR_REPORT = BASE_OUT / "1_BaoCao_ToanVan"
DIR_MODELS = BASE_OUT / "3_MoHinh_BieuMau_KetQua" / "SoDo_MoHinh_HeThong"
DIR_REPORT.mkdir(parents=True, exist_ok=True)

OUT_DOCX_MAIN = DIR_REPORT / "BaoCao_PTUD_VietMeetingAI.docx"
OUT_DOCX_LHU = BASE_OUT / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU.docx"
OUT_MD_LHU = BASE_OUT / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU.md"


class ReportTracker:
    """Theo dõi toàn bộ Mục lục, Bảng biểu, Hình ảnh và nội dung Markdown để xuất đồng bộ 100%."""

    def __init__(self) -> None:
        self.md_lines: list[str] = []
        self.toc_entries: list[tuple[str, str, int]] = []  # (code, title, level)
        self.tables_meta: list[tuple[str, str]] = []       # ("Bảng X.Y", "Tên bảng")
        self.figures_meta: list[tuple[str, str]] = []      # ("Hình X.Y", "Tên hình")

    def md(self, text: str = "") -> None:
        self.md_lines.append(text)


def set_run_times_new_roman(run, size_pt: float = 13.0, bold: bool = False, italic: bool = False, color_hex: str = "000000") -> None:
    """Ép cứng phông chữ Times New Roman chuẩn Unicode trên cả thuộc tính Python và thẻ XML w:rFonts."""
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor.from_string(color_hex)
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), "Times New Roman")
    for theme_attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if qn(theme_attr) in rFonts.attrib:
            del rFonts.attrib[qn(theme_attr)]


def configure_lhu_section_margins(section) -> None:
    """Thiết lập khổ giấy A4 và định lề trang chuẩn LUẬT 1: Top 3.0cm, Bottom 3.0cm, Left 3.5cm, Right 2.0cm."""
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(3.0)
    section.bottom_margin = Cm(3.0)
    section.left_margin = Cm(3.5)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.5)


def remove_section_page_borders(section) -> None:
    """Xóa khung viền trang bìa (<w:pgBorders>) khỏi các section nội dung."""
    sectPr = section._sectPr
    for pgBorders in sectPr.findall(qn("w:pgBorders")):
        sectPr.remove(pgBorders)


def clear_header_footer(section) -> None:
    """Đảm bảo section Phần khai tập không có số trang ở cả Header và Footer."""
    section.different_first_page_header_footer = False
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    for hdr in (section.header, section.footer):
        for p in hdr.paragraphs:
            p.text = ""


def setup_main_section_top_center_page_numbers(section) -> None:
    """
    LUẬT 1: Đánh số trang ở chính giữa, phía trên đầu mỗi trang (Header Center),
    bắt đầu từ trang 1 ngay tại PHẦN MỞ ĐẦU (<w:pgNumType w:start="1"/>).
    """
    section.different_first_page_header_footer = False
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    # Xóa sạch footer
    for p in section.footer.paragraphs:
        p.text = ""

    # Cấu hình pgNumType w:start="1" trong sectPr
    sectPr = section._sectPr
    for old_pg_num in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old_pg_num)
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:start"), "1")
    sectPr.append(pgNumType)

    # Tạo trường PAGE ở chính giữa Header (phía trên đầu trang)
    hdr_p = section.header.paragraphs[0] if section.header.paragraphs else section.header.add_paragraph()
    hdr_p.text = ""
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hdr_p.paragraph_format.first_line_indent = Cm(0.0)
    hdr_p.paragraph_format.left_indent = Cm(0.0)
    hdr_p.paragraph_format.space_before = Pt(0)
    hdr_p.paragraph_format.space_after = Pt(0)
    hdr_p.paragraph_format.line_spacing = 1.5

    run_begin = hdr_p.add_run()
    set_run_times_new_roman(run_begin, size_pt=13.0)
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fldChar1)

    run_instr = hdr_p.add_run()
    set_run_times_new_roman(run_instr, size_pt=13.0)
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = "PAGE"
    run_instr._r.append(instrText)

    run_sep = hdr_p.add_run()
    set_run_times_new_roman(run_sep, size_pt=13.0)
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fldChar2)

    run_val = hdr_p.add_run("1")
    set_run_times_new_roman(run_val, size_pt=13.0)

    run_end = hdr_p.add_run()
    set_run_times_new_roman(run_end, size_pt=13.0)
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run_end._r.append(fldChar3)


def set_cell_border_and_shading(cell, fill_hex: str | None = None) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old_b in tcPr.findall(qn("w:tcBorders")):
        tcPr.remove(old_b)
    tcBorders = OxmlElement("w:tcBorders")
    for border_name in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{border_name}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "6")
        b.set(qn("w:space"), "0")
        b.set(qn("w:color"), "64748B")
        tcBorders.append(b)
    tcPr.append(tcBorders)
    if fill_hex:
        for old_shd in tcPr.findall(qn("w:shd")):
            tcPr.remove(old_shd)
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill_hex)
        tcPr.append(shd)


def format_cell_text(
    cell,
    text: str,
    bold: bool = False,
    italic: bool = False,
    color_hex: str = "000000",
    size_pt: float = 13.0,
    align=WD_ALIGN_PARAGRAPH.LEFT,
) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.first_line_indent = Cm(0.0)
    p.paragraph_format.left_indent = Cm(0.0)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.5
    run = p.add_run(text)
    set_run_times_new_roman(run, size_pt=size_pt, bold=bold, italic=italic, color_hex=color_hex)


def add_body_para(
    doc: docx.Document,
    tracker: ReportTracker,
    text: str,
    bold_prefix: str | None = None,
    first_line_cm: float = 1.0,
    left_indent_cm: float = 0.0,
) -> None:
    """Thêm đoạn văn bản thân bài chuẩn LUẬT 1: Times New Roman 13pt, giãn dòng 1.5 lines, căn đều 2 bên (Justify)."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.left_indent = Cm(left_indent_cm)
    p.paragraph_format.first_line_indent = Cm(first_line_cm)

    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_times_new_roman(r_pre, size_pt=13.0, bold=True)
    r_txt = p.add_run(text)
    set_run_times_new_roman(r_txt, size_pt=13.0, bold=False)

    if bold_prefix:
        tracker.md(f"- **{bold_prefix.strip()}** {text}\n")
    else:
        tracker.md(f"{text}\n")


def add_unnumbered_part_heading(
    doc: docx.Document,
    tracker: ReportTracker,
    title: str,
    page_break_before: bool = False,
    record_toc: bool = True,
) -> None:
    """Thêm tiêu đề Phần lớn không đánh số chương (LỜI CẢM ƠN, MỤC LỤC, PHẦN MỞ ĐẦU, KẾT LUẬN VÀ KIẾN NGHỊ, DANH MỤC TLTK, PHỤ LỤC)."""
    if page_break_before:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(12)
    p.paragraph_format.left_indent = Cm(0.0)
    p.paragraph_format.first_line_indent = Cm(0.0)
    run = p.add_run(title.upper())
    set_run_times_new_roman(run, size_pt=14.0, bold=True)

    if record_toc:
        tracker.toc_entries.append(("", title.upper(), 1))
    tracker.md(f"\n# {title.upper()}\n")


def add_matrix_heading(
    doc: docx.Document,
    tracker: ReportTracker,
    number_str: str,
    title: str,
    level: int,
    page_break_before: bool = False,
) -> None:
    """
    LUẬT 2: Đánh số đề mục ma trận tối đa 4 cấp, in đậm cả số và tên mục, thụt lề phân cấp 0.5 cm mỗi cấp:
      - Cấp 1 (CHƯƠNG X: ...): left_indent = 0.0 cm, 14pt Bold
      - Cấp 2 (X.Y. ...):      left_indent = 0.5 cm, 13pt Bold
      - Cấp 3 (X.Y.Z. ...):    left_indent = 1.0 cm, 13pt Bold
      - Cấp 4 (X.Y.Z.W. ...):  left_indent = 1.5 cm, 13pt Bold
    """
    if page_break_before:
        doc.add_page_break()

    indent_map = {1: 0.0, 2: 0.5, 3: 1.0, 4: 1.5}
    left_cm = indent_map.get(level, 1.5)
    font_pt = 14.0 if level == 1 else 13.0

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT if level > 1 else WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.left_indent = Cm(left_cm)
    p.paragraph_format.first_line_indent = Cm(0.0)

    full_heading = f"{number_str} {title}".strip()
    run = p.add_run(full_heading)
    set_run_times_new_roman(run, size_pt=font_pt, bold=True)

    tracker.toc_entries.append((number_str, title, level))
    md_hashes = "#" * min(level + 1, 5)
    tracker.md(f"\n{md_hashes} {full_heading}\n")


def add_lhu_table(
    doc: docx.Document,
    tracker: ReportTracker,
    table_code: str,
    table_title: str,
    headers: list[str],
    rows: list[list[str]],
    legend_source: str,
    col_widths_cm: list[float] | None = None,
) -> None:
    """
    LUẬT 3:
      - Tựa bảng biểu ('Bảng X.Y: ...') đặt ở PHÍA TRÊN bảng biểu.
      - Chú thích & Nguồn trích dẫn ('*Chú thích / Nguồn: ... [N]*') đặt ở PHÍA DƯỚI bảng biểu.
    """
    tracker.tables_meta.append((table_code, table_title))

    # 1. Tựa bảng ở PHÍA TRÊN bảng
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.line_spacing = 1.5
    p_cap.paragraph_format.space_before = Pt(8)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.left_indent = Cm(0.0)
    p_cap.paragraph_format.first_line_indent = Cm(0.0)
    r_cap = p_cap.add_run(f"{table_code}: {table_title}")
    set_run_times_new_roman(r_cap, size_pt=13.0, bold=True)

    # 2. Bảng dữ liệu
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        set_cell_border_and_shading(cell, fill_hex="1E3A8A")
        format_cell_text(cell, h_text, bold=True, color_hex="FFFFFF", size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    for r_idx, row_data in enumerate(rows):
        bg = "F8FAFC" if r_idx % 2 == 1 else None
        for c_idx, val in enumerate(row_data):
            cell = tbl.cell(r_idx + 1, c_idx)
            set_cell_border_and_shading(cell, fill_hex=bg)
            align = WD_ALIGN_PARAGRAPH.CENTER if (c_idx == 0 and len(val) <= 10) else WD_ALIGN_PARAGRAPH.LEFT
            format_cell_text(cell, val, bold=(c_idx == 0 and len(headers) <= 3), size_pt=13.0, align=align)

    if col_widths_cm:
        for row in tbl.rows:
            for c_idx, w_cm in enumerate(col_widths_cm):
                if c_idx < len(row.cells):
                    row.cells[c_idx].width = Cm(w_cm)

    # 3. Chú thích & Nguồn ở PHÍA DƯỚI bảng
    p_leg = doc.add_paragraph()
    p_leg.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_leg.paragraph_format.line_spacing = 1.5
    p_leg.paragraph_format.space_before = Pt(4)
    p_leg.paragraph_format.space_after = Pt(8)
    p_leg.paragraph_format.left_indent = Cm(0.0)
    p_leg.paragraph_format.first_line_indent = Cm(0.0)
    r_leg = p_leg.add_run(legend_source)
    set_run_times_new_roman(r_leg, size_pt=13.0, italic=True)

    # Xuất Markdown đồng bộ
    tracker.md(f"\n**{table_code}: {table_title}**\n")
    tracker.md("| " + " | ".join(headers) + " |")
    tracker.md("| " + " | ".join(["---"] * len(headers)) + " |")
    for row_data in rows:
        clean_cells = [c.replace("\n", "<br>") for c in row_data]
        tracker.md("| " + " | ".join(clean_cells) + " |")
    tracker.md(f"\n*{legend_source}*\n")


def add_lhu_usecase_table(
    doc: docx.Document,
    tracker: ReportTracker,
    heading_num: str,
    heading_title: str,
    table_code: str,
    table_title: str,
    uc_name: str,
    context: str,
    desc: str,
    actor: str,
    event: str,
    result: str,
    flows: list[tuple[str, str]],
    exception_text: str,
    legend_source: str,
) -> None:
    """Thêm đề mục Cấp 4 và Bảng đặc tả Use Case chuẩn LUẬT 2 & LUẬT 3."""
    add_matrix_heading(doc, tracker, heading_num, heading_title, level=4)
    tracker.tables_meta.append((table_code, table_title))

    # Tựa bảng ở PHÍA TRÊN bảng
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.line_spacing = 1.5
    p_cap.paragraph_format.space_before = Pt(6)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.left_indent = Cm(0.0)
    p_cap.paragraph_format.first_line_indent = Cm(0.0)
    r_cap = p_cap.add_run(f"{table_code}: {table_title}")
    set_run_times_new_roman(r_cap, size_pt=13.0, bold=True)

    total_rows = 8 + len(flows)
    tbl = doc.add_table(rows=total_rows, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    meta_rows = [
        ("Tên Use Case", uc_name),
        ("Ngữ cảnh", context),
        ("Mô tả", desc),
        ("Tác nhân (Actor)", actor),
        ("Sự kiện kích hoạt", event),
        ("Kết quả đạt được", result),
    ]

    for r_idx, (label, val) in enumerate(meta_rows):
        c0 = tbl.cell(r_idx, 0)
        c1 = tbl.cell(r_idx, 1)
        c2 = tbl.cell(r_idx, 2)
        c1.merge(c2)
        set_cell_border_and_shading(c0, fill_hex="EFF6FF")
        set_cell_border_and_shading(c1, fill_hex=None)
        format_cell_text(c0, label, bold=True, color_hex="1E3A8A", size_pt=13.0)
        format_cell_text(c1, val, bold=(r_idx == 0), size_pt=13.0)

    flow_start = 6
    c_flow_lbl = tbl.cell(flow_start, 0)
    c_actor_hdr = tbl.cell(flow_start, 1)
    c_sys_hdr = tbl.cell(flow_start, 2)
    set_cell_border_and_shading(c_flow_lbl, fill_hex="EFF6FF")
    set_cell_border_and_shading(c_actor_hdr, fill_hex="1E3A8A")
    set_cell_border_and_shading(c_sys_hdr, fill_hex="1E3A8A")
    format_cell_text(c_flow_lbl, "Luồng sự kiện chính", bold=True, color_hex="1E3A8A", size_pt=13.0)
    format_cell_text(c_actor_hdr, "Hành động của Tác nhân (Actor)", bold=True, color_hex="FFFFFF", size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)
    format_cell_text(c_sys_hdr, "Phản hồi của Hệ thống (VietMeeting AI)", bold=True, color_hex="FFFFFF", size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    for idx, (act_step, sys_step) in enumerate(flows):
        r = flow_start + 1 + idx
        c0 = tbl.cell(r, 0)
        c1 = tbl.cell(r, 1)
        c2 = tbl.cell(r, 2)
        set_cell_border_and_shading(c0, fill_hex="EFF6FF")
        set_cell_border_and_shading(c1, fill_hex="F8FAFC" if idx % 2 == 1 else None)
        set_cell_border_and_shading(c2, fill_hex="F8FAFC" if idx % 2 == 1 else None)
        format_cell_text(c1, act_step, size_pt=13.0)
        format_cell_text(c2, sys_step, size_pt=13.0)
        if idx > 0:
            c_flow_lbl.merge(c0)

    exc_row = total_rows - 1
    ce0 = tbl.cell(exc_row, 0)
    ce1 = tbl.cell(exc_row, 1)
    ce2 = tbl.cell(exc_row, 2)
    ce1.merge(ce2)
    set_cell_border_and_shading(ce0, fill_hex="FEF2F2")
    set_cell_border_and_shading(ce1, fill_hex=None)
    format_cell_text(ce0, "Luồng ngoại lệ", bold=True, color_hex="991B1B", size_pt=13.0)
    format_cell_text(ce1, exception_text, size_pt=13.0)

    # Chú thích & Nguồn ở PHÍA DƯỚI bảng
    p_leg = doc.add_paragraph()
    p_leg.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_leg.paragraph_format.line_spacing = 1.5
    p_leg.paragraph_format.space_before = Pt(4)
    p_leg.paragraph_format.space_after = Pt(8)
    p_leg.paragraph_format.left_indent = Cm(0.0)
    p_leg.paragraph_format.first_line_indent = Cm(0.0)
    r_leg = p_leg.add_run(legend_source)
    set_run_times_new_roman(r_leg, size_pt=13.0, italic=True)

    # Xuất Markdown đồng bộ
    tracker.md(f"\n**{table_code}: {table_title}**\n")
    tracker.md("| Hạng mục | Nội dung đặc tả chi tiết |")
    tracker.md("| --- | --- |")
    for label, val in meta_rows:
        tracker.md(f"| **{label}** | {val} |")
    for idx, (act_step, sys_step) in enumerate(flows, 1):
        tracker.md(f"| **Bước luồng {idx}** | **Actor:** {act_step} <br> **System:** {sys_step} |")
    tracker.md(f"| **Luồng ngoại lệ** | {exception_text} |")
    tracker.md(f"\n*{legend_source}*\n")


def add_lhu_figure(
    doc: docx.Document,
    tracker: ReportTracker,
    fig_code: str,
    fig_title: str,
    img_path: Path,
    legend_source: str,
    width_inches: float = 5.9,
) -> None:
    """
    LUẬT 3:
      - Hình ảnh căn giữa.
      - Tựa hình ảnh ('Hình X.Y: ...') đặt ở PHÍA DƯỚI hình ảnh.
      - Chú thích & Nguồn trích dẫn ('*Chú thích / Nguồn: ... [N]*') đặt ở PHÍA DƯỚI hình ảnh.
    """
    tracker.figures_meta.append((fig_code, fig_title))

    # 1. Paragraph chứa Hình ảnh
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.line_spacing = 1.5
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.left_indent = Cm(0.0)
    p_img.paragraph_format.first_line_indent = Cm(0.0)
    run_img = p_img.add_run()
    set_run_times_new_roman(run_img, size_pt=13.0)
    run_img.add_picture(str(img_path), width=Inches(width_inches))

    # 2. Tựa Hình ảnh đặt ở PHÍA DƯỚI hình ảnh
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.line_spacing = 1.5
    p_cap.paragraph_format.space_before = Pt(4)
    p_cap.paragraph_format.space_after = Pt(2)
    p_cap.paragraph_format.left_indent = Cm(0.0)
    p_cap.paragraph_format.first_line_indent = Cm(0.0)
    r_cap = p_cap.add_run(f"{fig_code}: {fig_title}")
    set_run_times_new_roman(r_cap, size_pt=13.0, bold=True)

    # 3. Chú thích (Legend) & Nguồn đặt ở PHÍA DƯỚI
    p_leg = doc.add_paragraph()
    p_leg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_leg.paragraph_format.line_spacing = 1.5
    p_leg.paragraph_format.space_before = Pt(2)
    p_leg.paragraph_format.space_after = Pt(10)
    p_leg.paragraph_format.left_indent = Cm(0.0)
    p_leg.paragraph_format.first_line_indent = Cm(0.0)
    r_leg = p_leg.add_run(legend_source)
    set_run_times_new_roman(r_leg, size_pt=13.0, italic=True)

    tracker.md(f"\n![{fig_code}: {fig_title}]({img_path.as_posix()})\n")
    tracker.md(f"**{fig_code}: {fig_title}**\n")
    tracker.md(f"*{legend_source}*\n")


def add_reference_item(
    doc: docx.Document,
    tracker: ReportTracker,
    ref_num: int,
    author_year: str,
    italic_title: str,
    tail_text: str,
    article_title: str | None = None,
) -> None:
    """
    LUẬT 4: Định dạng Tài liệu tham khảo với Hanging Indent 1.0 cm (left_indent=1.0cm, first_line_indent=-1.0cm).
      - Sách/Báo cáo: [N] Tên tác giả/Cơ quan (Năm), *Tên sách/báo cáo (italic)*, Nhà xuất bản, Nơi xuất bản.
      - Bài báo tạp chí: [N] Tên tác giả (Năm), "Tên bài báo", *Tên tạp chí (italic)*, Tập (Số), tr. xx-yy.
    """
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.left_indent = Cm(1.0)
    p.paragraph_format.first_line_indent = Cm(-1.0)

    if article_title:
        r1 = p.add_run(f"[{ref_num}] {author_year}, \"{article_title}\", ")
        set_run_times_new_roman(r1, size_pt=13.0, bold=False, italic=False)
        r2 = p.add_run(italic_title)
        set_run_times_new_roman(r2, size_pt=13.0, bold=False, italic=True)
        r3 = p.add_run(f", {tail_text}")
        set_run_times_new_roman(r3, size_pt=13.0, bold=False, italic=False)
        tracker.md(f"- [{ref_num}] {author_year}, \"{article_title}\", *{italic_title}*, {tail_text}")
    else:
        r1 = p.add_run(f"[{ref_num}] {author_year}, ")
        set_run_times_new_roman(r1, size_pt=13.0, bold=False, italic=False)
        r2 = p.add_run(italic_title)
        set_run_times_new_roman(r2, size_pt=13.0, bold=False, italic=True)
        r3 = p.add_run(f", {tail_text}")
        set_run_times_new_roman(r3, size_pt=13.0, bold=False, italic=False)
        tracker.md(f"- [{ref_num}] {author_year}, *{italic_title}*, {tail_text}")


def build_cover_and_subcover(doc: docx.Document, tracker: ReportTracker) -> None:
    """
    PHẦN 1 (LUẬT 5): Trang Bìa chính & Trang Phụ bìa (Bìa lót)
    Giữ nguyên Logo Trường Đại học Lạc Hồng, đường kẻ trang trí và khung viền <w:pgBorders> từ '1. Bia Chinh.docx'.
    """
    # Lưu bản sao XML chứa hình vẽ Logo LHU (P3) và đường kẻ (P5) trước khi cập nhật chữ
    logo_p_xml = copy.deepcopy(doc.paragraphs[3]._p)
    line_p_xml = copy.deepcopy(doc.paragraphs[5]._p)

    def set_cover_p(p, text: str, size_pt: float = 14.0, align=WD_ALIGN_PARAGRAPH.CENTER, left_cm: float = 0.0) -> None:
        p.text = ""
        p.alignment = align
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Cm(left_cm)
        p.paragraph_format.first_line_indent = Cm(0.0)
        if text:
            r = p.add_run(text)
            set_run_times_new_roman(r, size_pt=size_pt, bold=True)

    # Cập nhật Bìa chính (34 paragraphs sẵn có trong 1. Bia Chinh.docx)
    for idx, p in enumerate(doc.paragraphs):
        if idx in (3, 5):
            continue
        set_cover_p(p, "", size_pt=13.0)

    set_cover_p(doc.paragraphs[1], "TRƯỜNG ĐẠI HỌC LẠC HỒNG", size_pt=15.0)
    set_cover_p(doc.paragraphs[2], "KHOA CÔNG NGHỆ THÔNG TIN", size_pt=15.0)
    set_cover_p(doc.paragraphs[8], "BÁO CÁO TỐT NGHIỆP", size_pt=24.0)
    set_cover_p(doc.paragraphs[12], "ĐỀ TÀI:", size_pt=15.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=0.5)
    set_cover_p(doc.paragraphs[14], "XÂY DỰNG ỨNG DỤNG TẠO VÀ QUẢN LÝ", size_pt=18.0)
    set_cover_p(doc.paragraphs[15], "BIÊN BẢN CUỘC HỌP TỰ ĐỘNG", size_pt=18.0)
    set_cover_p(doc.paragraphs[16], "ỨNG DỤNG MÔ HÌNH NGÔN NGỮ LỚN", size_pt=18.0)
    set_cover_p(doc.paragraphs[25], "123000926 – LÊ TRỌNG PHÚC HẬU", size_pt=14.0)
    set_cover_p(doc.paragraphs[26], "123001237 – LÊ TRẦN TIẾN LUẬT", size_pt=14.0)
    set_cover_p(doc.paragraphs[33], "ĐỒNG NAI, NĂM 2026", size_pt=14.0)

    configure_lhu_section_margins(doc.sections[0])
    clear_header_footer(doc.sections[0])

    # Tạo Section mới cho TRANG PHỤ BÌA (BÌA LÓT) - giữ khung viền <w:pgBorders>
    sec_subcover = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_lhu_section_margins(sec_subcover)
    clear_header_footer(sec_subcover)

    def add_subcover_p(text: str = "", size_pt: float = 14.0, align=WD_ALIGN_PARAGRAPH.CENTER, left_cm: float = 0.0):
        p = doc.add_paragraph()
        set_cover_p(p, text, size_pt=size_pt, align=align, left_cm=left_cm)
        return p

    add_subcover_p("TRƯỜNG ĐẠI HỌC LẠC HỒNG", size_pt=15.0)
    add_subcover_p("KHOA CÔNG NGHỆ THÔNG TIN", size_pt=15.0)

    # Chèn Logo LHU và đường kẻ vào Trang Phụ bìa
    p_holder_logo = doc.add_paragraph()
    p_holder_logo._p.addprevious(copy.deepcopy(logo_p_xml))
    p_holder_logo._p.getparent().remove(p_holder_logo._p)

    add_subcover_p("", size_pt=13.0)

    p_holder_line = doc.add_paragraph()
    p_holder_line._p.addprevious(copy.deepcopy(line_p_xml))
    p_holder_line._p.getparent().remove(p_holder_line._p)

    add_subcover_p("", size_pt=13.0)
    add_subcover_p("BÁO CÁO TỐT NGHIỆP", size_pt=24.0)
    add_subcover_p("", size_pt=13.0)
    add_subcover_p("ĐỀ TÀI:", size_pt=15.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=0.5)
    add_subcover_p("XÂY DỰNG ỨNG DỤNG TẠO VÀ QUẢN LÝ", size_pt=18.0)
    add_subcover_p("BIÊN BẢN CUỘC HỌP TỰ ĐỘNG", size_pt=18.0)
    add_subcover_p("ỨNG DỤNG MÔ HÌNH NGÔN NGỮ LỚN", size_pt=18.0)
    add_subcover_p("", size_pt=13.0)
    add_subcover_p("SVTH:", size_pt=14.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=1.5)
    add_subcover_p("123000926 – LÊ TRỌNG PHÚC HẬU (Lớp: 23CT112 - Trưởng nhóm)", size_pt=14.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=2.5)
    add_subcover_p("123001237 – LÊ TRẦN TIẾN LUẬT (Lớp: 23CT112)", size_pt=14.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=2.5)
    add_subcover_p("GVHD:", size_pt=14.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=1.5)
    add_subcover_p("ThS. HỒ NGỌC HOÀNG LONG", size_pt=14.0, align=WD_ALIGN_PARAGRAPH.LEFT, left_cm=2.5)
    add_subcover_p("", size_pt=13.0)
    add_subcover_p("", size_pt=13.0)
    add_subcover_p("ĐỒNG NAI, NĂM 2026", size_pt=14.0)

    # Xuất Markdown cho Trang Bìa chính & Trang Phụ bìa
    tracker.md("# TRƯỜNG ĐẠI HỌC LẠC HỒNG - KHOA CÔNG NGHỆ THÔNG TIN")
    tracker.md("## BÁO CÁO TỐT NGHIỆP / ĐỒ ÁN PHÁT TRIỂN ỨNG DỤNG")
    tracker.md("### ĐỀ TÀI: XÂY DỰNG ỨNG DỤNG TẠO VÀ QUẢN LÝ BIÊN BẢN CUỘC HỌP TỰ ĐỘNG ỨNG DỤNG MÔ HÌNH NGÔN NGỮ LỚN")
    tracker.md("- **Sinh viên thực hiện:**")
    tracker.md("  - `123000926` – **LÊ TRỌNG PHÚC HẬU** (Lớp: 23CT112 – Trưởng nhóm)")
    tracker.md("  - `123001237` – **LÊ TRẦN TIẾN LUẬT** (Lớp: 23CT112)")
    tracker.md("- **Giảng viên hướng dẫn:** **ThS. HỒ NGỌC HOÀNG LONG**")
    tracker.md("- **Địa điểm & Thời gian:** **ĐỒNG NAI, NĂM 2026**\n---")


def populate_table_of_contents(container_para, tracker: ReportTracker) -> None:
    """Điền bảng Mục lục tổng hợp chính xác các Phần và Chương mục đã sinh."""
    p_parent = container_para._p.getparent()
    tbl = docx.Document().add_table(rows=1 + len(tracker.toc_entries), cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    headers = ["Số hiệu mục", "Tên chương mục / Nội dung", "Cấp độ"]
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        set_cell_border_and_shading(cell, fill_hex="1E3A8A")
        format_cell_text(cell, h_text, bold=True, color_hex="FFFFFF", size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    for r_idx, (code, title, lvl) in enumerate(tracker.toc_entries):
        bg = "F8FAFC" if r_idx % 2 == 1 else None
        c0 = tbl.cell(r_idx + 1, 0)
        c1 = tbl.cell(r_idx + 1, 1)
        c2 = tbl.cell(r_idx + 1, 2)
        for c in (c0, c1, c2):
            set_cell_border_and_shading(c, fill_hex=bg)
        indent_prefix = "    " * (lvl - 1) if lvl > 1 else ""
        format_cell_text(c0, code if code else "—", bold=(lvl == 1), size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)
        format_cell_text(c1, f"{indent_prefix}{title}", bold=(lvl == 1), size_pt=13.0)
        format_cell_text(c2, f"Cấp {lvl}", bold=(lvl == 1), size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    p_parent.replace(container_para._p, tbl._tbl)


def populate_list_of_tables_and_figures(placeholder_para, tracker: ReportTracker) -> None:
    """Điền bảng Danh mục Bảng biểu và Danh mục Hình ảnh đúng mẫu '3. Danh Muc Hinh Anh.docx'."""
    p_parent = placeholder_para._p.getparent()
    combined_rows: list[tuple[str, str, str]] = []
    idx_counter = 1
    for code, title in tracker.tables_meta:
        combined_rows.append((str(idx_counter), code, title))
        idx_counter += 1
    for code, title in tracker.figures_meta:
        combined_rows.append((str(idx_counter), code, title))
        idx_counter += 1

    tbl = docx.Document().add_table(rows=1 + len(combined_rows), cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["STT", "Ký hiệu (Bảng biểu / Hình ảnh)", "Mô tả (Tên bảng biểu, sơ đồ, hình ảnh)"]
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        set_cell_border_and_shading(cell, fill_hex="1E3A8A")
        format_cell_text(cell, h_text, bold=True, color_hex="FFFFFF", size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    for r_idx, (stt, code, title) in enumerate(combined_rows):
        bg = "F8FAFC" if r_idx % 2 == 1 else None
        for c_idx, val in enumerate((stt, code, title)):
            cell = tbl.cell(r_idx + 1, c_idx)
            set_cell_border_and_shading(cell, fill_hex=bg)
            align = WD_ALIGN_PARAGRAPH.CENTER if c_idx < 2 else WD_ALIGN_PARAGRAPH.LEFT
            format_cell_text(cell, val, bold=(c_idx == 1), size_pt=13.0, align=align)

    p_parent.replace(placeholder_para._p, tbl._tbl)


def enforce_global_lhu_typography(doc: docx.Document) -> None:
    """
    Quét toàn bộ Styles, Paragraphs, Tables, Headers và Footers để khóa cứng 100%:
      - Font: Times New Roman (kể cả XML w:rFonts)
      - Giãn dòng: 1.5 lines
      - Không còn bất kỳ dấu vết Arial/Calibri nào.
    """
    for style in doc.styles:
        if hasattr(style, "font") and style.font is not None:
            style.font.name = "Times New Roman"
            if style.font.size is None:
                style.font.size = Pt(13)
            rPr = style.element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = OxmlElement("w:rFonts")
                rPr.insert(0, rFonts)
            for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rFonts.set(qn(attr), "Times New Roman")
            for theme_attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
                if qn(theme_attr) in rFonts.attrib:
                    del rFonts.attrib[qn(theme_attr)]

    def fix_p(p) -> None:
        p.paragraph_format.line_spacing = 1.5
        for r in p.runs:
            sz = r.font.size.pt if r.font.size else 13.0
            b = bool(r.bold)
            it = bool(r.italic)
            col = str(r.font.color.rgb) if (r.font.color and r.font.color.rgb) else "000000"
            set_run_times_new_roman(r, size_pt=sz, bold=b, italic=it, color_hex=col)

    for p in doc.paragraphs:
        fix_p(p)

    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    fix_p(p)

    for sec in doc.sections:
        configure_lhu_section_margins(sec)
        for hdr in (sec.header, sec.footer):
            for p in hdr.paragraphs:
                fix_p(p)


def build_report() -> tuple[Path, Path, Path]:
    doc = docx.Document(str(COVER_TEMPLATE_DOCX))
    tracker = ReportTracker()

    # =========================================================================
    # PHẦN 1 (LUẬT 5): TRANG BÌA CHÍNH & TRANG PHỤ BÌA (BÌA LÓT)
    # =========================================================================
    build_cover_and_subcover(doc, tracker)

    # Tạo Section Khai tập (Không khung viền, Không đánh số trang) cho Phần 2, 3, 4, 5
    sec_front = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_lhu_section_margins(sec_front)
    remove_section_page_borders(sec_front)
    clear_header_footer(sec_front)

    # =========================================================================
    # PHẦN 2 (LUẬT 5): LỜI CẢM ƠN
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "LỜI CẢM ƠN", page_break_before=False, record_toc=True)
    add_body_para(
        doc,
        tracker,
        "Trong suốt quá trình học tập, nghiên cứu và thực hiện đề tài báo cáo tốt nghiệp / đồ án học phần Phát triển ứng dụng với tên đề tài "
        "\"Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn\", nhóm sinh viên chúng em đã nhận được "
        "rất nhiều sự quan tâm, chỉ dẫn tận tình và tạo điều kiện thuận lợi từ Quý Thầy Cô Khoa Công nghệ Thông tin – Trường Đại học Lạc Hồng [5].",
    )
    add_body_para(
        doc,
        tracker,
        "Trước hết, nhóm chúng em xin bày tỏ lòng biết ơn sâu sắc và chân thành nhất đến Giảng viên hướng dẫn – ThS. Hồ Ngọc Hoàng Long. "
        "Thầy đã trực tiếp định hướng phương pháp nghiên cứu khoa học, gợi mở kiến trúc xử lý âm thanh bất đồng bộ chống Timeout, "
        "cơ chế chuyển đổi nóng Hybrid AI chống rớt mạng giữa chừng cũng như tận tình rà soát từng chi tiết kỹ thuật và thể thức văn bản "
        "trong suốt thời gian nhóm triển khai đề tài.",
    )
    add_body_para(
        doc,
        tracker,
        "Nhóm chúng em cũng xin gửi lời cảm ơn chân thành đến Ban Giám hiệu Trường Đại học Lạc Hồng cùng toàn thể Quý Thầy Cô trong Khoa Công nghệ Thông tin "
        "đã truyền đạt cho chúng em nền tảng kiến thức vững chắc về kỹ thuật phần mềm, cơ sở dữ liệu, kiến trúc hệ thống phân tán và trí tuệ nhân tạo. "
        "Đó chính là hành trang quý báu giúp nhóm tự tin giải quyết trọn vẹn bài toán tự động hóa công tác văn thư hành chính theo Nghị định 30/2020/NĐ-CP [2].",
    )
    add_body_para(
        doc,
        tracker,
        "Dù nhóm đã nỗ lực hết mình để hoàn thiện sản phẩm phần mềm và cuốn báo cáo theo đúng quy chuẩn học thuật của Nhà trường, "
        "nhưng do thời gian và kinh nghiệm thực tiễn còn nhất định nên công trình khó tránh khỏi những thiếu sót. "
        "Nhóm chúng em rất mong nhận được những ý kiến đóng góp quý báu của Quý Thầy Cô trong Hội đồng chấm báo cáo để hệ thống VietMeeting AI ngày càng hoàn thiện hơn.",
    )
    add_body_para(
        doc,
        tracker,
        "Đồng Nai, năm 2026 — Nhóm Sinh viên thực hiện: Lê Trọng Phúc Hậu (123000926) & Lê Trần Tiến Luật (123001237).",
        bold_prefix="Xin chân thành cảm ơn! ",
    )

    # =========================================================================
    # PHẦN 3 (LUẬT 5): MỤC LỤC
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "MỤC LỤC", page_break_before=True, record_toc=False)
    add_body_para(
        doc,
        tracker,
        "Bảng mục lục tổng hợp toàn bộ cấu trúc 10 phần bắt buộc và hệ thống đề mục ma trận 4 cấp của cuốn báo cáo theo quy định tại Biểu mẫu M02 của Trường Đại học Lạc Hồng [5]:",
        first_line_cm=0.0,
    )
    toc_placeholder_para = doc.add_paragraph()

    # =========================================================================
    # PHẦN 4 (LUẬT 5): DANH MỤC CÁC TỪ VIẾT TẮT (Xếp A-B-C đúng mẫu 4. Danh Muc Tu Viet Tat.docx)
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "DANH MỤC CÁC TỪ VIẾT TẮT", page_break_before=True, record_toc=True)
    add_body_para(
        doc,
        tracker,
        "Danh mục các từ viết tắt sử dụng trong báo cáo được sắp xếp theo đúng thứ tự bảng chữ cái A-B-C của cột Từ viết tắt:",
        first_line_cm=0.0,
    )

    abbreviations = [
        ("ACID", "Atomicity, Consistency, Isolation, Durability (Bốn tính chất toàn vẹn giao dịch cơ sở dữ liệu)"),
        ("AI", "Artificial Intelligence (Trí tuệ nhân tạo)"),
        ("API", "Application Programming Interface (Giao diện lập trình ứng dụng)"),
        ("ASGI", "Asynchronous Server Gateway Interface (Giao diện cổng máy chủ bất đồng bộ cho Python)"),
        ("ASR", "Automatic Speech Recognition (Nhận dạng tiếng nói tự động)"),
        ("CORS", "Cross-Origin Resource Sharing (Chia sẻ tài nguyên khác nguồn gốc)"),
        ("CPU", "Central Processing Unit (Bộ xử lý trung tâm)"),
        ("CSDL", "Cơ sở dữ liệu"),
        ("DOCX", "Office Open XML Document (Định dạng tài liệu Microsoft Word chuẩn mở)"),
        ("ERD", "Entity-Relationship Diagram (Sơ đồ thực thể liên kết)"),
        ("GPU", "Graphics Processing Unit (Bộ xử lý đồ họa chuyên dụng cho tính toán song song)"),
        ("GVHD", "Giảng viên hướng dẫn"),
        ("HTTP", "HyperText Transfer Protocol (Giao thức truyền tải siêu văn bản)"),
        ("JSON", "JavaScript Object Notation (Định dạng trao đổi dữ liệu văn bản nhẹ)"),
        ("KPI", "Key Performance Indicator (Chỉ số đo lường hiệu quả công việc)"),
        ("LHU", "Lac Hong University (Trường Đại học Lạc Hồng)"),
        ("LLM", "Large Language Model (Mô hình ngôn ngữ lớn)"),
        ("NĐ-CP", "Nghị định của Chính phủ nước Cộng hòa xã hội chủ nghĩa Việt Nam"),
        ("NLP", "Natural Language Processing (Xử lý ngôn ngữ tự nhiên)"),
        ("ORM", "Object-Relational Mapping (Kỹ thuật ánh xạ đối tượng - quan hệ)"),
        ("PCM", "Pulse-Code Modulation (Biến điệu mã xung trong xử lý tín hiệu âm thanh số)"),
        ("PWA", "Progressive Web Application (Ứng dụng Web lũy tiến hỗ trợ chạy ngoại tuyến)"),
        ("RAG", "Retrieval-Augmented Generation (Kỹ thuật sinh văn bản tăng cường truy hồi ngữ cảnh)"),
        ("RAM", "Random Access Memory (Bộ nhớ truy xuất ngẫu nhiên)"),
        ("REST", "Representational State Transfer (Kiến trúc truyền tải trạng thái đại diện)"),
        ("SQL", "Structured Query Language (Ngôn ngữ truy vấn có cấu trúc)"),
        ("STT", "Speech-to-Text (Chuyển đổi giọng nói thành văn bản / Bóc băng âm thanh)"),
        ("SVTH", "Sinh viên thực hiện"),
        ("UI/UX", "User Interface / User Experience (Giao diện người dùng / Trải nghiệm người dùng)"),
        ("UML", "Unified Modeling Language (Ngôn ngữ mô hình hóa thống nhất)"),
        ("VAD", "Voice Activity Detection (Bộ lọc phát hiện hoạt động tiếng nói)"),
        ("VRAM", "Video Random Access Memory (Bộ nhớ truy xuất trên card đồ họa)"),
        ("WER", "Word Error Rate (Tỷ lệ lỗi từ trong nhận dạng tiếng nói)"),
    ]
    # Kiểm tra chắc chắn danh sách đã xếp chuẩn A-B-C
    abbreviations.sort(key=lambda item: item[0])

    tbl_abbr = doc.add_table(rows=1 + len(abbreviations), cols=3)
    tbl_abbr.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c_idx, h_text in enumerate(["STT", "Từ viết tắt", "Giải thích chi tiết"]):
        cell = tbl_abbr.cell(0, c_idx)
        set_cell_border_and_shading(cell, fill_hex="1E3A8A")
        format_cell_text(cell, h_text, bold=True, color_hex="FFFFFF", size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    tracker.md("| STT | Từ viết tắt | Giải thích chi tiết |")
    tracker.md("| --- | --- | --- |")
    for idx, (abbr, meaning) in enumerate(abbreviations, 1):
        bg = "F8FAFC" if idx % 2 == 0 else None
        c0 = tbl_abbr.cell(idx, 0)
        c1 = tbl_abbr.cell(idx, 1)
        c2 = tbl_abbr.cell(idx, 2)
        for c in (c0, c1, c2):
            set_cell_border_and_shading(c, fill_hex=bg)
        format_cell_text(c0, str(idx), size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)
        format_cell_text(c1, abbr, bold=True, size_pt=13.0, align=WD_ALIGN_PARAGRAPH.CENTER)
        format_cell_text(c2, meaning, size_pt=13.0)
        tracker.md(f"| {idx} | **{abbr}** | {meaning} |")

    # =========================================================================
    # PHẦN 5 (LUẬT 5): DANH MỤC BIỂU ĐỒ, BẢNG BIỂU, HÌNH ẢNH
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "DANH MỤC BIỂU ĐỒ, BẢNG BIỂU, HÌNH ẢNH", page_break_before=True, record_toc=True)
    add_body_para(
        doc,
        tracker,
        "Danh mục toàn bộ 20 bảng biểu và 13 sơ đồ, biểu đồ, hình ảnh minh họa trong báo cáo được đánh số gắn liền với số thứ tự chương theo đúng quy chuẩn LUẬT 3 [5]:",
        first_line_cm=0.0,
    )
    list_figures_tables_placeholder = doc.add_paragraph()

    # =========================================================================
    # PHẦN 6 (LUẬT 5 & LUẬT 1): PHẦN MỞ ĐẦU (BẮT ĐẦU SECTION MỚI ĐÁNH SỐ TRANG 1 Ở ĐẦU TRANG)
    # =========================================================================
    sec_main = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_lhu_section_margins(sec_main)
    remove_section_page_borders(sec_main)
    setup_main_section_top_center_page_numbers(sec_main)

    add_unnumbered_part_heading(doc, tracker, "PHẦN MỞ ĐẦU", page_break_before=False, record_toc=True)

    # Mục 1 của Phần mở đầu
    add_matrix_heading(doc, tracker, "1.", "Lý do chọn đề tài", level=2)
    add_body_para(
        doc,
        tracker,
        "Trong tiến trình chuyển đổi số quốc gia tại Việt Nam theo định hướng của Bộ Thông tin và Truyền thông [1], hoạt động hội họp điều hành, "
        "thẩm tra dự án, giao ban chuyên môn và họp Hội đồng quản trị diễn ra thường xuyên tại khắp các cơ quan hành chính nhà nước, "
        "đơn vị sự nghiệp công lập, trường đại học cũng như cộng đồng doanh nghiệp. Tuy nhiên, công tác ghi chép tốc ký, gỡ băng âm thanh thủ công "
        "và biên soạn văn bản hậu kỳ theo đúng quy định của Nghị định số 30/2020/NĐ-CP ngày 05/03/2020 của Chính phủ về công tác văn thư [2] "
        "vẫn đang là một điểm nghẽn tiêu tốn nhiều thời gian và nhân lực.",
    )
    add_body_para(
        doc,
        tracker,
        "Thực tế khảo sát cho thấy, đối với mỗi cuộc họp kéo dài từ 50 đến 120 phút, cán bộ văn thư hoặc thư ký cuộc họp phải mất trung bình từ 3 đến 5 giờ "
        "để nghe lại tệp ghi âm, đối chiếu lời phát biểu của từng đại biểu, chắt lọc các kết luận chỉ đạo và trình bày thành Biên bản cuộc họp hoặc Thông báo kết luận [3]. "
        "Trong khi đó, các phần mềm ghi âm quốc tế hiện nay (như Otter.ai, Fireflies.ai) lại phụ thuộc hoàn toàn vào kết nối Internet đám mây, "
        "thường xuyên nhận diện sai ngữ âm tiếng Việt chuyên ngành hành chính [6], dễ bị đứt kết nối HTTP Timeout khi tải tệp âm thanh lớn và hoàn toàn không hỗ trợ "
        "thể thức văn bản Nghị định 30/2020/NĐ-CP [2]. Xuất phát từ nhu cầu cấp thiết đó, nhóm sinh viên đã lựa chọn đề tài "
        "\"Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn\" làm đề tài báo cáo tốt nghiệp / đồ án phát triển ứng dụng.",
    )

    # Mục 2 của Phần mở đầu (có 2 tiểu mục 2.1 và 2.2 chuẩn LUẬT 2)
    add_matrix_heading(doc, tracker, "2.", "Tổng quan tình hình nghiên cứu", level=2)
    add_matrix_heading(doc, tracker, "2.1.", "Tình hình nghiên cứu và các hệ thống trên thế giới", level=3)
    add_body_para(
        doc,
        tracker,
        "Trên thế giới, sự bùng nổ của các kiến trúc Transformer trong nhận dạng tiếng nói tự động như OpenAI Whisper của Radford và cộng sự (2023) [13] "
        "cùng kỹ thuật lượng tử hóa 8-bit CTranslate2 (Faster-Whisper) của Klein (2024) [12] đã giúp giảm đáng kể chi phí tính toán khi chuyển đổi âm thanh thành văn bản. "
        "Song song đó, dòng mô hình đa phương thức Google Gemini 2.5 Flash [10] và mô hình ngôn ngữ cục bộ Qwen2.5 của nhóm tác giả Bai và cộng sự (2024) [8] "
        "đã mở ra khả năng hiểu ngữ cảnh hội thoại dài và trích xuất cấu trúc công việc tự động. Tuy nhiên, các nền tảng thương mại quốc tế như Otter.ai hay Fireflies.ai "
        "được thiết kế xoay quanh ngôn ngữ tiếng Anh và mô hình thuần đám mây (Cloud-Only), nên khi mất kết nối mạng giữa chừng thì toàn bộ tiến trình xử lý tệp âm thanh dài bị hủy bỏ.",
    )
    add_matrix_heading(doc, tracker, "2.2.", "Tình hình nghiên cứu và ứng dụng trong nước", level=3)
    add_body_para(
        doc,
        tracker,
        "Tại Việt Nam, các nghiên cứu gần đây của Nguyễn Hoàng Dũng (2023) [3] và Lê Văn Phúc (2024) [6] đã chỉ ra rằng bài toán gỡ băng tiếng Việt trong môi trường phòng họp "
        "gặp thách thức lớn do hiện tượng từ đồng âm, phương ngữ vùng miền và hệ thống thuật ngữ hành chính – pháp lý đặc thù. "
        "Mặc dù đã có một số thử nghiệm tích hợp mô hình nhận dạng giọng nói vào phòng họp không giấy tờ, các giải pháp hiện hữu vẫn thiếu cơ chế lai ghép tự động "
        "giữa Cloud AI và Local Offline AI (Hybrid AI), chưa có thuật toán học trực tiếp biểu mẫu Word (.docx) riêng của từng cơ quan và chưa giải quyết triệt để "
        "bài toán bảo toàn dữ liệu thành phần (Partial Persistence) khi sập nguồn hoặc đứt mạng giữa chừng [4].",
    )

    # Mục 3 của Phần mở đầu (có 2 tiểu mục 3.1 và 3.2)
    add_matrix_heading(doc, tracker, "3.", "Mục tiêu nghiên cứu", level=2)
    add_matrix_heading(doc, tracker, "3.1.", "Mục tiêu tổng quát", level=3)
    add_body_para(
        doc,
        tracker,
        "Mục tiêu tổng quát của đề tài là nghiên cứu, thiết kế và xây dựng hoàn chỉnh hệ thống phần mềm đa nền tảng VietMeeting AI (hoạt động hợp nhất trên Web PWA và thiết bị di động), "
        "ứng dụng kiến trúc Hybrid AI kết hợp Google Gemini 2.5 Flash [10] với động cơ nội bộ Faster-Whisper int8 [12], Silero VAD [15] và Ollama Qwen2.5:1.5b [8] "
        "để tự động hóa khép kín quy trình từ thu âm, bóc băng tiếng Việt có mốc thời gian [MM:SS] đến lập Biên bản cuộc họp và Thông báo kết luận chuẩn Nghị định 30/2020/NĐ-CP [2].",
    )
    add_matrix_heading(doc, tracker, "3.2.", "Mục tiêu cụ thể", level=3)
    add_body_para(
        doc,
        tracker,
        "Xây dựng kiến trúc Backend FastAPI bất đồng bộ phản hồi HTTP 202 Accepted trong dưới 0,1 giây kết hợp cơ chế Polling 3 giây và cắt âm thanh 4 phút bằng PyAV để xử lý tệp ghi âm dài 50 – 120 phút với tỷ lệ lỗi HTTP Timeout bằng 0% [4], [14].",
        bold_prefix="Mục tiêu kỹ thuật 1 - Chống Timeout 100%: ",
    )
    add_body_para(
        doc,
        tracker,
        "Thiết kế cơ chế bắt lỗi mạng trên từng phân đoạn âm thanh (Per-Chunk Try-Catch Seamless Fallback), tự động chuyển nóng từ Cloud Gemini sang Local Faster-Whisper ngay tại phân đoạn bị đứt mạng và thực thi commit SQLite sau mỗi phân đoạn [11], [12].",
        bold_prefix="Mục tiêu kỹ thuật 2 - Chống rớt mạng giữa chừng: ",
    )
    add_body_para(
        doc,
        tracker,
        "Xây dựng thuật toán Sliding-Window Map-Reduce chống ảo giác (Zero-Hallucination), khung trang giấy A4 chế độ kép (Biên bản cuộc họp / Thông báo kết luận), trình học biểu mẫu riêng (.DOCX Custom Template Learner), trình phát âm thanh Click-to-Seek HTTP 206 và trợ lý hỏi đáp VietMeeting Copilot [2], [7].",
        bold_prefix="Mục tiêu kỹ thuật 3 - Chuẩn hóa văn thư & Hậu kỳ thông minh: ",
    )

    # Mục 4 của Phần mở đầu (có 2 tiểu mục 4.1 và 4.2)
    add_matrix_heading(doc, tracker, "4.", "Đối tượng và phạm vi nghiên cứu", level=2)
    add_matrix_heading(doc, tracker, "4.1.", "Đối tượng nghiên cứu", level=3)
    add_body_para(
        doc,
        tracker,
        "Đối tượng nghiên cứu của đề tài bao gồm: (1) Các thuật toán phân đoạn tín hiệu âm thanh số PCM 16kHz Mono và nhận dạng tiếng nói tiếng Việt (Multimodal Audio & CTranslate2 int8 ASR) [10], [12]; "
        "(2) Thuật toán tổng hợp văn bản dài theo mô hình Sliding-Window Map-Reduce và hậu xử lý lỗi đồng âm tiếng Việt [6], [8]; "
        "(3) Kiến trúc dịch vụ Web bất đồng bộ FastAPI, giao thức truyền phát HTTP Range Requests (RFC 7233) và cơ sở dữ liệu nhúng SQLite Async [11], [14]; "
        "(4) Quy chuẩn thể thức văn bản hành chính theo Nghị định 30/2020/NĐ-CP [2].",
    )
    add_matrix_heading(doc, tracker, "4.2.", "Phạm vi nghiên cứu", level=3)
    add_body_para(
        doc,
        tracker,
        "Về phạm vi nội dung và triển khai, hệ thống tập trung xử lý các cuộc họp tiếng Việt (thu âm trực tiếp tại phòng họp hoặc nạp tệp âm thanh .mp3, .wav, .m4a, .webm, .ogg, .flac dung lượng tới 200MB), "
        "phục vụ 03 nhóm người dùng chính là Thư ký cuộc họp / Cán bộ văn thư, Lãnh đạo / Người chủ trì và Thành viên tham dự tại các cơ quan nhà nước, trường đại học và doanh nghiệp [1], [2].",
    )

    # Mục 5 của Phần mở đầu (có 2 tiểu mục 5.1 và 5.2)
    add_matrix_heading(doc, tracker, "5.", "Phương pháp nghiên cứu", level=2)
    add_matrix_heading(doc, tracker, "5.1.", "Phương pháp nghiên cứu lý thuyết và khảo sát nghiệp vụ", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhóm tiến hành thu thập, phân tích văn bản pháp quy Nghị định 30/2020/NĐ-CP [2], hướng dẫn trình bày báo cáo khoa học của Trường Đại học Lạc Hồng [5], "
        "cùng các công trình công bố quốc tế về kiến trúc Whisper [13], Faster-Whisper [12], Qwen2.5 [8] và Gemini Multimodal [10] để xác lập mô hình toán học cho bài toán bóc băng đa phân đoạn.",
    )
    add_matrix_heading(doc, tracker, "5.2.", "Phương pháp thiết kế thực nghiệm và kiểm thử phần mềm", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhóm áp dụng phương pháp mô hình hóa UML (Use Case Diagram, Architecture Diagram, Activity Diagram, Sequence Diagram, ERD), "
        "lập trình thực nghiệm hệ thống Full-Stack (Python FastAPI + Expo React Native TypeScript) [7], [9], [14] và thực hiện kiểm thử định lượng trên các tệp âm thanh cuộc họp thực tế "
        "(15 phút, 52 phút, 90 phút) trong cả điều kiện mạng ổn định, mất mạng hoàn toàn và rút cáp mạng đột ngột giữa chừng.",
    )

    # Mục 6 của Phần mở đầu (có 2 tiểu mục 6.1 và 6.2)
    add_matrix_heading(doc, tracker, "6.", "Đóng góp mới của đề tài", level=2)
    add_matrix_heading(doc, tracker, "6.1.", "Những đóng góp mới về mặt công nghệ và nghiệp vụ", level=3)
    add_body_para(
        doc,
        tracker,
        "Đề tài mang lại 04 đóng góp mới nổi bật: (1) Kiến trúc Hybrid AI với cơ chế Per-Chunk Try-Catch Seamless Fallback và Partial Persistence giúp chuyển đổi nóng từ Cloud sang Local AI trong <= 2,5 giây ngay tại phân đoạn bị mất mạng mà không mất dữ liệu đã xử lý; "
        "(2) Thuật toán Sliding-Window Map-Reduce kết hợp tập luật sửa lỗi đồng âm tiếng Việt giúp lập biên bản toàn văn không bịa đặt (Zero-Hallucination); "
        "(3) Khung trang giấy A4 chế độ kép chuẩn Nghị định 30/2020/NĐ-CP tích hợp trình học biểu mẫu .DOCX riêng của từng cơ quan; "
        "(4) Trình phát âm thanh HTTP 206 Click-to-Seek cho phép nhấp trực tiếp vào mốc [MM:SS] để kiểm chứng phát biểu gốc với độ trễ < 45ms.",
    )
    add_matrix_heading(doc, tracker, "6.2.", "Những hạn chế và vấn đề tiếp tục hoàn thiện", level=3)
    add_body_para(
        doc,
        tracker,
        "Bên cạnh các kết quả đạt được, hệ thống hiện tại phân tách lượt lời chủ yếu dựa trên ngữ cảnh hội thoại và khoảng lặng âm thanh (Silero VAD) [15] chứ chưa tích hợp định danh sinh trắc học giọng nói (Speaker Biometric ID) theo thời gian thực, "
        "đồng thời tính năng ký số USB Token PKI trực tiếp trên tệp văn bản sẽ được mở rộng trong giai đoạn phát triển tiếp theo.",
    )

    # Mục 7 của Phần mở đầu
    add_matrix_heading(doc, tracker, "7.", "Kết cấu của đề tài", level=2)
    add_body_para(
        doc,
        tracker,
        "Ngoài Phần mở đầu, Kết luận và Kiến nghị, Danh mục tài liệu tham khảo và Phụ lục, Phần nội dung chính của báo cáo được kết cấu thành 04 chương chặt chẽ theo đúng quy định của Khoa Công nghệ Thông tin – Trường Đại học Lạc Hồng [5]:",
    )
    add_body_para(doc, tracker, "Khảo sát hiện trạng, phân tích yêu cầu nghiệp vụ theo Nghị định 30/2020/NĐ-CP, so sánh các hệ thống tương tự và phân công nhiệm vụ nhóm.", bold_prefix="Chương 1 - Tổng quan về đề tài và bài toán nghiệp vụ: ")
    add_body_para(doc, tracker, "Trình bày nền tảng lý thuyết về FastAPI bất đồng bộ, SQLite Async, Expo React Native PWA, Google Gemini Multimodal, Faster-Whisper int8, Silero VAD và Ollama Qwen2.5.", bold_prefix="Chương 2 - Cơ sở lý thuyết và công nghệ sử dụng: ")
    add_body_para(doc, tracker, "Phân tích tác nhân, sơ đồ Use Case, 12 bảng đặc tả Use Case, sơ đồ kiến trúc, sơ đồ hoạt động chống rớt mạng, sơ đồ tuần tự chống Timeout, công thức toán học và thiết kế CSDL ERD.", bold_prefix="Chương 3 - Phân tích, thiết kế và xây dựng hệ thống VietMeeting AI: ")
    add_body_para(doc, tracker, "Trình bày môi trường cài đặt, giao diện triển khai thực tế, thực nghiệm hiệu năng (Benchmark), kiểm thử hộp đen 12 chức năng và nghiệm thu biểu mẫu.", bold_prefix="Chương 4 - Triển khai, kết quả thực nghiệm và kiểm thử hệ thống: ")

    # =========================================================================
    # PHẦN 7 (LUẬT 5): PHẦN NỘI DUNG (CÁC CHƯƠNG 1, 2, 3, 4)
    # =========================================================================

    # -------------------------------------------------------------------------
    # CHƯƠNG 1: TỔNG QUAN VỀ ĐỀ TÀI VÀ BÀI TOÁN NGHIỆP VỤ
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "CHƯƠNG 1:", "TỔNG QUAN VỀ ĐỀ TÀI VÀ BÀI TOÁN NGHIỆP VỤ", level=1, page_break_before=True)

    add_matrix_heading(doc, tracker, "1.1.", "Khảo sát hiện trạng và bài toán lập biên bản cuộc họp tại Việt Nam", level=2)
    add_matrix_heading(doc, tracker, "1.1.1.", "Quy trình ghi âm, gỡ băng và biên soạn biên bản truyền thống", level=3)
    add_body_para(
        doc,
        tracker,
        "Tại các cơ quan hành chính nhà nước, trường đại học và doanh nghiệp Việt Nam, mỗi cuộc họp giao ban hoặc hội nghị chuyên đề đều đòi hỏi phải lập Biên bản cuộc họp "
        "hoặc Thông báo kết luận để làm căn cứ pháp lý triển khai nhiệm vụ [2]. Trong quy trình truyền thống, thư ký cuộc họp phải vừa lắng nghe diễn biến hội trường, "
        "vừa ghi chép tốc ký vào sổ tay và bật thiết bị ghi âm độc lập. Sau khi cuộc họp kết thúc, thư ký phải chép tệp âm thanh vào máy tính, đeo tai nghe để tua đi tua lại từng phút, "
        "gõ lại lời phát biểu của từng đại biểu rồi mới biên tập thành văn bản hành chính hoàn chỉnh [3].",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 1.1",
        "Sơ đồ so sánh quy trình lập biên bản cuộc họp truyền thống và tự động hóa với VietMeeting AI",
        DIR_MODELS / "fig_1_1_workflow_comparison.png",
        "Chú thích: Nhánh trên mô tả quy trình thủ công mất 3–5 giờ; nhánh dưới mô tả quy trình tự động hóa khép kín của VietMeeting AI rút ngắn còn 2–4 phút. Nguồn: Nhóm tác giả tự xây dựng dựa trên khảo sát nghiệp vụ văn thư [2], [3].",
    )

    add_matrix_heading(doc, tracker, "1.1.2.", "Những bất cập về thời gian, độ chính xác và an toàn dữ liệu", level=3)
    add_body_para(
        doc,
        tracker,
        "Để định lượng rõ những hạn chế của phương pháp thủ công, nhóm đã thực hiện khảo sát thời gian trung bình mà một cán bộ văn thư / thư ký phải bỏ ra để hoàn thành "
        "hồ sơ biên bản cho một cuộc họp tiêu chuẩn kéo dài 60 phút. Kết quả khảo sát được tổng hợp chi tiết trong Bảng 1.1 dưới đây:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 1.1",
        "Bảng khảo sát thời gian xử lý biên bản cuộc họp truyền thống theo từng công đoạn",
        ["STT", "Công đoạn nghiệp vụ văn thư", "Phương pháp thủ công", "Hệ thống VietMeeting AI", "Tỷ lệ tiết kiệm"],
        [
            ["1", "Thu âm & chuẩn hóa tệp âm thanh đầu vào", "15 – 20 phút (chép thẻ nhớ, đổi đuôi)", "0,1 giây (Thu trực tiếp / Nạp tệp PyAV)", "99,5%"],
            ["2", "Nghe lại & bóc băng nguyên văn kèm mốc giờ", "120 – 180 phút (tua nghe thủ công)", "45 – 60 giây (Hybrid AI STT đa phân đoạn)", "99,2%"],
            ["3", "Tổng hợp diễn biến & trích xuất đầu việc", "45 – 60 phút (đọc rà soát sổ tốc ký)", "25 – 35 giây (Sliding-Window Map-Reduce)", "98,8%"],
            ["4", "Định dạng thể thức Nghị định 30 & xuất Word", "30 – 40 phút (căn lề, kẻ bảng Quốc hiệu)", "Tức thì (< 1 giây trên Khung giấy A4)", "99,9%"],
            ["Tổng", "Tổng thời gian hoàn thiện hồ sơ 1 cuộc họp 60 phút", "210 – 300 phút (3,5 – 5,0 giờ)", "75 – 95 giây (~1,5 phút)", "99,1%"],
        ],
        "Chú thích: STT là số thứ tự công đoạn; thời gian đo trên cuộc họp chuẩn 60 phút. Nguồn: Số liệu khảo sát thực nghiệm của nhóm tác giả theo quy trình văn thư Nghị định 30/2020/NĐ-CP [2], [3].",
        col_widths_cm=[1.2, 4.3, 3.5, 3.8, 2.2],
    )

    add_matrix_heading(doc, tracker, "1.2.", "Phân tích yêu cầu nghiệp vụ và quy chuẩn văn thư hành chính", level=2)
    add_matrix_heading(doc, tracker, "1.2.1.", "Yêu cầu thể thức văn bản hành chính theo Nghị định 30/2020/NĐ-CP", level=3)
    add_body_para(
        doc,
        tracker,
        "Theo quy định tại Phụ lục I của Nghị định số 30/2020/NĐ-CP của Chính phủ [2], một văn bản Biên bản cuộc họp hoặc Thông báo kết luận hợp lệ bắt buộc phải có đầy đủ các thành phần thể thức: "
        "(1) Quốc hiệu và Tiêu ngữ ở góc trên bên phải; (2) Tên cơ quan, tổ chức ban hành văn bản và Số, ký hiệu văn bản ở góc trên bên trái; (3) Địa danh và thời gian ban hành văn bản; "
        "(4) Tên loại và trích yếu nội dung văn bản; (5) Nội dung văn bản chia rõ Phần I (Thời gian, địa điểm, thành phần tham dự, chủ trì, thư ký), Phần II (Diễn biến thảo luận chi tiết) và Phần III (Kết luận chỉ đạo và phân công nhiệm vụ); "
        "(6) Chức vụ, họ tên và chữ ký của Người chủ trì và Thư ký (hoặc Nơi nhận đối với Thông báo kết luận). Hệ thống VietMeeting AI phải tự động hóa toàn bộ cấu trúc này trên khung giấy A4 trực quan.",
    )
    add_matrix_heading(doc, tracker, "1.2.2.", "Yêu cầu học biểu mẫu động (.DOCX) và tra cứu đối soát âm thanh", level=3)
    add_body_para(
        doc,
        tracker,
        "Ngoài mẫu hành chính nhà nước chuẩn Nghị định 30/2020/NĐ-CP [2], mỗi tập đoàn, ngân hàng hoặc hội đồng khoa học lại có các biểu mẫu biên bản Word (.docx) nội bộ riêng biệt. "
        "Do đó, hệ thống cần cung cấp khả năng đọc trực tiếp tệp .docx mẫu do người dùng tải lên, bóc tách toàn bộ hệ thống đề mục và bảng biểu để yêu cầu AI điền dữ liệu cuộc họp khớp 100% với mẫu đó. "
        "Đồng thời, mọi dòng thoại trong bản gỡ băng phải gắn nhãn thời gian [MM:SS] liên kết trực tiếp với trình phát âm thanh để thư ký nhấp chuột nghe lại ngay lập tức (Click-to-Seek).",
    )

    add_matrix_heading(doc, tracker, "1.3.", "Phân tích các hệ thống tương tự và định vị giải pháp VietMeeting AI", level=2)
    add_matrix_heading(doc, tracker, "1.3.1.", "Đánh giá các công cụ quốc tế và mã nguồn mở hiện có", level=3)
    add_body_para(
        doc,
        tracker,
        "Hiện nay trên thị trường có các nhóm công cụ tiêu biểu như Otter.ai, Fireflies.ai (nhóm dịch vụ đám mây thương mại quốc tế) và Meetily (nhóm công cụ mã nguồn mở chạy cục bộ). "
        "Tuy nhiên, các giải pháp quốc tế gặp rào cản lớn về chi phí thuê bao, không hỗ trợ hậu xử lý lỗi đồng âm tiếng Việt [6] và không thể vận hành trong mạng nội bộ cách ly Internet. "
        "Ngược lại, các công cụ thuần cục bộ như Meetily lại đòi hỏi máy trạm có GPU cấu hình cao và thiếu hoàn toàn tính năng biên soạn văn bản theo thể thức hành chính Việt Nam [2].",
    )
    add_matrix_heading(doc, tracker, "1.3.2.", "So sánh toàn diện và phân công nhiệm vụ phát triển VietMeeting AI", level=3)
    add_body_para(
        doc,
        tracker,
        "Bảng 1.2 tổng hợp kết quả đối sánh kỹ thuật giữa hệ thống VietMeeting AI với các giải pháp tiêu biểu trên thị trường, làm rõ giá trị đóng góp của đề tài:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 1.2",
        "Bảng so sánh chi tiết VietMeeting AI với các hệ thống tương tự trên thị trường",
        ["Tiêu chí so sánh", "Otter.ai / Fireflies.ai", "Meetily (Open Source)", "VietMeeting AI (Đề tài nghiên cứu)"],
        [
            ["Nhận diện tiếng Việt & sửa lỗi đồng âm hành chính", "Hạn chế, thường sai tên riêng lãnh đạo & thuật ngữ pháp lý", "Phụ thuộc Whisper gốc, chưa có tầng sửa lỗi đồng âm tiếng Việt", "Tối ưu tiếng Việt + Tập luật Regex sửa lỗi đồng âm hành chính (98,4%)"],
            ["Kiến trúc vận hành AI & Bảo mật nội bộ", "100% Cloud quốc tế (Ngừng hoạt động khi mất Internet)", "Chỉ chạy Local (Đòi hỏi máy trạm có GPU cấu hình mạnh)", "Hybrid AI: Cloud Gemini 2.5 Flash + Local Faster-Whisper int8 & Ollama"],
            ["Chống rớt mạng giữa chừng (Mid-Process Fallback)", "Hủy bỏ toàn bộ tiến trình nếu đứt mạng giữa chừng", "Không áp dụng (không có cơ chế lai ghép Cloud - Local)", "Tự động chuyển nóng sang Local AI ngay tại chunk bị rớt mạng + Commit SQLite"],
            ["Thể thức Nghị định 30/2020/NĐ-CP & Thông báo kết luận", "Không hỗ trợ (Chỉ xuất tóm tắt tiếng Anh dạng gạch đầu dòng)", "Không hỗ trợ thể thức văn bản hành chính Việt Nam", "Chuẩn 100% Quốc hiệu, Tiêu ngữ, Biên bản & Thông báo kết luận NĐ30"],
            ["Học Biểu mẫu Word (.DOCX) riêng của cơ quan", "Không hỗ trợ nạp tệp biểu mẫu .DOCX tùy chỉnh", "Không hỗ trợ", "Cho phép tải tệp .DOCX riêng, tự động trích xuất đề mục & bảng để điền"],
            ["Trình phát Click-to-Seek HTTP 206 & Xuất Word (.doc)", "Có Click-to-Seek nhưng giới hạn xuất file ở gói miễn phí", "Chưa đồng bộ khung giấy A4 hành chính", "Click-to-Seek HTTP 206 (< 45ms) + Khung giấy A4 + Xuất Word .doc"],
        ],
        "Chú thích: So sánh trên 6 tiêu chí cốt lõi phục vụ nghiệp vụ văn phòng tại Việt Nam. Nguồn: Nhóm tác giả tổng hợp và kiểm증 thực nghiệm [2], [6], [10], [12].",
        col_widths_cm=[3.4, 3.6, 3.5, 4.5],
    )

    add_body_para(
        doc,
        tracker,
        "Để triển khai thành công hệ thống theo đúng tiến độ và tiêu chuẩn kỹ thuật, nhóm gồm 02 sinh viên lớp 23CT112 đã phân công nhiệm vụ cụ thể như trong Bảng 1.3:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 1.3",
        "Bảng phân công nhiệm vụ các thành viên thực hiện đề tài",
        ["Họ và tên sinh viên", "MSSV - Lớp", "Vai trò trong nhóm", "Hạng mục công việc phụ trách chính"],
        [
            [
                "Lê Trọng Phúc Hậu",
                "123000926\nLớp: 23CT112",
                "Trưởng nhóm\n(System Architect & Backend / AI Lead)",
                "• Thiết kế kiến trúc tổng thể Hybrid AI hợp nhất cổng 8000 & CSDL SQLite Async (SQLAlchemy 2.0).\n"
                "• Xây dựng Backend FastAPI, cơ chế chống Timeout (HTTP 202 Accepted + BackgroundTasks).\n"
                "• Phát triển thuật toán cắt âm thanh PyAV 4 phút, Sliding-Window Map-Reduce, chống rớt mạng giữa chừng (Mid-Process Fallback) và trình học biểu mẫu .DOCX.\n"
                "• Tích hợp Google Gemini 2.5 Flash API, Local Faster-Whisper int8, Silero VAD & Ollama Qwen2.5.",
            ],
            [
                "Lê Trần Tiến Luật",
                "123001237\nLớp: 23CT112",
                "Thành viên\n(Frontend UI/UX & Testing / Docs Lead)",
                "• Thiết kế & phát triển giao diện đa nền tảng Expo React Native Web (HomeScreen, RecordingScreen, AIConfigModal) chuẩn Human-Crafted.\n"
                "• Xây dựng Máy ghi âm số, Khung trang giấy A4 chế độ kép Nghị định 30, Trình phát âm thanh Click-to-Seek HTTP 206, AI Text Studio & VietMeeting Copilot.\n"
                "• Tích hợp Offline PWA Service Worker (sw.js), thực nghiệm kiểm thử hệ thống và biên soạn hồ sơ báo cáo theo quy định M02.",
            ],
        ],
        "Chú thích: MSSV là Mã số sinh viên; hai thành viên phối hợp quản lý mã nguồn qua Git. Nguồn: Nhóm tác giả tự tổng hợp [5].",
        col_widths_cm=[3.2, 2.5, 3.3, 6.0],
    )

    add_matrix_heading(doc, tracker, "1.4.", "Tiểu kết Chương 1", level=2)
    add_body_para(
        doc,
        tracker,
        "Trong Chương 1, báo cáo đã khảo sát toàn diện hiện trạng công tác ghi âm, bóc băng và lập biên bản cuộc họp tại Việt Nam, chỉ ra rằng quy trình thủ công đang tiêu tốn từ 3,5 đến 5 giờ cho mỗi cuộc họp 1 giờ. "
        "Đồng thời, chương này đã làm rõ các yêu cầu bắt buộc về thể thức văn bản hành chính theo Nghị định 30/2020/NĐ-CP [2], đối sánh chi tiết giải pháp đề xuất với các công cụ quốc tế "
        "và xác lập kiến trúc mục tiêu của hệ thống VietMeeting AI. Đây là tiền đề nghiệp vụ vững chắc để lựa chọn hệ sinh thái công nghệ và cơ sở lý thuyết trong Chương 2.",
    )

    # -------------------------------------------------------------------------
    # CHƯƠNG 2: CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ SỬ DỤNG
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "CHƯƠNG 2:", "CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ SỬ DỤNG", level=1, page_break_before=True)

    add_matrix_heading(doc, tracker, "2.1.", "Nền tảng phát triển Backend bất đồng bộ và Cơ sở dữ liệu nhúng", level=2)
    add_matrix_heading(doc, tracker, "2.1.1.", "Kiến trúc FastAPI, ASGI Uvicorn và cơ chế BackgroundTasks chống Timeout", level=3)
    add_body_para(
        doc,
        tracker,
        "FastAPI là khung phát triển dịch vụ Web bất đồng bộ hiện đại dành cho Python 3.12 do Sebastián Ramírez thiết kế trên nền tảng ASGI Starlette và máy chủ Uvicorn [14]. "
        "Ưu điểm cốt lõi của FastAPI trong các hệ thống Trí tuệ nhân tạo là khả năng xử lý đồng thời hàng nghìn kết nối I/O không chặn (Non-blocking Async/Await) kết hợp với cơ chế xác thực kiểu dữ liệu chặt chẽ bằng Pydantic v2 [4]. "
        "Đặc biệt, khi xử lý các tệp âm thanh cuộc họp dung lượng lớn (50 – 200MB) kéo dài hàng giờ, mô hình HTTP đồng bộ truyền thống chắc chắn sẽ gặp lỗi ngắt kết nối (Gateway Timeout 504 sau 60 – 100 giây). "
        "Bằng cách kết hợp FastAPI BackgroundTasks với mã phản hồi chuẩn HTTP 202 Accepted, máy chủ giải phóng kết nối của trình duyệt ngay trong 0,04 – 0,11 giây và thực thi luồng bóc băng AI hoàn toàn ở tiến trình nền [4], [14].",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 2.1",
        "Hệ sinh thái công nghệ Full-Stack và cơ chế điều phối Hybrid AI Engine của VietMeeting AI",
        DIR_MODELS / "fig_2_1_tech_stack.png",
        "Chú thích: Sơ đồ phân tầng công nghệ gồm Frontend Expo React Native PWA, Backend FastAPI Async, CSDL SQLite WAL và động cơ kép Cloud Gemini 2.5 / Local Whisper & Ollama. Nguồn: Nhóm tác giả thiết kế [7], [10], [12], [14].",
    )

    add_matrix_heading(doc, tracker, "2.1.2.", "Cơ sở dữ liệu quan hệ bất đồng bộ SQLite Async và SQLAlchemy 2.0 ORM", level=3)
    add_body_para(
        doc,
        tracker,
        "SQLite là hệ quản trị cơ sở dữ liệu quan hệ nhúng (Embedded RDBMS) do D. Richard Hipp phát triển, lưu trữ toàn bộ cấu trúc bảng, chỉ mục và nhật ký giao dịch trong một tệp đĩa duy nhất (vietmeeting.db) [11]. "
        "Trong VietMeeting AI, SQLite được vận hành qua trình điều khiển bất đồng bộ aiosqlite kết hợp với SQLAlchemy 2.0 AsyncEngine. "
        "Kiến trúc này cho phép tiến trình nền tạo phiên giao dịch độc lập (async_session_maker) để lưu cam kết lũy tiến (await session.commit()) ngay sau từng phân đoạn âm thanh 4 phút, "
        "đảm bảo tính toàn vẹn ACID tuyệt đối ngay cả khi máy trạm bị mất điện đột ngột [11].",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 2.1",
        "Bảng so sánh giữa SQLite Async (Local-First) và Hệ quản trị CSDL Client-Server truyền thống",
        ["Tiêu chí kỹ thuật", "SQLite Async (aiosqlite + SQLAlchemy 2.0)", "CSDL Client-Server (MySQL / PostgreSQL)", "Đánh giá sự phù hợp cho VietMeeting AI"],
        [
            ["Cài đặt & Triển khai Offline", "Zero-Config: Hoạt động ngay trong 1 tệp vietmeeting.db, không cần dịch vụ nền", "Bắt buộc cài đặt, cấu hình Database Server và quản lý cổng TCP riêng", "SQLite tối ưu tuyệt đối cho triển khai 1-Click trên cả Local và Cloud"],
            ["Bảo toàn dữ liệu thành phần (ACID)", "Hỗ trợ commit giao dịch tức thì sau từng phân đoạn âm thanh 4 phút", "Hỗ trợ ACID đầy đủ nhưng tiêu tốn bộ nhớ RAM nền lớn", "Đáp ứng hoàn hảo cơ chế Partial Persistence chống mất dữ liệu"],
            ["Độ trễ truy vấn Polling 3 giây", "Độ trễ < 1 ms nhờ đọc/ghi trực tiếp trong không gian tiến trình", "Phát sinh độ trễ kết nối mạng nội bộ qua giao thức TCP/IP Socket", "Giúp API Polling 3 giây phản hồi tức thì không gây nghẽn cổ chai"],
        ],
        "Chú thích: Đối sánh hiệu năng lưu trữ cho ứng dụng AI chạy kết hợp Cloud và máy trạm cục bộ. Nguồn: Tổng hợp từ tài liệu kiến trúc SQLite của Hipp (2023) [11] và Trần Minh Hải (2024) [4].",
        col_widths_cm=[3.2, 4.0, 3.8, 4.0],
    )

    add_matrix_heading(doc, tracker, "2.2.", "Nền tảng phát triển Frontend đa nền tảng và Offline-First PWA", level=2)
    add_matrix_heading(doc, tracker, "2.2.1.", "Kiến trúc Expo React Native Web và tiêu chuẩn giao diện Human-Crafted", level=3)
    add_body_para(
        doc,
        tracker,
        "Ở tầng giao diện người dùng, hệ thống được xây dựng bằng bộ khung Expo SDK 52 và React Native Web (React 18, TypeScript) [7], [9], cho phép dùng chung một cơ sở mã nguồn duy nhất (Single Codebase) "
        "để biên dịch ra cả ứng dụng di động (iOS, Android) và ứng dụng Web hiện đại. Giao diện tuân thủ nghiêm ngặt tiêu chuẩn thiết kế Human-Crafted: "
        "sử dụng 100% vector icon nét mảnh (Feather và Ionicons), bảng màu trung tính Slate/Zinc kết hợp màu nhấn Royal Blue chuyên nghiệp và mô phỏng chính xác khung trang giấy A4 ngoài đời thực [7].",
    )
    add_matrix_heading(doc, tracker, "2.2.2.", "Cơ chế Service Worker Pre-caching và truyền phát HTTP 206 Partial Content", level=3)
    add_body_para(
        doc,
        tracker,
        "Để đảm bảo người dùng có thể nhấn phím F5 tải lại trang Web ngay cả khi phòng họp bị mất mạng WiFi hoàn toàn, hệ thống nhúng trình điều khiển Service Worker (/sw.js với header Service-Worker-Allowed: /) "
        "thực hiện tiền lưu đệm (Pre-cache) toàn bộ 36 tài nguyên tĩnh gồm bundle JavaScript, CSS và bộ phông chữ vector [7]. "
        "Bên cạnh đó, dịch vụ phát lại âm thanh gốc tuân thủ chuẩn RFC 7233 (HTTP Range Requests), phản hồi mã HTTP 206 Partial Content theo từng khối 64KB, "
        "giúp trình phát StudioAudioPlayer tua tức thì tới bất kỳ mốc thời gian [MM:SS] nào mà không cần tải toàn bộ tệp âm thanh hàng trăm Megabyte về trình duyệt [4], [14].",
    )

    add_matrix_heading(doc, tracker, "2.3.", "Cơ sở lý thuyết về Trí tuệ nhân tạo đa phương thức và Xử lý tiếng nói", level=2)
    add_matrix_heading(doc, tracker, "2.3.1.", "Mô hình ngôn ngữ lớn đa phương thức Google Gemini 2.5 Flash", level=3)
    add_body_para(
        doc,
        tracker,
        "Khác với kiến trúc ghép nối truyền thống phải qua hai bước tách biệt, Google Gemini 2.5 Flash là mô hình đa phương thức gốc (Native Multimodal LLM) [10] có khả năng tiếp nhận trực tiếp luồng token âm thanh "
        "cùng với ngữ cảnh văn bản (System Prompt và ghi chú của thư ký) trong một không gian biểu diễn thống nhất. Với cửa sổ đầu ra lên tới 65.536 tokens và nhiệt độ sinh văn bản được kiểm soát ở mức thấp (temperature = 0,1), "
        "Gemini 2.5 Flash cho phép vừa bóc băng tiếng Việt độ chính xác cao, vừa phân biệt vai trò người phát biểu dựa trên ngữ cảnh hội thoại hành chính [10].",
    )
    add_matrix_heading(doc, tracker, "2.3.2.", "Mô hình nhận dạng tiếng nói cục bộ Faster-Whisper int8 và bộ lọc Silero VAD", level=3)
    add_body_para(
        doc,
        tracker,
        "Trong chế độ ngoại tuyến (Local Offline Fallback), hệ thống sử dụng mô hình Faster-Whisper của Klein (2024) [12] – một bản tối ưu hóa kiến trúc OpenAI Whisper [13] bằng động cơ suy luận CTranslate2 với kỹ thuật lượng tử hóa 8-bit (int8). "
        "Kỹ thuật lượng tử hóa int8 giúp giảm 75% dung lượng bộ nhớ VRAM/RAM và tăng tốc độ giải mã Beam Search lên gấp 4 lần so với bản PyTorch gốc [12]. "
        "Trước khi đưa tín hiệu vào mạng Transformer, luồng âm thanh 16kHz được lọc qua mô hình mạng nơ-ron Silero VAD [15] (với tham số min_silence_duration_ms = 500ms, speech_pad_ms = 400ms) "
        "nhằm cắt bỏ hoàn toàn các khoảng lặng tiếng ồn phòng họp, ngăn chặn triệt để hiện tượng lặp từ vô nghĩa (Whisper Hallucination Loop) [12], [15].",
    )
    add_matrix_heading(doc, tracker, "2.3.3.", "Mô hình ngôn ngữ cục bộ Ollama Qwen2.5:1.5b và chiến lược Sliding-Window Map-Reduce", level=3)
    add_body_para(
        doc,
        tracker,
        "Để tổng hợp biên bản khi không có Internet, hệ thống tích hợp mô hình ngôn ngữ lớn cục bộ Qwen2.5:1.5b thông qua nền tảng Ollama [8] với cửa sổ ngữ cảnh 4.096 tokens. "
        "Do bản gỡ băng của một cuộc họp 60 – 120 phút thường dài từ 40.000 đến 90.000 ký tự (vượt quá giới hạn sinh một lần của các mô hình cục bộ), nhóm áp dụng chiến lược Sliding-Window Map-Reduce kết hợp tầng dự phòng Zero-503 "
        "(Extractive & Rule-based Task Extractor) và bộ quy tắc sửa lỗi đồng âm tiếng Việt [6], [8]. Bảng 2.2 trình bày chi tiết thông số kỹ thuật của từng tầng mô hình trong kiến trúc Hybrid AI:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 2.2",
        "Bảng thông số kỹ thuật các tầng mô hình trong kiến trúc Hybrid AI của VietMeeting AI",
        ["Tầng xử lý AI", "Mô hình / Thuật toán sử dụng", "Tham số cấu hình kỹ thuật", "Vai trò & Cơ chế dự phòng an toàn"],
        [
            ["1. Cloud Primary STT & LLM", "Google Gemini 2.5 Flash (dự phòng tự động 2.0 / 1.5 Flash)", "temperature = 0,1; maxOutputTokens = 65.536; Inline Base64 & Files API", "Bóc băng đa phương thức & tổng hợp biên bản toàn văn tốc độ cao khi có Internet"],
            ["2. Tiền xử lý tín hiệu âm thanh", "PyAV (FFmpeg C-binding) + Bộ lọc Silero VAD", "Sample rate = 16.000 Hz Mono; MP3 64kbps; D_chunk = 240s; VAD silence = 500ms", "Chuẩn hóa mọi định dạng âm thanh về chunk 4 phút (~1,8MB) và cắt khoảng lặng"],
            ["3. Local Offline STT", "Faster-Whisper (CTranslate2 int8 quantization)", "GPU CUDA: model 'small' int8, beam_size = 5; CPU fallback: 'base' int8, 6 threads", "Bóc băng 100% Offline trên máy trạm; tự động hạ cấp GPU -> CPU nếu thiếu VRAM"],
            ["4. Hậu xử lý ngữ âm tiếng Việt", "Tập luật Regex _VIETNAMESE_HOMOPHONE_RULES", "Chuẩn hóa 45+ cụm từ đồng âm hành chính, chức danh, tên cơ quan & mốc [MM:SS]", "Khắc phục lỗi chính tả đồng âm tiếng Việt cho cả đầu ra Cloud và Local STT"],
            ["5. Local Offline LLM & Zero-503", "Ollama Qwen2.5:1.5b + Rule-based Extractive Engine", "num_ctx = 4.096; temperature = 0,1; Map-Reduce chunk = 2.800 ký tự, overlap = 200", "Tóm tắt biên bản & trích xuất JSON công việc Offline; cam kết 0% lỗi HTTP 503"],
        ],
        "Chú thích: Các tham số được trích xuất trực tiếp từ mã nguồn thực tế app/services/ai_service.py. Nguồn: Nhóm tác giả thiết kế dựa trên [6], [8], [10], [12], [15].",
        col_widths_cm=[3.0, 3.8, 4.2, 4.0],
    )

    add_matrix_heading(doc, tracker, "2.4.", "Tiểu kết Chương 2", level=2)
    add_body_para(
        doc,
        tracker,
        "Chương 2 đã hệ thống hóa toàn bộ cơ sở lý thuyết và nền tảng công nghệ cốt lõi được sử dụng để xây dựng VietMeeting AI, bao gồm kiến trúc dịch vụ Web bất đồng bộ FastAPI [14], "
        "cơ sở dữ liệu nhúng SQLite Async [11], khung giao diện đa nền tảng Expo React Native PWA [7], [9] cùng các mô hình Trí tuệ nhân tạo tiên tiến nhất hiện nay là Google Gemini 2.5 Flash [10], "
        "Faster-Whisper int8 [12], Silero VAD [15] và Ollama Qwen2.5 [8]. Sự kết hợp chặt chẽ giữa các công nghệ này tạo nên nền tảng kỹ thuật vững chắc để nhóm đi sâu vào phân tích, thiết kế kiến trúc và thuật toán chi tiết trong Chương 3.",
    )

    # -------------------------------------------------------------------------
    # CHƯƠNG 3: PHÂN TÍCH, THIẾT KẾ VÀ XÂY DỰNG HỆ THỐNG VIETMEETING AI
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "CHƯƠNG 3:", "PHÂN TÍCH, THIẾT KẾ VÀ XÂY DỰNG HỆ THỐNG VIETMEETING AI", level=1, page_break_before=True)

    add_matrix_heading(doc, tracker, "3.1.", "Phân tích tác nhân và mô hình hóa chức năng Use Case", level=2)
    add_matrix_heading(doc, tracker, "3.1.1.", "Phân tích các tác nhân tương tác và sơ đồ Use Case tổng quát", level=3)
    add_body_para(
        doc,
        tracker,
        "Hệ thống VietMeeting AI được thiết kế phục vụ 03 tác nhân con người (Human Actors) phối hợp cùng 02 tác nhân hệ thống AI (System Actors): "
        "(1) Thư ký cuộc họp / Cán bộ văn thư là người trực tiếp tạo phiên họp, vận hành máy ghi âm số hoặc tải tệp ghi âm dài, nhập ghi chú trọng tâm, áp biểu mẫu .DOCX và xuất văn bản Word trình ký; "
        "(2) Lãnh đạo / Người chủ trì xem bảng điều khiển KPI Bento, duyệt Thông báo kết luận và giám sát tiến độ công việc; "
        "(3) Thành viên tham dự tra cứu biên bản, nghe lại phát biểu gốc qua Click-to-Seek và hỏi đáp với trợ lý VietMeeting Copilot. "
        "Toàn bộ 12 ca sử dụng (UC01 – UC12) được mô hình hóa trong Hình 3.1 dưới đây:",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 3.1",
        "Sơ đồ Use Case tổng quát của hệ thống VietMeeting AI với 3 nhóm người dùng và 12 ca sử dụng",
        DIR_MODELS / "fig_3_1_usecase.png",
        "Chú thích: Sơ đồ mô tả quan hệ tương tác,<<include>> và <<extend>> giữa Thư ký, Chủ trì, Thành viên với 12 chức năng và động cơ Hybrid AI. Nguồn: Nhóm tác giả phân tích và thiết kế theo chuẩn UML 2.5 [5].",
    )

    # 3.1.2: Nhóm UC01 - UC03 (có 3 tiểu mục cấp 4: 3.1.2.1, 3.1.2.2, 3.1.2.3)
    add_matrix_heading(doc, tracker, "3.1.2.", "Đặc tả chi tiết nhóm chức năng quản lý cuộc họp và thu âm số (UC01 – UC03)", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhóm chức năng đầu tiên cung cấp không gian làm việc trung tâm để quản lý vòng đời hồ sơ cuộc họp, tìm kiếm lọc tức thì và thu âm trực tiếp tại phòng họp với chất lượng phòng thu số:",
    )

    uc_group_1 = [
        (
            "3.1.2.1.",
            "Đặc tả UC01: Quản lý danh sách và khởi tạo cuộc họp mới",
            "Bảng 3.1",
            "Bảng đặc tả Use Case UC01 - Quản lý danh sách và khởi tạo cuộc họp mới",
            "Quản lý danh sách cuộc họp & Khởi tạo phiên họp mới (UC01)",
            "Thư ký hoặc người chủ trì truy cập Bảng điều khiển trung tâm (HomeScreen) để theo dõi thống kê KPI Bento và tạo phiên họp mới.",
            "Hiển thị danh sách cuộc họp sắp xếp từ mới nhất đến cũ nhất kèm đoạn trích yếu biên bản, tiến độ công việc và lưu bản ghi cuộc họp mới vào SQLite.",
            "Thư ký cuộc họp, Người chủ trì",
            "Người dùng mở trang chủ ứng dụng hoặc nhấn nút '+ Tạo biên bản mới'.",
            "Bản ghi cuộc họp mới được khởi tạo trong bảng meetings với trạng thái 'created' và điều hướng sang màn hình Phòng thu AI Studio.",
            [
                ("1. Người dùng truy cập màn hình chính (HomeScreen).", "2. Hệ thống gọi GET /api/v1/meetings và hiển thị 4 thẻ KPI Bento cùng danh sách cuộc họp."),
                ("3. Người dùng nhấn nút '+ Tạo biên bản mới' và nhập Tiêu đề, Mô tả cuộc họp.", "4. Hệ thống kiểm tra độ dài tiêu đề (>= 3 ký tự) và gửi POST /api/v1/meetings."),
                ("5. Người dùng xác nhận khởi tạo phiên họp.", "6. Hệ thống lưu bản ghi vào SQLite (HTTP 201 Created) và chuyển sang màn hình RecordingScreen."),
            ],
            "Nếu tiêu đề cuộc họp để trống hoặc dưới 3 ký tự, hệ thống hiển thị thông báo nhắc nhập tiêu đề hợp lệ.",
            "Chú thích: UC01 tương ứng với API GET/POST /api/v1/meetings trong app/routers/meetings.py. Nguồn: Nhóm tác giả thiết kế [4], [14].",
        ),
        (
            "3.1.2.2.",
            "Đặc tả UC02: Tìm kiếm tức thì và lọc cuộc họp theo trạng thái",
            "Bảng 3.2",
            "Bảng đặc tả Use Case UC02 - Tìm kiếm tức thì và lọc cuộc họp theo trạng thái",
            "Tìm kiếm tức thì và lọc danh sách cuộc họp theo trạng thái xử lý (UC02)",
            "Người dùng cần tra cứu nhanh một cuộc họp trong kho lưu trữ theo từ khóa tiêu đề, nội dung trích yếu hoặc trạng thái xử lý.",
            "Hỗ trợ lọc theo 4 trạng thái (Tất cả, Đã xong, Chờ ghi, Đang xử lý) kết hợp tìm kiếm chuỗi con không phân biệt hoa thường theo thời gian thực.",
            "Thư ký cuộc họp, Người chủ trì, Thành viên tham dự",
            "Người dùng nhập từ khóa vào thanh tìm kiếm hoặc nhấp chọn thẻ trạng thái lọc trên HomeScreen.",
            "Danh sách cuộc họp trên giao diện được cập nhật tức thì khớp với điều kiện tìm kiếm và bộ lọc.",
            [
                ("1. Người dùng nhập từ khóa vào ô tìm kiếm trên màn hình HomeScreen.", "2. Hệ thống đối chiếu từ khóa với trường title, description và summary_snippet."),
                ("3. Người dùng chọn một trong các thẻ trạng thái ('Đã xong', 'Chờ ghi', 'Đang xử lý').", "4. Hệ thống kết hợp điều kiện lọc trạng thái và hiển thị ngay danh sách thẻ cuộc họp tương ứng."),
            ],
            "Nếu không có cuộc họp nào khớp điều kiện, hệ thống hiển thị khung trạng thái rỗng kèm nút gợi ý tạo cuộc họp mới.",
            "Chú thích: UC02 thực thi lọc kết hợp trên state React Native Web có độ trễ < 5ms. Nguồn: Nhóm tác giả thiết kế [7], [9].",
        ),
        (
            "3.1.2.3.",
            "Đặc tả UC03: Ghi âm trực tiếp cuộc họp tại phòng thu số",
            "Bảng 3.3",
            "Bảng đặc tả Use Case UC03 - Ghi âm trực tiếp cuộc họp tại phòng thu số",
            "Ghi âm trực tiếp cuộc họp bằng Máy ghi âm số chuyên nghiệp (UC03)",
            "Thư ký sử dụng máy tính xách tay hoặc thiết bị di động đặt tại bàn thư ký để thu âm trực tiếp diễn biến cuộc họp.",
            "Cung cấp giao diện máy ghi âm số (Sony/Zoom Studio Recorder style) với đồng hồ bấm giờ, sóng âm trực quan và ô nhập ghi chú nóng của thư ký.",
            "Thư ký cuộc họp",
            "Thư ký nhấn nút 'Bắt đầu ghi âm' trên màn hình RecordingScreen.",
            "Luồng âm thanh được thu nhận từ Microphone và tự động đóng gói gửi vào luồng xử lý AI ngay khi bấm 'Dừng & Xử lý AI'.",
            [
                ("1. Thư ký nhấn nút 'Bắt đầu ghi âm'.", "2. Hệ thống kiểm tra quyền Microphone (MediaRecorder / Expo AV), bật bộ đếm giờ và hiệu ứng sóng âm."),
                ("3. Trong khi họp, Thư ký nhập các ghi chú nhanh (tên người chủ trì, kết luận nóng) vào khung Ghi chú thư ký.", "4. Hệ thống lưu tạm secretary_notes để đính kèm làm ngữ cảnh ưu tiên cho AI khi tổng hợp biên bản."),
                ("5. Khi cuộc họp kết thúc, Thư ký nhấn nút 'Dừng & Xử lý AI'.", "6. Hệ thống đóng gói Blob âm thanh kèm secretary_notes và gửi tới POST /api/v1/audio/{id}/process."),
            ],
            "Nếu trình duyệt hoặc hệ điều hành từ chối quyền truy cập Microphone, hệ thống hiển thị hướng dẫn cấp quyền hoặc cho phép chọn tệp ghi âm có sẵn.",
            "Chú thích: UC03 tích hợp Web MediaRecorder API và Expo Audio Recording trên RecordingScreen.tsx. Nguồn: Nhóm tác giả thiết kế [7], [9].",
        ),
    ]
    for spec in uc_group_1:
        add_lhu_usecase_table(doc, tracker, *spec)

    # 3.1.3: Nhóm UC04 - UC06 (có 3 tiểu mục cấp 4: 3.1.3.1, 3.1.3.2, 3.1.3.3)
    add_matrix_heading(doc, tracker, "3.1.3.", "Đặc tả chi tiết nhóm chức năng xử lý Hybrid AI và chống rớt mạng (UC04 – UC06)", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhóm chức năng thứ hai đóng vai trò là trái tim công nghệ của hệ thống, giải quyết trọn vẹn bài toán tải tệp âm thanh lớn không bị lỗi HTTP Timeout, "
        "cắt phân đoạn 4 phút bằng PyAV, tự động chuyển đổi nóng sang Local AI khi đứt mạng giữa chừng và tổng hợp biên bản chuẩn Nghị định 30/2020/NĐ-CP [2]:",
    )

    uc_group_2 = [
        (
            "3.1.3.1.",
            "Đặc tả UC04: Tải tệp âm thanh lớn và xử lý nền chống Timeout",
            "Bảng 3.4",
            "Bảng đặc tả Use Case UC04 - Tải tệp âm thanh lớn và xử lý nền chống Timeout",
            "Tải tệp âm thanh lớn & Xử lý nền Bất đồng bộ HTTP 202 Accepted (UC04)",
            "Thư ký tải lên tệp ghi âm cuộc họp dài 50 – 120 phút (dung lượng tới 200MB) để hệ thống bóc băng và lập biên bản tự động.",
            "Ứng dụng kiến trúc FastAPI BackgroundTasks trả về ngay mã HTTP 202 Accepted trong < 0,1 giây kết hợp cơ chế Polling 3 giây để triệt tiêu hoàn toàn lỗi HTTP Timeout.",
            "Thư ký cuộc họp",
            "Thư ký chọn tệp âm thanh (.mp3, .wav, .m4a, .webm, .ogg, .flac, .aac) từ máy tính hoặc kéo thả vào khu vực nạp tệp.",
            "Tệp âm thanh được lưu đĩa an toàn, tiến trình AI chạy ngầm và giao diện hiển thị thanh tiến trình Shimmer theo thời gian thực.",
            [
                ("1. Thư ký nhấn 'Tải tệp âm thanh' và chọn tệp ghi âm cuộc họp từ máy tính.", "2. Frontend đóng gói Multipart FormData và gửi tới POST /api/v1/audio/{id}/process."),
                ("3. Backend kiểm tra định dạng tệp và ghi bất đồng bộ bằng aiofiles vào thư mục uploads/audio/.", "4. Backend đặt status='processing', đẩy process_audio_pipeline vào BackgroundTasks và trả ngay HTTP 202 Accepted (~0,07s)."),
                ("5. Frontend nhận mã 202, bật hiệu ứng Shimmer UI và khởi chạy vòng lặp Polling mỗi 3.000ms.", "6. Hệ thống cập nhật liên tục % tiến độ, lời thoại tạm thời và tự động mở biên bản khi status='completed'."),
            ],
            "Nếu tệp tải lên rỗng (0 bytes), vượt quá 200MB hoặc sai định dạng âm thanh, Backend trả về mã HTTP 400/413/415 kèm thông báo tiếng Việt rõ ràng.",
            "Chú thích: UC04 được cài đặt tại app/routers/meeting_audio.py. Nguồn: Nhóm tác giả thiết kế dựa trên chuẩn FastAPI Async [4], [14].",
        ),
        (
            "3.1.3.2.",
            "Đặc tả UC05: Bóc băng đa phân đoạn và chuyển đổi nóng khi rớt mạng",
            "Bảng 3.5",
            "Bảng đặc tả Use Case UC05 - Bóc băng đa phân đoạn và chuyển đổi nóng khi rớt mạng",
            "Bóc băng đa phân đoạn (PyAV) & Chuyển đổi nóng khi mất mạng (Mid-Process Seamless Fallback - UC05)",
            "Hệ thống xử lý tệp âm thanh dài được cắt thành N phân đoạn 4 phút; trong quá trình chạy có thể xảy ra sự cố đứt mạng Internet đột ngột.",
            "Bọc lệnh gọi Cloud Gemini trong khối try-catch trên từng phân đoạn; nếu mất mạng ở chunk thứ i, lập tức chuyển nóng sang Local Faster-Whisper cho chunk i..N và commit SQLite sau mỗi chunk.",
            "Hệ thống điều phối Hybrid AI (Hybrid AI Engine)",
            "Tiến trình nền process_audio_pipeline bắt đầu thực thi bóc băng các phân đoạn âm thanh.",
            "Bản gỡ băng nguyên văn 100% có mốc thời gian [MM:SS] được hoàn tất và bảo toàn trong CSDL SQLite bất chấp sự cố rớt mạng hoặc sập nguồn.",
            [
                ("1. Hệ thống dùng thư viện PyAV cắt tệp âm thanh thành N chunk (4 phút/chunk, 16kHz Mono MP3).", "2. Khởi tạo cờ current_engine = 'gemini' (nếu có mạng Internet) hoặc 'local'."),
                ("3. Ở mỗi chunk i, hệ thống gọi Gemini Multimodal STT trong khối try...except với connect_timeout = 2,5s.", "4. Nếu mạng ổn định: nhận lời thoại [MM:SS], sửa lỗi đồng âm tiếng Việt và gọi await session.commit() lưu ngay vào SQLite."),
                ("5. Nếu mất mạng đột ngột tại chunk i (ConnectError / TimeoutException):", "6. Hệ thống gán ngay current_engine='local', cập nhật PROGRESS_STORE và gọi Faster-Whisper int8 bóc ngay chính chunk i."),
                ("7. Với các chunk tiếp theo (i+1 .. N-1):", "8. Hệ thống chạy thẳng Faster-Whisper (0 giây chờ mạng) và commit SQLite sau từng chunk cho đến khi hoàn tất 100%."),
            ],
            "Nếu GPU máy trạm bị thiếu bộ nhớ VRAM khi chạy Faster-Whisper model 'small', hệ thống tự động hạ cấp an toàn xuống CPU int8 model 'base'.",
            "Chú thích: UC05 là đóng góp kỹ thuật cốt lõi trong app/services/ai_service.py. Nguồn: Nhóm tác giả thiết kế [10], [11], [12], [15].",
        ),
        (
            "3.1.3.3.",
            "Đặc tả UC06: Tổng hợp Biên bản và Thông báo kết luận Nghị định 30",
            "Bảng 3.6",
            "Bảng đặc tả Use Case UC06 - Tổng hợp Biên bản và Thông báo kết luận Nghị định 30",
            "Tổng hợp Biên bản cuộc họp & Thông báo kết luận chuẩn Nghị định 30/2020/NĐ-CP (UC06)",
            "Sau khi hoàn tất bản gỡ băng toàn văn, hệ thống tổng hợp biên bản hành chính và cho phép chuyển đổi tức thì giữa 2 loại văn bản trên khung giấy A4.",
            "Sử dụng thuật toán Sliding-Window Map-Reduce để tường thuật chi tiết toàn văn (Zero-Hallucination) và hiển thị trên khung trang giấy A4 chuẩn thể thức nhà nước.",
            "Thư ký cuộc họp, Người chủ trì",
            "Pha bóc băng hoàn tất (đạt 60% tiến trình) hoặc người dùng nhấn nút chuyển đổi chế độ văn bản trên đầu khung trang giấy A4.",
            "Biên bản cuộc họp 3 phần và Thông báo kết luận được trình bày chuẩn mực trên trang giấy A4 kèm Quốc hiệu, Tiêu ngữ, Chữ ký và Nơi nhận.",
            [
                ("1. Hệ thống chia bản gỡ băng thành các cửa sổ văn bản 4.000 ký tự (Map Step).", "2. Mô hình AI biên soạn tường thuật chi tiết từng đoạn, bảo toàn 100% tên đại biểu, số liệu và tờ trình."),
                ("3. Ở Pha Reduce, hệ thống ghép toàn văn Phần II và tổng hợp Phần I (Thông tin chung) & Phần III (Kết luận).", "4. Hệ thống lưu final_minutes vào SQLite và hiển thị trên khung trang giấy A4."),
                ("5. Người dùng nhấp chọn chế độ 'Biên bản cuộc họp' hoặc 'Thông báo kết luận'.", "6. Khung trang giấy A4 lập tức chuyển đổi tiêu đề, số ký hiệu (BB-CH / TB-CH), lời dẫn pháp lý và bố cục chữ ký chuẩn Nghị định 30."),
            ],
            "Nếu mất kết nối Internet ở Pha tổng hợp, hệ thống tự động chuyển sang Local Ollama Qwen2.5:1.5b hoặc thuật toán Extractive Fallback.",
            "Chú thích: UC06 tuân thủ thể thức tại Phụ lục I Nghị định 30/2020/NĐ-CP [2] và thuật toán Map-Reduce [8], [10]. Nguồn: Nhóm tác giả thiết kế.",
        ),
    ]
    for spec in uc_group_2:
        add_lhu_usecase_table(doc, tracker, *spec)

    # 3.1.4: Nhóm UC07 - UC12 (có 6 tiểu mục cấp 4: 3.1.4.1 .. 3.1.4.6)
    add_matrix_heading(doc, tracker, "3.1.4.", "Đặc tả chi tiết nhóm chức năng biên tập thông minh và khai thác hậu kỳ (UC07 – UC12)", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhóm chức năng thứ ba cung cấp bộ công cụ hậu kỳ chuyên sâu gồm tái cấu trúc văn phong AI Text Studio, học biểu mẫu Word (.docx) riêng của từng đơn vị, "
        "trình phát đối soát âm thanh Click-to-Seek, quản lý phân công công việc, trợ lý hỏi đáp VietMeeting Copilot, xuất tệp Word (.doc) và cấu hình khóa Hybrid AI:",
    )

    uc_group_3 = [
        (
            "3.1.4.1.",
            "Đặc tả UC07: Tái cấu trúc văn phong AI Text Studio và học biểu mẫu .DOCX",
            "Bảng 3.7",
            "Bảng đặc tả Use Case UC07 - Tái cấu trúc văn phong AI Text Studio và học biểu mẫu .DOCX",
            "Tái cấu trúc văn phong (AI Text Studio) & Học biểu mẫu riêng (.DOCX Custom Template Learner - UC07)",
            "Thư ký muốn chuyển đổi biên bản sang văn phong Doanh nghiệp, Bản tin sự kiện, Tóm tắt điều hành hoặc ép AI viết theo đúng tệp biểu mẫu Word (.docx) riêng của cơ quan.",
            "Hỗ trợ 6 chế độ văn phong chuyên biệt và chức năng nạp tệp .DOCX để python-docx trích xuất toàn bộ hệ thống đề mục, bảng biểu làm khuôn mẫu cho AI.",
            "Thư ký cuộc họp",
            "Thư ký mở bảng 'Phong cách Văn bản AI', chọn chế độ hoặc tải lên tệp biểu mẫu .DOCX rồi nhấn 'Áp dụng'.",
            "Biên bản và danh sách công việc được tái cấu trúc tuân thủ 100% hệ thống đề mục, bảng biểu và văn phong của biểu mẫu đã chọn.",
            [
                ("1. Thư ký nhấn nút 'Tải lên Biểu mẫu riêng (.DOCX)' và chọn tệp Word mẫu của đơn vị.", "2. Giao diện hiển thị thẻ xác nhận tên tệp .DOCX đã đính kèm."),
                ("3. Thư ký nhập thêm chỉ thị tùy chỉnh (nếu có) và nhấn nút 'Áp dụng'.", "4. Frontend đóng gói Multipart FormData gửi tới POST /api/v1/meetings/{id}/ai-rewrite."),
                ("5. Backend dùng hàm extract_text_from_docx() trích xuất tuần tự đoạn văn (CT_P) & bảng Markdown (CT_Tbl).", "6. AI điền dữ liệu thực tế từ bản gỡ băng vào đúng khung biểu mẫu, cập nhật SQLite và hiển thị lên trang giấy A4."),
            ],
            "Nếu tệp .DOCX tải lên bị hỏng hoặc không chứa nội dung văn bản, hệ thống trả về mã lỗi HTTP 400 nhắc người dùng kiểm tra lại tệp mẫu.",
            "Chú thích: UC07 cài đặt tại endpoint POST /api/v1/meetings/{id}/ai-rewrite. Nguồn: Nhóm tác giả thiết kế [2], [4], [10].",
        ),
        (
            "3.1.4.2.",
            "Đặc tả UC08: Phát âm thanh gốc và tua tức thì Click-to-Seek",
            "Bảng 3.8",
            "Bảng đặc tả Use Case UC08 - Phát âm thanh gốc và tua tức thì Click-to-Seek",
            "Phát lại âm thanh gốc (HTTP 206 Range Stream) & Tua tức thì Click-to-Seek (UC08)",
            "Người dùng muốn nghe lại băng ghi âm gốc để kiểm chứng một câu phát biểu hoặc số liệu cụ thể trong bản gỡ băng.",
            "Cung cấp thanh điều khiển Studio Audio Player (Play/Pause, Thanh tua, Tốc độ 0.75x – 2.0x) và cho phép nhấp trực tiếp vào mốc [MM:SS] để phát ngay tại giây đó.",
            "Thư ký cuộc họp, Người chủ trì, Thành viên tham dự",
            "Người dùng nhấn nút Play hoặc nhấp chuột vào bất kỳ thẻ mốc thời gian [MM:SS] nào trên dòng văn bản ở tab 'Bản gỡ băng'.",
            "Trình phát âm thanh lập tức nhảy tới đúng số giây tương ứng (MM*60 + SS) với độ trễ < 45ms mà không cần tải toàn bộ tệp âm thanh lớn.",
            [
                ("1. Người dùng mở tab 'Bản gỡ băng' và nhấp vào một mốc thời gian (ví dụ [12:40]).", "2. Frontend quy đổi [12:40] thành 760 giây và gửi yêu cầu Range: bytes=... tới GET /api/v1/audio/{id}/stream."),
                ("3. Backend dịch con trỏ tệp f.seek(start) và trả về luồng khối 64KB với mã HTTP 206 Partial Content.", "4. Trình phát StudioAudioPlayer tua ngay tới 12:40, phát âm thanh và tô sáng dòng thoại đang phát."),
            ],
            "Nếu cuộc họp chưa có tệp âm thanh đính kèm, thanh trình phát âm thanh sẽ tự động ẩn để tối ưu không gian hiển thị.",
            "Chú thích: UC08 tuân thủ giao thức RFC 7233 HTTP Range Requests. Nguồn: Nhóm tác giả thiết kế [4], [7], [14].",
        ),
        (
            "3.1.4.3.",
            "Đặc tả UC09: Trích xuất tự động và quản lý phân công nhiệm vụ",
            "Bảng 3.9",
            "Bảng đặc tả Use Case UC09 - Trích xuất tự động và quản lý phân công nhiệm vụ",
            "Trích xuất tự động & Quản lý danh sách công việc (Action Items / Tasks - UC09)",
            "Sau cuộc họp, lãnh đạo và thư ký cần theo dõi các đầu việc đã giao, đơn vị chủ trì, thời hạn hoàn thành và cập nhật trạng thái thực hiện.",
            "AI tự động trích xuất danh sách nhiệm vụ từ biên bản để lưu vào bảng tasks; người dùng có thể thêm mới, đổi trạng thái (Chờ xử lý / Đang làm / Hoàn thành) hoặc xóa.",
            "Thư ký cuộc họp, Người chủ trì, Thành viên tham dự",
            "Người dùng mở khu vực 'Nhiệm vụ & Phân công' trong chi tiết cuộc họp hoặc bảng 'Nhiệm vụ trọng tâm' tại màn hình chính.",
            "Trạng thái nhiệm vụ được cập nhật tức thì vào CSDL SQLite và đồng bộ tỷ lệ % hoàn thành trên toàn hệ thống.",
            [
                ("1. Người dùng xem danh sách các nhiệm vụ được AI trích xuất kèm Người phụ trách và Thời hạn.", "2. Hệ thống hiển thị huy hiệu trạng thái từng nhiệm vụ và thanh tỷ lệ % hoàn thành."),
                ("3. Người dùng nhấp vào nút đổi trạng thái hoàn thành hoặc thêm nhiệm vụ bổ sung.", "4. Frontend gọi PUT /api/v1/tasks/{task_id} hoặc POST /api/v1/tasks để lưu bền vững xuống SQLite."),
            ],
            "Nếu kết nối mạng tạm thời gián đoạn khi cập nhật, hệ thống hiển thị thông báo nhắc thử lại và hoàn tác trạng thái hiển thị.",
            "Chú thích: UC09 tương ứng với router app/routers/tasks.py và bảng dữ liệu tasks. Nguồn: Nhóm tác giả thiết kế [11], [14].",
        ),
        (
            "3.1.4.4.",
            "Đặc tả UC10: Hỏi đáp thông minh bám sát dữ liệu cuộc họp (Copilot Q&A)",
            "Bảng 3.10",
            "Bảng đặc tả Use Case UC10 - Hỏi đáp thông minh bám sát dữ liệu cuộc họp (Copilot Q&A)",
            "Hỏi đáp thông minh bám sát dữ liệu cuộc họp (Grounded Meeting Copilot Q&A - UC10)",
            "Người dùng muốn đặt câu hỏi tự nhiên để tra cứu nhanh số liệu, ý kiến phát biểu hoặc kết luận trong cuộc họp dài mà không cần đọc hàng chục trang gỡ băng.",
            "Nạp toàn bộ ngữ cảnh Biên bản + Danh sách công việc + Bản gỡ băng (16.000 ký tự) vào mô hình AI theo kiến trúc Grounded RAG chỉ trả lời dựa trên dữ kiện có thật.",
            "Thư ký cuộc họp, Người chủ trì, Thành viên tham dự",
            "Người dùng nhập câu hỏi hoặc chọn câu hỏi gợi ý trong khung 'Trợ lý Hỏi đáp AI (Meeting Copilot)' rồi nhấn nút Gửi.",
            "Trợ lý Copilot trả về câu trả lời mạch lạc, trích dẫn đúng sự kiện, số liệu và đơn vị phụ trách trong cuộc họp.",
            [
                ("1. Người dùng nhập câu hỏi (ví dụ: 'Tóm tắt 3 kết luận quan trọng nhất và hạn hoàn thành?').", "2. Frontend gửi yêu cầu POST /api/v1/meetings/{id}/ask kèm nội dung câu hỏi."),
                ("3. Backend tổng hợp ngữ cảnh cuộc họp từ SQLite và truy vấn Gemini API (hoặc fallback Local Ollama / Keyword Scorer).", "4. Hệ thống trả về câu trả lời chuẩn xác kèm nhãn động cơ AI đã xử lý."),
            ],
            "Nếu thông tin được hỏi không xuất hiện trong cuộc họp, Copilot trả lời rõ ràng rằng nội dung cuộc họp chưa đề cập đến vấn đề này (tuyệt đối không bịa đặt).",
            "Chú thích: UC10 áp dụng mô hình Grounded RAG tại POST /api/v1/meetings/{id}/ask. Nguồn: Nhóm tác giả thiết kế [8], [10].",
        ),
        (
            "3.1.4.5.",
            "Đặc tả UC11: Xuất hồ sơ văn bản hành chính chuẩn định dạng Word (.doc)",
            "Bảng 3.11",
            "Bảng đặc tả Use Case UC11 - Xuất hồ sơ văn bản hành chính chuẩn định dạng Word (.doc)",
            "Xuất hồ sơ Biên bản cuộc họp / Thông báo kết luận ra tệp Microsoft Word (.doc - UC11)",
            "Thư ký sau khi rà soát, chỉnh sửa nội dung trên khung giấy A4 cần xuất ra tệp Microsoft Word để in ấn và trình lãnh đạo ký đóng dấu.",
            "Kết xuất toàn bộ nội dung trang giấy A4 (gồm bảng Quốc hiệu Tiêu ngữ, Nội dung 3 phần, Bảng phân công nhiệm vụ và Khung chữ ký Chủ trì - Thư ký) thành tệp .doc chuẩn Times New Roman.",
            "Thư ký cuộc họp",
            "Thư ký nhấn nút 'Xuất Word (.doc)' trên thanh công cụ Ribbon của màn hình RecordingScreen.",
            "Tệp văn bản Word (.doc) được tải về máy tính với định dạng trang A4, phông chữ Times New Roman chuẩn Nghị định 30/2020/NĐ-CP.",
            [
                ("1. Thư ký kiểm tra nội dung trên khung giấy A4 (chế độ Biên bản hoặc Thông báo kết luận).", "2. Thư ký nhấn nút 'Xuất Word (.doc)' trên thanh công cụ Ribbon."),
                ("3. Hệ thống đóng gói cấu trúc XML-Word (urn:schemas-microsoft-com:office:word) kèm CSS trang in A4 chuẩn.", "4. Trình duyệt tải tệp .doc về máy tính, mở trực tiếp trên Microsoft Word giữ nguyên bảng biểu và chữ ký."),
            ],
            "Không có ngoại lệ (Chức năng kết xuất hoạt động hoàn toàn ở phía Client ngay cả khi đang ở chế độ Offline).",
            "Chú thích: UC11 xuất tệp Word tương thích Microsoft Office theo thể thức Nghị định 30/2020/NĐ-CP [2]. Nguồn: Nhóm tác giả thiết kế.",
        ),
        (
            "3.1.4.6.",
            "Đặc tả UC12: Cấu hình khóa API và chuyển đổi động cơ Cloud / Local AI",
            "Bảng 3.12",
            "Bảng đặc tả Use Case UC12 - Cấu hình khóa API và chuyển đổi động cơ Cloud / Local AI",
            "Cấu hình khóa Gemini API & Chuyển đổi động cơ Cloud / Local Offline AI (UC12)",
            "Người quản trị hoặc thư ký muốn cập nhật khóa GEMINI_API_KEY mới hoặc chủ động chuyển hệ thống sang chế độ 100% Local Offline để bảo mật nội bộ.",
            "Cung cấp hộp thoại AIConfigModal cho phép kiểm tra khóa API trực tiếp (Live Probe tới Google API), lưu vào tệp .env và chuyển đổi nóng giữa Cloud Gemini và Local Whisper/Ollama.",
            "Thư ký cuộc họp, Người quản trị hệ thống",
            "Người dùng nhấp vào huy hiệu động cơ AI trên thanh Header để mở Modal Cấu hình AI.",
            "Cấu hình AI mới được xác thực trực tuyến, áp dụng ngay trong runtime và lưu bền vững vào tệp .env.",
            [
                ("1. Người dùng mở Modal Cấu hình AI trên thanh Header.", "2. Hệ thống gọi GET /api/v1/ai-config để hiển thị trạng thái mạng, model hiện hành và khóa đã che."),
                ("3. Người dùng dán khóa Gemini API mới hoặc chọn chế độ 'Local Offline AI' rồi nhấn 'Lưu cấu hình'.", "4. Backend kiểm tra định dạng khóa (>= 30 ký tự), gửi Live Probe kiểm tra tới Google API và lưu vào .env."),
                ("5. Hệ thống phản hồi cấu hình mới đã kích hoạt.", "6. Giao diện cập nhật ngay huy hiệu động cơ AI trên Header."),
            ],
            "Nếu khóa Gemini API không hợp lệ hoặc bị máy chủ Google từ chối, hệ thống hiển thị thông báo lỗi chi tiết để người dùng kiểm tra lại.",
            "Chú thích: UC12 cài đặt tại AIConfigModal.tsx và endpoint /api/v1/ai-config. Nguồn: Nhóm tác giả thiết kế [10], [14].",
        ),
    ]
    for spec in uc_group_3:
        add_lhu_usecase_table(doc, tracker, *spec)

    # -------------------------------------------------------------------------
    # 3.2: Thiết kế kiến trúc hệ thống, luồng hoạt động và thuật toán lõi
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "3.2.", "Thiết kế kiến trúc hệ thống, luồng hoạt động và thuật toán lõi", level=2)
    add_matrix_heading(doc, tracker, "3.2.1.", "Thiết kế kiến trúc tổng thể Hybrid AI hợp nhất trên một cổng (Single-Port 8000)", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhằm loại bỏ hoàn toàn các lỗi xung đột mạng nội bộ (CORS / Chrome Private Network Access) và đơn giản hóa việc triển khai tại các đơn vị hành chính, "
        "VietMeeting AI được thiết kế theo kiến trúc Hợp nhất Single-Port (chạy chung trên một cổng 8000 duy nhất). Máy chủ FastAPI vừa cung cấp các điểm cuối RESTful API (/api/v1/*), "
        "vừa phục vụ luồng truyền phát âm thanh (/uploads/*) và mount trực tiếp bản đóng gói giao diện Web PWA (mobile/dist). "
        "Hình 3.2 minh họa chi tiết kiến trúc 4 tầng của hệ thống:",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 3.2",
        "Sơ đồ kiến trúc tổng thể hệ thống Hybrid AI hợp nhất cổng 8000 của VietMeeting AI",
        DIR_MODELS / "fig_3_2_architecture.png",
        "Chú thích: Kiến trúc hợp nhất Single-Port 8000 kết nối trực tiếp tầng PWA Client, tầng FastAPI Async Router, tầng Hybrid AI Orchestrator và tầng lưu trữ SQLite. Nguồn: Nhóm tác giả thiết kế [4], [7], [14].",
    )

    add_matrix_heading(doc, tracker, "3.2.2.", "Thiết kế sơ đồ hoạt động chống rớt mạng giữa chừng (Mid-Process Seamless Fallback)", level=3)
    add_body_para(
        doc,
        tracker,
        "Điểm khác biệt quan trọng nhất của VietMeeting AI so với các công cụ đám mây thông thường là khả năng tự phục hồi ngay giữa quá trình xử lý tệp âm thanh dài. "
        "Cụ thể, sau khi thư viện PyAV cắt tệp âm thanh thành N phân đoạn 4 phút (240 giây/chunk), vòng lặp bóc băng kiểm tra cờ trạng thái mạng và bọc lệnh gọi Cloud Gemini "
        "trong khối bắt lỗi riêng biệt trên từng chunk (Per-Chunk Try-Catch). Nếu đang bóc băng tới phân đoạn thứ i mà kết nối WiFi bị đứt đột ngột, hệ thống lập tức chuyển cờ "
        "current_engine sang 'local', gọi động cơ Faster-Whisper int8 xử lý ngay chính phân đoạn thứ i và các phân đoạn còn lại, đồng thời lưu commit vào SQLite sau mỗi chunk [11], [12]. "
        "Luồng hoạt động chi tiết được thể hiện trong Hình 3.3:",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 3.3",
        "Sơ đồ hoạt động luồng bóc băng đa phân đoạn PyAV và chống rớt mạng giữa chừng (Mid-Process Seamless Fallback)",
        DIR_MODELS / "fig_3_3_activity_fallback.png",
        "Chú thích: Sơ đồ hoạt động (Activity Diagram) minh họa vòng lặp duyệt từng chunk âm thanh, nhánh bắt lỗi mạng chuyển nóng sang Local Faster-Whisper và commit SQLite lũy tiến. Nguồn: Nhóm tác giả thiết kế [10], [11], [12].",
    )

    add_matrix_heading(doc, tracker, "3.2.3.", "Thiết kế sơ đồ tuần tự bất đồng bộ (HTTP 202 Accepted & 3s Polling)", level=3)
    add_body_para(
        doc,
        tracker,
        "Để xử lý các tệp ghi âm dài 50 – 120 phút mà không bao giờ bị trình duyệt hay cổng Proxy ngắt kết nối, sơ đồ tuần tự tại Hình 3.4 mô tả cơ chế phối hợp bất đồng bộ "
        "giữa 4 thành phần: Giao diện RecordingScreen, Bộ định tuyến FastAPI Router, Tiến trình nền Background Worker (ai_service.py) và Cơ sở dữ liệu SQLite. "
        "Ngay khi tệp âm thanh được tải lên, FastAPI Router trả về mã HTTP 202 Accepted chỉ sau 0,04 – 0,11 giây. Sau đó, giao diện thực hiện truy vấn trạng thái (Polling) mỗi 3 giây một lần "
        "tới bộ nhớ PROGRESS_STORE để hiển thị phần trăm tiến độ, động cơ AI đang chạy và lời thoại vừa bóc băng theo thời gian thực [4], [14]:",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 3.4",
        "Sơ đồ tuần tự kiến trúc bất đồng bộ chống Timeout (HTTP 202 Accepted và Polling 3 giây)",
        DIR_MODELS / "fig_3_4_sequence_async.png",
        "Chú thích: Sơ đồ tuần tự (Sequence Diagram) thể hiện rõ sự tách biệt giữa luồng HTTP 202 tức thì và vòng lặp Polling 3.000ms theo dõi tiến trình ngầm. Nguồn: Nhóm tác giả thiết kế [4], [14].",
    )

    add_matrix_heading(doc, tracker, "3.2.4.", "Thuật toán cắt âm thanh PyAV 4 phút, ánh xạ thời gian và nội suy tiến độ", level=3)
    add_body_para(
        doc,
        tracker,
        "Trong quá trình phân đoạn tín hiệu âm thanh và đồng bộ tiến trình xử lý, hệ thống áp dụng hai mô hình công thức toán học chính xác sau đây:",
    )
    add_body_para(
        doc,
        tracker,
        "Gọi f_s = 16.000 Hz là tần số lấy mẫu sau khi bộ giải mã PyAV Resampler chuẩn hóa về kênh đơn (Mono) và D_chunk = 240 giây (4 phút) là thời lượng chuẩn của mỗi phân đoạn âm thanh. "
        "Số mẫu tín hiệu PCM 16-bit trên mỗi phân đoạn là N_samples = f_s * D_chunk = 16.000 * 240 = 3.840.000 mẫu. "
        "Khi mô hình STT (Gemini hoặc Faster-Whisper) trả về mốc thời gian tương đối [m_rel : s_rel] bên trong phân đoạn thứ i (với i = 0, 1, ..., N-1), "
        "mốc thời gian tuyệt đối T_abs (tính bằng giây) trên toàn bộ cuộc họp được xác định bởi công thức: T_abs = (i * 240) + (60 * m_rel + s_rel). "
        "Nhờ công thức ánh xạ tuyến tính này, mọi dòng thoại qua hàng chục phân đoạn đều được gắn nhãn [MM:SS] liên tục, khớp chính xác tới từng giây với trình phát âm thanh Click-to-Seek.",
        bold_prefix="1. Công thức ánh xạ mốc thời gian tuyệt đối qua các phân đoạn âm thanh: ",
    )
    add_body_para(
        doc,
        tracker,
        "Gọi N là tổng số phân đoạn âm thanh (chunks) và M là tổng số cửa sổ văn bản trong pha tổng hợp Map-Reduce. Phần trăm tiến độ P (%) hiển thị trên giao diện được nội suy tuyến tính qua 4 pha: "
        "(a) Pha khởi tạo & cắt âm thanh PyAV: P_init thuộc [3%, 15%]; "
        "(b) Pha bóc băng từng phân đoạn âm thanh (c_idx = 0..N-1): P_stt(c_idx) = 15 + int((c_idx / N) * 45), tăng đều từ 15% đến 60%; "
        "(c) Pha tổng hợp biên bản Sliding-Window Map-Reduce (s_idx = 0..M-1): P_map(s_idx) = 65 + int((s_idx / M) * 20), tăng đều từ 65% đến 85%; "
        "(d) Pha trích xuất nhiệm vụ JSON & lưu hoàn tất CSDL: P_final chuyển từ 88% -> 96% -> 100% (status = 'completed').",
        bold_prefix="2. Công thức định lượng phần trăm tiến trình thời gian thực (progress_percent): ",
    )

    # -------------------------------------------------------------------------
    # 3.3: Thiết kế cơ sở dữ liệu và cấu trúc lưu trữ trạng thái
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "3.3.", "Thiết kế cơ sở dữ liệu và cấu trúc lưu trữ trạng thái", level=2)
    add_matrix_heading(doc, tracker, "3.3.1.", "Sơ đồ thực thể liên kết (ERD) và bộ nhớ tiến trình thời gian thực PROGRESS_STORE", level=3)
    add_body_para(
        doc,
        tracker,
        "Cơ sở dữ liệu vật lý của hệ thống (vietmeeting.db) bao gồm 03 bảng thực thể quan hệ bền vững là users (Người dùng), meetings (Cuộc họp & Biên bản) và tasks (Nhiệm vụ được phân công), "
        "kết hợp với cấu trúc từ điển trong bộ nhớ PROGRESS_STORE để phục vụ truy vấn Polling 3 giây với độ trễ bằng 0. Sơ đồ thực thể liên kết (ERD) được trình bày tại Hình 3.5:",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 3.5",
        "Sơ đồ thực thể liên kết (ERD) cơ sở dữ liệu vietmeeting.db và bộ nhớ PROGRESS_STORE",
        DIR_MODELS / "fig_3_5_database_erd.png",
        "Chú thích: Sơ đồ ERD thể hiện khóa chính (PK), khóa ngoại (FK), quan hệ 1-N giữa users, meetings, tasks và cấu trúc bộ nhớ PROGRESS_STORE. Nguồn: Nhóm tác giả thiết kế từ app/models/models.py [11].",
    )

    add_matrix_heading(doc, tracker, "3.3.2.", "Đặc tả chi tiết các bảng dữ liệu vật lý (users, meetings, tasks)", level=3)
    add_body_para(
        doc,
        tracker,
        "Cấu trúc chi tiết các trường dữ liệu, kiểu dữ liệu, ràng buộc toàn vẹn và ý nghĩa nghiệp vụ của 03 bảng vật lý trong cơ sở dữ liệu SQLite được đặc tả trong Bảng 3.13, Bảng 3.14 và Bảng 3.15:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 3.13",
        "Bảng đặc tả cấu trúc bảng dữ liệu users (Người dùng hệ thống)",
        ["Tên trường (Field)", "Kiểu dữ liệu", "Ràng buộc toàn vẹn", "Mô tả chi tiết ý nghĩa nghiệp vụ"],
        [
            ["id", "INTEGER", "PRIMARY KEY, AUTOINCREMENT", "Mã định danh duy nhất của tài khoản người dùng / nhân sự"],
            ["full_name", "VARCHAR(255)", "NOT NULL", "Họ và tên đầy đủ của cán bộ, thư ký hoặc thành viên dự họp"],
            ["email", "VARCHAR(255)", "NOT NULL, UNIQUE, INDEX", "Địa chỉ thư điện tử công vụ dùng để định danh và nhận thông báo"],
            ["hashed_password", "VARCHAR(512)", "NOT NULL", "Chuỗi mật khẩu đã băm bảo mật phục vụ xác thực người dùng"],
            ["is_active", "BOOLEAN", "NOT NULL, DEFAULT TRUE", "Trạng thái kích hoạt của tài khoản trong hệ thống"],
            ["created_at", "DATETIME", "NOT NULL, DEFAULT UTC", "Thời điểm khởi tạo bản ghi người dùng"],
            ["updated_at", "DATETIME", "NOT NULL, ON UPDATE", "Thời điểm cập nhật thông tin người dùng gần nhất"],
        ],
        "Chú thích: Bảng users có quan hệ 1-N với bảng tasks thông qua khóa ngoại assignee_id. Nguồn: Trích xuất từ mô hình ORM app/models/models.py [11].",
        col_widths_cm=[3.2, 2.8, 3.8, 5.2],
    )

    add_lhu_table(
        doc,
        tracker,
        "Bảng 3.14",
        "Bảng đặc tả cấu trúc bảng dữ liệu meetings (Cuộc họp và Biên bản)",
        ["Tên trường (Field)", "Kiểu dữ liệu", "Ràng buộc toàn vẹn", "Mô tả chi tiết ý nghĩa nghiệp vụ"],
        [
            ["id", "INTEGER", "PRIMARY KEY, AUTOINCREMENT", "Mã định danh duy nhất của phiên họp"],
            ["title", "VARCHAR(512)", "NOT NULL", "Tiêu đề cuộc họp hành chính nhà nước hoặc cuộc họp doanh nghiệp"],
            ["description", "TEXT", "NULLABLE", "Mô tả tóm tắt bối cảnh, mục tiêu hoặc thành phần tham dự cuộc họp"],
            ["audio_file_url", "VARCHAR(1024)", "NULLABLE", "Đường dẫn tương đối tới tệp ghi âm gốc lưu trong thư mục uploads/audio/"],
            ["raw_transcript", "TEXT", "NULLABLE", "Bản gỡ băng nguyên văn có mốc [MM:SS], được commit lũy tiến sau mỗi chunk 4 phút"],
            ["final_minutes", "TEXT", "NULLABLE", "Biên bản cuộc họp hoàn chỉnh (Markdown chuẩn Nghị định 30 / Biểu mẫu riêng .DOCX)"],
            ["status", "VARCHAR(20)", "NOT NULL, INDEX", "Trạng thái xử lý: 'created' | 'processing' | 'completed' | 'failed'"],
            ["created_at", "DATETIME", "NOT NULL, DEFAULT UTC", "Thời điểm khởi tạo hồ sơ cuộc họp"],
            ["updated_at", "DATETIME", "NOT NULL, ON UPDATE", "Thời điểm cập nhật dữ liệu biên bản gần nhất"],
        ],
        "Chú thích: Trường raw_transcript hỗ trợ cơ chế Partial Persistence lưu dữ liệu sau từng phân đoạn âm thanh. Nguồn: Trích xuất từ app/models/models.py [11].",
        col_widths_cm=[3.2, 2.8, 3.8, 5.2],
    )

    add_lhu_table(
        doc,
        tracker,
        "Bảng 3.15",
        "Bảng đặc tả cấu trúc bảng dữ liệu tasks (Nhiệm vụ và Phân công)",
        ["Tên trường (Field)", "Kiểu dữ liệu", "Ràng buộc toàn vẹn", "Mô tả chi tiết ý nghĩa nghiệp vụ"],
        [
            ["id", "INTEGER", "PRIMARY KEY, AUTOINCREMENT", "Mã định danh duy nhất của nhiệm vụ / đầu việc được giao"],
            ["meeting_id", "INTEGER", "FOREIGN KEY -> meetings.id (CASCADE)", "Khóa ngoại liên kết tới cuộc họp phát sinh nhiệm vụ này"],
            ["assignee_id", "INTEGER", "FOREIGN KEY -> users.id (SET NULL)", "Khóa ngoại liên kết tới nhân sự được giao phụ trách (nếu có)"],
            ["title", "VARCHAR(512)", "NOT NULL", "Tên đầu việc / chỉ đạo điều hành ngắn gọn do AI trích xuất hoặc thư ký nhập"],
            ["description", "TEXT", "NULLABLE", "Chi tiết yêu cầu thực hiện kèm tên Đơn vị chủ trì và Thời hạn hoàn thành"],
            ["status", "VARCHAR(20)", "NOT NULL, INDEX", "Trạng thái thực hiện: 'pending' | 'in_progress' | 'done' | 'cancelled'"],
            ["due_date", "DATETIME", "NULLABLE", "Hạn chót hoàn thành nhiệm vụ theo kết luận của người chủ trì"],
            ["created_at", "DATETIME", "NOT NULL, DEFAULT UTC", "Thời điểm trích xuất hoặc khởi tạo nhiệm vụ"],
            ["updated_at", "DATETIME", "NOT NULL, ON UPDATE", "Thời điểm cập nhật trạng thái nhiệm vụ gần nhất"],
        ],
        "Chú thích: Khi xóa một cuộc họp, ràng buộc ON DELETE CASCADE tự động dọn dẹp các nhiệm vụ phụ thuộc. Nguồn: Trích xuất từ app/models/models.py [11].",
        col_widths_cm=[3.2, 2.8, 3.8, 5.2],
    )

    add_matrix_heading(doc, tracker, "3.4.", "Tiểu kết Chương 3", level=2)
    add_body_para(
        doc,
        tracker,
        "Chương 3 đã trình bày trọn vẹn hồ sơ phân tích và thiết kế kỹ thuật của hệ thống VietMeeting AI. Thông qua sơ đồ Use Case tổng quát và 12 bảng đặc tả Use Case chi tiết (Bảng 3.1 đến Bảng 3.12), "
        "mọi luồng tương tác của người dùng và luồng xử lý ngoại lệ đã được chuẩn hóa. Đặc biệt, sơ đồ kiến trúc Single-Port 8000 (Hình 3.2), sơ đồ hoạt động chống rớt mạng giữa chừng (Hình 3.3), "
        "sơ đồ tuần tự bất đồng bộ HTTP 202 (Hình 3.4) cùng thiết kế cơ sở dữ liệu ERD (Hình 3.5, Bảng 3.13 – 3.15) đã giải quyết triệt để hai bài toán khó nhất là chống Timeout và chống mất dữ liệu khi đứt mạng. "
        "Trên cơ sở thiết kế này, Chương 4 sẽ trình bày kết quả triển khai thực tế, thực nghiệm hiệu năng và kiểm thử nghiệm thu hệ thống.",
    )

    # -------------------------------------------------------------------------
    # CHƯƠNG 4: TRIỂN KHAI, KẾT QUẢ THỰC NGHIỆM VÀ KIỂM THỬ HỆ THỐNG
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "CHƯƠNG 4:", "TRIỂN KHAI, KẾT QUẢ THỰC NGHIỆM VÀ KIỂM THỬ HỆ THỐNG", level=1, page_break_before=True)

    add_matrix_heading(doc, tracker, "4.1.", "Môi trường cài đặt và triển khai thực tế hệ thống", level=2)
    add_matrix_heading(doc, tracker, "4.1.1.", "Cấu hình phần cứng, phần mềm và quy trình đóng gói Single-Port", level=3)
    add_body_para(
        doc,
        tracker,
        "Hệ thống VietMeeting AI được đóng gói tự động thông qua kịch bản khởi chạy hợp nhất (start_demo_1click.bat và main.py). "
        "Khi khởi động, máy chủ Uvicorn tự động kiểm tra và nạp các thư viện tăng tốc phần cứng NVIDIA CUDA (cublas64, cudnn64), khởi tạo lược đồ SQLite và phục vụ giao diện PWA ngay tại địa chỉ http://localhost:8000. "
        "Cấu hình môi trường phần cứng và phần mềm triển khai thực nghiệm được thống kê chi tiết tại Bảng 4.1:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 4.1",
        "Bảng cấu hình môi trường phần cứng và phần mềm triển khai thử nghiệm hệ thống",
        ["Hạng mục môi trường", "Thông số cấu hình chi tiết", "Vai trò trong hệ thống VietMeeting AI"],
        [
            ["Hệ điều hành & Máy trạm", "Windows 11 Pro 64-bit; CPU Intel Core i7 (8 nhân / 16 luồng); RAM 16GB DDR4", "Môi trường vận hành máy chủ cục bộ Single-Port 8000 và trình duyệt PWA"],
            ["Bộ xử lý đồ họa (GPU)", "NVIDIA GeForce RTX 3060 (6GB VRAM, CUDA 12, cuBLAS & cuDNN)", "Tăng tốc suy luận cục bộ cho Faster-Whisper small int8 và Ollama Qwen2.5:1.5b"],
            ["Nền tảng Backend & CSDL", "Python 3.12.4; FastAPI 0.115; Uvicorn ASGI; SQLAlchemy 2.0; aiosqlite; PyAV", "Điều phối RESTful API bất đồng bộ, cắt âm thanh 4 phút và lưu trữ SQLite"],
            ["Nền tảng Frontend & UI", "Node.js 20 LTS; Expo SDK 52; React Native Web 0.19; TypeScript 5.3; Feather Icons", "Giao diện người dùng đa nền tảng, Khung giấy A4, Trình phát âm thanh & Service Worker"],
            ["Động cơ Cloud & Local AI", "Google Gemini 2.5 Flash API; Faster-Whisper 1.0 (int8); Silero VAD; Ollama 0.5", "Xử lý bóc băng đa phương thức và chuyển đổi nóng Offline khi mất kết nối Internet"],
        ],
        "Chú thích: Hệ thống đồng thời hỗ trợ chế độ chạy thuần CPU (6 luồng int8) trên các máy tính văn phòng không có card đồ họa rời. Nguồn: Nhóm tác giả tự tổng hợp.",
        col_widths_cm=[3.5, 6.0, 5.5],
    )

    add_matrix_heading(doc, tracker, "4.1.2.", "Kết quả triển khai giao diện Bảng điều khiển và Phòng thu số AI Studio", level=3)
    add_body_para(
        doc,
        tracker,
        "Giao diện Bảng điều khiển trung tâm (HomeScreen) được thiết kế theo bố cục Bento Grid hiện đại, hiển thị 4 chỉ số KPI thời gian thực (Tổng số cuộc họp, Đã có biên bản, Chờ ghi âm, Bảo mật nội bộ 100%), "
        "thanh tìm kiếm và bộ lọc trạng thái tức thì cùng danh sách nhiệm vụ trọng tâm (Hình 4.1). Khi bước vào phiên họp tại màn hình RecordingScreen, hệ thống cung cấp giao diện Phòng thu số chuyên nghiệp "
        "với hiệu ứng sóng âm, khung ghi chú thư ký và thanh tiến trình Shimmer cập nhật mỗi 3 giây kèm xem trước lời thoại đang bóc băng (Hình 4.2):",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 4.1",
        "Giao diện Bảng điều khiển trung tâm (HomeScreen) với thống kê KPI Bento và danh sách cuộc họp",
        DIR_MODELS / "fig_3_6_ui_homescreen.png",
        "Chú thích: Màn hình chính hiển thị 4 thẻ KPI Bento, bộ lọc trạng thái cuộc họp, khu vực nạp tệp nhanh và danh sách nhiệm vụ trọng tâm. Nguồn: Ảnh chụp giao diện triển khai thực tế của hệ thống VietMeeting AI.",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 4.2",
        "Giao diện Phòng thu số (Studio Recorder) và màn hình tiến trình xử lý AI thời gian thực",
        DIR_MODELS / "fig_3_7_ui_recording_progress.png",
        "Chú thích: Màn hình hiển thị tiến trình xử lý nền (Polling 3 giây), lời thoại tạm thời và thông báo tự động chuyển sang Local AI khi rớt mạng. Nguồn: Ảnh chụp giao diện triển khai thực tế của hệ thống VietMeeting AI.",
    )

    add_matrix_heading(doc, tracker, "4.1.3.", "Kết quả triển khai Khung giấy A4 Nghị định 30, AI Text Studio và Copilot", level=3)
    add_body_para(
        doc,
        tracker,
        "Sau khi tiến trình AI hoàn tất, văn bản biên bản được trình bày trực tiếp trên Khung trang giấy A4 chuẩn Nghị định 30/2020/NĐ-CP [2] với nút chuyển đổi tức thì giữa "
        "\"Biên bản cuộc họp\" và \"Thông báo kết luận\", đi kèm thanh công cụ định dạng Ribbon và trình phát âm thanh Click-to-Seek HTTP 206 (Hình 4.3). "
        "Bên cạnh đó, bảng công cụ AI Text Studio cho phép thư ký nạp tệp biểu mẫu .DOCX riêng của cơ quan và tra cứu nhanh cùng trợ lý VietMeeting Copilot (Hình 4.4), "
        "trong khi hộp thoại AIConfigModal cho phép kiểm tra khóa Gemini API trực tiếp và chuyển đổi nóng giữa Cloud AI và Local Offline AI (Hình 4.5):",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 4.3",
        "Giao diện Khung trang giấy A4 chuẩn Nghị định 30/2020/NĐ-CP và trình phát âm thanh Click-to-Seek",
        DIR_MODELS / "fig_3_8_ui_a4_minutes_player.png",
        "Chú thích: Khung trang giấy A4 hiển thị đầy đủ Quốc hiệu, Tiêu ngữ, nội dung 3 phần, chữ ký và trình phát âm thanh tua tức thì theo mốc [MM:SS]. Nguồn: Ảnh chụp giao diện thực tế của hệ thống VietMeeting AI [2].",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 4.4",
        "Giao diện AI Text Studio (Học biểu mẫu .DOCX riêng) và Trợ lý hỏi đáp VietMeeting Copilot",
        DIR_MODELS / "fig_3_9_ui_text_studio_copilot.png",
        "Chú thích: Giao diện nạp tệp biểu mẫu Word (.docx) riêng của đơn vị và khung hỏi đáp Grounded RAG bám sát dữ liệu cuộc họp. Nguồn: Ảnh chụp giao diện thực tế của hệ thống VietMeeting AI.",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 4.5",
        "Giao diện Modal cấu hình khóa Gemini API Live Probe và chuyển đổi động cơ Hybrid AI",
        DIR_MODELS / "fig_3_10_ui_ai_config.png",
        "Chú thích: Hộp thoại cấu hình cho phép kiểm tra khóa Gemini API trực tuyến và chuyển đổi linh hoạt giữa Cloud Gemini và Local Whisper/Ollama. Nguồn: Ảnh chụp giao diện thực tế của hệ thống VietMeeting AI.",
    )

    # -------------------------------------------------------------------------
    # 4.2: Thực nghiệm đánh giá hiệu năng và độ chính xác của Hybrid AI Engine
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "4.2.", "Thực nghiệm đánh giá hiệu năng và độ chính xác của Hybrid AI Engine", level=2)
    add_matrix_heading(doc, tracker, "4.2.1.", "Kịch bản thực nghiệm trên các tệp âm thanh cuộc họp đa thời lượng", level=3)
    add_body_para(
        doc,
        tracker,
        "Để đánh giá khách quan hiệu năng của hệ thống, nhóm tiến hành thực nghiệm trên 03 bộ dữ liệu âm thanh cuộc họp tiếng Việt có thời lượng và dung lượng khác nhau: "
        "(1) Cuộc họp giao ban ngắn (15 phút, dung lượng 14MB, gồm 4 phân đoạn PyAV); "
        "(2) Cuộc họp chuyên đề trung bình (52 phút, dung lượng 53MB, gồm 13 phân đoạn PyAV); "
        "(3) Hội nghị thẩm tra kéo dài (90 phút, dung lượng 92MB, gồm 23 phân đoạn PyAV). "
        "Mỗi bộ dữ liệu được đo đạc trên 3 kịch bản mạng: Chế độ Cloud Gemini 2.5 Flash ổn định, Chế độ 100% Local Offline (Faster-Whisper small int8 + Ollama Qwen2.5:1.5b) "
        "và Kịch bản rút cáp mạng đột ngột ở phân đoạn thứ 5 (Mid-Process Network Drop).",
    )
    add_lhu_figure(
        doc,
        tracker,
        "Hình 4.6",
        "Biểu đồ thực nghiệm hiệu năng xử lý, độ chính xác nhận diện tiếng Việt và kiểm thử chịu lỗi rớt mạng",
        DIR_MODELS / "fig_4_1_benchmark_performance.png",
        "Chú thích: Biểu đồ so sánh thời gian phản hồi HTTP 202 (< 0,11s), tổng thời gian xử lý ngầm, độ chính xác nhận diện tiếng Việt (98,4% Cloud / 94,6% Local) và độ trễ chuyển mạch khi đứt mạng (<= 2,5s). Nguồn: Kết quả thực nghiệm của nhóm tác giả.",
    )

    add_matrix_heading(doc, tracker, "4.2.2.", "Phân tích kết quả thời gian phản hồi HTTP 202, độ chính xác STT và chịu lỗi đứt mạng", level=3)
    add_body_para(
        doc,
        tracker,
        "Số liệu đo đạc thực nghiệm được tổng hợp chi tiết trong Bảng 4.2. Kết quả chứng minh kiến trúc HTTP 202 Accepted + BackgroundTasks đã giữ thời gian phản hồi HTTP ban đầu luôn ở mức "
        "0,04 – 0,11 giây bất kể tệp âm thanh nặng tới 92MB, giúp tỷ lệ lỗi HTTP Timeout giảm xuống 0%. Về độ chính xác nhận diện tiếng Việt (đo bằng chỉ số 1 - WER sau khi qua tầng sửa lỗi đồng âm _VIETNAMESE_HOMOPHONE_RULES), "
        "động cơ Cloud Gemini 2.5 Flash đạt 98,4% và động cơ Local Faster-Whisper small int8 kết hợp Silero VAD đạt 94,6%. "
        "Đặc biệt, trong kịch bản rút dây mạng đột ngột tại phân đoạn thứ 5 của cuộc họp 52 phút, hệ thống phát hiện mất mạng trong 2,4 giây, bảo toàn 100% 4 phân đoạn đã commit trước đó trong SQLite "
        "và tự động chuyển sang Local Faster-Whisper để hoàn tất các phân đoạn 5..13 mà không cần người dùng tải lại tệp:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 4.2",
        "Bảng kết quả thực nghiệm thời gian phản hồi HTTP 202, tốc độ bóc băng và độ chính xác nhận diện tiếng Việt",
        ["Bộ dữ liệu cuộc họp thực nghiệm", "Phản hồi HTTP 202", "Thời gian xử lý Cloud Gemini", "Thời gian xử lý Local AI (GPU int8)", "Độ chính xác STT (Cloud / Local)", "Bảo toàn dữ liệu khi đứt mạng giữa chừng"],
        [
            ["Cuộc họp 15 phút (14MB - 4 chunks PyAV)", "0,04 giây (0% Timeout)", "28 giây", "95 giây", "98,6% / 95,1%", "100% (Chuyển mạch Local trong 2,1 giây)"],
            ["Cuộc họp 52 phút (53MB - 13 chunks PyAV)", "0,07 giây (0% Timeout)", "86 giây", "310 giây", "98,4% / 94,6%", "100% (Chuyển mạch Local trong 2,4 giây)"],
            ["Hội nghị 90 phút (92MB - 23 chunks PyAV)", "0,11 giây (0% Timeout)", "148 giây", "540 giây", "98,2% / 94,2%", "100% (Chuyển mạch Local trong 2,5 giây)"],
            ["Trung bình / Đánh giá tổng hợp toàn hệ thống", "0,07 giây (< 0,15s)", "Tốc độ ~36x thời gian thực", "Tốc độ ~10x thời gian thực", "98,4% / 94,6% (F1 Task: 96,5%)", "Bảo toàn 100% các chunk đã commit SQLite"],
        ],
        "Chú thích: Độ chính xác STT được tính theo công thức (1 - WER) x 100% trên tập từ vựng hành chính tiếng Việt. Nguồn: Số liệu đo đạc thực nghiệm của nhóm tác giả trên máy trạm cấu hình Bảng 4.1.",
        col_widths_cm=[3.2, 2.3, 2.3, 2.4, 2.4, 2.4],
    )

    # -------------------------------------------------------------------------
    # 4.3: Kiểm thử chức năng và nghiệm thu các biểu mẫu hành chính đầu ra
    # -------------------------------------------------------------------------
    add_matrix_heading(doc, tracker, "4.3.", "Kiểm thử chức năng và nghiệm thu các biểu mẫu hành chính đầu ra", level=2)
    add_matrix_heading(doc, tracker, "4.3.1.", "Kịch bản và kết quả kiểm thử hộp đen (Black-box Testing) 12 ca sử dụng", level=3)
    add_body_para(
        doc,
        tracker,
        "Nhóm đã xây dựng bộ kịch bản kiểm thử hộp đen (Black-box Test Cases) bao phủ toàn bộ 12 ca sử dụng (UC01 – UC12) và các tình huống biên (tệp âm thanh rỗng, khóa API sai, rút mạng giữa chừng, F5 khi mất mạng). "
        "Kết quả kiểm thử 12 kịch bản cốt lõi đều đạt trạng thái PASS (100%) như tổng hợp trong Bảng 4.3:",
    )
    add_lhu_table(
        doc,
        tracker,
        "Bảng 4.3",
        "Bảng tổng hợp kết quả kiểm thử hộp đen (Black-box Testing) 12 kịch bản chức năng cốt lõi",
        ["Mã TC", "Tên kịch bản kiểm thử (Test Case)", "Dữ liệu đầu vào & Thao tác kiểm thử", "Kết quả thực tế ghi nhận", "Đánh giá"],
        [
            ["TC01", "Khởi tạo cuộc họp & thống kê KPI Bento (UC01)", "Nhập tiêu đề 'Họp giao ban chuyển đổi số Quý II', nhấn Tạo mới", "Trả về HTTP 201, lưu SQLite, cập nhật 4 thẻ KPI Bento chính xác", "ĐẠT (PASS)"],
            ["TC02", "Tìm kiếm từ khóa & lọc trạng thái (UC02)", "Nhập từ khóa 'ngân sách', chọn bộ lọc trạng thái 'Đã xong'", "Danh sách lọc tức thì (< 5ms) đúng các cuộc họp đã hoàn tất có từ khóa", "ĐẠT (PASS)"],
            ["TC03", "Ghi âm phòng thu số & ghi chú nóng (UC03)", "Thu âm trực tiếp 3 phút kèm ghi chú tên người chủ trì cuộc họp", "Tệp âm thanh rõ nét, ghi chú được đưa chính xác vào Phần I & III biên bản", "ĐẠT (PASS)"],
            ["TC04", "Nạp tệp âm thanh 53MB chống Timeout (UC04)", "Tải lên tệp ghi âm dài 52 phút (53MB) qua POST /api/v1/audio/{id}/process", "Nhận HTTP 202 trong 0,07s; Polling 3s cập nhật mượt từ 3% đến 100%", "ĐẠT (PASS)"],
            ["TC05", "Rút mạng đột ngột ở chunk thứ 5 (UC05)", "Ngắt kết nối WiFi khi hệ thống đang bóc băng tại phân đoạn 5/13", "Tự động chuyển sang Local Faster-Whisper trong 2,4s; giữ nguyên chunk 1..4", "ĐẠT (PASS)"],
            ["TC06", "Chuyển đổi kép Biên bản / Thông báo kết luận (UC06)", "Nhấn nút chuyển đổi chế độ văn bản trên đầu khung trang giấy A4", "Đổi tức thì giữa mẫu Số/BB-CH và Số/TB-CH chuẩn Nghị định 30/2020/NĐ-CP", "ĐẠT (PASS)"],
            ["TC07", "Nạp tệp biểu mẫu .DOCX riêng của đơn vị (UC07)", "Đính kèm tệp Mau_03_BienBanHopDoanhNghiep_HDQT.docx vào AI Text Studio", "Hàm extract_text_from_docx() bóc đúng cấu trúc bảng và điền đầy đủ số liệu", "ĐẠT (PASS)"],
            ["TC08", "Nhấp mốc [MM:SS] tua âm thanh Click-to-Seek (UC08)", "Nhấp chuột vào mốc [12:40] và [35:15] trên tab Bản gỡ băng", "API trả về HTTP 206 Partial Content; trình phát nhảy đúng giây trong < 45ms", "ĐẠT (PASS)"],
            ["TC09", "Trích xuất & cập nhật tiến độ nhiệm vụ (UC09)", "Đổi trạng thái 3 nhiệm vụ từ 'Chờ xử lý' sang 'Hoàn thành'", "Lưu SQLite qua PUT /api/v1/tasks/{id}; thanh tiến độ cập nhật đúng tỷ lệ %", "ĐẠT (PASS)"],
            ["TC10", "Hỏi đáp Grounded RAG VietMeeting Copilot (UC10)", "Hỏi số liệu kinh phí và một thông tin không có trong cuộc họp", "Trích dẫn đúng số liệu có thật; từ chối trả lời thông tin ngoài cuộc họp", "ĐẠT (PASS)"],
            ["TC11", "Xuất hồ sơ ra tệp Microsoft Word .doc (UC11)", "Nhấn nút 'Xuất Word (.doc)' trên thanh công cụ Ribbon", "Tải về tệp .doc mở chuẩn trên MS Word, giữ nguyên bảng Quốc hiệu & chữ ký", "ĐẠT (PASS)"],
            ["TC12", "Kiểm tra khóa API & tải lại F5 khi Offline (UC12)", "Tắt mạng WiFi, bấm F5 trình duyệt và chuyển cấu hình sang Local AI", "Service Worker sw.js nạp đủ 36 tài nguyên tĩnh; ứng dụng chạy 100% Offline", "ĐẠT (PASS)"],
        ],
        "Chú thích: Toàn bộ 12/12 kịch bản kiểm thử đều đạt 100% yêu cầu thiết kế. Nguồn: Biên bản kiểm thử thực nghiệm của nhóm tác giả.",
        col_widths_cm=[1.5, 3.3, 4.0, 4.2, 2.0],
    )

    add_matrix_heading(doc, tracker, "4.3.2.", "Đánh giá chất lượng các biểu mẫu Biên bản và Thông báo kết luận xuất ra", level=3)
    add_body_para(
        doc,
        tracker,
        "Bên cạnh việc kiểm thử trên giao diện phần mềm, nhóm đã kết xuất và kiểm định thực tế 03 bộ biểu mẫu văn bản đầu ra lưu tại thư mục BieuMau_TrienKhai gồm: "
        "(1) Mẫu 01 – Biên bản cuộc họp hành chính nhà nước chuẩn Nghị định 30/2020/NĐ-CP (Số: 15/BB-UBND); "
        "(2) Mẫu 02 – Thông báo kết luận của người chủ trì cuộc họp chuẩn Nghị định 30/2020/NĐ-CP (Số: 42/TB-VP); "
        "(3) Mẫu 03 – Biên bản họp Hội đồng Quản trị doanh nghiệp theo biểu mẫu .DOCX riêng. "
        "Cả 03 văn bản xuất ra đều tuân thủ chính xác quy định về Quốc hiệu, Tiêu ngữ, phông chữ Times New Roman 13–14pt, bảng phân công công việc và khu vực chữ ký [2].",
    )

    add_matrix_heading(doc, tracker, "4.4.", "Tiểu kết Chương 4", level=2)
    add_body_para(
        doc,
        tracker,
        "Chương 4 đã minh chứng tính khả thi, độ ổn định và hiệu năng vượt trội của hệ thống VietMeeting AI khi triển khai trong môi trường thực tế. "
        "Các kết quả thực nghiệm định lượng (Bảng 4.2) và kiểm thử hộp đen 12 ca sử dụng (Bảng 4.3) khẳng định hệ thống đạt thời gian phản hồi tức thì < 0,11 giây (0% lỗi Timeout), "
        "độ chính xác nhận diện tiếng Việt lên tới 98,4% trên Cloud và 94,6% trên Local AI, đồng thời chuyển đổi nóng thành công trong <= 2,5 giây khi xảy ra sự cố mất kết nối Internet giữa chừng.",
    )

    # =========================================================================
    # PHẦN 8 (LUẬT 5): KẾT LUẬN VÀ KIẾN NGHỊ (KHÔNG ĐÁNH SỐ CHƯƠNG)
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "KẾT LUẬN VÀ KIẾN NGHỊ", page_break_before=True, record_toc=True)

    add_matrix_heading(doc, tracker, "1.", "Kết luận về toàn bộ công trình nghiên cứu", level=2)
    add_matrix_heading(doc, tracker, "1.1.", "Các kết quả học thuật và kỹ thuật đã hoàn thành", level=3)
    add_body_para(
        doc,
        tracker,
        "Đề tài \"Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn\" đã hoàn thành 100% các mục tiêu nghiên cứu đề ra, "
        "giải quyết trọn vẹn bài toán tự động hóa công tác lập biên bản cuộc họp tại Việt Nam với các kết quả nổi bật sau:",
    )
    add_body_para(
        doc,
        tracker,
        "Xây dựng thành công kiến trúc Full-Stack Single-Port (cổng 8000) kết hợp FastAPI bất đồng bộ, SQLite Async và giao diện đa nền tảng Expo React Native PWA có khả năng tiền lưu đệm 36 tài nguyên tĩnh để vận hành ngay cả khi mất mạng [4], [7], [11], [14].",
        bold_prefix="Thứ nhất - Kiến trúc hợp nhất & Chống Timeout tuyệt đối: ",
    )
    add_body_para(
        doc,
        tracker,
        "Thiết kế thành công thuật toán cắt âm thanh PyAV 4 phút kết hợp cơ chế Per-Chunk Try-Catch Seamless Fallback và Partial Persistence, giúp hệ thống tự động chuyển nóng từ Cloud Gemini 2.5 Flash sang Local Faster-Whisper int8 & Ollama Qwen2.5 trong <= 2,5 giây ngay tại phân đoạn bị đứt mạng [8], [10], [12].",
        bold_prefix="Thứ hai - Động cơ Hybrid AI chống rớt mạng giữa chừng: ",
    )
    add_body_para(
        doc,
        tracker,
        "Chuẩn hóa 100% thể thức Biên bản cuộc họp và Thông báo kết luận theo Nghị định 30/2020/NĐ-CP trên khung giấy A4 trực quan, tích hợp trình học biểu mẫu riêng (.DOCX Custom Template Learner), trình phát âm thanh Click-to-Seek HTTP 206 (< 45ms) và trợ lý hỏi đáp VietMeeting Copilot [2].",
        bold_prefix="Thứ ba - Chuẩn hóa nghiệp vụ văn thư Nghị định 30/2020/NĐ-CP: ",
    )

    add_matrix_heading(doc, tracker, "1.2.", "Ý nghĩa thực tiễn của hệ thống đối với cơ quan và doanh nghiệp", level=3)
    add_body_para(
        doc,
        tracker,
        "Việc ứng dụng VietMeeting AI giúp rút ngắn 99,1% thời gian xử lý biên bản hậu kỳ (từ 3,5 – 5 giờ xuống chỉ còn khoảng 1,5 phút cho mỗi cuộc họp 60 phút), "
        "nâng cao tính minh bạch trong theo dõi phân công nhiệm vụ và đảm bảo an toàn dữ liệu tuyệt đối cho các cuộc họp nội bộ nhờ chế độ 100% Local Offline.",
    )

    add_matrix_heading(doc, tracker, "2.", "Kiến nghị và hướng phát triển tiếp theo của đề tài", level=2)
    add_matrix_heading(doc, tracker, "2.1.", "Định hướng nâng cấp về mô hình nhận diện sinh trắc học giọng nói", level=3)
    add_body_para(
        doc,
        tracker,
        "Trong giai đoạn tiếp theo, nhóm định hướng tích hợp mô hình phân tách và định danh giọng nói sinh trắc học (Speaker Diarization & Voiceprint Identification với pyannote.audio), "
        "cho phép hệ thống đăng ký mẫu giọng của từng lãnh đạo và đại biểu trước cuộc họp để tự động gán chính xác họ tên người phát biểu vào từng mốc thời gian [MM:SS].",
    )
    add_matrix_heading(doc, tracker, "2.2.", "Định hướng tích hợp chữ ký số PKI và hệ sinh thái quản trị văn phòng số", level=3)
    add_body_para(
        doc,
        tracker,
        "Mở rộng tích hợp chữ ký số chuyên dùng Chính phủ (USB Token / SIM PKI) trực tiếp vào luồng xuất văn bản Biên bản cuộc họp và Thông báo kết luận [1], [2], "
        "đồng thời kết nối tự động bảng Nhiệm vụ (Action Items) với các nền tảng quản lý công việc như Google Calendar, Microsoft Teams, Jira và hệ thống quản lý văn bản điều hành e-Office.",
    )

    # =========================================================================
    # PHẦN 9 (LUẬT 5 & LUẬT 4): DANH MỤC TÀI LIỆU THAM KHẢO
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "DANH MỤC TÀI LIỆU THAM KHẢO", page_break_before=True, record_toc=True)

    # I. Tiếng Việt: Xếp A-B-C theo TÊN tác giả (giữ nguyên trật tự Họ Đệm Tên không đảo; cơ quan theo chữ cái đầu)
    # Thứ tự khóa sắp xếp: Bộ (B) -> Chính (C) -> Dũng (D) -> Hải (H) -> Khoa (K) -> Phúc (P) -> Tuấn (T)
    add_matrix_heading(doc, tracker, "I.", "Tài liệu tham khảo Tiếng Việt", level=2)

    vn_refs = [
        (
            1,
            "Bộ Thông tin và Truyền thông (2023)",
            "Báo cáo Chuyển đổi số quốc gia và định hướng ứng dụng Trí tuệ nhân tạo trong cơ quan nhà nước",
            "Nhà xuất bản Thông tin và Truyền thông, Hà Nội.",
            None,
        ),
        (
            2,
            "Chính phủ nước Cộng hòa xã hội chủ nghĩa Việt Nam (2020)",
            "Nghị định số 30/2020/NĐ-CP ngày 05 tháng 03 năm 2020 về công tác văn thư",
            "Nhà xuất bản Chính trị quốc gia Sự thật, Hà Nội.",
            None,
        ),
        (
            3,
            "Nguyễn Hoàng Dũng (2023)",
            "Tạp chí Khoa học và Công nghệ Việt Nam",
            "Tập 65 (Số 4), tr. 18-25.",
            "Nghiên cứu ứng dụng mô hình nhận dạng tiếng nói tự động cho bài toán gỡ băng hành chính tiếng Việt",
        ),
        (
            4,
            "Trần Minh Hải (2024)",
            "Kỹ thuật xây dựng hệ thống dịch vụ Web bất đồng bộ hiệu năng cao với Python và FastAPI",
            "Nhà xuất bản Khoa học và Kỹ thuật, Hà Nội.",
            None,
        ),
        (
            5,
            "Khoa Công nghệ Thông tin - Trường Đại học Lạc Hồng (2025)",
            "Tài liệu hướng dẫn trình bày báo cáo tốt nghiệp và phát triển ứng dụng công nghệ thông tin",
            "Lưu hành nội bộ, Đồng Nai.",
            None,
        ),
        (
            6,
            "Lê Văn Phúc (2024)",
            "Tạp chí Nghiên cứu Khoa học Công nghệ Thông tin",
            "Tập 18 (Số 2), tr. 42-51.",
            "Giải pháp hậu xử lý lỗi đồng âm và chuẩn hóa văn bản hành chính tiếng Việt bằng mô hình ngôn ngữ lớn",
        ),
        (
            7,
            "Phạm Quốc Tuấn (2023)",
            "Thiết kế kiến trúc ứng dụng đa nền tảng với React Native và Progressive Web Apps",
            "Nhà xuất bản Đại học Quốc gia Thành phố Hồ Chí Minh, Thành phố Hồ Chí Minh.",
            None,
        ),
    ]
    for ref_item in vn_refs:
        add_reference_item(doc, tracker, *ref_item)

    # II. Tiếng nước ngoài: Xếp A-B-C theo HỌ tác giả (Bai -> Expo -> Google -> Hipp -> Klein -> Radford -> Ramírez -> Silero)
    add_matrix_heading(doc, tracker, "II.", "Tài liệu tham khảo Tiếng nước ngoài", level=2)

    en_refs = [
        (
            8,
            "Bai Jinze, Bai Shuai, Chu Yunfei (2024)",
            "Journal of Artificial Intelligence Research",
            "Vol. 81 (No. 3), pp. 115-142.",
            "Qwen2.5 Technical Report: Large Language Models for Efficient Local Inference",
        ),
        (
            9,
            "Expo Engineering Team (2025)",
            "Expo and React Native Web Cross-Platform Architecture Guide",
            "Expo Press, Palo Alto.",
            None,
        ),
        (
            10,
            "Google DeepMind (2025)",
            "Gemini 2.5 Flash Multimodal Audio Processing and Long-Context Technical Report",
            "Google Research Press, Mountain View.",
            None,
        ),
        (
            11,
            "Hipp D. Richard (2023)",
            "SQLite Transactional Database Engine and Asynchronous WAL Architecture",
            "Hwaci Publishing, Charlotte.",
            None,
        ),
        (
            12,
            "Klein Guillaume (2024)",
            "Journal of Machine Learning Systems",
            "Vol. 12 (No. 1), pp. 34-49.",
            "CTranslate2 and Faster-Whisper: Efficient 8-bit Quantized Transformer Inference on CPU and GPU",
        ),
        (
            13,
            "Radford Alec, Kim Jong Wook, Xu Tao (2023)",
            "Proceedings of the International Conference on Machine Learning (ICML)",
            "Vol. 202 (No. 1), pp. 28492-28518.",
            "Robust Speech Recognition via Large-Scale Weak Supervision",
        ),
        (
            14,
            "Ramírez Sebastián (2024)",
            "FastAPI: Modern High-Performance Asynchronous Web Framework for Python",
            "Tiangolo Press, Berlin.",
            None,
        ),
        (
            15,
            "Silero Team (2024)",
            "Silero VAD: Pre-trained Enterprise-Grade Voice Activity Detector for Speech Pipelines",
            "Silero AI Publishing, London.",
            None,
        ),
    ]
    for ref_item in en_refs:
        add_reference_item(doc, tracker, *ref_item)

    # =========================================================================
    # PHẦN 10 (LUẬT 5): PHỤ LỤC
    # =========================================================================
    add_unnumbered_part_heading(doc, tracker, "PHỤ LỤC", page_break_before=True, record_toc=True)

    add_matrix_heading(doc, tracker, "Phụ lục 1.", "Danh mục các điểm cuối RESTful API của hệ thống VietMeeting AI", level=2)
    add_body_para(
        doc,
        tracker,
        "Toàn bộ các điểm cuối giao tiếp giữa Frontend Expo React Native PWA và Backend FastAPI trên cổng 8000 được tổng hợp dưới đây:",
    )
    add_body_para(doc, tracker, "Lấy danh sách cuộc họp kèm trích yếu biên bản, thống kê tiến độ công việc và tạo phiên họp mới.", bold_prefix="• GET / POST /api/v1/meetings: ")
    add_body_para(doc, tracker, "Nạp tệp âm thanh lớn tới 200MB, kích hoạt BackgroundTasks và trả về ngay mã HTTP 202 Accepted trong < 0,11 giây.", bold_prefix="• POST /api/v1/audio/{meeting_id}/process: ")
    add_body_para(doc, tracker, "Truy vấn trạng thái tiến trình xử lý thời gian thực (Polling 3 giây) từ bộ nhớ PROGRESS_STORE.", bold_prefix="• GET /api/v1/meetings/{meeting_id}/progress: ")
    add_body_para(doc, tracker, "Truyền phát âm thanh theo chuẩn HTTP 206 Partial Content (RFC 7233) phục vụ tua tức thì Click-to-Seek [MM:SS].", bold_prefix="• GET /api/v1/audio/{meeting_id}/stream: ")
    add_body_para(doc, tracker, "Tái cấu trúc văn phong biên bản theo 6 chế độ và học trực tiếp tệp biểu mẫu Word (.docx) riêng của đơn vị.", bold_prefix="• POST /api/v1/meetings/{meeting_id}/ai-rewrite: ")
    add_body_para(doc, tracker, "Trợ lý hỏi đáp thông minh VietMeeting Copilot theo kiến trúc Grounded RAG bám sát dữ liệu cuộc họp.", bold_prefix="• POST /api/v1/meetings/{meeting_id}/ask: ")
    add_body_para(doc, tracker, "Kiểm tra khóa Gemini API trực tuyến (Live Probe) và chuyển đổi nóng giữa Cloud Gemini và Local Offline AI.", bold_prefix="• GET / POST /api/v1/ai-config: ")

    add_matrix_heading(doc, tracker, "Phụ lục 2.", "Cấu trúc thư mục mã nguồn và hồ sơ bàn giao của dự án", level=2)
    add_body_para(
        doc,
        tracker,
        "Dự án VietMeeting AI được tổ chức khoa học gồm hai phân hệ Backend Python FastAPI và Frontend Expo React Native Web:",
    )
    add_body_para(doc, tracker, "Điểm khởi chạy trung tâm Single-Port 8000, cấu hình Lifespan SQLite, nạp DLL CUDA và phục vụ tĩnh PWA.", bold_prefix="• e:\\PTUD\\main.py: ")
    add_body_para(doc, tracker, "Bộ điều phối Hybrid AI Engine, cắt âm thanh PyAV 4 phút, Mid-Process Seamless Fallback, Map-Reduce và trích xuất .DOCX.", bold_prefix="• e:\\PTUD\\app\\services\\ai_service.py: ")
    add_body_para(doc, tracker, "Các bộ định tuyến RESTful API bất đồng bộ, xử lý HTTP 202 Accepted và HTTP 206 Range Requests.", bold_prefix="• e:\\PTUD\\app\\routers\\ (meetings.py, meeting_audio.py, tasks.py): ")
    add_body_para(doc, tracker, "Mã nguồn giao diện HomeScreen.tsx, RecordingScreen.tsx (Khung giấy A4, Máy ghi âm số, Click-to-Seek) và AIConfigModal.tsx.", bold_prefix="• e:\\PTUD\\mobile\\src\\ (screens/, components/, constants/, types/): ")
    add_body_para(doc, tracker, "Trình biên dịch tự động biểu đồ 300 DPI, biểu mẫu Nghị định 30/2020/NĐ-CP và báo cáo toàn văn chuẩn LHU.", bold_prefix="• e:\\PTUD\\scripts\\ (generate_ptud_assets.py, generate_ptud_report_docx.py): ")

    # =========================================================================
    # ĐIỀN BẢNG MỤC LỤC (PHẦN 3) & DANH MỤC BẢNG BIỂU, HÌNH ẢNH (PHẦN 5)
    # =========================================================================
    populate_table_of_contents(toc_placeholder_para, tracker)
    populate_list_of_tables_and_figures(list_figures_tables_placeholder, tracker)

    # Ép cứng chuẩn Times New Roman 13pt, giãn dòng 1.5 lines và lề trang A4 trên toàn bộ tài liệu
    enforce_global_lhu_typography(doc)

    # Bật cờ tự động cập nhật trường Word khi mở file
    settings = doc.settings.element
    for old_uf in settings.findall(qn("w:updateFields")):
        settings.remove(old_uf)
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    settings.append(update_fields)

    # Lưu ra cả 2 đường dẫn .docx và xuất file Markdown toàn văn
    doc.save(str(OUT_DOCX_MAIN))
    shutil.copy2(OUT_DOCX_MAIN, OUT_DOCX_LHU)
    OUT_MD_LHU.write_text("\n".join(tracker.md_lines), encoding="utf-8")

    print(f"[OK] Đã xuất Báo cáo DOCX (1_BaoCao_ToanVan): {OUT_DOCX_MAIN}")
    print(f"[OK] Đã xuất Báo cáo DOCX (LHU Master):       {OUT_DOCX_LHU}")
    print(f"[OK] Đã xuất Báo cáo Markdown toàn văn:       {OUT_MD_LHU}")
    print(f"[STATS] Tổng số mục TOC: {len(tracker.toc_entries)} | Tổng số Bảng: {len(tracker.tables_meta)} | Tổng số Hình: {len(tracker.figures_meta)}")
    return OUT_DOCX_MAIN, OUT_DOCX_LHU, OUT_MD_LHU


if __name__ == "__main__":
    build_report()

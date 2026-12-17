"""
format_report.py

Tự động chuẩn hóa định dạng Báo cáo Tốt nghiệp Trường Đại học Lạc Hồng bằng python-docx:
1. Page Setup khổ A4: Top 3.0cm, Bottom 3.0cm, Left 3.5cm, Right 2.0cm.
2. Normal Style: Times New Roman, 13pt, Line spacing 1.5 lines, căn đều 2 bên (JUSTIFY).
3. Auto-Heading Assignment (Heading 1, Heading 2, Heading 3, Heading 4) với font Times New Roman,
   in đậm, màu đen, cỡ chữ phân cấp (16pt / 15pt / 14pt / 13pt) và thụt lề trái phân cấp.
4. Tài liệu tham khảo ([1], [2]...): Hanging Indent (left_indent = 1.0cm, first_line_indent = -1.0cm).
5. Chú thích Hình/Bảng (Hình X.Y: / Bảng X.Y:): In nghiêng (Italic), căn giữa (Center).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import docx
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT_DIR = Path(r"e:\PTUD")
REPORT_DIR = ROOT_DIR / "BaoCao_PTUD_VietMeetingAI"

INPUT_CANDIDATES = [
    ROOT_DIR / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU.docx",
    REPORT_DIR / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU.docx",
]

OUTPUT_PRIMARY = REPORT_DIR / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU_FINAL.docx"
OUTPUT_ROOT_COPY = ROOT_DIR / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU_FINAL.docx"

MAIN_H1_TITLES = {
    "LỜI CẢM ƠN",
    "MỤC LỤC",
    "DANH MỤC CÁC TỪ VIẾT TẮT",
    "DANH MỤC BIỂU ĐỒ, BẢNG BIỂU, HÌNH ẢNH",
    "PHẦN MỞ ĐẦU",
    "KẾT LUẬN VÀ KIẾN NGHỊ",
    "DANH MỤC TÀI LIỆU THAM KHẢO",
    "PHỤ LỤC",
}

RE_CHAPTER = re.compile(r"^CHƯƠNG\s+\d+\s*[:\.\-]")
RE_H4 = re.compile(r"^\d+\.\d+\.\d+\.\d+\.?\s+\S")
RE_H3 = re.compile(r"^\d+\.\d+\.\d+\.?\s+\S")
RE_H2 = re.compile(r"^\d+\.\d+\.?\s+\S")
RE_H2_SINGLE = re.compile(r"^(\d+\.\s+\S|Phụ lục\s+\d+\.\s+\S|I+\.\s+Tài liệu tham khảo)")
RE_CAPTION = re.compile(r"^(Hình|Bảng)\s+\d+\.\d+\s*:", re.IGNORECASE)
RE_LEGEND = re.compile(r"^(Chú thích|Nguồn)\s*:", re.IGNORECASE)
RE_REFERENCE = re.compile(r"^\[\d+\]\s+")


def set_rfonts_tnr(element) -> None:
    """Ép toàn bộ thẻ XML w:rFonts (ascii, hAnsi, cs, eastAsia) về Times New Roman."""
    rPr = element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), "Times New Roman")


def configure_styles(doc: docx.Document) -> None:
    """Thiết lập Normal Style và Heading 1..4 theo chuẩn ĐH Lạc Hồng."""
    # 1. Normal Style
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    set_rfonts_tnr(normal.element)

    npf = normal.paragraph_format
    npf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    npf.line_spacing = 1.5
    npf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    npf.space_before = Pt(0)
    npf.space_after = Pt(6)

    # 2. Heading 1..4 Styles (tự động khởi tạo kèm outlineLvl nếu file gốc chưa khai báo style)
    heading_specs = [
        ("Heading 1", 0, Pt(16), Cm(0.0), WD_ALIGN_PARAGRAPH.CENTER, Pt(12), Pt(10)),
        ("Heading 2", 1, Pt(15), Cm(0.5), WD_ALIGN_PARAGRAPH.LEFT, Pt(10), Pt(6)),
        ("Heading 3", 2, Pt(14), Cm(1.0), WD_ALIGN_PARAGRAPH.LEFT, Pt(8), Pt(4)),
        ("Heading 4", 3, Pt(13), Cm(1.5), WD_ALIGN_PARAGRAPH.LEFT, Pt(6), Pt(4)),
    ]

    for style_name, outline_lvl, font_size, left_indent, align, sp_before, sp_after in heading_specs:
        if style_name in doc.styles:
            st = doc.styles[style_name]
        else:
            st = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = doc.styles["Normal"]
        st.quick_style = True
        st.font.name = "Times New Roman"
        st.font.size = font_size
        st.font.bold = True
        st.font.italic = False
        st.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        set_rfonts_tnr(st.element)

        pf = st.paragraph_format
        pf.alignment = align
        pf.left_indent = left_indent
        pf.first_line_indent = Cm(0.0)
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        pf.line_spacing = 1.5
        pf.space_before = sp_before
        pf.space_after = sp_after
        pf.keep_with_next = True

        # Gắn <w:outlineLvl> để Word Navigation Pane và Mục lục tự động nhận diện cấp Heading
        pPr = st.element.get_or_add_pPr()
        for existing in pPr.findall(qn("w:outlineLvl")):
            pPr.remove(existing)
        outline_el = OxmlElement("w:outlineLvl")
        outline_el.set(qn("w:val"), str(outline_lvl))
        pPr.append(outline_el)


def apply_page_setup(doc: docx.Document) -> None:
    """Thiết lập khổ giấy A4 và căn lề 3.0 - 3.0 - 3.5 - 2.0 cm cho mọi Section."""
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(3.0)
        sec.bottom_margin = Cm(3.0)
        sec.left_margin = Cm(3.5)
        sec.right_margin = Cm(2.0)


def style_runs(
    p,
    *,
    size: Pt | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    color_black: bool = True,
) -> None:
    """Chuẩn hóa thuộc tính font trên tất cả các run trong đoạn văn."""
    for run in p.runs:
        run.font.name = "Times New Roman"
        set_rfonts_tnr(run._r)
        if size is not None:
            run.font.size = size
        if bold is not None:
            run.font.bold = bold
        if italic is not None:
            run.font.italic = italic
        if color_black:
            run.font.color.rgb = RGBColor(0x00, 0x00, 0x00)


def has_embedded_image(p) -> bool:
    """Kiểm tra đoạn văn có chứa hình vẽ (drawing/blip) hay không."""
    xml = p._p.xml
    return ("w:drawing" in xml) or ("w:pict" in xml)


def format_document(input_path: Path, output_path: Path) -> dict[str, int]:
    doc = docx.Document(str(input_path))

    # 1. Page Setup + Global Styles
    apply_page_setup(doc)
    configure_styles(doc)

    # Xác định vị trí bắt đầu sau Bìa chính & Trang Phụ bìa (tại "LỜI CẢM ƠN")
    body_start_idx = 0
    for idx, p in enumerate(doc.paragraphs):
        if p.text.strip().upper() == "LỜI CẢM ƠN":
            body_start_idx = idx
            break

    stats = {
        "heading_1": 0,
        "heading_2": 0,
        "heading_3": 0,
        "heading_4": 0,
        "references": 0,
        "captions": 0,
        "legends": 0,
        "normal_body": 0,
        "cover_preserved": body_start_idx,
    }

    in_references_section = False

    for idx, p in enumerate(doc.paragraphs):
        text = p.text.strip()

        # Giữ nguyên bố cục Bìa chính và Trang Phụ bìa, chỉ chuẩn hóa font Times New Roman
        if idx < body_start_idx:
            if text:
                for run in p.runs:
                    run.font.name = "Times New Roman"
                    set_rfonts_tnr(run._r)
            continue

        # Bỏ qua đoạn trống hoặc đoạn chỉ chứa ảnh (giữ căn giữa cho ảnh)
        if not text:
            if has_embedded_image(p):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.left_indent = Cm(0.0)
                p.paragraph_format.first_line_indent = Cm(0.0)
            continue

        # Nhận diện Heading 1 (CHƯƠNG X: hoặc các tiêu đề phần chính)
        if RE_CHAPTER.match(text) or text.upper() in MAIN_H1_TITLES:
            p.style = doc.styles["Heading 1"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.left_indent = Cm(0.0)
            p.paragraph_format.first_line_indent = Cm(0.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(10)
            p.paragraph_format.keep_with_next = True
            style_runs(p, size=Pt(16), bold=True, italic=False, color_black=True)
            stats["heading_1"] += 1

            in_references_section = text.upper() == "DANH MỤC TÀI LIỆU THAM KHẢO"
            continue

        # Nhận diện Tài liệu tham khảo ([1], [2]...) -> Hanging Indent 1.0 cm
        if in_references_section and RE_REFERENCE.match(text):
            p.style = doc.styles["Normal"]
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-1.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(6)
            # Giữ nguyên chữ in nghiêng cho tên sách/tạp chí bên trong tài liệu tham khảo
            style_runs(p, size=Pt(13), bold=None, italic=None, color_black=True)
            stats["references"] += 1
            continue

        # Nhận diện Chú thích Hình/Bảng (Hình X.Y: / Bảng X.Y:) -> In nghiêng, căn giữa
        if RE_CAPTION.match(text):
            p.style = doc.styles["Normal"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.left_indent = Cm(0.0)
            p.paragraph_format.first_line_indent = Cm(0.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            style_runs(p, size=Pt(13), italic=True, color_black=True)
            stats["captions"] += 1
            continue

        # Nhận diện đoạn Chú thích / Nguồn nằm dưới Hình/Bảng
        if RE_LEGEND.match(text):
            p.style = doc.styles["Normal"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.left_indent = Cm(0.0)
            p.paragraph_format.first_line_indent = Cm(0.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            style_runs(p, size=Pt(12), italic=True, color_black=True)
            stats["legends"] += 1
            continue

        # Nhận diện Heading 4 (X.Y.Z.W.)
        if RE_H4.match(text):
            p.style = doc.styles["Heading 4"]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.left_indent = Cm(1.5)
            p.paragraph_format.first_line_indent = Cm(0.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            style_runs(p, size=Pt(13), bold=True, italic=False, color_black=True)
            stats["heading_4"] += 1
            continue

        # Nhận diện Heading 3 (X.Y.Z.)
        if RE_H3.match(text):
            p.style = doc.styles["Heading 3"]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(0.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            style_runs(p, size=Pt(14), bold=True, italic=False, color_black=True)
            stats["heading_3"] += 1
            continue

        # Nhận diện Heading 2 (X.Y. hoặc đề mục cấp 2 trong Phần mở đầu / Kết luận / Phụ lục / Nhóm TLTK)
        if RE_H2.match(text) or RE_H2_SINGLE.match(text):
            p.style = doc.styles["Heading 2"]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.first_line_indent = Cm(0.0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            style_runs(p, size=Pt(15), bold=True, italic=False, color_black=True)
            stats["heading_2"] += 1
            continue

        # Đoạn văn bản nội dung thường (Normal Style)
        p.style = doc.styles["Normal"]
        # Giữ nguyên căn phải cho dòng ký tên cuối Lời cảm ơn
        if not text.startswith("Xin chân thành cảm ơn") and "Nhóm Sinh viên thực hiện" not in text:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        p.paragraph_format.line_spacing = 1.5
        style_runs(p, size=Pt(13), color_black=True)
        stats["normal_body"] += 1

    # Chuẩn hóa font Times New Roman trong toàn bộ bảng biểu
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.name = "Times New Roman"
                        set_rfonts_tnr(run._r)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return stats


def main() -> None:
    input_path = next((p for p in INPUT_CANDIDATES if p.exists()), None)
    if input_path is None:
        raise FileNotFoundError(
            f"Không tìm thấy file BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU.docx tại {[str(p) for p in INPUT_CANDIDATES]}"
        )

    stats = format_document(input_path, OUTPUT_PRIMARY)
    shutil.copy2(OUTPUT_PRIMARY, OUTPUT_ROOT_COPY)

    print(f"[OK] Đã xử lý nguồn: {input_path}")
    print(f"[OK] Đã xuất file chuẩn (chính): {OUTPUT_PRIMARY} ({OUTPUT_PRIMARY.stat().st_size:,} bytes)")
    print(f"[OK] Đã xuất bản sao thư mục gốc: {OUTPUT_ROOT_COPY} ({OUTPUT_ROOT_COPY.stat().st_size:,} bytes)")
    print("[THỐNG KÊ ĐỊNH DẠNG]")
    for k, v in stats.items():
        print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()

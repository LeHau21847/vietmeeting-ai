"""
scripts/build_lhu_defense_slides.py

Sinh bộ Slide thuyết trình Bảo vệ Tốt nghiệp / Đồ án PTUD (14 slides)
cho hệ thống VietMeeting AI — phong cách tối giản, ít chữ, thoáng mắt (Human-Crafted).
Tuân thủ 100%:
  1. Cấu trúc chuẩn: e:\\PTUD\\Mẫu báo cáo PTUD\\Cấu Trúc Slide Báo Cáo Tốt Nghiệp Chuẩn.pptx
  2. Giao diện Master LHU: e:\\PTUD\\Mẫu báo cáo PTUD\\Template-slides-bao-cao.pptx

Đầu ra:
  1. e:\\PTUD\\BaoCao_PTUD_VietMeetingAI\\2_Slide_ThuyetTrinh\\Slide_BaoCao_TotNghiep_VietMeetingAI_LHU_Chuan.pptx
  2. e:\\PTUD\\Slide_BaoCao_TotNghiep_VietMeetingAI_LHU_Chuan.pptx
"""

from __future__ import annotations

import shutil
from pathlib import Path
from PIL import Image

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

# =============================================================================
# ĐƯỜNG DẪN TÀI NGUYÊN & ĐẦU RA
# =============================================================================
ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PPTX = ROOT_DIR / "Mẫu báo cáo PTUD" / "Template-slides-bao-cao.pptx"
DIR_MODELS = ROOT_DIR / "BaoCao_PTUD_VietMeetingAI" / "3_MoHinh_BieuMau_KetQua" / "SoDo_MoHinh_HeThong"

OUT_PRIMARY = (
    ROOT_DIR
    / "BaoCao_PTUD_VietMeetingAI"
    / "2_Slide_ThuyetTrinh"
    / "Slide_BaoCao_TotNghiep_VietMeetingAI_LHU_Chuan.pptx"
)
OUT_ROOT_COPY = ROOT_DIR / "Slide_BaoCao_TotNghiep_VietMeetingAI_LHU_Chuan.pptx"

# =============================================================================
# BẢNG MÀU TỐI GIẢN CHUẨN ĐH LẠC HỒNG (3 MÀU CHỦ ĐẠO + TRẠNG THÁI NHẸ)
# =============================================================================
C_NAVY = RGBColor(30, 58, 138)          # #1E3A8A — Xanh LHU chủ đạo
C_BLUE_SOFT = RGBColor(37, 99, 235)     # #2563EB — Xanh nhấn nhẹ
C_GOLD = RGBColor(245, 167, 0)          # #F5A700 — Vàng LHU (accent1)
C_GOLD_DARK = RGBColor(180, 83, 9)      # #B45309 — Vàng đậm dễ đọc trên nền trắng
C_GREEN = RGBColor(5, 122, 85)          # #057A55 — Xanh lá trầm (chỉ số đạt)
C_RED = RGBColor(185, 28, 28)           # #B91C1C — Đỏ trầm (hạn chế)

C_TEXT = RGBColor(15, 23, 42)           # #0F172A — Chữ chính
C_SUB = RGBColor(71, 85, 105)           # #475569 — Chữ phụ
C_LINE = RGBColor(203, 213, 225)        # #CBD5E1 — Đường kẻ mảnh
C_BG_TINT = RGBColor(248, 250, 252)     # #F8FAFC — Nền xám rất nhạt
C_BG_BLUE = RGBColor(239, 246, 255)     # #EFF6FF — Nền xanh rất nhạt
C_BG_GOLD = RGBColor(255, 251, 235)     # #FFFBEB — Nền vàng rất nhạt
C_WHITE = RGBColor(255, 255, 255)

FONT_MAIN = "Arial"
TOTAL_SLIDES = 14
FOOTER_TEXT = "VietMeeting AI  |  Khoa Công nghệ Thông tin – Trường Đại học Lạc Hồng  |  Lớp 23CT112 (2026)"


# =============================================================================
# HÀM TIỆN ÍCH
# =============================================================================
def clear_existing_slides(prs: Presentation) -> None:
    sldIdLst = prs.slides._sldIdLst
    for sldId in list(sldIdLst):
        prs.part.drop_rel(sldId.rId)
        sldIdLst.remove(sldId)


def prepare_cropped_asset(src_name: str, dst_name: str, crop_box: tuple[int, int, int, int]) -> Path:
    src = DIR_MODELS / src_name
    dst = DIR_MODELS / dst_name
    with Image.open(src) as im:
        im.crop(crop_box).save(dst, "PNG", optimize=True)
    return dst


def set_notes(slide, text: str) -> None:
    tf = slide.notes_slide.notes_text_frame
    tf.clear()
    tf.text = text.strip()


def remove_placeholder(slide, idx: int) -> None:
    for ph in list(slide.placeholders):
        if ph.placeholder_format.idx == idx:
            sp = ph._element
            sp.getparent().remove(sp)
            return


def set_placeholder_text(
    slide,
    idx: int,
    text: str,
    *,
    font_size: float = 20,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    align=PP_ALIGN.LEFT,
    line_spacing: float = 1.2,
) -> None:
    for ph in slide.placeholders:
        if ph.placeholder_format.idx == idx:
            tf = ph.text_frame
            tf.clear()
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf.margin_top = tf.margin_bottom = 0
            for i, line in enumerate(text.split("\n")):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.alignment = align
                p.line_spacing = line_spacing
                r = p.add_run()
                r.text = line
                r.font.name = FONT_MAIN
                r.font.size = Pt(font_size)
                r.font.bold = bold
                r.font.color.rgb = color
            return


def add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill: RGBColor,
    border: RGBColor | None = None,
    border_pt: float = 0.75,
):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    return sh


def add_round_box(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill: RGBColor = C_WHITE,
    border: RGBColor | None = C_LINE,
    border_pt: float = 0.75,
    radius: float = 0.04,
):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    if sh.adjustments and len(sh.adjustments) > 0:
        sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    return sh


def add_oval(slide, left: float, top: float, size: float, fill: RGBColor, text: str, text_color: RGBColor = C_WHITE, font_size: float = 14):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(left), Inches(top), Inches(size), Inches(size))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    tf = sh.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = FONT_MAIN
    r.font.size = Pt(font_size)
    r.font.bold = True
    r.font.color.rgb = text_color
    return sh


def add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    font_size: float = 14,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = C_TEXT,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    line_spacing: float = 1.2,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = color
    return tb


def add_clean_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    lines: list[str],
    *,
    font_size: float = 15.0,
    color: RGBColor = C_TEXT,
    space_after: float = 12.0,
    line_spacing: float = 1.25,
    prefix: str = "–  ",
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, text in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = f"{prefix}{text}"
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_size)
        r.font.color.rgb = color
    return tb


def add_picture_fit(
    slide,
    img_path: Path,
    left: float,
    top: float,
    max_w: float,
    max_h: float,
    *,
    border: bool = True,
) -> tuple[float, float, float, float]:
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    if ratio > max_w / max_h:
        w = max_w
        h = max_w / ratio
    else:
        h = max_h
        w = max_h * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    if border:
        add_round_box(slide, x - 0.04, y - 0.04, w + 0.08, h + 0.08, fill=C_WHITE, border=C_LINE, border_pt=0.75, radius=0.015)
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w))
    return x, y, w, h


def add_arrow_right(slide, left: float, top: float, width: float = 0.28, height: float = 0.16, color: RGBColor = C_NAVY) -> None:
    arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(left), Inches(top), Inches(width), Inches(height))
    arr.fill.solid()
    arr.fill.fore_color.rgb = color
    arr.line.fill.background()


def add_arrow_down(slide, left: float, top: float, width: float = 0.16, height: float = 0.22, color: RGBColor = C_GOLD_DARK) -> None:
    arr = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(left), Inches(top), Inches(width), Inches(height))
    arr.fill.solid()
    arr.fill.fore_color.rgb = color
    arr.line.fill.background()


def add_styled_table(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    *,
    font_size: float = 12.0,
    header_size: float = 12.0,
    highlight_col: int | None = None,
    highlight_last_row: bool = False,
) -> None:
    tbl_shape = slide.shapes.add_table(
        len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tbl = tbl_shape.table
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)

    for ci, htext in enumerate(headers):
        cell = tbl.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_NAVY if ci != highlight_col else C_BLUE_SOFT
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.10)
        cell.margin_right = Inches(0.10)
        cell.margin_top = Inches(0.05)
        cell.margin_bottom = Inches(0.05)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = htext
        r.font.name = FONT_MAIN
        r.font.size = Pt(header_size)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for ri, rdata in enumerate(rows):
        is_last = highlight_last_row and (ri == len(rows) - 1)
        row_bg = C_BG_BLUE if is_last else (C_WHITE if ri % 2 == 0 else C_BG_TINT)
        for ci, val in enumerate(rdata):
            cell = tbl.cell(ri + 1, ci)
            cell.fill.solid()
            if highlight_col is not None and ci == highlight_col:
                cell.fill.fore_color.rgb = C_BG_BLUE
            else:
                cell.fill.fore_color.rgb = row_bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.10)
            cell.margin_right = Inches(0.10)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.05)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_size)
            r.font.bold = is_last or ci == 0 or (highlight_col is not None and ci == highlight_col)
            is_pos = (highlight_col is None) or (ci == highlight_col)
            if is_pos and ("Đạt" in val or "100%" in val or "98,4%" in val):
                r.font.color.rgb = C_GREEN
            elif highlight_col is not None and ci == highlight_col:
                r.font.color.rgb = C_NAVY
            elif highlight_col is not None and ci > 0 and ("Không" in val or "Hủy" in val or "Chỉ" in val or "Sai" in val):
                r.font.color.rgb = C_RED
            else:
                r.font.color.rgb = C_TEXT


def add_lhu_slide(
    prs: Presentation,
    kicker: str,
    title: str,
    slide_num: int,
    *,
    show_header: bool = True,
):
    """Slide sạch trên Layout [12]: 'BLANK' giữ nguyên Master LHU, logo và sóng đáy."""
    slide = prs.slides.add_slide(prs.slide_layouts[12])
    remove_placeholder(slide, 12)

    add_textbox(
        slide,
        11.35,
        7.08,
        1.48,
        0.32,
        f"{slide_num} / {TOTAL_SLIDES}",
        font_size=12,
        bold=True,
        color=C_WHITE,
        align=PP_ALIGN.RIGHT,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(
        slide,
        0.50,
        7.12,
        9.80,
        0.28,
        FOOTER_TEXT,
        font_size=10,
        color=C_WHITE,
        valign=MSO_ANCHOR.MIDDLE,
    )

    if show_header:
        add_textbox(
            slide,
            2.86,
            0.14,
            8.34,
            0.24,
            kicker,
            font_size=10.5,
            bold=True,
            color=C_GOLD_DARK,
            valign=MSO_ANCHOR.MIDDLE,
        )
        add_textbox(
            slide,
            2.86,
            0.39,
            8.34,
            0.46,
            title,
            font_size=21,
            bold=True,
            color=C_NAVY,
            valign=MSO_ANCHOR.MIDDLE,
        )
        add_rect(slide, 0.50, 0.96, 1.35, 0.03, fill=C_GOLD)
        add_rect(slide, 1.85, 0.96, 10.95, 0.012, fill=C_LINE)

    return slide


# =============================================================================
# 14 SLIDE CHUẨN LHU — ÍT CHỮ, THOÁNG MẮT, TỰ NHIÊN NHƯ NGƯỜI THIẾT KẾ
# =============================================================================
def build_presentation() -> None:
    crop_sequence = prepare_cropped_asset(
        "fig_3_4_sequence_async.png", "slide_crop_sequence_async.png", (20, 96, 1780, 992)
    )
    crop_homescreen = prepare_cropped_asset(
        "fig_3_6_ui_homescreen.png", "slide_crop_ui_homescreen.png", (20, 96, 1780, 992)
    )

    prs = Presentation(str(TEMPLATE_PPTX))
    clear_existing_slides(prs)

    # =========================================================================
    # SLIDE 1: TRANG BÌA (LAYOUT 0: TITLE) — PHẦN 1 (1/2)
    # =========================================================================
    s1 = prs.slides.add_slide(prs.slide_layouts[0])

    add_textbox(
        s1,
        2.85,
        0.24,
        8.35,
        0.32,
        "TRƯỜNG ĐẠI HỌC LẠC HỒNG  •  KHOA CÔNG NGHỆ THÔNG TIN",
        font_size=13,
        bold=True,
        color=C_NAVY,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(
        s1,
        2.85,
        0.56,
        8.35,
        0.26,
        "BÁO CÁO TỐT NGHIỆP  /  ĐỒ ÁN PHÁT TRIỂN ỨNG DỤNG",
        font_size=11,
        bold=True,
        color=C_SUB,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )

    for ph in s1.placeholders:
        if ph.placeholder_format.idx == 0:
            ph.left = Inches(1.05)
            ph.top = Inches(1.38)
            ph.width = Inches(11.23)
            ph.height = Inches(1.95)
        elif ph.placeholder_format.idx == 1:
            ph.left = Inches(2.70)
            ph.top = Inches(3.52)
            ph.width = Inches(7.93)
            ph.height = Inches(0.56)

    set_placeholder_text(
        s1,
        0,
        "XÂY DỰNG ỨNG DỤNG TẠO VÀ QUẢN LÝ BIÊN BẢN\nCUỘC HỌP TỰ ĐỘNG ỨNG DỤNG MÔ HÌNH NGÔN NGỮ LỚN",
        font_size=26.5,
        bold=True,
        color=C_NAVY,
        align=PP_ALIGN.CENTER,
        line_spacing=1.28,
    )
    set_placeholder_text(
        s1,
        1,
        "AI Online & Offline  •  Chuẩn Nghị định 30/2020/NĐ-CP",
        font_size=15,
        bold=True,
        color=C_TEXT,
        align=PP_ALIGN.CENTER,
        line_spacing=1.0,
    )

    add_rect(s1, 2.25, 4.46, 8.83, 0.015, fill=C_LINE)
    add_rect(s1, 6.95, 4.68, 0.015, 1.12, fill=C_LINE)

    add_textbox(s1, 2.25, 4.64, 4.50, 0.26, "SINH VIÊN THỰC HIỆN (23CT112)", font_size=10.5, bold=True, color=C_GOLD_DARK)
    add_textbox(
        s1,
        2.25,
        4.96,
        4.50,
        0.88,
        "Lê Trọng Phúc Hậu  –  123000926\nLê Trần Tiến Luật  –  123001237",
        font_size=14,
        bold=True,
        color=C_TEXT,
        line_spacing=1.45,
    )

    add_textbox(s1, 7.22, 4.64, 3.85, 0.26, "GIẢNG VIÊN HƯỚNG DẪN", font_size=10.5, bold=True, color=C_GOLD_DARK)
    add_textbox(
        s1,
        7.22,
        4.96,
        3.85,
        0.88,
        "ThS. Hồ Ngọc Hoàng Long\nĐồng Nai, 2026",
        font_size=14,
        bold=True,
        color=C_TEXT,
        line_spacing=1.45,
    )

    add_textbox(
        s1,
        0.50,
        7.12,
        12.33,
        0.28,
        "Khoa Công nghệ Thông tin  •  Trường Đại học Lạc Hồng",
        font_size=10.5,
        bold=True,
        color=C_WHITE,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    set_notes(
        s1,
        "Kính chào Quý Thầy Cô trong Hội đồng chấm báo cáo. Nhóm chúng em gồm Lê Trọng Phúc Hậu (nhóm trưởng, 123000926) "
        "và Lê Trần Tiến Luật (123001237), lớp 23CT112, dưới sự hướng dẫn của ThS. Hồ Ngọc Hoàng Long. Hôm nay nhóm xin "
        "trình bày đề tài: Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn (VietMeeting AI), "
        "hoạt động kết hợp cả trực tuyến lẫn ngoại tuyến và xuất văn bản đúng thể thức Nghị định 30/2020/NĐ-CP.",
    )

    # =========================================================================
    # SLIDE 2: ĐẶT VẤN ĐỀ, MỤC TIÊU & PHẠM VI — PHẦN 1 (2/2)
    # =========================================================================
    s2 = add_lhu_slide(prs, "PHẦN 1 — GIỚI THIỆU", "Đặt Vấn Đề, Mục Tiêu & Phạm Vi", 2)

    stats_s2 = [
        ("3,5 – 5 giờ", "Soạn thủ công họp 60 phút", C_RED),
        ("~1,5 phút", "Hoàn tất với VietMeeting AI", C_GREEN),
        ("Tiết kiệm 99%", "Thời gian hậu kỳ văn thư", C_NAVY),
    ]
    for idx, (val, lbl, col) in enumerate(stats_s2):
        sx = 0.70 + idx * 4.05
        add_textbox(s2, sx, 1.24, 3.65, 0.56, val, font_size=29, bold=True, color=col)
        add_textbox(s2, sx, 1.84, 3.65, 0.34, lbl, font_size=13, color=C_SUB)
        if idx < 2:
            add_rect(s2, sx + 3.82, 1.30, 0.012, 0.86, fill=C_LINE)

    add_rect(s2, 0.50, 2.40, 12.30, 0.012, fill=C_LINE)

    add_textbox(s2, 0.60, 2.66, 5.60, 0.36, "Thực trạng", font_size=16, bold=True, color=C_NAVY)
    add_clean_bullets(
        s2,
        0.60,
        3.14,
        5.65,
        2.00,
        [
            "Gỡ băng thủ công chậm, dễ sót số liệu",
            "Công cụ ngoại phụ thuộc mạng, sai tiếng Việt",
            "Thiếu mẫu Nghị định 30 & biểu mẫu .DOCX",
        ],
        font_size=15.0,
        space_after=14,
    )

    add_rect(s2, 6.52, 2.68, 0.012, 2.38, fill=C_LINE)

    add_textbox(s2, 6.82, 2.66, 5.80, 0.36, "Mục tiêu", font_size=16, bold=True, color=C_NAVY)
    add_clean_bullets(
        s2,
        6.82,
        3.14,
        5.85,
        2.00,
        [
            "Xử lý tệp 50–120 phút không lỗi Timeout",
            "Tự chuyển Offline <= 2,5s khi mất mạng",
            "Lập biên bản NĐ30 & học mẫu Word riêng",
        ],
        font_size=15.0,
        space_after=14,
    )

    add_rect(s2, 0.50, 5.42, 0.06, 0.44, fill=C_GOLD)
    add_textbox(
        s2,
        0.70,
        5.42,
        10.45,
        0.44,
        "Phạm vi: Cuộc họp tiếng Việt (thu trực tiếp / tệp <= 200MB) cho Thư ký, Chủ tọa, Thành viên.",
        font_size=13.5,
        bold=True,
        color=C_SUB,
        valign=MSO_ANCHOR.MIDDLE,
    )
    set_notes(
        s2,
        "Qua khảo sát thực tế, một cuộc họp 60 phút khiến thư ký mất từ 3,5 đến 5 giờ (210 đến 300 phút) để nghe lại băng, "
        "tốc ký và định dạng theo Nghị định 30/2020/NĐ-CP. Các phần mềm quốc tế như Otter.ai hay Fireflies lại phụ thuộc "
        "hoàn toàn Internet, hay nhận sai từ đồng âm hành chính tiếng Việt và không hỗ trợ thể thức văn bản Việt Nam. "
        "Vì vậy nhóm xây dựng VietMeeting AI với 3 mục tiêu: chống Timeout 100% cho tệp dài tới 200MB, tự chuyển sang chạy "
        "offline khi đứt mạng giữa chừng mà không mất dữ liệu, và tự động lập biên bản chuẩn Nghị định 30 kèm khả năng học biểu mẫu .DOCX riêng.",
    )

    # =========================================================================
    # SLIDE 3: SO SÁNH GIẢI PHÁP & PHÂN CÔNG — PHẦN 1–2
    # =========================================================================
    s3 = add_lhu_slide(prs, "PHẦN 1 — ĐỊNH VỊ", "So Sánh Hệ Thống & Phân Công Nhóm", 3)

    add_styled_table(
        s3,
        0.50,
        1.18,
        12.30,
        2.82,
        ["Tiêu chí", "Otter / Fireflies", "Meetily", "VietMeeting AI"],
        [
            ["Tiếng Việt", "Sai tên riêng, đồng âm", "Whisper gốc", "45+ luật sửa (98,4%)"],
            ["Chế độ AI", "Chỉ chạy Cloud", "Chỉ chạy Local", "Online & Offline"],
            ["Đứt mạng giữa chừng", "Hủy toàn bộ phiên", "Không hỗ trợ", "Chuyển Offline <= 2,5s"],
            ["NĐ30 & Mẫu .DOCX", "Không hỗ trợ", "Không hỗ trợ", "Chuẩn NĐ30 + .DOCX"],
            ["Đối soát & Xuất file", "Giới hạn bản free", "Chưa có khung A4", "Tua < 45ms + Xuất .doc"],
        ],
        [2.65, 3.00, 2.95, 3.70],
        font_size=12.5,
        header_size=13.0,
        highlight_col=3,
    )

    add_rect(s3, 0.50, 4.38, 0.06, 1.38, fill=C_NAVY)
    add_textbox(s3, 0.70, 4.36, 4.95, 0.30, "Lê Trọng Phúc Hậu (123000926) – Trưởng nhóm", font_size=13.5, bold=True, color=C_NAVY)
    add_clean_bullets(
        s3,
        0.70,
        4.74,
        4.95,
        1.02,
        ["Kiến trúc cổng 8000, FastAPI & SQLite", "Động cơ AI lai, PyAV 4p & học mẫu .DOCX"],
        font_size=13.5,
        space_after=8,
    )

    add_rect(s3, 5.95, 4.38, 0.06, 1.38, fill=C_GREEN)
    add_textbox(s3, 6.15, 4.36, 5.05, 0.30, "Lê Trần Tiến Luật (123001237) – Thành viên", font_size=13.5, bold=True, color=C_GREEN)
    add_clean_bullets(
        s3,
        6.15,
        4.74,
        5.05,
        1.02,
        ["Giao diện Web/Mobile, Khung A4 & Audio", "Chế độ Offline, kiểm thử 12 TC & báo cáo"],
        font_size=13.5,
        space_after=8,
    )
    set_notes(
        s3,
        "Bảng so sánh cho thấy các công cụ thương mại như Otter.ai hay Fireflies tuy tiện lợi cho tiếng Anh nhưng phụ thuộc "
        "hoàn toàn vào Cloud và không hiểu thể thức văn bản hành chính Việt Nam. Mã nguồn mở Meetily thì chỉ chạy cục bộ và "
        "chưa tối ưu tiếng Việt. VietMeeting AI giải quyết trọn vẹn 5 tiêu chí trên. Về phân công, em Hậu phụ trách kiến trúc, "
        "Backend FastAPI và toàn bộ thuật toán AI; bạn Luật phụ trách giao diện Expo React Native Web, khung giấy A4 chuẩn "
        "Nghị định 30, kiểm thử hộp đen 12 ca sử dụng và biên soạn báo cáo.",
    )

    # =========================================================================
    # SLIDE 4: CÔNG NGHỆ & PHƯƠNG PHÁP — PHẦN 2
    # =========================================================================
    s4 = add_lhu_slide(prs, "PHẦN 2 — CÔNG NGHỆ", "Công Nghệ Sử Dụng & Phương Pháp Thực Hiện", 4)

    tech_cols = [
        ("Giao diện", C_NAVY, ["Expo React Native Web", "TypeScript, Vector Icon", "Service Worker (36 tệp)"]),
        ("Backend", C_BLUE_SOFT, ["Python 3.12 & FastAPI", "HTTP 202 bất đồng bộ", "PyAV & python-docx"]),
        ("Lưu trữ", C_GOLD_DARK, ["SQLite & SQLAlchemy", "Lưu sau mỗi đoạn 4p", "Đệm tiến độ (< 1ms)"]),
        ("AI lai", C_GREEN, ["Gemini 2.5 Flash", "Faster-Whisper int8", "Silero VAD & Qwen2.5"]),
    ]
    cw4 = 2.86
    cg4 = 0.28
    for idx, (ttitle, tcol, titems) in enumerate(tech_cols):
        tx = 0.50 + idx * (cw4 + cg4)
        add_rect(s4, tx, 1.30, cw4, 0.05, fill=tcol)
        add_textbox(s4, tx, 1.48, cw4, 0.36, ttitle, font_size=16, bold=True, color=tcol)
        add_clean_bullets(s4, tx, 1.98, cw4, 2.15, titems, font_size=14.0, space_after=14)

    add_rect(s4, 0.50, 4.38, 12.30, 0.012, fill=C_LINE)

    methods = [
        ("1", "Khảo sát NĐ30"),
        ("2", "Thiết kế UML"),
        ("3", "Xây dựng hệ thống"),
        ("4", "Đo đạc 15–90p"),
    ]
    mw = 2.48
    mg = 0.29
    for idx, (num_m, mtitle) in enumerate(methods):
        mx = 0.50 + idx * (mw + mg)
        add_oval(s4, mx, 4.94, 0.42, C_NAVY if idx < 3 else C_GREEN, num_m, C_WHITE, 13)
        add_textbox(s4, mx + 0.52, 4.94, mw - 0.52, 0.42, mtitle, font_size=14, bold=True, color=C_TEXT, valign=MSO_ANCHOR.MIDDLE)
        if idx < 3:
            add_arrow_right(s4, mx + mw + 0.04, 5.07, 0.20, 0.14, C_GOLD)

    set_notes(
        s4,
        "Về công nghệ, nhóm chọn các nền tảng gọn nhẹ nhưng đạt hiệu năng thực tế cao: giao diện viết bằng Expo React Native Web "
        "kèm Service Worker tiền lưu đệm 36 tài nguyên tĩnh để nhấn F5 không cần mạng; Backend dùng FastAPI bất đồng bộ kết hợp "
        "PyAV cắt âm thanh và python-docx đọc biểu mẫu Word; CSDL SQLite Async đảm bảo lưu an toàn từng phân đoạn; "
        "và tầng AI kết hợp Gemini 2.5 Flash khi có mạng với Faster-Whisper int8, Silero VAD và Ollama Qwen2.5:1.5b khi offline. "
        "Phương pháp nghiên cứu đi từ khảo sát pháp lý, mô hình hóa UML đến lập trình thực nghiệm và đo đạc trên 3 bộ tệp 15, 52 và 90 phút.",
    )

    # =========================================================================
    # SLIDE 5: KIẾN TRÚC TỔNG THỂ (CỔNG 8000) — PHẦN 3 (1/4)
    # =========================================================================
    s5 = add_lhu_slide(prs, "PHẦN 3 — KIẾN TRÚC", "Kiến Trúc Tổng Thể Hợp Nhất Cổng 8000", 5)

    # Sơ đồ khối lớn, siêu sạch, chỉ từ khóa ngắn (y=[1.26..5.16])
    add_round_box(s5, 0.55, 1.28, 3.00, 1.72, fill=C_BG_BLUE, border=C_NAVY, border_pt=1.2, radius=0.06)
    add_textbox(s5, 0.72, 1.42, 2.66, 0.34, "1. Giao diện PWA", font_size=14.5, bold=True, color=C_NAVY)
    add_clean_bullets(s5, 0.72, 1.84, 2.66, 1.05, ["Ghi âm & Nạp tệp", "Khung A4 & Hỏi đáp", "Chạy được Offline"], font_size=13.0, space_after=6)

    add_round_box(s5, 0.55, 3.40, 3.00, 1.72, fill=C_BG_TINT, border=C_GREEN, border_pt=1.2, radius=0.06)
    add_textbox(s5, 0.72, 3.54, 2.66, 0.34, "2. Lưu trữ cục bộ", font_size=14.5, bold=True, color=C_GREEN)
    add_clean_bullets(s5, 0.72, 3.96, 2.66, 1.05, ["SQLite (3 bảng)", "Đệm tiến độ (RAM)", "Âm thanh HTTP 206"], font_size=13.0, space_after=6)

    add_textbox(s5, 3.60, 1.74, 0.88, 0.36, "HTTP 202\n3s / lần", font_size=10, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM)
    add_arrow_right(s5, 3.85, 2.16, 0.38, 0.16, C_NAVY)
    add_textbox(s5, 3.60, 3.88, 0.88, 0.36, "Lưu từng\nđoạn 4p", font_size=10, bold=True, color=C_GREEN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM)
    add_arrow_right(s5, 3.85, 4.30, 0.38, 0.16, C_GREEN)

    add_round_box(s5, 4.54, 1.28, 3.62, 3.84, fill=C_WHITE, border=C_NAVY, border_pt=1.5, radius=0.05)
    add_rect(s5, 4.54, 1.28, 3.62, 0.46, fill=C_NAVY)
    add_textbox(s5, 4.66, 1.32, 3.38, 0.38, "3. FastAPI (Cổng 8000)", font_size=14.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_clean_bullets(
        s5,
        4.76,
        1.96,
        3.18,
        3.00,
        [
            "Gộp API & Web (0 lỗi CORS)",
            "Xử lý nền bất đồng bộ",
            "PyAV cắt đoạn 4 phút",
            "Sửa lỗi đồng âm tiếng Việt",
            "Đọc mẫu Word (.DOCX)",
        ],
        font_size=13.5,
        space_after=13,
    )

    add_textbox(s5, 8.20, 1.74, 0.86, 0.36, "Online", font_size=10, bold=True, color=C_BLUE_SOFT, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM)
    add_arrow_right(s5, 8.44, 2.16, 0.38, 0.16, C_BLUE_SOFT)
    add_textbox(s5, 8.20, 3.88, 0.86, 0.36, "Offline", font_size=10, bold=True, color=C_GOLD_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM)
    add_arrow_right(s5, 8.44, 4.30, 0.38, 0.16, C_GOLD_DARK)

    add_round_box(s5, 9.12, 1.28, 3.66, 1.72, fill=C_BG_BLUE, border=C_BLUE_SOFT, border_pt=1.2, radius=0.06)
    add_textbox(s5, 9.30, 1.42, 3.30, 0.34, "4A. AI Đám mây", font_size=14.5, bold=True, color=C_BLUE_SOFT)
    add_clean_bullets(s5, 9.30, 1.84, 3.30, 1.05, ["Gemini 2.5 Flash (98,4%)", "Lập biên bản & giao việc"], font_size=13.0, space_after=8)

    add_arrow_down(s5, 10.86, 3.06, 0.18, 0.24, C_RED)
    add_textbox(s5, 11.12, 3.06, 1.66, 0.24, "Mất mạng <= 2,5s", font_size=10, bold=True, color=C_RED, valign=MSO_ANCHOR.MIDDLE)

    add_round_box(s5, 9.12, 3.40, 3.66, 1.72, fill=C_BG_GOLD, border=C_GOLD, border_pt=1.2, radius=0.06)
    add_textbox(s5, 9.30, 3.54, 3.30, 0.34, "4B. AI Nội bộ", font_size=14.5, bold=True, color=C_GOLD_DARK)
    add_clean_bullets(s5, 9.30, 3.96, 3.30, 1.05, ["Faster-Whisper + Silero VAD", "Ollama Qwen2.5 (100% Offline)"], font_size=13.0, space_after=8)

    add_textbox(
        s5,
        0.55,
        5.42,
        10.60,
        0.42,
        "Triển khai gọn trên 1 cổng duy nhất, bảo mật nội bộ và tự dự phòng khi mất mạng.",
        font_size=13.5,
        bold=True,
        color=C_SUB,
        valign=MSO_ANCHOR.MIDDLE,
    )
    set_notes(
        s5,
        "Hệ thống được thiết kế theo kiến trúc hợp nhất trên duy nhất cổng 8000: máy chủ FastAPI vừa cung cấp các RESTful API "
        "dưới đường dẫn /api/v1/*, vừa phát luồng âm thanh HTTP 206, vừa phục vụ trực tiếp giao diện Web PWA. Cách làm này "
        "loại bỏ hoàn toàn lỗi CORS và giúp triển khai rất dễ chỉ bằng một tập lệnh khởi chạy. Ở tầng AI, khi có mạng hệ thống "
        "gọi Gemini 2.5 Flash; nếu đứt mạng đột ngột sẽ tự chuyển sang Faster-Whisper và Ollama Qwen2.5 trong dưới 2,5 giây; "
        "và nếu ngay cả Ollama cũng tắt thì vẫn có tầng trích xuất dự phòng để không bao giờ báo lỗi 503.",
    )

    # =========================================================================
    # SLIDE 6: 12 USE CASES & CSDL ERD — PHẦN 3 (2/4)
    # =========================================================================
    s6 = add_lhu_slide(prs, "PHẦN 3 — THIẾT KẾ", "12 Ca Sử Dụng & Lược Đồ CSDL ERD", 6)

    add_textbox(s6, 0.55, 1.24, 5.65, 0.36, "3 Tác nhân  •  12 Use Cases", font_size=16, bold=True, color=C_NAVY)
    add_textbox(s6, 0.55, 1.62, 5.65, 0.28, "Thư ký / Chủ tọa  •  Thành viên  •  Hệ thống AI", font_size=12, bold=True, color=C_GOLD_DARK)

    uc_blocks = [
        ("UC01 – UC03: Quản lý & Ghi âm", "Tạo họp, lọc nhanh, ghi âm kèm ghi chú.", C_NAVY),
        ("UC04 – UC06: Xử lý AI & NĐ30", "Nạp 200MB, chuyển Offline, lập biên bản.", C_BLUE_SOFT),
        ("UC07 – UC12: Hậu kỳ & Hỏi đáp", "Học .DOCX, tua âm thanh, giao việc, xuất .doc.", C_GREEN),
    ]
    y_uc = 2.12
    for utitle, udesc, ucol in uc_blocks:
        add_rect(s6, 0.55, y_uc + 0.04, 0.06, 0.88, fill=ucol)
        add_textbox(s6, 0.76, y_uc, 5.40, 0.32, utitle, font_size=14.5, bold=True, color=ucol)
        add_textbox(s6, 0.76, y_uc + 0.36, 5.40, 0.56, udesc, font_size=13.5, color=C_TEXT)
        y_uc += 1.22

    add_rect(s6, 6.42, 1.24, 0.012, 4.56, fill=C_LINE)

    add_textbox(s6, 6.72, 1.24, 6.08, 0.36, "Lược đồ SQLite & Bộ nhớ tiến độ", font_size=16, bold=True, color=C_NAVY)

    erd_data = [
        ("users", C_NAVY, "PK id\nfull_name\nemail\nis_active"),
        ("meetings", C_BLUE_SOFT, "PK id\ntitle, status\naudio_url\nraw_transcript\nfinal_minutes"),
        ("tasks", C_GREEN, "PK id\nFK meeting_id\nFK assignee_id\ntitle, due_date"),
    ]
    ew = 1.72
    eg = 0.42
    for idx, (ename, ecol, efields) in enumerate(erd_data):
        ex = 6.72 + idx * (ew + eg)
        add_round_box(s6, ex, 1.76, ew, 1.98, fill=C_WHITE, border=ecol, border_pt=1.2, radius=0.05)
        add_rect(s6, ex, 1.76, ew, 0.34, fill=ecol)
        add_textbox(s6, ex, 1.78, ew, 0.30, ename, font_size=12.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s6, ex + 0.12, 2.20, ew - 0.24, 1.46, efields, font_size=11.5, color=C_TEXT, line_spacing=1.30)

    add_textbox(s6, 8.45, 2.58, 0.40, 0.30, "1:N", font_size=11, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)
    add_textbox(s6, 10.59, 2.58, 0.40, 0.30, "1:N", font_size=11, bold=True, color=C_GREEN, align=PP_ALIGN.CENTER)

    add_arrow_down(s6, 9.64, 3.80, 0.16, 0.22, C_GOLD_DARK)
    add_textbox(s6, 9.88, 3.78, 1.35, 0.26, "1:1 (RAM)", font_size=10.5, bold=True, color=C_GOLD_DARK)
    add_round_box(s6, 6.72, 4.08, 6.00, 0.98, fill=C_BG_GOLD, border=C_GOLD, border_pt=1.0, radius=0.06)
    add_textbox(s6, 6.90, 4.18, 5.64, 0.28, "PROGRESS_STORE (RAM)", font_size=12.5, bold=True, color=C_GOLD_DARK)
    add_textbox(s6, 6.90, 4.50, 5.64, 0.44, "Lưu %, lời thoại tạm & chế độ AI (< 1ms).", font_size=12.5, color=C_TEXT)

    set_notes(
        s6,
        "Hệ thống có 3 nhóm tác nhân và 12 ca sử dụng bao phủ trọn vòng đời cuộc họp: từ khởi tạo, thu âm, tải tệp 200MB, "
        "bóc băng tự chuyển offline, lập biên bản Nghị định 30 đến học biểu mẫu .DOCX riêng, tua âm thanh, quản lý công việc "
        "và hỏi đáp AI. Về cơ sở dữ liệu, SQLite gồm 3 bảng chuẩn hóa là users, meetings và tasks với ràng buộc ON DELETE CASCADE; "
        "trường raw_transcript được commit ngay sau từng đoạn 4 phút để chống mất dữ liệu, còn tiến độ phần trăm nằm trên RAM "
        "trong PROGRESS_STORE để giao diện hỏi mỗi 3 giây mà không làm chậm đĩa.",
    )

    # =========================================================================
    # SLIDE 7: XỬ LÝ BẤT ĐỒNG BỘ CHỐNG TIMEOUT — PHẦN 3 (3/4)
    # =========================================================================
    s7 = add_lhu_slide(prs, "PHẦN 3 — THUẬT TOÁN (1/2)", "Xử Lý Bất Đồng Bộ Chống Timeout", 7)

    add_picture_fit(s7, crop_sequence, 0.50, 1.18, 8.40, 4.76, border=True)

    add_textbox(s7, 9.18, 1.24, 3.60, 0.62, "0,07 giây", font_size=33, bold=True, color=C_NAVY)
    add_textbox(s7, 9.18, 1.88, 3.60, 0.44, "HTTP 202  •  0% Timeout\n(Tệp âm thanh tới 200MB)", font_size=13, bold=True, color=C_GREEN)

    add_rect(s7, 9.18, 2.50, 3.55, 0.015, fill=C_LINE)

    add_clean_bullets(
        s7,
        9.18,
        2.74,
        3.60,
        2.36,
        [
            "Đẩy xử lý nền ngay khi tải",
            "PyAV cắt đoạn 4 phút (16kHz)",
            "Khớp giờ: T = i × 240 + t",
            "Cập nhật tiến độ mỗi 3 giây",
        ],
        font_size=13.5,
        space_after=12,
    )
    set_notes(
        s7,
        "Với tệp ghi âm dài 50 đến 120 phút nặng hàng trăm MB, nếu xử lý đồng bộ thì trình duyệt chắc chắn bị ngắt kết nối "
        "Timeout sau 60 đến 100 giây. Nhóm giải quyết bằng cơ chế bất đồng bộ như sơ đồ bên trái: máy chủ lưu tệp, đẩy luồng "
        "AI vào BackgroundTasks và trả ngay mã HTTP 202 Accepted trong trung bình 0,07 giây. Thư viện PyAV chuẩn hóa âm thanh "
        "về 16kHz đơn kênh, cắt thành các đoạn 4 phút (~1,8MB), rồi cộng bù thời gian T = i * 240 + t để mọi mốc [MM:SS] khớp "
        "tuyệt đối khi người dùng nhấp nghe lại. Giao diện chỉ cần hỏi tiến độ mỗi 3 giây để hiển thị phần trăm và lời thoại đang bóc.",
    )

    # =========================================================================
    # SLIDE 8: CHUYỂN OFFLINE & TỔNG HỢP BIÊN BẢN — PHẦN 3 (4/4)
    # =========================================================================
    s8 = add_lhu_slide(prs, "PHẦN 3 — THUẬT TOÁN (2/2)", "Chuyển Offline Khi Mất Mạng & Tổng Hợp Biên Bản", 8)

    flow_s8 = [
        ("1", "Cắt đoạn 4 phút", "Chia tệp thành N đoạn", C_NAVY),
        ("2", "Lưu từng đoạn", "Ghi SQLite sau mỗi đoạn", C_BLUE_SOFT),
        ("3", "Mất mạng đoạn i", "Phát hiện <= 2,5 giây", C_GOLD_DARK),
        ("4", "Chạy tiếp Offline", "Whisper bóc từ đoạn i", C_GREEN),
    ]
    fw8 = 2.72
    fg8 = 0.44
    for idx, (fnum, fhead, fsub, fcol) in enumerate(flow_s8):
        fx = 0.55 + idx * (fw8 + fg8)
        add_oval(s8, fx + 1.06, 1.38, 0.58, fcol, fnum, C_WHITE, 16)
        add_textbox(s8, fx, 2.08, fw8, 0.34, fhead, font_size=14.5, bold=True, color=fcol, align=PP_ALIGN.CENTER)
        add_textbox(s8, fx, 2.46, fw8, 0.38, fsub, font_size=12.5, color=C_SUB, align=PP_ALIGN.CENTER)
        if idx < 3:
            add_arrow_right(s8, fx + fw8 + 0.08, 1.59, 0.28, 0.16, C_LINE)

    add_rect(s8, 0.50, 3.12, 12.30, 0.012, fill=C_LINE)

    add_textbox(s8, 0.60, 3.40, 5.10, 0.36, "Tổng hợp biên bản chống bịa đặt", font_size=15.5, bold=True, color=C_NAVY)
    add_clean_bullets(
        s8,
        0.60,
        3.90,
        5.10,
        1.95,
        [
            "Chia cửa sổ 4.000 ký tự để giữ đủ số liệu",
            "Kết hợp ghi chú thư ký vào biên bản NĐ30",
            "Tự hạ sang Ollama Qwen2.5 khi mất mạng",
        ],
        font_size=14.0,
        space_after=12,
    )

    add_rect(s8, 5.88, 3.42, 0.012, 2.30, fill=C_LINE)

    add_textbox(s8, 6.16, 3.40, 5.10, 0.36, "Sửa tiếng Việt & Trích xuất việc", font_size=15.5, bold=True, color=C_GREEN)
    add_clean_bullets(
        s8,
        6.16,
        3.90,
        5.10,
        1.95,
        [
            "45+ luật chuẩn hóa đồng âm (đạt 98,4%)",
            "Silero VAD cắt khoảng lặng, tránh lặp từ",
            "Tự trích xuất đầu việc & hạn (F1 = 96,5%)",
        ],
        font_size=14.0,
        space_after=12,
    )
    set_notes(
        s8,
        "Đây là điểm kỹ thuật nhóm tâm đắc nhất. Khi xử lý cuộc họp dài, hệ thống lặp qua từng đoạn 4 phút và lưu ngay vào "
        "SQLite sau mỗi đoạn. Nếu đến đoạn thứ 5 mà WiFi bị ngắt đột ngột, hệ thống bắt lỗi trong tối đa 2,5 giây, lập tức "
        "chuyển sang Faster-Whisper chạy cục bộ từ đúng đoạn thứ 5 trở đi; 4 đoạn trước đã nằm an toàn trong cơ sở dữ liệu "
        "nên người dùng không mất một chữ nào và không phải tải lại tệp. Ở bước lập biên bản, nhóm chia văn bản theo cửa sổ "
        "trượt Map-Reduce (4.000 ký tự online, 2.800 ký tự offline) kết hợp 45 luật sửa lỗi đồng âm tiếng Việt để giữ đúng số liệu, không bịa đặt.",
    )

    # =========================================================================
    # SLIDE 9: GIAO DIỆN THỰC TẾ 1/2 — MÀN HÌNH CHÍNH & PHÒNG THU — PHẦN 4 (1/4)
    # =========================================================================
    s9 = add_lhu_slide(prs, "PHẦN 4 — SẢN PHẨM", "Giao Diện Màn Hình Chính & Phòng Thu Số", 9)

    add_picture_fit(s9, crop_homescreen, 0.50, 1.18, 7.95, 4.70, border=True)

    points_s9 = [
        ("Màn hình chính", "Thống kê nhanh, lọc dưới 5ms, nạp tệp trực tiếp."),
        ("Phòng thu âm số", "Sóng âm trực tiếp, ghi chú nóng, tiến độ theo giây."),
        ("Chạy không cần mạng", "Lưu đệm 36 tệp tĩnh, bấm F5 vẫn hoạt động."),
    ]
    y9 = 1.36
    for idx, (ptitle, pdesc) in enumerate(points_s9):
        bar_c = [C_NAVY, C_GOLD_DARK, C_GREEN][idx]
        add_rect(s9, 8.72, y9 + 0.04, 0.06, 0.96, fill=bar_c)
        add_textbox(s9, 8.92, y9, 3.86, 0.34, ptitle, font_size=15, bold=True, color=bar_c)
        add_textbox(s9, 8.92, y9 + 0.38, 3.86, 0.68, pdesc, font_size=13.5, color=C_TEXT, line_spacing=1.25)
        y9 += 1.32

    set_notes(
        s9,
        "Bên trái là ảnh giao diện màn hình chính thực tế của VietMeeting AI, được thiết kế gọn gàng, chỉ dùng icon nét mảnh "
        "và màu trung tính dễ nhìn. Người dùng xem ngay 4 chỉ số tổng quan, tìm kiếm và lọc cuộc họp gần như tức thì dưới 5 "
        "mili-giây, hoặc tải trực tiếp tệp ghi âm dài. Khi vào chi tiết cuộc họp, màn hình phòng thu cho phép thu âm trực tiếp, "
        "nhập ghi chú nhanh của thư ký và xem lời thoại bóc băng cập nhật từng bước. Nhờ Service Worker lưu đệm 36 tài nguyên tĩnh, "
        "ngay cả khi mất mạng WiFi bấm F5 thì giao diện vẫn hoạt động ổn định.",
    )

    # =========================================================================
    # SLIDE 10: GIAO DIỆN THỰC TẾ 2/2 — BIÊN BẢN A4, HỌC .DOCX & HỎI ĐÁP — PHẦN 4 (2/4)
    # =========================================================================
    s10 = add_lhu_slide(prs, "PHẦN 4 — SẢN PHẨM", "Biên Bản A4, Học Mẫu Word & Hỏi Đáp AI", 10)

    # Trái: Mô phỏng tối giản trực quan trang giấy A4 NĐ30 (dùng vạch dòng tượng trưng -> cực thoáng!)
    add_round_box(s10, 0.60, 1.24, 4.90, 0.48, fill=C_NAVY, border=None, radius=0.14)
    add_textbox(s10, 0.78, 1.28, 4.54, 0.40, "12:40 / 52:15   |   Tốc độ 1.0x   |   HTTP 206", font_size=11.5, bold=True, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)

    add_round_box(s10, 0.60, 1.84, 4.90, 4.02, fill=C_WHITE, border=C_LINE, border_pt=1.2, radius=0.02)
    # Khối Quốc hiệu / Cơ quan tượng trưng
    add_textbox(s10, 0.78, 1.98, 1.90, 0.36, "CƠ QUAN CHỦ QUẢN", font_size=8.5, bold=True, color=C_SUB, align=PP_ALIGN.CENTER)
    add_textbox(s10, 2.74, 1.98, 2.58, 0.36, "QUỐC HIỆU – TIÊU NGỮ", font_size=8.5, bold=True, color=C_SUB, align=PP_ALIGN.CENTER)
    add_rect(s10, 3.55, 2.34, 0.96, 0.015, fill=C_SUB)
    add_textbox(s10, 0.80, 2.52, 4.50, 0.34, "BIÊN BẢN CUỘC HỌP", font_size=13, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)

    # 3 phần cấu trúc kèm đường kẻ mô phỏng đoạn văn (rất trực quan & sạch)
    for idx_sec, sec_lbl in enumerate(["I. Thông tin chung", "II. Diễn biến thảo luận", "III. Kết luận & Giao việc"]):
        sy = 2.98 + idx_sec * 0.76
        add_textbox(s10, 0.86, sy, 4.38, 0.26, sec_lbl, font_size=11, bold=True, color=C_TEXT)
        add_rect(s10, 0.86, sy + 0.30, 4.20, 0.09, fill=C_BG_BLUE)
        add_rect(s10, 0.86, sy + 0.45, 3.30, 0.09, fill=C_BG_TINT)

    add_textbox(s10, 0.86, 5.42, 1.90, 0.28, "THƯ KÝ", font_size=9, bold=True, color=C_SUB, align=PP_ALIGN.CENTER)
    add_textbox(s10, 3.34, 5.42, 1.90, 0.28, "CHỦ TỌA", font_size=9, bold=True, color=C_SUB, align=PP_ALIGN.CENTER)

    # Phải: 3 điểm nhấn cực gọn (x=[5.95..12.80], y=[1.30..5.16])
    feats_s10 = [
        ("1. Khung giấy A4 & Tua âm thanh", "Đổi Biên bản / Thông báo NĐ30, xuất Word (.doc).\nNhấp mốc [MM:SS] nghe lại băng gốc (< 45ms).", C_NAVY),
        ("2. Học biểu mẫu Word (.DOCX)", "Tải tệp .DOCX của đơn vị để AI tự đọc đề mục,\nbảng biểu và điền nội dung khớp 100%.", C_GOLD_DARK),
        ("3. Trợ lý hỏi đáp & Đổi chế độ AI", "Hỏi đáp bám sát nội dung họp, không bịa đặt.\nKiểm tra khóa API trực tiếp & đổi sang Offline.", C_GREEN),
    ]
    y10 = 1.32
    for ftitle, fbody, fcol in feats_s10:
        add_textbox(s10, 5.95, y10, 6.80, 0.36, ftitle, font_size=15.5, bold=True, color=fcol)
        add_textbox(s10, 5.95, y10 + 0.40, 6.80, 0.76, fbody, font_size=14.0, color=C_TEXT, line_spacing=1.28)
        if y10 < 3.6:
            add_rect(s10, 5.95, y10 + 1.24, 6.80, 0.012, fill=C_LINE)
        y10 += 1.38

    set_notes(
        s10,
        "Điểm nổi bật về trải nghiệm người dùng nằm ở màn hình kết quả: văn bản hiển thị trực tiếp trên khung trang giấy A4 "
        "có đầy đủ Quốc hiệu, Tiêu ngữ, nội dung 3 phần và khu vực chữ ký chuẩn Nghị định 30. Thư ký có thể chuyển qua lại "
        "giữa Biên bản cuộc họp và Thông báo kết luận, xuất ngay tệp Word .doc hoặc nhấp vào bất kỳ mốc thời gian [MM:SS] nào "
        "để nghe đối soát âm thanh gốc qua giao thức HTTP 206 với độ trễ dưới 45 mili-giây. Ngoài ra, hệ thống còn hỗ trợ tải "
        "lên biểu mẫu .DOCX riêng của cơ quan/doanh nghiệp và có trợ lý hỏi đáp bám sát 100% nội dung cuộc họp.",
    )

    # =========================================================================
    # SLIDE 11: THỰC NGHIỆM & KIỂM THỬ — PHẦN 4 (3/4)
    # =========================================================================
    s11 = add_lhu_slide(prs, "PHẦN 4 — THỰC NGHIỆM", "Kết Quả Hiệu Năng & Kiểm Thử Hệ Thống", 11)

    kpis_s11 = [
        ("0,07 giây", "Phản hồi HTTP 202 (0% Timeout)", C_NAVY),
        ("98,4% / 94,6%", "Chính xác tiếng Việt (Online / Offline)", C_GREEN),
        ("12 / 12 Đạt", "Kiểm thử chức năng (F1 việc: 96,5%)", C_GOLD_DARK),
    ]
    for idx, (kv, kl, kc) in enumerate(kpis_s11):
        kx = 0.55 + idx * 4.15
        add_textbox(s11, kx, 1.12, 3.90, 0.44, kv, font_size=23, bold=True, color=kc)
        add_textbox(s11, kx, 1.58, 3.90, 0.28, kl, font_size=12, color=C_SUB)
        if idx < 2:
            add_rect(s11, kx + 3.98, 1.18, 0.012, 0.62, fill=C_LINE)

    add_rect(s11, 0.50, 1.98, 12.30, 0.012, fill=C_LINE)

    add_textbox(s11, 0.50, 2.12, 5.95, 0.30, "Thời gian xử lý toàn trình (giây)", font_size=13, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)
    chart_data = CategoryChartData()
    chart_data.categories = ["15 phút\n(14 MB)", "52 phút\n(53 MB)", "90 phút\n(92 MB)"]
    chart_data.add_series("Online: Gemini (~36x)", (28, 86, 148))
    chart_data.add_series("Offline: Whisper (~10x)", (95, 310, 540))

    ch_shape = s11.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.50), Inches(2.46), Inches(5.95), Inches(3.46), chart_data
    )
    ch = ch_shape.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.name = FONT_MAIN
    ch.legend.font.size = Pt(11)

    plot = ch.plots[0]
    plot.has_data_labels = True
    plot.gap_width = 95
    dl = plot.data_labels
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.name = FONT_MAIN
    dl.font.size = Pt(10.5)
    dl.font.bold = True
    dl.font.color.rgb = C_TEXT
    dl.number_format = '0"s"'

    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = C_NAVY
    plot.series[1].format.fill.solid()
    plot.series[1].format.fill.fore_color.rgb = C_GOLD

    ch.value_axis.minimum_scale = 0
    ch.value_axis.maximum_scale = 600
    ch.value_axis.major_unit = 100
    ch.value_axis.has_major_gridlines = True
    ch.value_axis.tick_labels.font.name = FONT_MAIN
    ch.value_axis.tick_labels.font.size = Pt(10)
    ch.category_axis.tick_labels.font.name = FONT_MAIN
    ch.category_axis.tick_labels.font.size = Pt(11)
    ch.category_axis.tick_labels.font.bold = True

    add_styled_table(
        s11,
        6.72,
        2.16,
        6.08,
        2.20,
        ["Tệp thử", "HTTP 202", "Online / Offline", "Chính xác", "Rút mạng"],
        [
            ["15p", "0,04s", "28s / 95s", "98,6% / 95,1%", "100% (2,1s)"],
            ["52p", "0,07s", "86s / 310s", "98,4% / 94,6%", "100% (2,4s)"],
            ["90p", "0,11s", "148s / 540s", "98,2% / 94,2%", "100% (2,5s)"],
            ["TB", "0,07s", "~36x / ~10x", "98,4% / 94,6%", "Đạt 100%"],
        ],
        [0.88, 0.94, 1.48, 1.52, 1.26],
        font_size=11.0,
        header_size=11.0,
        highlight_last_row=True,
    )

    add_textbox(
        s11,
        6.72,
        4.52,
        6.08,
        0.64,
        "Máy đo: Core i7, RAM 16GB, RTX 3060 6GB (hỗ trợ chạy CPU).\n12/12 ca kiểm thử (gồm rút mạng & F5 Offline) đều Đạt.",
        font_size=11.5,
        color=C_SUB,
        line_spacing=1.28,
    )
    set_notes(
        s11,
        "Nhóm tiến hành thực nghiệm trên máy trạm Core i7, RAM 16GB, card RTX 3060 với 3 tệp ghi âm thực tế dài 15 phút, "
        "52 phút và 90 phút. Kết quả cho thấy thời gian phản hồi HTTP 202 chỉ từ 0,04 đến 0,11 giây, không xảy ra lỗi Timeout. "
        "Tốc độ xử lý đạt khoảng 36 lần thời gian thực khi chạy online và 10 lần khi chạy offline trên GPU. Độ chính xác tiếng Việt "
        "đạt 98,4% online và 94,6% offline. Khi thử rút mạng ở đoạn thứ 5, hệ thống chuyển sang chạy nội bộ trong 2,4 giây "
        "và giữ nguyên 100% dữ liệu trước đó. Cả 12/12 ca kiểm thử hộp đen đều đạt yêu cầu.",
    )

    # =========================================================================
    # SLIDE 12: DEMO SẢN PHẨM (BẮT BUỘC) — PHẦN 4 (4/4)
    # =========================================================================
    s12 = add_lhu_slide(prs, "PHẦN 4 — TRÌNH DIỄN", "DEMO SẢN PHẨM VIETMEETING AI", 12)

    demo_items = [
        ("01", "Nạp tệp 52 phút", "Phản hồi HTTP 202 & xem tiến độ.", C_NAVY),
        ("02", "Tắt WiFi giữa chừng", "Tự chuyển Offline <= 2,5 giây.", C_GOLD_DARK),
        ("03", "Khung A4 & .DOCX", "Đổi mẫu NĐ30 & nhấp nghe lại.", C_BLUE_SOFT),
        ("04", "Hỏi đáp & Xuất .doc", "Tra cứu AI & tải tệp Word.", C_GREEN),
    ]
    dw12 = 2.86
    dg12 = 0.28
    for idx, (dnum, dtitle, ddesc, dcol) in enumerate(demo_items):
        dx = 0.50 + idx * (dw12 + dg12)
        add_textbox(s12, dx, 1.46, dw12, 0.70, dnum, font_size=38, bold=True, color=dcol)
        add_rect(s12, dx, 2.24, 0.65, 0.04, fill=C_GOLD)
        add_textbox(s12, dx, 2.44, dw12, 0.38, dtitle, font_size=15.5, bold=True, color=C_TEXT)
        add_textbox(s12, dx, 2.88, dw12, 1.15, ddesc, font_size=14.0, color=C_SUB, line_spacing=1.35)
        if idx < 3:
            add_rect(s12, dx + dw12 + 0.13, 1.62, 0.012, 2.38, fill=C_LINE)

    add_round_box(s12, 0.50, 4.78, 10.70, 1.00, fill=C_BG_TINT, border=C_LINE, border_pt=0.75, radius=0.06)
    add_rect(s12, 0.50, 4.78, 0.08, 1.00, fill=C_NAVY)
    add_textbox(
        s12,
        0.78,
        4.88,
        10.20,
        0.80,
        "Chạy trực tiếp:  http://localhost:8000  (start_demo_1click.bat)\n"
        "Dự phòng mất mạng:  Chạy 100% Offline kèm 3 biên bản mẫu đã xuất.",
        font_size=13.5,
        bold=True,
        color=C_TEXT,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.42,
    )
    set_notes(
        s12,
        "Kính thưa Quý Thầy Cô, tiếp theo nhóm xin phép chạy demo trực tiếp sản phẩm VietMeeting AI trên máy với 4 bước: "
        "Bước 1 nạp tệp ghi âm 52 phút để kiểm chứng phản hồi không bị Timeout; Bước 2 ngắt kết nối WiFi trực tiếp để Hội đồng "
        "thấy hệ thống tự chuyển sang chạy offline trong dưới 2,5 giây; Bước 3 kiểm tra khung giấy A4 Nghị định 30, tải biểu mẫu "
        ".DOCX riêng và nhấp vào mốc thời gian nghe lại; Bước 4 hỏi đáp với trợ lý AI và xuất tệp Word .doc. Trường hợp phòng "
        "hội đồng không có Internet, hệ thống vẫn chạy hoàn chỉnh 100% ở chế độ offline.",
    )

    # =========================================================================
    # SLIDE 13: KẾT LUẬN, HẠN CHẾ & HƯỚNG PHÁT TRIỂN (2 CỘT) — PHẦN 5 (1/2)
    # =========================================================================
    s13 = add_lhu_slide(prs, "PHẦN 5 — TỔNG KẾT", "Kết Luận & Hướng Phát Triển", 13)

    add_rect(s13, 0.55, 1.28, 1.80, 0.04, fill=C_NAVY)
    add_textbox(s13, 0.55, 1.44, 5.60, 0.36, "Kết quả đạt được", font_size=16.5, bold=True, color=C_NAVY)
    add_clean_bullets(
        s13,
        0.55,
        2.00,
        5.60,
        3.70,
        [
            "Hệ thống hợp nhất cổng 8000, chạy được khi mất mạng",
            "Không lỗi Timeout (0,07s); chuyển Offline <= 2,5 giây",
            "Chuẩn Nghị định 30, học mẫu .DOCX, tua < 45ms",
            "Tiết kiệm 99,1% thời gian; 12/12 kiểm thử đạt",
        ],
        font_size=15.0,
        space_after=18,
    )

    add_rect(s13, 6.45, 1.28, 0.012, 4.46, fill=C_LINE)

    add_rect(s13, 6.75, 1.28, 1.40, 0.04, fill=C_GOLD_DARK)
    add_textbox(s13, 6.75, 1.44, 5.95, 0.34, "Hạn chế", font_size=16, bold=True, color=C_GOLD_DARK)
    add_clean_bullets(
        s13,
        6.75,
        1.90,
        5.95,
        1.10,
        [
            "Chưa định danh tên người nói theo mẫu giọng",
            "Chưa tích hợp ký số USB Token / SIM PKI",
        ],
        font_size=14.5,
        space_after=10,
    )

    add_rect(s13, 6.75, 3.14, 1.80, 0.04, fill=C_GREEN)
    add_textbox(s13, 6.75, 3.30, 5.95, 0.34, "Hướng phát triển", font_size=16, bold=True, color=C_GREEN)
    add_clean_bullets(
        s13,
        6.75,
        3.76,
        5.95,
        1.48,
        [
            "Định danh giọng nói đại biểu (pyannote.audio)",
            "Tích hợp chữ ký số lên Biên bản & Thông báo",
            "Liên thông e-Office, Calendar và Teams",
        ],
        font_size=14.5,
        space_after=10,
    )
    set_notes(
        s13,
        "Tổng kết lại, đề tài đã hoàn thành 100% mục tiêu đặt ra: xây dựng hệ thống VietMeeting AI gọn nhẹ trên cổng 8000, "
        "giải quyết dứt điểm lỗi Timeout và đứt mạng giữa chừng, chuẩn hóa văn bản theo Nghị định 30 và rút ngắn 99,1% thời gian "
        "làm biên bản. Nhóm cũng thẳng thắn nhìn nhận hai hạn chế là chưa định danh người nói theo mẫu giọng sinh trắc học và "
        "chưa ký số trực tiếp; đây chính là hai hướng mở rộng trọng tâm cùng việc liên thông với e-Office và Google Calendar trong giai đoạn tiếp theo.",
    )

    # =========================================================================
    # SLIDE 14: CẢM ƠN & HỎI ĐÁP (Q&A) — PHẦN 5 (2/2)
    # =========================================================================
    s14 = add_lhu_slide(prs, "", "", 14, show_header=False)

    add_textbox(
        s14,
        2.85,
        0.34,
        8.35,
        0.32,
        "KHOA CÔNG NGHỆ THÔNG TIN  •  TRƯỜNG ĐẠI HỌC LẠC HỒNG",
        font_size=12.5,
        bold=True,
        color=C_SUB,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_rect(s14, 5.75, 0.78, 1.83, 0.035, fill=C_GOLD)

    add_textbox(
        s14,
        1.60,
        1.42,
        9.60,
        0.82,
        "XIN CHÂN THÀNH CẢM ƠN!",
        font_size=36,
        bold=True,
        color=C_NAVY,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(
        s14,
        2.10,
        2.32,
        8.60,
        0.68,
        "Cảm ơn Quý Thầy Cô Hội đồng và ThS. Hồ Ngọc Hoàng Long\nđã lắng nghe và hướng dẫn đề tài VietMeeting AI.",
        font_size=15,
        color=C_SUB,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.35,
    )

    qa = add_round_box(s14, 2.30, 3.38, 8.20, 0.86, fill=C_NAVY, border=C_GOLD, border_pt=2.0, radius=0.14)
    qtf = qa.text_frame
    qtf.vertical_anchor = MSO_ANCHOR.MIDDLE
    qp = qtf.paragraphs[0]
    qp.alignment = PP_ALIGN.CENTER
    qr = qp.add_run()
    qr.text = "HỘI ĐỒNG XIN VUI LÒNG ĐẶT CÂU HỎI (Q&A)"
    qr.font.name = FONT_MAIN
    qr.font.size = Pt(19)
    qr.font.bold = True
    qr.font.color.rgb = C_WHITE

    add_rect(s14, 3.40, 4.60, 6.00, 0.012, fill=C_LINE)
    add_textbox(
        s14,
        2.10,
        4.78,
        8.60,
        0.94,
        "Lê Trọng Phúc Hậu (123000926)   &   Lê Trần Tiến Luật (123001237)\nLớp 23CT112  •  Đồng Nai, 2026",
        font_size=13.5,
        bold=True,
        color=C_TEXT,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.45,
    )
    set_notes(
        s14,
        "Phần trình bày của nhóm về đề tài VietMeeting AI đến đây là hết. Nhóm xin chân thành cảm ơn Quý Thầy Cô trong Hội đồng "
        "đã lắng nghe và rất mong nhận được các câu hỏi phản biện cũng như góp ý từ Quý Thầy Cô.",
    )

    # =========================================================================
    # LƯU 2 BẢN XUẤT ĐỒNG NHẤT
    # =========================================================================
    OUT_PRIMARY.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PRIMARY))
    shutil.copy2(OUT_PRIMARY, OUT_ROOT_COPY)
    print(f"[OK] Primary PPTX : {OUT_PRIMARY} ({OUT_PRIMARY.stat().st_size:,} bytes, {len(prs.slides)} slides)")
    print(f"[OK] Root Copy    : {OUT_ROOT_COPY} ({OUT_ROOT_COPY.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_presentation()

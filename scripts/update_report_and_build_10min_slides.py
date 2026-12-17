r"""
scripts/update_report_and_build_10min_slides.py

Thực thi đồng thời 2 nhiệm vụ chuẩn Rubric CLO1 & CLO5 (Trường Đại học Lạc Hồng):
1. Cập nhật Mục 1.1.2 và Bảng 1.1 trong file báo cáo Word -> xuất `Toàn văn báo cáo_FINAL.docx`
2. Xây dựng bộ Slide thuyết trình đúng 10 Slide cho 10 phút trên Template chính thức ĐH Lạc Hồng,
   sử dụng font Times New Roman, bullet ngắn gọn in đậm từ khóa kỹ thuật -> xuất `Trình bày báo cáo_10Mins.pptx`
"""

from __future__ import annotations

import shutil
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as PptRGB
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt as PptPt

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT_DIR / "BaoCao_PTUD_VietMeetingAI"
SLIDE_DIR = REPORT_DIR / "2_Slide_ThuyetTrinh"
TEMPLATE_PPTX = ROOT_DIR / "Mẫu báo cáo PTUD" / "Template-slides-bao-cao.pptx"

WORD_SOURCES = [
    ROOT_DIR / "Toàn văn báo cáo.docx",
    ROOT_DIR / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU_FINAL.docx",
    REPORT_DIR / "BAO_CAO_TOT_NGHIEP_VIETMEETING_AI_LHU_FINAL.docx",
]
WORD_OUT_ROOT = ROOT_DIR / "Toàn văn báo cáo_FINAL.docx"
WORD_OUT_DIR = REPORT_DIR / "Toàn văn báo cáo_FINAL.docx"

PPTX_OUT_ROOT = ROOT_DIR / "Trình bày báo cáo_10Mins.pptx"
PPTX_OUT_DIR = SLIDE_DIR / "Trình bày báo cáo_10Mins.pptx"


# =============================================================================
# NHIỆM VỤ 1: CẬP NHẬT BÁO CÁO WORD (MỤC 1.1.2 & BẢNG 1.1)
# =============================================================================
NEW_112_PARAGRAPHS = [
    (
        "Để đánh giá khách quan hiện trạng công tác văn thư, nhóm đã thực hiện khảo sát trên 116 đối tượng. "
        "Kết quả cho thấy một sự phân hóa đáng kể về kỹ năng: trong khi 48% người dùng có thể hoàn thành "
        "biên bản cuộc họp 60 phút trong dưới 3 giờ, vẫn còn tới 52% cán bộ (trong đó 22% mất từ 3 đến 5 giờ "
        "và 30% mất trên 5 giờ) phải chật vật với khối lượng công việc này. Sự chênh lệch lớn về kỹ năng văn thư "
        "khiến tiến độ công việc không đồng đều. Hệ thống VietMeeting AI ra đời nhằm cào bằng khoảng cách này, "
        "giúp mọi cán bộ đều hoàn thành xuất sắc nhiệm vụ chỉ trong khoảng 1,5 phút."
    ),
    (
        "Khảo sát chỉ ra 77,6% người dùng bị ám ảnh với việc căn chỉnh thể thức Nghị định 30/2020/NĐ-CP và 75% "
        "tốn quá nhiều thời gian tua lại tệp ghi âm. Mặc dù lỗi Timeout khi tải tệp ghi âm nặng chỉ xảy ra với "
        "16% người dùng (thường trong môi trường mạng kém), nhưng hậu quả là vô cùng nghiêm trọng (hủy bỏ toàn "
        "bộ phiên). Do đó, mục tiêu \"Chống Timeout 100%\" và các tính năng tự động hóa (Khung A4, Click-to-seek) "
        "sẽ giải quyết triệt để \"nỗi đau\" của số đông và đảm bảo tính tin cậy cấp doanh nghiệp."
    ),
    (
        "Đặc biệt, 64,7% người dùng rất e ngại rò rỉ dữ liệu mật khi đưa tệp ghi âm lên các phần mềm AI đám mây. "
        "Sự quan ngại này là cơ sở vững chắc, đòi hỏi VietMeeting AI phải bảo vệ dữ liệu bằng kiến trúc lai "
        "(Hybrid AI) – kết hợp linh hoạt Cloud AI và Local Offline Whisper + Ollama."
    ),
]


def set_word_tnr(run, *, size_pt: float = 13.0, bold: bool = False, italic: bool = False) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), "Times New Roman")


def format_body_paragraph(p, text: str, doc: docx.Document) -> None:
    p.clear()
    p.style = doc.styles["Normal"]
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.line_spacing = 1.5
    pf.first_line_indent = Cm(1.0)
    pf.left_indent = Cm(0.0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    r = p.add_run(text)
    set_word_tnr(r, size_pt=13.0)


def update_word_report() -> dict:
    src_path = next((p for p in WORD_SOURCES if p.exists()), None)
    if src_path is None:
        raise FileNotFoundError(f"Không tìm thấy tệp báo cáo Word nguồn trong {[str(p) for p in WORD_SOURCES]}")

    doc = docx.Document(str(src_path))

    # 1. Tìm Mục 1.1.2 và tựa Bảng 1.1
    idx_112 = None
    idx_tbl11 = None
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if t.startswith("1.1.2.") and "bất cập" in t.lower():
            idx_112 = i
        elif idx_112 is not None and t.startswith("Bảng 1.1:"):
            idx_tbl11 = i
            break

    if idx_112 is None or idx_tbl11 is None:
        raise RuntimeError(f"Không tìm thấy mốc Mục 1.1.2 ({idx_112}) hoặc Bảng 1.1 ({idx_tbl11})")

    # Xóa các đoạn văn cũ nằm giữa 1.1.2 và Bảng 1.1 (trừ đoạn đầu dùng làm chỗ chèn)
    old_body_indices = list(range(idx_112 + 1, idx_tbl11))
    target_caption_p = doc.paragraphs[idx_tbl11]

    # Xóa hết đoạn cũ trong vùng 1.1.2
    for i in reversed(old_body_indices):
        el = doc.paragraphs[i]._element
        el.getparent().remove(el)

    # Chèn đúng 3 đoạn văn biện luận mới ngay trước tựa Bảng 1.1
    for text in NEW_112_PARAGRAPHS:
        new_p = target_caption_p.insert_paragraph_before("")
        format_body_paragraph(new_p, text, doc)

    # Thêm 1 câu dẫn ngắn nối vào Bảng 1.1
    lead_p = target_caption_p.insert_paragraph_before("")
    format_body_paragraph(
        lead_p,
        "Bảng 1.1 dưới đây tổng hợp chi tiết mức độ cải thiện thời gian giữa phương pháp thủ công (linh hoạt theo kỹ năng) và hệ thống VietMeeting AI cho một cuộc họp chuẩn 60 phút:",
        doc,
    )

    # 2. Cập nhật Bảng 1.1 (đổi cột "Phương pháp thủ công" hàng Tổng cộng thành "Từ 1 đến 5 giờ (tùy kỹ năng)")
    tbl_updated = False
    manual_updates = {
        "1": "5 – 20 phút (chép thẻ nhớ, đổi đuôi)",
        "2": "30 – 180 phút (tua nghe thủ công)",
        "3": "15 – 60 phút (đọc rà soát sổ tốc ký)",
        "4": "15 – 40 phút (căn lề, kẻ bảng Quốc hiệu)",
        "Tổng": "Từ 1 đến 5 giờ (tùy kỹ năng)",
    }
    for tbl in doc.tables:
        if len(tbl.rows) >= 2 and any("Công đoạn nghiệp vụ" in c.text for c in tbl.rows[0].cells):
            for row in tbl.rows[1:]:
                key = row.cells[0].text.strip()
                if key in manual_updates:
                    cell = row.cells[2]
                    is_bold = key == "Tổng"
                    cell.text = ""
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.line_spacing = 1.15
                    r = p.add_run(manual_updates[key])
                    set_word_tnr(r, size_pt=12.0, bold=is_bold)
                    if key == "Tổng":
                        tbl_updated = True
            break

    if not tbl_updated:
        raise RuntimeError("Không tìm thấy Bảng 1.1 để cập nhật hàng Tổng cộng!")

    WORD_OUT_DIR.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(WORD_OUT_ROOT))
    shutil.copy2(WORD_OUT_ROOT, WORD_OUT_DIR)
    return {
        "source": str(src_path),
        "out_root": str(WORD_OUT_ROOT),
        "out_dir": str(WORD_OUT_DIR),
        "size_bytes": WORD_OUT_ROOT.stat().st_size,
        "paragraphs_inserted": len(NEW_112_PARAGRAPHS) + 1,
        "table_1_1_updated": tbl_updated,
    }


# =============================================================================
# NHIỆM VỤ 2: TẠO FILE POWERPOINT 10 SLIDE CHO 10 PHÚT (`Trình bày báo cáo_10Mins.pptx`)
# =============================================================================
FONT_PPT = "Times New Roman"

C_NAVY = PptRGB(0x1E, 0x3A, 0x8A)      # Xanh ĐH Lạc Hồng đậm
C_BLUE = PptRGB(0x1F, 0x50, 0x9E)      # Xanh sóng Template LHU
C_GOLD = PptRGB(0xD9, 0x77, 0x06)      # Vàng hổ phách nhấn học thuật
C_GOLD_BRIGHT = PptRGB(0xF5, 0xA3, 0x00)
C_GREEN = PptRGB(0x15, 0x80, 0x3D)
C_RED = PptRGB(0xB9, 0x1C, 0x1C)
C_TEXT = PptRGB(0x1E, 0x29, 0x3B)
C_MUTED = PptRGB(0x47, 0x55, 0x69)
C_WHITE = PptRGB(0xFF, 0xFF, 0xFF)
C_BG_SOFT = PptRGB(0xF8, 0xFA, 0xFC)
C_BG_BLUE = PptRGB(0xEF, 0xF6, 0xFF)
C_BG_GREEN = PptRGB(0xF0, 0xFD, 0xF4)
C_BG_GOLD = PptRGB(0xFF, 0xFB, 0xEB)
C_LINE = PptRGB(0xCB, 0xD5, 0xE1)


def clear_slides(prs: Presentation) -> None:
    sldIdLst = prs.slides._sldIdLst
    for sldId in list(sldIdLst):
        prs.part.drop_rel(sldId.rId)
        sldIdLst.remove(sldId)


def remove_all_placeholders(slide) -> None:
    for ph in list(slide.placeholders):
        el = ph._element
        el.getparent().remove(el)


def set_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def add_rich_runs(p, segments: list[tuple[str, bool, PptRGB | None]], size: float) -> None:
    for txt, is_bold, col in segments:
        r = p.add_run()
        r.text = txt
        r.font.name = FONT_PPT
        r.font.size = PptPt(size)
        r.font.bold = is_bold
        r.font.color.rgb = col if col is not None else C_TEXT


def add_header_footer(slide, kicker: str, title: str, slide_num: int, total: int = 10) -> None:
    # Kicker nhỏ phía trên tiêu đề (vùng an toàn x=2.85..11.20 tránh hoàn toàn 2 Logo LHU/FIT)
    tb_k = slide.shapes.add_textbox(Inches(2.85), Inches(0.14), Inches(8.35), Inches(0.28))
    tf_k = tb_k.text_frame
    tf_k.margin_left = tf_k.margin_top = tf_k.margin_right = tf_k.margin_bottom = 0
    pk = tf_k.paragraphs[0]
    rk = pk.add_run()
    rk.text = kicker.upper()
    rk.font.name = FONT_PPT
    rk.font.size = PptPt(11)
    rk.font.bold = True
    rk.font.color.rgb = C_GOLD

    # Tiêu đề chính của Slide
    tb_t = slide.shapes.add_textbox(Inches(2.85), Inches(0.42), Inches(8.45), Inches(0.52))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    tf_t.margin_left = tf_t.margin_top = tf_t.margin_right = tf_t.margin_bottom = 0
    pt = tf_t.paragraphs[0]
    rt = pt.add_run()
    rt.text = title
    rt.font.name = FONT_PPT
    rt.font.size = PptPt(21)
    rt.font.bold = True
    rt.font.color.rgb = C_NAVY

    # Gạch ngang phân cách thanh mảnh (Vàng nhấn + Xám mảnh)
    line_gold = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.50), Inches(1.02), Inches(1.35), Inches(0.04))
    line_gold.fill.solid()
    line_gold.fill.fore_color.rgb = C_GOLD_BRIGHT
    line_gold.line.fill.background()

    line_gray = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.85), Inches(1.03), Inches(10.95), Inches(0.015))
    line_gray.fill.solid()
    line_gray.fill.fore_color.rgb = C_LINE
    line_gray.line.fill.background()

    # Chân trang chữ trắng trên dải sóng xanh #1F509E của Template LHU
    tb_f = slide.shapes.add_textbox(Inches(0.50), Inches(7.08), Inches(9.50), Inches(0.30))
    tf_f = tb_f.text_frame
    tf_f.margin_left = tf_f.margin_top = 0
    pf = tf_f.paragraphs[0]
    rf = pf.add_run()
    rf.text = "VietMeeting AI  |  Khoa Công nghệ Thông tin – Trường Đại học Lạc Hồng  |  Lớp 23CT112 (2026)"
    rf.font.name = FONT_PPT
    rf.font.size = PptPt(11)
    rf.font.color.rgb = C_WHITE

    tb_n = slide.shapes.add_textbox(Inches(11.30), Inches(7.06), Inches(1.55), Inches(0.32))
    tf_n = tb_n.text_frame
    tf_n.margin_left = tf_n.margin_top = 0
    pn = tf_n.paragraphs[0]
    pn.alignment = PP_ALIGN.RIGHT
    rn = pn.add_run()
    rn.text = f"{slide_num} / {total}"
    rn.font.name = FONT_PPT
    rn.font.size = PptPt(12)
    rn.font.bold = True
    rn.font.color.rgb = C_WHITE


def add_accent_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullet_lines: list[list[tuple[str, bool, PptRGB | None]]],
    *,
    accent: PptRGB = C_NAVY,
    bg: PptRGB = C_BG_SOFT,
    title_size: float = 15.0,
    body_size: float = 14.0,
) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.adjustments[0] = 0.03
    box.fill.solid()
    box.fill.fore_color.rgb = bg
    box.line.color.rgb = C_LINE
    box.line.width = PptPt(0.75)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(0.08), Inches(height))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(top + 0.14), Inches(width - 0.34), Inches(height - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0

    p0 = tf.paragraphs[0]
    p0.space_after = PptPt(8)
    r0 = p0.add_run()
    r0.text = title
    r0.font.name = FONT_PPT
    r0.font.size = PptPt(title_size)
    r0.font.bold = True
    r0.font.color.rgb = accent

    for segs in bullet_lines:
        p = tf.add_paragraph()
        p.space_after = PptPt(7)
        add_rich_runs(p, segs, body_size)


def add_stat_strip(slide, top: float, stats: list[tuple[str, str, PptRGB]]) -> None:
    n = len(stats)
    total_w = 12.30
    w = total_w / n
    start_x = 0.50
    for i, (val, lbl, col) in enumerate(stats):
        x = start_x + i * w
        if i > 0:
            sep = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(top + 0.10), Inches(0.015), Inches(0.95))
            sep.fill.solid()
            sep.fill.fore_color.rgb = C_LINE
            sep.line.fill.background()

        tb = slide.shapes.add_textbox(Inches(x + 0.18), Inches(top), Inches(w - 0.30), Inches(1.15))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0

        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = val
        r1.font.name = FONT_PPT
        r1.font.size = PptPt(30)
        r1.font.bold = True
        r1.font.color.rgb = col

        p2 = tf.add_paragraph()
        p2.space_before = PptPt(3)
        r2 = p2.add_run()
        r2.text = lbl
        r2.font.name = FONT_PPT
        r2.font.size = PptPt(13)
        r2.font.color.rgb = C_MUTED


def add_open_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    bullet_lines: list[list[tuple[str, bool, PptRGB | None]]],
    *,
    font_size: float = 15.5,
    space_after: float = 10.0,
) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for idx, segs in enumerate(bullet_lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = PptPt(space_after)
        add_rich_runs(p, segs, font_size)


def add_step_flow(slide, top: float, steps: list[tuple[str, str, str, PptRGB]]) -> None:
    """Vẽ dải quy trình ngang 4 bước sạch sẽ với mũi tên chuyển tiếp."""
    n = len(steps)
    gap = 0.42
    total_w = 12.30
    card_w = (total_w - gap * (n - 1)) / n
    start_x = 0.50

    for i, (num, hdr, desc, col) in enumerate(steps):
        x = start_x + i * (card_w + gap)
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(top), Inches(card_w), Inches(2.22))
        card.adjustments[0] = 0.04
        card.fill.solid()
        card.fill.fore_color.rgb = C_WHITE
        card.line.color.rgb = col
        card.line.width = PptPt(1.25)

        badge = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.16), Inches(top + 0.16), Inches(0.50), Inches(0.50))
        badge.fill.solid()
        badge.fill.fore_color.rgb = col
        badge.line.fill.background()
        tf_b = badge.text_frame
        tf_b.margin_left = tf_b.margin_right = tf_b.margin_top = tf_b.margin_bottom = 0
        tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
        pb = tf_b.paragraphs[0]
        pb.alignment = PP_ALIGN.CENTER
        rb = pb.add_run()
        rb.text = num
        rb.font.name = FONT_PPT
        rb.font.size = PptPt(14)
        rb.font.bold = True
        rb.font.color.rgb = C_WHITE

        tb = slide.shapes.add_textbox(Inches(x + 0.16), Inches(top + 0.72), Inches(card_w - 0.30), Inches(1.42))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0

        p1 = tf.paragraphs[0]
        p1.space_after = PptPt(5)
        r1 = p1.add_run()
        r1.text = hdr
        r1.font.name = FONT_PPT
        r1.font.size = PptPt(14.5)
        r1.font.bold = True
        r1.font.color.rgb = col

        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = desc
        r2.font.name = FONT_PPT
        r2.font.size = PptPt(13)
        r2.font.color.rgb = C_TEXT

        if i < n - 1:
            arr = slide.shapes.add_textbox(Inches(x + card_w + 0.04), Inches(top + 0.90), Inches(gap - 0.08), Inches(0.42))
            tfa = arr.text_frame
            pa = tfa.paragraphs[0]
            pa.alignment = PP_ALIGN.CENTER
            ra = pa.add_run()
            ra.text = "→"
            ra.font.name = FONT_PPT
            ra.font.size = PptPt(22)
            ra.font.bold = True
            ra.font.color.rgb = C_BLUE


def build_10min_presentation() -> dict:
    prs = Presentation(str(TEMPLATE_PPTX))
    clear_slides(prs)
    TOTAL = 10

    # =========================================================================
    # SLIDE 1: TRANG BÌA (LAYOUT 0: TITLE)
    # =========================================================================
    s1 = prs.slides.add_slide(prs.slide_layouts[0])
    remove_all_placeholders(s1)

    tb_org = s1.shapes.add_textbox(Inches(2.40), Inches(0.32), Inches(8.53), Inches(0.75))
    tf_o = tb_org.text_frame
    p = tf_o.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "TRƯỜNG ĐẠI HỌC LẠC HỒNG  •  KHOA CÔNG NGHỆ THÔNG TIN"
    r.font.name = FONT_PPT
    r.font.size = PptPt(14)
    r.font.bold = True
    r.font.color.rgb = C_NAVY
    p2 = tf_o.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = "BÁO CÁO ĐỒ ÁN / KHÓA LUẬN TỐT NGHIỆP (THỜI LƯỢNG 10 PHÚT)"
    r2.font.name = FONT_PPT
    r2.font.size = PptPt(12.5)
    r2.font.bold = True
    r2.font.color.rgb = C_GOLD

    tb_title = s1.shapes.add_textbox(Inches(0.90), Inches(1.55), Inches(11.53), Inches(1.55))
    tf_t = tb_title.text_frame
    tf_t.word_wrap = True
    pt = tf_t.paragraphs[0]
    pt.alignment = PP_ALIGN.CENTER
    rt = pt.add_run()
    rt.text = "XÂY DỰNG ỨNG DỤNG TẠO VÀ QUẢN LÝ BIÊN BẢN\nCUỘC HỌP TỰ ĐỘNG ỨNG DỤNG MÔ HÌNH NGÔN NGỮ LỚN"
    rt.font.name = FONT_PPT
    rt.font.size = PptPt(26)
    rt.font.bold = True
    rt.font.color.rgb = C_NAVY

    # Nhãn sản phẩm VietMeeting AI (1 dòng gọn gàng)
    pill = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(2.25), Inches(3.28), Inches(8.83), Inches(0.50))
    pill.adjustments[0] = 0.20
    pill.fill.solid()
    pill.fill.fore_color.rgb = C_GOLD_BRIGHT
    pill.line.fill.background()
    tfp = pill.text_frame
    tfp.margin_left = tfp.margin_right = tfp.margin_top = tfp.margin_bottom = 0
    tfp.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = tfp.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    rp = pp.add_run()
    rp.text = "VietMeeting AI  •  Hybrid AI (Cloud & Local Offline)  •  Chuẩn Nghị định 30/2020/NĐ-CP"
    rp.font.name = FONT_PPT
    rp.font.size = PptPt(13.5)
    rp.font.bold = True
    rp.font.color.rgb = C_TEXT

    # Khối thông tin SVTH & GVHD gọn đẹp, không đụng Chim Lạc góc dưới phải
    info_box = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.45), Inches(4.15), Inches(9.55), Inches(1.55))
    info_box.adjustments[0] = 0.04
    info_box.fill.solid()
    info_box.fill.fore_color.rgb = C_BG_SOFT
    info_box.line.color.rgb = C_LINE
    info_box.line.width = PptPt(0.75)

    bar_l = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.45), Inches(4.15), Inches(0.10), Inches(1.55))
    bar_l.fill.solid()
    bar_l.fill.fore_color.rgb = C_NAVY
    bar_l.line.fill.background()

    tb_sv = s1.shapes.add_textbox(Inches(1.75), Inches(4.36), Inches(5.15), Inches(1.36))
    tf_sv = tb_sv.text_frame
    tf_sv.word_wrap = True
    p = tf_sv.paragraphs[0]
    p.space_after = PptPt(6)
    add_rich_runs(p, [("SINH VIÊN THỰC HIỆN (LỚP 23CT112)", True, C_GOLD)], 12.5)
    p = tf_sv.add_paragraph()
    p.space_after = PptPt(4)
    add_rich_runs(p, [("• Lê Trọng Phúc Hậu ", True, C_TEXT), ("(123000926 – Nhóm trưởng)", False, C_MUTED)], 13.5)
    p = tf_sv.add_paragraph()
    add_rich_runs(p, [("• Lê Trần Tiến Luật ", True, C_TEXT), ("(123001237)", False, C_MUTED)], 13.5)

    sep_v = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(7.02), Inches(4.38), Inches(0.015), Inches(1.26))
    sep_v.fill.solid()
    sep_v.fill.fore_color.rgb = C_LINE
    sep_v.line.fill.background()

    tb_gv = s1.shapes.add_textbox(Inches(7.24), Inches(4.36), Inches(3.55), Inches(1.36))
    tf_gv = tb_gv.text_frame
    tf_gv.word_wrap = True
    p = tf_gv.paragraphs[0]
    p.space_after = PptPt(6)
    add_rich_runs(p, [("GIẢNG VIÊN HƯỚNG DẪN", True, C_GOLD)], 12.5)
    p = tf_gv.add_paragraph()
    p.space_after = PptPt(4)
    add_rich_runs(p, [("• ThS. Hồ Ngọc Hoàng Long", True, C_TEXT)], 13.5)
    p = tf_gv.add_paragraph()
    add_rich_runs(p, [("• Đồng Nai, Năm 2026", False, C_MUTED)], 13.0)

    # Footer trắng trên dải sóng xanh Trang Bìa
    tb_f1 = s1.shapes.add_textbox(Inches(1.50), Inches(7.06), Inches(10.33), Inches(0.32))
    p_f1 = tb_f1.text_frame.paragraphs[0]
    p_f1.alignment = PP_ALIGN.CENTER
    r_f1 = p_f1.add_run()
    r_f1.text = "Hội đồng Bảo vệ Đồ án / Khóa luận Tốt nghiệp  •  Khoa Công nghệ Thông tin – Trường Đại học Lạc Hồng"
    r_f1.font.name = FONT_PPT
    r_f1.font.size = PptPt(11.5)
    r_f1.font.bold = True
    r_f1.font.color.rgb = C_WHITE

    set_notes(
        s1,
        "[0:00 – 0:25] Kính chào Quý Thầy Cô Hội đồng. Em là Lê Trọng Phúc Hậu cùng bạn Lê Trần Tiến Luật, lớp 23CT112, "
        "dưới sự hướng dẫn của ThS. Hồ Ngọc Hoàng Long. Hôm nay nhóm xin trình bày đề tài 'Xây dựng ứng dụng tạo và quản lý "
        "biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn' với sản phẩm VietMeeting AI.",
    )

    # =========================================================================
    # SLIDE 2: ĐẶT VẤN ĐỀ & KHẢO SÁT (NỖI ĐAU THỰC TẾ)
    # =========================================================================
    s2 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s2)
    add_header_footer(s2, "Phần 1 • Khảo sát thực tế (N = 116)", "Đặt Vấn Đề & Khảo Sát (Nỗi Đau Thực Tế)", 2, TOTAL)

    add_stat_strip(
        s2,
        1.25,
        [
            ("> 55,2%", "Tốn 3 đến trên 5 giờ / 1 biên bản", C_RED),
            ("77,6%", "Ám ảnh căn chỉnh Nghị định 30", C_GOLD),
            ("75%", "Tốn thời gian tua lại ghi âm", C_NAVY),
            ("64,7%", "E ngại rò rỉ dữ liệu Cloud AI", C_GREEN),
        ],
    )

    hl = s2.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.50), Inches(2.58), Inches(12.30), Inches(0.015))
    hl.fill.solid()
    hl.fill.fore_color.rgb = C_LINE
    hl.line.fill.background()

    add_accent_card(
        s2,
        0.50, 2.75, 11.15, 2.95,
        "4 ĐIỂM NGHẼN CỐT LÕI TỪ KHẢO SÁT NGƯỜI DÙNG THỰC TẾ",
        [
            [("• ", True, C_RED), ("Hơn ", False, None), ("55,2%", True, C_RED), (" người dùng tốn từ ", False, None), ("3 đến trên 5 giờ", True, C_NAVY), (" để hoàn thiện một biên bản; chất lượng không đồng đều.", False, None)],
            [("• ", True, C_GOLD), ("77,6%", True, C_GOLD), (" mệt mỏi và tốn thời gian căn chỉnh ", False, None), ("thể thức Nghị định 30/2020/NĐ-CP", True, C_NAVY), (".", False, None)],
            [("• ", True, C_NAVY), ("75%", True, C_NAVY), (" ám ảnh với việc ", False, None), ("tua đi tua lại", True, C_NAVY), (" tệp ghi âm để nghe rõ chữ và đối soát số liệu.", False, None)],
            [("• ", True, C_GREEN), ("64,7%", True, C_GREEN), (" e ngại ", False, None), ("rò rỉ dữ liệu mật", True, C_GREEN), (" khi dùng AI đám mây quốc tế — cơ sở xây dựng ", False, None), ("Hybrid AI", True, C_NAVY), (".", False, None)],
        ],
        accent=C_NAVY,
        bg=C_BG_SOFT,
        title_size=14.5,
        body_size=15.0,
    )
    set_notes(
        s2,
        "[0:25 – 1:15] Từ khảo sát thực tế trên 116 cán bộ văn thư và nhân sự văn phòng: hơn 55,2% tốn từ 3 đến trên 5 giờ "
        "cho một biên bản do chênh lệch kỹ năng; 77,6% mệt mỏi căn chỉnh Nghị định 30; 75% mất công tua đi tua lại băng ghi âm; "
        "và đặc biệt 64,7% lo ngại rò rỉ dữ liệu mật khi đẩy lên AI đám mây quốc tế.",
    )

    # =========================================================================
    # SLIDE 3: MỤC TIÊU CỐT LÕI
    # =========================================================================
    s3 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s3)
    add_header_footer(s3, "Phần 1 • Định hướng giải pháp", "Mục Tiêu Cốt Lõi Của VietMeeting AI", 3, TOTAL)

    add_stat_strip(
        s3,
        1.28,
        [
            ("Tiết kiệm 99%", "Hoàn tất chỉ trong ~1,5 phút/họp", C_GREEN),
            ("0% Timeout", "Ổn định với tệp 50 – 120 phút", C_NAVY),
            ("<= 2,5 giây", "Tự chuyển nóng sang Local Offline", C_GOLD),
        ],
    )

    add_accent_card(
        s3,
        0.50, 2.75, 5.90, 2.95,
        "MỤC TIÊU KỸ THUẬT TRỌNG TÂM",
        [
            [("• ", True, C_GREEN), ("Tiết kiệm 99% thời gian:", True, C_NAVY), (" Hoàn tất hồ sơ chỉ trong ", False, None), ("~1,5 phút/cuộc họp", True, C_GREEN), (".", False, None)],
            [("• ", True, C_NAVY), ("Chống Timeout 100%:", True, C_NAVY), (" Xử lý mượt mà tệp âm thanh dài ", False, None), ("50 – 120 phút", True, C_NAVY), (" (<= 200MB).", False, None)],
            [("• ", True, C_GOLD), ("Chuyển nóng Offline <= 2,5s:", True, C_NAVY), (" Tự động chuyển sang ", False, None), ("Local AI", True, C_GOLD), (" khi rớt mạng.", False, None)],
        ],
        accent=C_NAVY,
        bg=C_BG_BLUE,
        title_size=14.5,
        body_size=14.5,
    )

    add_accent_card(
        s3,
        6.68, 2.75, 5.65, 2.95,
        "ĐIỂM KHÁC BIỆT ĐỘT PHÁ",
        [
            [("• ", True, C_GREEN), ("Tối ưu Tiếng Việt:", True, C_NAVY), (" Bộ luật sửa lỗi đồng âm chuyên ngành hành chính.", False, None)],
            [("• ", True, C_NAVY), ("Kiến trúc Hybrid AI:", True, C_NAVY), (" Kết hợp linh hoạt ", False, None), ("Cloud Gemini", True, C_NAVY), (" + ", False, None), ("Local Whisper & Ollama", True, C_GOLD), (".", False, None)],
            [("• ", True, C_GOLD), ("Chuẩn 100% NĐ30/2020:", True, C_NAVY), (" Biên bản, Thông báo kết luận & học ", False, None), ("mẫu .DOCX riêng", True, C_GREEN), (".", False, None)],
        ],
        accent=C_GREEN,
        bg=C_BG_GREEN,
        title_size=14.5,
        body_size=14.5,
    )
    set_notes(
        s3,
        "[1:15 – 1:55] Để giải quyết triệt để 4 nỗi đau trên, VietMeeting AI đặt ra 3 mục tiêu định lượng rõ ràng: "
        "tiết kiệm 99% thời gian xuống còn ~1,5 phút; chống Timeout 100% cho tệp 50–120 phút; và chuyển nóng sang Local AI "
        "trong <= 2,5 giây kèm chuẩn hóa thể thức Nghị định 30/2020/NĐ-CP.",
    )

    # =========================================================================
    # SLIDE 4: KIẾN TRÚC HỢP NHẤT SINGLE-PORT 8000
    # =========================================================================
    s4 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s4)
    add_header_footer(s4, "Phần 2 • Kiến trúc & Công nghệ", "Kiến Trúc Hợp Nhất Single-Port 8000", 4, TOTAL)

    add_step_flow(
        s4,
        1.32,
        [
            ("1", "Frontend PWA", "Expo React Native Web\nĐệm 36 tệp tĩnh (sw.js)\nChạy mượt Offline", C_NAVY),
            ("2", "Backend FastAPI", "Single-Port 8000\nFastAPI Async + Uvicorn\nKhông lỗi CORS nội bộ", C_BLUE),
            ("3", "CSDL SQLite", "vietmeeting.db\nSQLAlchemy 2.0 Async\nGọn nhẹ, Zero-Config", C_GREEN),
            ("4", "Hybrid AI Engine", "Cloud: Gemini 2.5 Flash\nLocal: Whisper int8 +\nOllama Qwen2.5:1.5b", C_GOLD),
        ],
    )

    add_accent_card(
        s4,
        0.50, 3.78, 11.15, 2.05,
        "GIÁ TRỊ CỐT LÕI CỦA KIẾN TRÚC HỢP NHẤT",
        [
            [("• ", True, C_NAVY), ("1 Cổng duy nhất (Port 8000):", True, C_NAVY), (" Phục vụ chung API & Web tĩnh, ", False, None), ("loại bỏ hoàn toàn lỗi xung đột CORS", True, C_GREEN), (" mạng nội bộ.", False, None)],
            [("• ", True, C_BLUE), ("Backend FastAPI Async & SQLite:", True, C_NAVY), (" Điều phối bất đồng bộ hiệu năng cao, lưu trữ cục bộ ", False, None), ("Zero-Config", True, C_NAVY), (".", False, None)],
            [("• ", True, C_GOLD), ("Giao diện Offline-First PWA:", True, C_NAVY), (" Service Worker tiền lưu đệm ", False, None), ("36 tệp tĩnh", True, C_GOLD), (", bấm F5 không cần Internet.", False, None)],
        ],
        accent=C_BLUE,
        bg=C_BG_SOFT,
        title_size=14.0,
        body_size=14.0,
    )
    set_notes(
        s4,
        "[1:55 – 2:50] Về kiến trúc tổng thể, thay vì tách rời phức tạp dễ gặp lỗi CORS trong mạng cơ quan, nhóm hợp nhất toàn bộ "
        "trên 1 cổng duy nhất Port 8000: FastAPI Async vừa chạy RESTful API vừa phục vụ tĩnh Expo Web PWA (đệm 36 tệp tĩnh), "
        "lưu trữ cục bộ trên SQLite Zero-Config và điều phối linh hoạt động cơ Hybrid AI.",
    )

    # =========================================================================
    # SLIDE 5: THUẬT TOÁN 1 - CHỐNG TIMEOUT (HTTP 202)
    # =========================================================================
    s5 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s5)
    add_header_footer(s5, "Phần 3 • Thuật toán cốt lõi (1/3)", "Thuật Toán 1 — Chống Timeout (HTTP 202)", 5, TOTAL)

    # Khung vấn đề ngắn gọn ở trên
    prob = s5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.50), Inches(1.24), Inches(12.30), Inches(0.74))
    prob.adjustments[0] = 0.10
    prob.fill.solid()
    prob.fill.fore_color.rgb = PptRGB(0xFE, 0xF2, 0xF2)
    prob.line.color.rgb = C_RED
    prob.line.width = PptPt(1.0)
    tf_p = prob.text_frame
    tf_p.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf_p.margin_left = Inches(0.22)
    pp = tf_p.paragraphs[0]
    add_rich_runs(
        pp,
        [
            ("Vấn đề thực tế: ", True, C_RED),
            ("Trình duyệt và Proxy tự ngắt kết nối (", False, C_TEXT),
            ("HTTP Timeout sau 60–100 giây", True, C_RED),
            (") khi xử lý đồng bộ tệp ghi âm dài 50–120 phút.", False, C_TEXT),
        ],
        14.5,
    )

    add_step_flow(
        s5,
        2.28,
        [
            ("01", "Upload Tệp Lớn", "Nạp tệp <= 200MB\nLưu ngay xuống đĩa\nĐặt status = processing", C_NAVY),
            ("02", "BackgroundTasks", "Đẩy tác vụ xử lý nặng\nvào tiến trình nền\nAsyncSession độc lập", C_BLUE),
            ("03", "HTTP 202 (0,07s)", "Trả mã 202 Accepted\ntức thì trong 0,07s\nChống Timeout 100%", C_GREEN),
            ("04", "Polling Mỗi 3s", "Truy vấn /progress\nCập nhật 0% → 100%\n& lời thoại trực tiếp", C_GOLD),
        ],
    )

    add_open_bullets(
        s5,
        0.55, 4.82, 12.10, 1.35,
        [
            [("• ", True, C_GREEN), ("Hiệu quả đo thực tế: ", True, C_NAVY), ("Tệp 14MB đến 92MB đều trả ", False, None), ("HTTP 202 trong 0,04 – 0,11 giây", True, C_GREEN), (", giải phóng ngay luồng HTTP.", False, None)],
            [("• ", True, C_BLUE), ("Trải nghiệm mượt mà: ", True, C_NAVY), ("Người dùng thấy từng đoạn gỡ băng hiện ra trực tiếp nhờ ", False, None), ("PROGRESS_STORE", True, C_BLUE), (" trên RAM.", False, None)],
        ],
        font_size=14.5,
        space_after=8,
    )
    set_notes(
        s5,
        "[2:50 – 3:40] Thuật toán thứ nhất giải quyết dứt điểm lỗi Timeout 60–100 giây. Khi người dùng tải tệp 90 phút, "
        "FastAPI lưu tệp, đẩy việc bóc băng vào BackgroundTasks và trả ngay mã HTTP 202 Accepted chỉ trong 0,07 giây. "
        "Sau đó giao diện dùng vòng lặp Polling mỗi 3 giây cập nhật tiến độ từ 0 đến 100%.",
    )

    # =========================================================================
    # SLIDE 6: THUẬT TOÁN 2 - CHUYỂN NÓNG HYBRID AI (MID-PROCESS FALLBACK)
    # =========================================================================
    s6 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s6)
    add_header_footer(s6, "Phần 3 • Thuật toán cốt lõi (2/3)", "Thuật Toán 2 — Chuyển Nóng Hybrid AI (Mid-Process Fallback)", 6, TOTAL)

    add_step_flow(
        s6,
        1.32,
        [
            ("01", "Chia Nhỏ PyAV", "Cắt tệp dài thành các\nđoạn 4 phút (16kHz)\nDung lượng ~1,8MB", C_NAVY),
            ("02", "Bắt Lỗi Từng Đoạn", "Try-Catch kiểm tra\ntrạng thái mạng trên\nTỪNG phân đoạn i", C_BLUE),
            ("03", "Chuyển Nóng Local", "Rớt mạng -> Chuyển\nngay Faster-Whisper\n(int8) trong <= 2,5s", C_GOLD),
            ("04", "Commit SQLite", "Lưu bền vững sau\nMỖI đoạn 4 phút\nBảo toàn 100% dữ liệu", C_GREEN),
        ],
    )

    add_accent_card(
        s6,
        0.50, 3.78, 11.15, 2.05,
        "ĐẢM BẢO LIỀN MẠCH KHI ĐỨT MẠNG GIỮA CHỪNG",
        [
            [("• ", True, C_GOLD), ("Không hủy phiên làm việc:", True, C_NAVY), (" Rớt mạng ở đoạn 5/13 → ", False, None), ("Local Faster-Whisper", True, C_GOLD), (" bóc tiếp ngay đoạn 5, giữ nguyên đoạn 1..4.", False, None)],
            [("• ", True, C_NAVY), ("Không lệch mốc thời gian:", True, C_NAVY), (" Công thức bù độ lệch ", False, None), ("T = i × 240 + t", True, C_NAVY), (" giữ mốc ", False, None), ("[MM:SS]", True, C_NAVY), (" chính xác từng giây.", False, None)],
            [("• ", True, C_GREEN), ("Tầng dự phòng Partial Persistence:", True, C_NAVY), (" ", False, None), ("Commit SQLite liên tục", True, C_GREEN), (" chống mất chữ ngay cả khi sập nguồn.", False, None)],
        ],
        accent=C_GOLD,
        bg=C_BG_GOLD,
        title_size=14.0,
        body_size=14.0,
    )
    set_notes(
        s6,
        "[3:40 – 4:35] Thuật toán thứ hai đảm bảo hệ thống không bao giờ hỏng giữa chừng khi mất WiFi. PyAV cắt tệp thành từng "
        "chunk 4 phút. Khối Try-Catch kiểm tra lỗi trên từng chunk: nếu mất mạng tại đoạn 5, hệ thống lập tức chuyển sang Local "
        "Faster-Whisper int8 xử lý tiếp ngay đoạn 5, và commit SQLite sau mỗi đoạn để bảo toàn 100% dữ liệu.",
    )

    # =========================================================================
    # SLIDE 7: THUẬT TOÁN 3 - ZERO-HALLUCINATION & CHUẨN HÓA NĐ30
    # =========================================================================
    s7 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s7)
    add_header_footer(s7, "Phần 3 • Thuật toán cốt lõi (3/3)", "Thuật Toán 3 — Zero-Hallucination & Chuẩn Hóa NĐ30", 7, TOTAL)

    add_accent_card(
        s7,
        0.50, 1.30, 5.90, 4.45,
        "SLIDING-WINDOW MAP-REDUCE (CHỐNG ẢO GIÁC)",
        [
            [("• ", True, C_NAVY), ("Chia cửa sổ 4.000 ký tự:", True, C_NAVY), (" Tránh quá tải ngữ cảnh với biên bản họp dài 1–2 giờ.", False, None)],
            [("• ", True, C_BLUE), ("Zero-Hallucination:", True, C_NAVY), (" Giữ nguyên số liệu, tên đại biểu và kết luận (", False, None), ("temperature = 0.1", True, C_BLUE), (").", False, None)],
            [("• ", True, C_GREEN), ("Sửa đồng âm tiếng Việt:", True, C_NAVY), (" Áp dụng ", False, None), ("28 luật Regex (> 45 biến thể)", True, C_GREEN), (" chuyên ngành hành chính.", False, None)],
            [("• ", True, C_GOLD), ("Trích xuất JSON Nhiệm vụ:", True, C_NAVY), (" Tự động tách đầu việc, người phụ trách và hạn hoàn thành.", False, None)],
        ],
        accent=C_NAVY,
        bg=C_BG_BLUE,
        title_size=14.5,
        body_size=14.2,
    )

    add_accent_card(
        s7,
        6.68, 1.30, 5.65, 4.45,
        "CHUẨN HÓA NGHỊ ĐỊNH 30 & HỌC MẪU .DOCX",
        [
            [("• ", True, C_GREEN), ("Sinh Biên bản 3 phần chuẩn:", True, C_NAVY), (" Thông tin chung, Diễn biến chi tiết & Kết luận giao việc.", False, None)],
            [("• ", True, C_NAVY), ("Khung giấy A4 chế độ kép:", True, C_NAVY), (" Đổi 1-nhấp giữa ", False, None), ("Biên bản (BB-CH)", True, C_NAVY), (" và ", False, None), ("Thông báo (TB-CH)", True, C_BLUE), (" chuẩn NĐ30.", False, None)],
            [("• ", True, C_GOLD), ("Học Biểu mẫu .DOCX riêng:", True, C_NAVY), (" Dùng ", False, None), ("python-docx", True, C_GOLD), (" bóc cấu trúc bảng/đề mục và điền khớp 100% mẫu đơn vị.", False, None)],
            [("• ", True, C_BLUE), ("Xuất Word (.doc) & Đối soát:", True, C_NAVY), (" Giữ nguyên Quốc hiệu, chữ ký và tua ", False, None), ("Click-to-seek", True, C_BLUE), (".", False, None)],
        ],
        accent=C_GREEN,
        bg=C_BG_GREEN,
        title_size=14.5,
        body_size=14.2,
    )
    set_notes(
        s7,
        "[4:35 – 5:30] Thuật toán thứ ba xử lý bài toán chống bịa đặt số liệu và chuẩn hóa hành chính. Bản gỡ băng dài được "
        "chia cửa sổ 4.000 ký tự theo cơ chế Sliding-Window Map-Reduce kết hợp 28 luật sửa đồng âm tiếng Việt, sinh Biên bản 3 phần "
        "chuẩn Nghị định 30 và cho phép tải file .DOCX riêng của cơ quan để AI tự điền đúng mẫu.",
    )

    # =========================================================================
    # SLIDE 8: THỰC NGHIỆM & ĐÁNH GIÁ (BENCHMARK)
    # =========================================================================
    s8 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s8)
    add_header_footer(s8, "Phần 4 • Thực nghiệm định lượng", "Thực Nghiệm & Đánh Giá (Benchmark)", 8, TOTAL)

    # Trái: Biểu đồ cột native PowerPoint so sánh thời gian xử lý 15p / 52p / 90p
    chart_frame = s8.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.50), Inches(1.24), Inches(5.85), Inches(4.55))
    chart_frame.adjustments[0] = 0.03
    chart_frame.fill.solid()
    chart_frame.fill.fore_color.rgb = C_WHITE
    chart_frame.line.color.rgb = C_LINE
    chart_frame.line.width = PptPt(0.75)

    tb_ct = s8.shapes.add_textbox(Inches(0.62), Inches(1.34), Inches(5.60), Inches(0.36))
    pct = tb_ct.text_frame.paragraphs[0]
    pct.alignment = PP_ALIGN.CENTER
    rct = pct.add_run()
    rct.text = "THỜI GIAN XỬ LÝ TOÀN TRÌNH (GIÂY): CLOUD VS LOCAL GPU"
    rct.font.name = FONT_PPT
    rct.font.size = PptPt(11.5)
    rct.font.bold = True
    rct.font.color.rgb = C_NAVY

    chart_data = CategoryChartData()
    chart_data.categories = ["15 phút\n(14MB)", "52 phút\n(53MB)", "90 phút\n(92MB)"]
    chart_data.add_series("Cloud Gemini (~36x RT)", (28, 86, 148))
    chart_data.add_series("Local GPU int8 (~10x RT)", (95, 310, 540))

    ch_shape = s8.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.66), Inches(1.74), Inches(5.52), Inches(3.92), chart_data
    )
    chart = ch_shape.chart
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.name = FONT_PPT
    chart.legend.font.size = PptPt(11)

    va = chart.value_axis
    va.minimum_scale = 0.0
    va.maximum_scale = 600.0
    va.major_unit = 100.0
    va.tick_labels.font.name = FONT_PPT
    va.tick_labels.font.size = PptPt(10.5)
    chart.category_axis.tick_labels.font.name = FONT_PPT
    chart.category_axis.tick_labels.font.size = PptPt(11)

    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.font.name = FONT_PPT
    plot.data_labels.font.size = PptPt(10.5)
    plot.data_labels.font.bold = True
    plot.data_labels.number_format = '0"s"'
    plot.series[0].format.fill.solid()
    plot.series[0].format.fill.fore_color.rgb = C_NAVY
    plot.series[1].format.fill.solid()
    plot.series[1].format.fill.fore_color.rgb = C_GOLD_BRIGHT

    # Phải: 4 kết quả thực nghiệm nổi bật đúng yêu cầu (giữ an toàn phía trên Chim Lạc)
    add_accent_card(
        s8,
        6.58, 1.24, 5.72, 4.55,
        "KẾT QUẢ BENCHMARK & KIỂM THỬ HỆ THỐNG",
        [
            [("• ", True, C_NAVY), ("Tốc độ phản hồi:", True, C_NAVY), (" Mã HTTP 202 luôn ", False, None), ("< 0,11 giây (0% Timeout)", True, C_GREEN), (" cho tệp 14MB – 92MB.", False, None)],
            [("• ", True, C_GREEN), ("Độ chính xác Tiếng Việt:", True, C_NAVY), (" Đạt ", False, None), ("98,4%", True, C_GREEN), (" (Cloud Gemini) và ", False, None), ("94,6%", True, C_BLUE), (" (Local Whisper).", False, None)],
            [("• ", True, C_GOLD), ("Chống rớt mạng:", True, C_NAVY), (" Chuyển đổi Offline thành công trong ", False, None), ("2,1s – 2,5s", True, C_GOLD), (", giữ 100% dữ liệu.", False, None)],
            [("• ", True, C_BLUE), ("Kiểm thử hộp đen:", True, C_NAVY), (" Đạt ", False, None), ("12/12 Test Cases PASS", True, C_GREEN), (" (F1 Task = 96,5%; HTTP 206 < 45ms).", False, None)],
            [("• ", True, C_MUTED), ("Môi trường đo:", True, C_MUTED), (" Core i7 / 16GB RAM / RTX 3060 6GB (hỗ trợ hạ CPU 6 luồng).", False, C_MUTED)],
        ],
        accent=C_GREEN,
        bg=C_BG_SOFT,
        title_size=14.5,
        body_size=14.0,
    )
    set_notes(
        s8,
        "[5:30 – 6:30] Trên môi trường thực nghiệm với 3 tệp âm thanh 15, 52 và 90 phút: phản hồi HTTP 202 luôn dưới 0,11 giây, "
        "độ chính xác tiếng Việt đạt 98,4% trên Cloud và 94,6% trên Local; rút mạng giữa chừng chuyển Offline trong 2,1 đến 2,5 giây "
        "và 12/12 Test Cases kiểm thử hộp đen đều đạt 100%.",
    )

    # =========================================================================
    # SLIDE 9: KỊCH BẢN LIVE DEMO (TRỌNG TÂM)
    # =========================================================================
    s9 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s9)
    add_header_footer(s9, "Phần 4 • Trình diễn trực tiếp (2 phút 30 giây)", "Kịch Bản Live Demo (Trọng Tâm)", 9, TOTAL)

    demo_steps = [
        ("01", "Nạp tệp dài 52 phút", "Chứng minh phản hồi HTTP 202 tức thì (~0,07s) & thanh tiến trình Polling 3s.", C_NAVY),
        ("02", "Rút cáp mạng / Tắt WiFi đột ngột", "Quan sát hệ thống tự chuyển Offline (<= 2,5s) sang Local AI, không mất chữ.", C_RED),
        ("03", "Khung giấy A4 & Học file .DOCX", "Đổi chế độ Biên bản / Thông báo NĐ30 & tải biểu mẫu .DOCX riêng của đơn vị.", C_GOLD),
        ("04", "Tua âm thanh Click-to-seek", "Nhấp trực tiếp mốc [MM:SS] nghe đối soát băng gốc (độ trễ < 45ms, HTTP 206).", C_BLUE),
        ("05", "Hỏi đáp Copilot & Xuất Word (.doc)", "Hỏi đáp số liệu cuộc họp không bịa đặt & tải tệp Word chuẩn thể thức NĐ30.", C_GREEN),
    ]

    y = 1.20
    for idx_d, (num, head, desc, col) in enumerate(demo_steps):
        row_w = 11.15 if idx_d >= 3 else 12.10
        row_bg = s9.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.50), Inches(y), Inches(row_w), Inches(0.76))
        row_bg.adjustments[0] = 0.08
        row_bg.fill.solid()
        row_bg.fill.fore_color.rgb = C_BG_SOFT
        row_bg.line.color.rgb = C_LINE
        row_bg.line.width = PptPt(0.75)

        badge = s9.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.64), Inches(y + 0.13), Inches(0.64), Inches(0.50))
        badge.adjustments[0] = 0.15
        badge.fill.solid()
        badge.fill.fore_color.rgb = col
        badge.line.fill.background()
        tf_b = badge.text_frame
        tf_b.margin_left = tf_b.margin_right = tf_b.margin_top = tf_b.margin_bottom = 0
        tf_b.vertical_anchor = MSO_ANCHOR.MIDDLE
        pb = tf_b.paragraphs[0]
        pb.alignment = PP_ALIGN.CENTER
        rb = pb.add_run()
        rb.text = num
        rb.font.name = FONT_PPT
        rb.font.size = PptPt(15)
        rb.font.bold = True
        rb.font.color.rgb = C_WHITE

        tb = s9.shapes.add_textbox(Inches(1.44), Inches(y + 0.08), Inches(row_w - 1.08), Inches(0.60))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = 0
        p = tf.paragraphs[0]
        add_rich_runs(p, [(head + ": ", True, col), (desc, False, C_TEXT)], 14.0)
        y += 0.86

    # Dòng dự phòng ngắn ở đáy vùng an toàn (trên dải sóng xanh)
    tb_bk = s9.shapes.add_textbox(Inches(0.55), Inches(5.60), Inches(10.50), Inches(0.36))
    pbk = tb_bk.text_frame.paragraphs[0]
    add_rich_runs(
        pbk,
        [
            ("Khởi chạy & Dự phòng: ", True, C_NAVY),
            ("Chạy 1-nhấp tại ", False, C_MUTED),
            ("http://localhost:8000 (start_demo.bat)", True, C_BLUE),
            (" — sẵn sàng chế độ ", False, C_MUTED),
            ("100% Local Offline", True, C_GREEN),
            (".", False, C_MUTED),
        ],
        13.0,
    )
    set_notes(
        s9,
        "[6:30 – 9:00] Kính mời Quý Thầy Cô theo dõi 5 thao tác trực tiếp trên hệ thống tại localhost:8000: "
        "(1) Nạp tệp 52 phút xem HTTP 202; (2) Tắt WiFi xem chuyển nóng Offline <= 2,5s; (3) Đổi chế độ A4 NĐ30 & nạp mẫu .DOCX; "
        "(4) Nhấp mốc [MM:SS] nghe lại < 45ms; (5) Hỏi đáp Copilot và xuất file Word .doc.",
    )

    # =========================================================================
    # SLIDE 10: KẾT LUẬN & HƯỚNG PHÁT TRIỂN
    # =========================================================================
    s10 = prs.slides.add_slide(prs.slide_layouts[12])
    remove_all_placeholders(s10)
    add_header_footer(s10, "Phần 5 • Tổng kết & Cảm ơn", "Kết Luận & Hướng Phát Triển", 10, TOTAL)

    add_accent_card(
        s10,
        0.50, 1.30, 5.95, 3.25,
        "KẾT QUẢ ĐẠT ĐƯỢC",
        [
            [("• ", True, C_GREEN), ("Đạt 100% mục tiêu kỹ thuật:", True, C_NAVY), (" Giải quyết triệt để bài toán ", False, None), ("thời gian, độ chính xác và bảo mật", True, C_GREEN), (".", False, None)],
            [("• ", True, C_NAVY), ("Vận hành bền bỉ:", True, C_NAVY), (" Single-Port 8000, ", False, None), ("0% Timeout", True, C_NAVY), (", tự chuyển Offline <= 2,5s.", False, None)],
            [("• ", True, C_BLUE), ("Sẵn sàng thực tiễn:", True, C_NAVY), (" Chuẩn ", False, None), ("Nghị định 30", True, C_BLUE), (", học mẫu .DOCX, đạt ", False, None), ("12/12 Test Cases", True, C_GREEN), (".", False, None)],
        ],
        accent=C_NAVY,
        bg=C_BG_BLUE,
        title_size=15.0,
        body_size=14.2,
    )

    add_accent_card(
        s10,
        6.80, 1.30, 6.00, 3.25,
        "HƯỚNG PHÁT TRIỂN TIẾP THEO",
        [
            [("• ", True, C_GOLD), ("Sinh trắc học giọng nói:", True, C_NAVY), (" Tích hợp ", False, None), ("Speaker Diarization (pyannote.audio)", True, C_GOLD), (" tự gán tên đại biểu.", False, None)],
            [("• ", True, C_GREEN), ("Chữ ký số PKI:", True, C_NAVY), (" Tích hợp ký số ", False, None), ("USB Token / SIM PKI", True, C_GREEN), (" trực tiếp lên Biên bản & Thông báo.", False, None)],
            [("• ", True, C_BLUE), ("Hệ sinh thái e-Office:", True, C_NAVY), (" Liên thông đồng bộ nhiệm vụ sang ", False, None), ("e-Office, Calendar và Teams", True, C_BLUE), (".", False, None)],
        ],
        accent=C_GREEN,
        bg=C_BG_GREEN,
        title_size=15.0,
        body_size=14.2,
    )

    # Banner Cảm ơn gọn đẹp, chừa góc phải cho Chim Lạc
    thanks = s10.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.50), Inches(4.78), Inches(10.50), Inches(1.16))
    thanks.adjustments[0] = 0.08
    thanks.fill.solid()
    thanks.fill.fore_color.rgb = C_NAVY
    thanks.line.fill.background()
    tft = thanks.text_frame
    tft.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tft.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = "XIN CHÂN THÀNH CẢM ƠN QUÝ THẦY CÔ HỘI ĐỒNG!"
    r1.font.name = FONT_PPT
    r1.font.size = PptPt(21)
    r1.font.bold = True
    r1.font.color.rgb = C_WHITE

    p2 = tft.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    p2.space_before = PptPt(5)
    r2 = p2.add_run()
    r2.text = "Kính mời Quý Thầy Cô đặt câu hỏi phản biện (Q&A)  •  Lê Trọng Phúc Hậu (123000926) & Lê Trần Tiến Luật (123001237)"
    r2.font.name = FONT_PPT
    r2.font.size = PptPt(12.5)
    r2.font.color.rgb = PptRGB(0xBF, 0xDB, 0xFE)

    set_notes(
        s10,
        "[9:00 – 10:00] Tổng kết lại, đề tài đã hoàn thành 100% mục tiêu kỹ thuật về tốc độ, độ chính xác và bảo mật dữ liệu nội bộ. "
        "Hướng phát triển tiếp theo của nhóm là định danh giọng nói sinh trắc học, tích hợp chữ ký số PKI và liên thông e-Office. "
        "Xin chân thành cảm ơn Quý Thầy Cô Hội đồng đã lắng nghe và kính mời Quý Thầy Cô đặt câu hỏi phản biện!",
    )

    PPTX_OUT_DIR.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(PPTX_OUT_ROOT))
    shutil.copy2(PPTX_OUT_ROOT, PPTX_OUT_DIR)
    return {
        "out_root": str(PPTX_OUT_ROOT),
        "out_dir": str(PPTX_OUT_DIR),
        "slides": len(prs.slides),
        "size_bytes": PPTX_OUT_ROOT.stat().st_size,
    }


def main() -> None:
    w_res = update_word_report()
    p_res = build_10min_presentation()
    print("[OK] NHIỆM VỤ 1 (WORD):", w_res)
    print("[OK] NHIỆM VỤ 2 (PPTX):", p_res)


if __name__ == "__main__":
    main()

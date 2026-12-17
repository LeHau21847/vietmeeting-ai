"""
scripts/generate_ptud_slides_pptx.py

Tạo bộ Slide thuyết trình PowerPoint (.pptx) cho Báo cáo Học phần Phát triển ứng dụng (PTUD)
- Khoa Công nghệ Thông tin - Trường Đại học Lạc Hồng.
- Đề tài: Xây dựng hệ thống ghi âm, bóc băng và lập biên bản cuộc họp thông minh VietMeeting AI
- GVHD: Hồ Ngọc Hoàng Long
- Lớp: 23CT112
- SVTH:
    1. Lê Trọng Phúc Hậu - 123000926 (Trưởng nhóm)
    2. Lê Trần Tiến Luật - 123001237
"""

from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

BASE_OUT = Path(__file__).resolve().parent.parent / "BaoCao_PTUD_VietMeetingAI"
DIR_SLIDES = BASE_OUT / "2_Slide_ThuyetTrinh"
DIR_MODELS = BASE_OUT / "3_MoHinh_BieuMau_KetQua" / "SoDo_MoHinh_HeThong"
DIR_SLIDES.mkdir(parents=True, exist_ok=True)
OUT_PPTX = DIR_SLIDES / "Slide_BaoCao_PTUD_VietMeetingAI.pptx"

C_NAVY = RGBColor(15, 23, 42)
C_BLUE = RGBColor(30, 64, 175)
C_ROYAL = RGBColor(37, 99, 235)
C_SKY = RGBColor(56, 189, 248)
C_GREEN = RGBColor(21, 128, 61)
C_AMBER = RGBColor(217, 119, 6)
C_WHITE = RGBColor(255, 255, 255)
C_BG_LIGHT = RGBColor(248, 250, 252)
C_CARD_BORDER = RGBColor(203, 213, 225)
C_TEXT_DARK = RGBColor(15, 23, 42)
C_TEXT_MUTED = RGBColor(71, 85, 105)


def add_header_footer(slide, slide_num: int, total_slides: int, section_tag: str, title_text: str) -> None:
    # Background canvas
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_BG_LIGHT
    bg.line.fill.background()

    # Top Navy Banner
    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.95))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = C_NAVY
    hdr.line.fill.background()

    # Section Pill
    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.45), Inches(0.14), Inches(2.5), Inches(0.28))
    pill.fill.solid()
    pill.fill.fore_color.rgb = C_ROYAL
    pill.line.fill.background()
    tf_p = pill.text_frame
    tf_p.margin_left = tf_p.margin_right = tf_p.margin_top = tf_p.margin_bottom = 0
    p_p = tf_p.paragraphs[0]
    p_p.alignment = PP_ALIGN.CENTER
    r_p = p_p.add_run()
    r_p.text = section_tag
    r_p.font.name = "Arial"
    r_p.font.size = Pt(10)
    r_p.font.bold = True
    r_p.font.color.rgb = C_WHITE

    # Title in Header
    tb = slide.shapes.add_textbox(Inches(0.45), Inches(0.44), Inches(11.8), Inches(0.45))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = 0
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title_text
    r.font.name = "Arial"
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    # Bottom Footer Bar
    ftr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(7.12), Inches(13.333), Inches(0.38))
    ftr.fill.solid()
    ftr.fill.fore_color.rgb = RGBColor(226, 232, 240)
    ftr.line.fill.background()

    tb_f = slide.shapes.add_textbox(Inches(0.45), Inches(7.16), Inches(10.8), Inches(0.3))
    p_f = tb_f.text_frame.paragraphs[0]
    r_f = p_f.add_run()
    r_f.text = (
        "Báo cáo Học phần Phát triển ứng dụng • Lớp 23CT112 • GVHD: Hồ Ngọc Hoàng Long • "
        "SVTH: Lê Trọng Phúc Hậu (123000926) & Lê Trần Tiến Luật (123001237)"
    )
    r_f.font.name = "Arial"
    r_f.font.size = Pt(10)
    r_f.font.color.rgb = C_TEXT_MUTED

    tb_n = slide.shapes.add_textbox(Inches(11.8), Inches(7.16), Inches(1.1), Inches(0.3))
    p_n = tb_n.text_frame.paragraphs[0]
    p_n.alignment = PP_ALIGN.RIGHT
    r_n = p_n.add_run()
    r_n.text = f"Slide {slide_num}/{total_slides}"
    r_n.font.name = "Arial"
    r_n.font.size = Pt(10)
    r_n.font.bold = True
    r_n.font.color.rgb = C_BLUE


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullets: list[str],
    header_color: RGBColor = C_BLUE,
    body_font_pt: int = 13,
) -> None:
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    card.adjustments[0] = 0.03
    card.fill.solid()
    card.fill.fore_color.rgb = C_WHITE
    card.line.color.rgb = C_CARD_BORDER
    card.line.width = Pt(1.2)

    hdr = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(0.48),
    )
    hdr.adjustments[0] = 0.03
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = header_color
    hdr.line.fill.background()

    tf_h = hdr.text_frame
    tf_h.margin_left = Inches(0.18)
    p_h = tf_h.paragraphs[0]
    r_h = p_h.add_run()
    r_h.text = title
    r_h.font.name = "Arial"
    r_h.font.size = Pt(14)
    r_h.font.bold = True
    r_h.font.color.rgb = C_WHITE

    tb = slide.shapes.add_textbox(
        Inches(left + 0.14),
        Inches(top + 0.56),
        Inches(width - 0.28),
        Inches(height - 0.64),
    )
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, b_txt in enumerate(bullets):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(5)
        r = p.add_run()
        r.text = b_txt
        r.font.name = "Arial"
        r.font.size = Pt(body_font_pt)
        r.font.color.rgb = C_TEXT_DARK
        if b_txt.startswith(("•", "1.", "2.", "3.", "4.", "5.", "6.", "[")):
            r.font.bold = b_txt.endswith(":")


def build_slides() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]
    total_slides = 15

    # =======================================================================
    # SLIDE 1: TRANG BÌA (COVER SLIDE)
    # =======================================================================
    s1 = prs.slides.add_slide(blank_layout)
    bg1 = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg1.fill.solid()
    bg1.fill.fore_color.rgb = C_NAVY
    bg1.line.fill.background()

    # Accent stripe
    stripe = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = C_SKY
    stripe.line.fill.background()

    tb_uni = s1.shapes.add_textbox(Inches(0.9), Inches(0.55), Inches(11.5), Inches(1.1))
    tf_uni = tb_uni.text_frame
    p_u1 = tf_uni.paragraphs[0]
    r_u1 = p_u1.add_run()
    r_u1.text = "TRƯỜNG ĐẠI HỌC LẠC HỒNG  •  KHOA CÔNG NGHỆ THÔNG TIN"
    r_u1.font.name = "Arial"
    r_u1.font.size = Pt(16)
    r_u1.font.bold = True
    r_u1.font.color.rgb = C_SKY

    badge = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(1.3), Inches(5.3), Inches(0.52))
    badge.fill.solid()
    badge.fill.fore_color.rgb = C_ROYAL
    badge.line.fill.background()
    p_b = badge.text_frame.paragraphs[0]
    p_b.alignment = PP_ALIGN.CENTER
    r_b = p_b.add_run()
    r_b.text = "BÁO CÁO HỌC PHẦN PHÁT TRIỂN ỨNG DỤNG"
    r_b.font.name = "Arial"
    r_b.font.size = Pt(15)
    r_b.font.bold = True
    r_b.font.color.rgb = C_WHITE

    tb_title = s1.shapes.add_textbox(Inches(0.9), Inches(2.05), Inches(11.6), Inches(2.1))
    tf_t = tb_title.text_frame
    tf_t.word_wrap = True
    p_t1 = tf_t.paragraphs[0]
    r_t1 = p_t1.add_run()
    r_t1.text = "ĐỀ TÀI: XÂY DỰNG HỆ THỐNG GHI ÂM, BÓC BĂNG VÀ\nLẬP BIÊN BẢN CUỘC HỌP THÔNG MINH VIETMEETING AI"
    r_t1.font.name = "Arial"
    r_t1.font.size = Pt(30)
    r_t1.font.bold = True
    r_t1.font.color.rgb = C_WHITE

    p_t2 = tf_t.add_paragraph()
    p_t2.space_before = Pt(12)
    r_t2 = p_t2.add_run()
    r_t2.text = "Kiến trúc Hybrid Cloud & Local Offline AI • Chống Timeout HTTP 202 • Chuẩn Nghị định 30/2020/NĐ-CP & Học Biểu mẫu .DOCX"
    r_t2.font.name = "Arial"
    r_t2.font.size = Pt(15)
    r_t2.font.color.rgb = RGBColor(148, 163, 184)

    # Info cards on Cover
    info_card = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.9), Inches(4.55), Inches(11.5), Inches(2.2))
    info_card.adjustments[0] = 0.04
    info_card.fill.solid()
    info_card.fill.fore_color.rgb = RGBColor(30, 41, 59)
    info_card.line.color.rgb = RGBColor(59, 130, 246)
    info_card.line.width = Pt(1.5)

    tb_info = s1.shapes.add_textbox(Inches(1.2), Inches(4.72), Inches(10.9), Inches(1.9))
    tf_i = tb_info.text_frame
    tf_i.word_wrap = True
    info_lines = [
        ("GIẢNG VIÊN HƯỚNG DẪN:  ", "Thầy Hồ Ngọc Hoàng Long"),
        ("LỚP HỌC PHẦN:  ", "23CT112  —  Khoa Công nghệ Thông tin"),
        ("SINH VIÊN THỰC HIỆN 1 (TRƯỞNG NHÓM):  ", "Lê Trọng Phúc Hậu   |   MSSV: 123000926   |   Lớp: 23CT112"),
        ("SINH VIÊN THỰC HIỆN 2 (THÀNH VIÊN):  ", "Lê Trần Tiến Luật    |   MSSV: 123001237   |   Lớp: 23CT112"),
    ]
    for idx, (k, v) in enumerate(info_lines):
        p = tf_i.paragraphs[0] if idx == 0 else tf_i.add_paragraph()
        p.space_after = Pt(6)
        rk = p.add_run()
        rk.text = k
        rk.font.name = "Arial"
        rk.font.size = Pt(15)
        rk.font.bold = True
        rk.font.color.rgb = C_SKY
        rv = p.add_run()
        rv.text = v
        rv.font.name = "Arial"
        rv.font.size = Pt(15)
        rv.font.bold = True
        rv.font.color.rgb = C_WHITE

    # =======================================================================
    # SLIDE 2: BỐ CỤC TRÌNH BÀY & PHÂN CÔNG NHÓM
    # =======================================================================
    s2 = prs.slides.add_slide(blank_layout)
    add_header_footer(s2, 2, total_slides, "TỔNG QUAN", "CẤU TRÚC BÁO CÁO HỌC PHẦN & PHÂN CÔNG NHIỆM VỤ NHÓM")
    add_card(
        s2, 0.45, 1.2, 5.9, 5.65,
        "MẠCH NỘI DUNG BÁO CÁO (5 PHẦN TRỌNG TÂM)",
        [
            "• PHẦN 1 — ĐẶT VẤN ĐỀ & MỤC TIÊU ĐỀ TÀI:",
            "  Thực trạng gỡ băng, lập biên bản họp tại Việt Nam và bảng so sánh với các hệ thống quốc tế.",
            "• PHẦN 2 — CƠ SỞ LÝ THUYẾT & CÔNG NGHỆ (TECH STACK):",
            "  FastAPI Async, Expo React Native Web PWA, Hybrid AI (Gemini 2.5 + Local Whisper/Ollama), SQLite.",
            "• PHẦN 3 — PHÂN TÍCH & THIẾT KẾ HỆ THỐNG:",
            "  Sơ đồ Use Case (12 chức năng), Kiến trúc Single-Port, Chống Timeout HTTP 202, Chống rớt mạng giữa chừng & ERD.",
            "• PHẦN 4 — KẾT QUẢ TRIỂN KHAI & DEMO SẢN PHẨM:",
            "  Giao diện thực tế, Khung giấy A4 Nghị định 30, Học biểu mẫu .DOCX riêng & Trình phát Click-to-Seek.",
            "• PHẦN 5 — KẾT LUẬN & HƯỚNG PHÁT TRIỂN",
        ],
        header_color=C_BLUE,
    )
    add_card(
        s2, 6.65, 1.2, 6.23, 5.65,
        "PHÂN CÔNG NHIỆM VỤ THÀNH VIÊN (LỚP 23CT112)",
        [
            "1. Lê Trọng Phúc Hậu — MSSV: 123000926 (Trưởng nhóm):",
            "  • Thiết kế kiến trúc tổng thể Hybrid Cloud – Local AI & CSDL SQLite Async (SQLAlchemy 2.0).",
            "  • Xây dựng Backend FastAPI, kiến trúc chống Timeout (HTTP 202 Accepted + BackgroundTasks).",
            "  • Phát triển bộ cắt âm thanh PyAV (4 phút/chunk), thuật toán Sliding-Window Map-Reduce.",
            "  • Xây dựng cơ chế Chống rớt mạng giữa chừng (Mid-Process Fallback) & Học biểu mẫu .DOCX.",
            "",
            "2. Lê Trần Tiến Luật — MSSV: 123001237 (Thành viên):",
            "  • Thiết kế giao diện đa nền tảng Expo React Native Web (HomeScreen, RecordingScreen, AIConfigModal).",
            "  • Xây dựng Khung giấy A4 chuẩn Nghị định 30/2020/NĐ-CP & Trình phát âm thanh Click-to-Seek [MM:SS].",
            "  • Phát triển giao diện AI Text Studio, VietMeeting Copilot Q&A & Offline PWA Service Worker (sw.js).",
            "  • Kiểm thử tích hợp hệ thống, thiết kế biểu mẫu triển khai và biên soạn báo cáo học phần.",
        ],
        header_color=C_GREEN,
    )

    # =======================================================================
    # SLIDE 3: PHẦN 1 - ĐẶT VẤN ĐỀ & TÍNH CẤP THIẾT
    # =======================================================================
    s3 = prs.slides.add_slide(blank_layout)
    add_header_footer(s3, 3, total_slides, "PHẦN 1: MỞ ĐẦU", "TÍNH CẤP THIẾT CỦA ĐỀ TÀI & BÀI TOÁN THỰC TIỄN")
    add_card(
        s3, 0.45, 1.2, 6.0, 5.65,
        "THỰC TRẠNG CÔNG TÁC LẬP BIÊN BẢN CUỘC HỌP",
        [
            "• Tốn kém thời gian & nhân lực văn thư:",
            "  Một cuộc họp dài 60 phút cần trung bình 3 – 5 giờ để thư ký nghe lại băng ghi âm, gỡ băng thủ công và trình bày biên bản.",
            "• Đòi hỏi khắt khe về thể thức hành chính:",
            "  Các cơ quan, đơn vị tại Việt Nam bắt buộc tuân thủ thể thức Nghị định 30/2020/NĐ-CP hoặc biểu mẫu .DOCX nội bộ riêng.",
            "• Dễ thất thoát đầu việc sau cuộc họp:",
            "  Các chỉ đạo, kết luận và phân công trách nhiệm thường nằm rải rác trong lời thoại dài, dẫn đến chậm trễ theo dõi tiến độ.",
        ],
        header_color=C_AMBER,
        body_font_pt=14,
    )
    add_card(
        s3, 6.75, 1.2, 6.13, 5.65,
        "HẠN CHẾ CỦA CÁC CÔNG CỤ HIỆN CÓ TRÊN THỊ TRƯỜNG",
        [
            "• Nhận diện tiếng Việt chuyên ngành còn yếu:",
            "  Các công cụ ngoại (Otter.ai, Fireflies.ai) thường nhận diện sai chức danh, tên riêng lãnh đạo, địa danh và thuật ngữ pháp lý Việt Nam.",
            "• Rủi ro đứt kết nối & Timeout trên tệp ghi âm dài:",
            "  Khi tải lên tệp âm thanh 50 – 120 phút, kiến trúc đồng bộ truyền thống thường bị văng lỗi HTTP Timeout sau 60 – 100 giây.",
            "• Phụ thuộc 100% vào Internet đám mây:",
            "  Khi mất WiFi đột ngột giữa chừng hoặc họp trong phòng bảo mật cách ly Internet, các công cụ Cloud hoàn toàn tê liệt.",
        ],
        header_color=C_BLUE,
        body_font_pt=14,
    )

    # =======================================================================
    # SLIDE 4: PHẦN 1 - MỤC TIÊU & BẢNG SO SÁNH HỆ THỐNG
    # =======================================================================
    s4 = prs.slides.add_slide(blank_layout)
    add_header_footer(s4, 4, total_slides, "PHẦN 1: MỞ ĐẦU", "MỤC TIÊU ĐỀ TÀI & SO SÁNH VỚI CÁC HỆ THỐNG TƯƠNG TỰ")
    add_card(
        s4, 0.45, 1.2, 12.43, 2.35,
        "5 MỤC TIÊU KỸ THUẬT CỐT LÕI CỦA HỆ THỐNG VIETMEETING AI",
        [
            "1. Bóc băng tiếng Việt nguyên văn 100% kèm mốc [MM:SS] cho tệp âm thanh dài (50-120 phút) qua thuật toán cắt chunk 4 phút bằng PyAV.",
            "2. Kiến trúc Bất đồng bộ Chống Timeout (FastAPI BackgroundTasks trả HTTP 202 Accepted trong 0.07s + Frontend Polling 3 giây).",
            "3. Bảo vệ chống rớt mạng giữa chừng (Mid-Process Seamless Fallback): Tự động chuyển nóng từ Cloud Gemini sang Local Whisper & Ollama ngay tại chunk đứt mạng + Commit SQLite sau mỗi chunk.",
            "4. Lập Biên bản cuộc họp & Thông báo kết luận chuẩn Nghị định 30/2020/NĐ-CP + Học trực tiếp tệp Biểu mẫu Word (.DOCX) riêng của từng đơn vị.",
            "5. Trình phát âm thanh HTTP Range 206 tua tức thì Click-to-Seek [MM:SS], Trích xuất bảng công việc (Tasks) & Trợ lý hỏi đáp VietMeeting Copilot.",
        ],
        header_color=C_BLUE,
        body_font_pt=12,
    )
    add_card(
        s4, 0.45, 3.75, 12.43, 3.15,
        "SO SÁNH VIETMEETING AI VỚI OTTER.AI / FIREFLIES.AI VÀ MEETILY",
        [
            "• Ngữ âm Tiếng Việt Hành chính:  Otter/Fireflies (Hạn chế)  |  Meetily (Trung bình)  |  VietMeeting AI (Chuyên sâu + Tầng sửa lỗi đồng âm tiếng Việt)",
            "• Kiến trúc Vận hành AI:  Otter/Fireflies (100% Cloud)  |  Meetily (Chỉ chạy Local)  |  VietMeeting AI (Hybrid Cloud Gemini 2.5 + Local Whisper & Ollama)",
            "• Khi rớt mạng ở phút thứ 20/50:  Otter/Fireflies (Lỗi hỏng toàn bộ file)  |  VietMeeting AI (Chuyển nóng sang Local Whisper ngay tại chunk bị rớt mạng)",
            "• Thể thức Nghị định 30 & Thông báo kết luận:  Otter/Fireflies/Meetily (Không có)  |  VietMeeting AI (Khung giấy A4 chuẩn 100% + Xuất Word .doc)",
            "• Học Biểu mẫu Word (.DOCX) riêng của cơ quan:  Otter/Fireflies/Meetily (Không có)  |  VietMeeting AI (Trích xuất đề mục & bảng từ .DOCX để điền tự động)",
        ],
        header_color=C_GREEN,
        body_font_pt=13,
    )

    # =======================================================================
    # SLIDE 5: PHẦN 2 - CƠ SỞ LÝ THUYẾT & CÔNG NGHỆ SỬ DỤNG
    # =======================================================================
    s5 = prs.slides.add_slide(blank_layout)
    add_header_footer(s5, 5, total_slides, "PHẦN 2: CÔNG NGHỆ", "CƠ SỞ LÝ THUYẾT & NỀN TẢNG CÔNG NGHỆ SỬ DỤNG (TECH STACK)")
    add_card(
        s5, 0.45, 1.2, 4.0, 5.65,
        "1. BACKEND & CƠ SỞ DỮ LIỆU",
        [
            "• Python 3.12 & FastAPI (ASGI Uvicorn):",
            "  Hiệu năng bất đồng bộ cao, tự động xác thực kiểu dữ liệu qua Pydantic v2 & sinh tài liệu OpenAPI 3.1.",
            "• FastAPI BackgroundTasks:",
            "  Xử lý ngầm pipeline âm thanh dài, trả mã HTTP 202 Accepted trong 0.07s.",
            "• SQLite Async (aiosqlite + SQLAlchemy 2.0):",
            "  CSDL nhúng chuẩn ACID, lưu Partial Transcript sau mỗi chunk 4 phút.",
            "• PyAV (FFmpeg binding) & python-docx:",
            "  Cắt âm thanh PCM 16kHz Mono & trích xuất cấu trúc biểu mẫu Word (.docx).",
        ],
        header_color=C_BLUE,
    )
    add_card(
        s5, 4.65, 1.2, 4.0, 5.65,
        "2. ĐỘNG CƠ HYBRID AI ENGINE",
        [
            "• Cloud Chủ lực — Google Gemini 2.5/2.0 Flash:",
            "  Multimodal Audio STT trực tiếp trên byte âm thanh + Sliding-Window Map-Reduce (maxOutputTokens 65536).",
            "• Local Offline STT — faster-whisper (int8):",
            "  Chạy cục bộ trên GPU CUDA hoặc tự động hạ cấp CPU int8, tích hợp bộ lọc khoảng lặng Silero VAD.",
            "• Local Offline LLM — Ollama Qwen2.5:1.5b:",
            "  Tổng hợp biên bản 3 phần & trích xuất JSON Tasks hoàn toàn không cần Internet.",
            "• Tầng dự phòng Extractive & Rule-based:",
            "  Đảm bảo 0% lỗi HTTP 503 trong mọi tình huống.",
        ],
        header_color=C_ROYAL,
    )
    add_card(
        s5, 8.85, 1.2, 4.03, 5.65,
        "3. FRONTEND & OFFLINE PWA",
        [
            "• Expo React Native & React Native Web:",
            "  TypeScript + React 18, biên dịch đa nền tảng (Web PWA & Mobile) từ một codebase.",
            "• Chuẩn giao diện Human-Crafted & Vercel UI:",
            "  100% Vector Icon (Feather/Ionicons), hiệu ứng Shimmer Progress, Vercel Toast, chế độ Sáng/Tối.",
            "• Offline-First PWA Service Worker (sw.js):",
            "  Tự động Pre-cache 36 tài nguyên tĩnh, cho phép nhấn F5 tải lại ứng dụng ngay cả khi đã rút dây mạng.",
        ],
        header_color=C_GREEN,
    )

    # =======================================================================
    # SLIDE 6..10: PHẦN 3 - CÁC SƠ ĐỒ PHÂN TÍCH & THIẾT KẾ HỆ THỐNG
    # =======================================================================
    diagram_slides = [
        (
            6, "PHẦN 3: THIẾT KẾ", "SƠ ĐỒ USE CASE TỔNG QUÁT & 12 CHỨC NĂNG CỐT LÕI",
            DIR_MODELS / "fig_3_1_usecase.png",
            "PHÂN TÍCH TÁC NHÂN & CA SỬ DỤNG",
            [
                "• 03 Tác nhân con người:",
                "  1. Thư ký cuộc họp (Ghi âm, tải file, biên tập A4, nạp mẫu .DOCX, xuất Word).",
                "  2. Người chủ trì (Xem KPI, duyệt Thông báo kết luận, kiểm soát nhiệm vụ).",
                "  3. Thành viên (Tra cứu Click-to-Seek, cập nhật việc, hỏi đáp Copilot).",
                "• 02 Tác nhân hệ thống AI:",
                "  Cloud Gemini API & Local Offline AI (Whisper + Ollama) phối hợp tự động.",
                "• 12 Bảng đặc tả Use Case:",
                "  Được trình bày chi tiết đầy đủ Luồng sự kiện & Ngoại lệ trong cuốn Báo cáo.",
            ],
        ),
        (
            7, "PHẦN 3: KIẾN TRÚC", "KIẾN TRÚC TỔNG THỂ HỆ THỐNG HYBRID CLOUD – LOCAL AI",
            DIR_MODELS / "fig_3_2_architecture.png",
            "ĐIỂM NỔI BẬT TRONG KIẾN TRÚC",
            [
                "• Kiến trúc Hợp nhất Single-Port (8000):",
                "  FastAPI phục vụ đồng thời RESTful API, luồng stream âm thanh HTTP 206 và giao diện Web PWA (mobile/dist).",
                "• Điều phối Hybrid Thông minh:",
                "  Kiểm tra kết nối Internet siêu tốc (<= 2.0s). Khi có mạng ưu tiên Gemini 2.5; khi mất mạng tự động chuyển sang Local Whisper & Ollama.",
                "• Lưu trữ Kép (SQLite + PROGRESS_STORE):",
                "  Đảm bảo tốc độ Polling 3 giây cực nhanh và an toàn dữ liệu bền vững.",
            ],
        ),
        (
            8, "PHẦN 3: THUẬT TOÁN", "LUỒNG BÓC BĂNG ĐA PHÂN ĐOẠN & CHỐNG RỚT MẠNG GIỮA CHỪNG",
            DIR_MODELS / "fig_3_3_activity_fallback.png",
            "CHUYỂN ĐỔI NÓNG (MID-PROCESS FALLBACK)",
            [
                "• Cắt phân đoạn 4 phút bằng PyAV:",
                "  Chuyển đổi mọi định dạng âm thanh về chuẩn 16kHz Mono MP3 (~1.8MB/chunk).",
                "• Bắt lỗi mạng trên TỪNG CHUNK:",
                "  Nếu rớt mạng đột ngột ở chunk thứ i, hệ thống gán ngay current_engine='local' và gọi faster-whisper bóc chính chunk i.",
                "• Tiết kiệm thời gian chờ:",
                "  Các chunk (i+1 .. N) đi thẳng vào faster-whisper, không thử gọi lại Google.",
                "• Partial Persistence:",
                "  Thực thi await db.commit() sau MỖI chunk để không mất dữ liệu khi sập nguồn.",
            ],
        ),
        (
            9, "PHẦN 3: BẤT ĐỒNG BỘ", "SƠ ĐỒ TUẦN TỰ KIẾN TRÚC CHỐNG TIMEOUT (HTTP 202 + POLLING)",
            DIR_MODELS / "fig_3_4_sequence_async.png",
            "GIẢI QUYẾT TRIỆT ĐỂ LỖI TIMEOUT 60-100S",
            [
                "• Vấn đề thực tế:",
                "  Tệp ghi âm dài 52 phút cần 1 – 3 phút để bóc băng và lập biên bản, vượt quá giới hạn 60-100s của HTTP đồng bộ.",
                "• Giải pháp BackgroundTasks + HTTP 202:",
                "  API nhận tệp chỉ lưu đĩa, tạo bản ghi status='processing' và trả ngay HTTP 202 Accepted trong 0.07 giây!",
                "• Đồng bộ Giao diện Thời gian thực:",
                "  Frontend Polling mỗi 3 giây qua GET /meetings/{id} & GET /progress, tự động đổi màu huy hiệu AI khi chuyển sang Local.",
            ],
        ),
        (
            10, "PHẦN 3: CƠ SỞ DỮ LIỆU", "THIẾT KẾ CƠ SỞ DỮ LIỆU QUAN HỆ (ERD) & PROGRESS_STORE",
            DIR_MODELS / "fig_3_5_database_erd.png",
            "CẤU TRÚC LƯU TRỮ DỮ LIỆU",
            [
                "• Bảng meetings (Cuộc họp & Biên bản):",
                "  Lưu tiêu đề, đường dẫn audio_file_url, bản gỡ băng raw_transcript (cập nhật lũy tiến từng chunk) và biên bản final_minutes.",
                "• Bảng tasks (Nhiệm vụ & Phân công):",
                "  Liên kết khóa ngoại 1-N với meetings (ON DELETE CASCADE), lưu đầu việc, đơn vị phụ trách, hạn chót và trạng thái.",
                "• Bảng users & PROGRESS_STORE:",
                "  Quản lý thông tin nhân sự và trạng thái tiến trình thời gian thực (progress_percent, current_engine).",
            ],
        ),
    ]

    for s_num, sec_tag, s_title, img_path, side_title, side_bullets in diagram_slides:
        sl = prs.slides.add_slide(blank_layout)
        add_header_footer(sl, s_num, total_slides, sec_tag, s_title)
        sl.shapes.add_picture(str(img_path), Inches(0.45), Inches(1.18), width=Inches(8.55))
        add_card(sl, 9.15, 1.18, 3.75, 5.7, side_title, side_bullets, header_color=C_BLUE, body_font_pt=12)

    # =======================================================================
    # SLIDE 11: PHẦN 4 - GIAO DIỆN HOMESCREEN & PHÒNG THU SỐ
    # =======================================================================
    s11 = prs.slides.add_slide(blank_layout)
    add_header_footer(s11, 11, total_slides, "PHẦN 4: SẢN PHẨM", "GIAO DIỆN BẢNG ĐIỀU KHIỂN TRUNG TÂM & PHÒNG THU SỐ AI STUDIO")
    s11.shapes.add_picture(str(DIR_MODELS / "fig_3_6_ui_homescreen.png"), Inches(0.45), Inches(1.18), width=Inches(6.1))
    s11.shapes.add_picture(str(DIR_MODELS / "fig_3_7_ui_recording_progress.png"), Inches(6.78), Inches(1.18), width=Inches(6.1))
    add_card(
        s11, 0.45, 4.78, 6.1, 2.1,
        "BẢNG ĐIỀU KHIỂN HOMESCREEN",
        [
            "• Thống kê 4 chỉ số KPI Bento trực quan, tìm kiếm & lọc cuộc họp tức thì.",
            "• Khu vực Nạp tệp âm thanh nhanh và theo dõi Nhiệm vụ trọng tâm.",
        ],
        header_color=C_BLUE,
        body_font_pt=12,
    )
    add_card(
        s11, 6.78, 4.78, 6.1, 2.1,
        "PHÒNG THU SỐ & TIẾN TRÌNH THỜI GIAN THỰC",
        [
            "• Thu âm trực tiếp hoặc tải tệp âm thanh lớn kèm Ghi chú nhanh của Thư ký.",
            "• Hiển thị thanh Shimmer, lời thoại trực tiếp & tự động đổi huy hiệu Cloud/Local AI.",
        ],
        header_color=C_GREEN,
        body_font_pt=12,
    )

    # =======================================================================
    # SLIDE 12: PHẦN 4 - KHUNG GIẤY A4 NGHỊ ĐỊNH 30 & CLICK-TO-SEEK
    # =======================================================================
    s12 = prs.slides.add_slide(blank_layout)
    add_header_footer(s12, 12, total_slides, "PHẦN 4: SẢN PHẨM", "KHUNG TRANG GIẤY A4 CHUẨN NGHỊ ĐỊNH 30 & TRÌNH PHÁT CLICK-TO-SEEK")
    s12.shapes.add_picture(str(DIR_MODELS / "fig_3_8_ui_a4_minutes_player.png"), Inches(0.45), Inches(1.18), width=Inches(8.55))
    add_card(
        s12, 9.15, 1.18, 3.75, 5.7,
        "TÍNH NĂNG ĐỘT PHÁ CHO THƯ KÝ",
        [
            "• Chế độ Kép chuẩn Nghị định 30:",
            "  Chuyển đổi tức thì trên trang giấy A4 giữa 'Biên bản cuộc họp' và 'Thông báo kết luận' (Quốc hiệu, Tiêu ngữ, Chữ ký, Nơi nhận).",
            "• Trình phát Studio Audio Player:",
            "  Hỗ trợ HTTP 206 Partial Content giúp tua ngay trên tệp 52MB không độ trễ, chỉnh tốc độ nghe 1.0x / 1.25x / 1.5x.",
            "• Click-to-Seek [MM:SS]:",
            "  Nhấp trực tiếp vào mốc thời gian ở Bản gỡ băng để phát lại đúng câu nói đó!",
            "• Xuất hồ sơ Word (.doc):",
            "  Tải về tệp Word chuẩn phông Times New Roman để in trình ký ngay.",
        ],
        header_color=C_BLUE,
        body_font_pt=12,
    )

    # =======================================================================
    # SLIDE 13: PHẦN 4 - AI TEXT STUDIO, HỌC MẪU .DOCX & COPILOT
    # =======================================================================
    s13 = prs.slides.add_slide(blank_layout)
    add_header_footer(s13, 13, total_slides, "PHẦN 4: SẢN PHẨM", "AI TEXT STUDIO, HỌC BIỂU MẪU .DOCX RIÊNG & VIETMEETING COPILOT")
    s13.shapes.add_picture(str(DIR_MODELS / "fig_3_9_ui_text_studio_copilot.png"), Inches(0.45), Inches(1.18), width=Inches(6.1))
    s13.shapes.add_picture(str(DIR_MODELS / "fig_3_10_ui_ai_config.png"), Inches(6.78), Inches(1.18), width=Inches(6.1))
    add_card(
        s13, 0.45, 4.78, 6.1, 2.1,
        "CUSTOM TEMPLATE LEARNER (.DOCX) & COPILOT",
        [
            "• Tải lên bất kỳ tệp biểu mẫu Word (.docx) nào của cơ quan/doanh nghiệp: AI tự động học 100% đề mục & bảng biểu để điền biên bản.",
            "• Trợ lý VietMeeting Copilot giải đáp câu hỏi bám sát dữ liệu cuộc họp.",
        ],
        header_color=C_ROYAL,
        body_font_pt=12,
    )
    add_card(
        s13, 6.78, 4.78, 6.1, 2.1,
        "QUẢN LÝ CẤU HÌNH HYBRID AI LINH HOẠT",
        [
            "• Xác thực khóa Gemini API trực tiếp (Live Probe) ngay khi bấm Lưu.",
            "• Chuyển đổi chủ động hoặc tự động dự phòng giữa Cloud Gemini và Local Whisper + Ollama Qwen2.5:1.5b.",
        ],
        header_color=C_GREEN,
        body_font_pt=12,
    )

    # =======================================================================
    # SLIDE 14: KỊCH BẢN DEMO SẢN PHẨM THỰC TẾ
    # =======================================================================
    s14 = prs.slides.add_slide(blank_layout)
    add_header_footer(s14, 14, total_slides, "PHẦN 4: DEMO", "KỊCH BẢN DEMO SẢN PHẨM THỰC TẾ & KẾT QUẢ KIỂM THỬ")
    add_card(
        s14, 0.45, 1.2, 6.05, 5.65,
        "4 KỊCH BẢN DEMO TRỰC TIẾP TRÊN HỆ THỐNG",
        [
            "1. Kịch bản 1 — Xử lý tệp âm thanh dài 52 phút (Anti-Timeout):",
            "  • Tải lên tệp demo.mp3 (52.9 MB, thời lượng 52:15).",
            "  • Backend trả ngay HTTP 202 Accepted trong 0.07 giây; giao diện chạy Shimmer Polling 3 giây mượt mà, hiển thị lời thoại từng chunk.",
            "2. Kịch bản 2 — Ngắt mạng đột ngột giữa chừng (Mid-Process Fallback):",
            "  • Đang bóc băng ở chunk 2 thì ngắt kết nối mạng.",
            "  • Hệ thống tự động chuyển nóng sang Local faster-whisper ngay tại chunk 2, đổi huy hiệu sang 'Local AI' và bảo toàn dữ liệu các chunk.",
            "3. Kịch bản 3 — Học Biểu mẫu Word (.DOCX) riêng của đơn vị:",
            "  • Tải lên tệp Mau_01_BienBanCuocHop_NghiDinh30.docx trong AI Text Studio -> AI trích xuất bảng & đề mục, điền biên bản chuẩn xác 100%.",
            "4. Kịch bản 4 — Kiểm chứng Click-to-Seek & Xuất Word (.doc):",
            "  • Nhấp vào mốc [MM:SS] để tua âm thanh tức thì; chuyển đổi qua lại 'Biên bản họp' / 'Thông báo kết luận' và xuất tệp Word (.doc).",
        ],
        header_color=C_BLUE,
        body_font_pt=12,
    )
    add_card(
        s14, 6.75, 1.2, 6.13, 5.65,
        "KẾT QUẢ KIỂM THỬ ĐỊNH LƯỢNG (VERIFICATION METRICS)",
        [
            "• Kiểm tra biên dịch & kiểu dữ liệu:",
            "  - Backend Python 3.12 (py_compile): 0 lỗi cú pháp.",
            "  - Frontend TypeScript (npx tsc --noEmit): 0 lỗi kiểu dữ liệu.",
            "• Thời gian phản hồi tiếp nhận tệp âm thanh lớn:",
            "  - POST /api/v1/audio/{id}/process: ~0.07 giây (HTTP 202 Accepted).",
            "  - Tỷ lệ lỗi HTTP Timeout trên tệp > 50 phút: 0%.",
            "• Kiểm thử mô phỏng đứt mạng tại Chunk 2/4:",
            "  - Số lần gọi Gemini: 2 (Chunk 1 OK, Chunk 2 phát hiện mất mạng).",
            "  - Số phân đoạn Local Whisper tự động tiếp quản: 3 (Chunk 2, 3, 4).",
            "  - Số lần commit SQLite (Partial Persistence): 4/4 chunk (An toàn 100%).",
            "• Kiểm thử Offline PWA Service Worker (sw.js):",
            "  - Pre-cache 36 tài nguyên tĩnh, tải lại trang F5 khi mất mạng đạt 200 OK.",
        ],
        header_color=C_GREEN,
        body_font_pt=12,
    )

    # =======================================================================
    # SLIDE 15: PHẦN 5 - KẾT LUẬN, HƯỚNG PHÁT TRIỂN & LỜI CẢM ƠN
    # =======================================================================
    s15 = prs.slides.add_slide(blank_layout)
    add_header_footer(s15, 15, total_slides, "PHẦN 5: TỔNG KẾT", "KẾT LUẬN, HƯỚNG PHÁT TRIỂN & LỜI CẢM ƠN")
    add_card(
        s15, 0.45, 1.2, 6.05, 3.65,
        "KẾT QUẢ ĐẠT ĐƯỢC CỦA ĐỀ TÀI HỌC PHẦN",
        [
            "• Hoàn thành 100% mục tiêu đề tài học phần Phát triển ứng dụng:",
            "  Xây dựng hoàn chỉnh hệ thống VietMeeting AI Full-Stack (FastAPI + Expo React Native Web PWA + SQLite Async).",
            "• Giải quyết trọn vẹn 3 bài toán kỹ thuật khó:",
            "  (1) Kiến trúc bất đồng bộ chống Timeout cho tệp âm thanh dài;",
            "  (2) Chuyển đổi nóng Cloud -> Local AI ngay tại chunk rớt mạng;",
            "  (3) Tự động lập Biên bản / Thông báo kết luận chuẩn Nghị định 30 & Học biểu mẫu .DOCX riêng của từng cơ quan.",
        ],
        header_color=C_BLUE,
        body_font_pt=13,
    )
    add_card(
        s15, 6.75, 1.2, 6.13, 3.65,
        "HƯỚNG PHÁT TRIỂN TIẾP THEO",
        [
            "• Phân tách danh tính người nói (Speaker Diarization):",
            "  Tích hợp pyannote.audio để tự động gán tên đại biểu cho từng câu thoại.",
            "• Đồng bộ hệ sinh thái quản trị công việc:",
            "  Kết nối danh sách Nhiệm vụ (Tasks) với Google Calendar, Jira, Zalo OA.",
            "• Tích hợp Chữ ký số hành chính (USB Token / SIM PKI):",
            "  Ký số trực tiếp trên Biên bản và Thông báo kết luận điện tử.",
            "• Phát hành ứng dụng Native Mobile (iOS / Android):",
            "  Hỗ trợ ghi âm nền ngoại tuyến trên điện thoại và đồng bộ tự động.",
        ],
        header_color=C_GREEN,
        body_font_pt=13,
    )

    thank_box = s15.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.45), Inches(5.05), Inches(12.43), Inches(1.85))
    thank_box.adjustments[0] = 0.04
    thank_box.fill.solid()
    thank_box.fill.fore_color.rgb = C_NAVY
    thank_box.line.color.rgb = C_SKY
    thank_box.line.width = Pt(1.5)

    tb_th = s15.shapes.add_textbox(Inches(0.65), Inches(5.15), Inches(12.0), Inches(1.65))
    tf_th = tb_th.text_frame
    tf_th.word_wrap = True
    p_th1 = tf_th.paragraphs[0]
    p_th1.alignment = PP_ALIGN.CENTER
    r_th1 = p_th1.add_run()
    r_th1.text = "XIN CHÂN THÀNH CẢM ƠN THẦY HỒ NGỌC HOÀNG LONG VÀ QUÝ THẦY CÔ ĐÃ LẮNG NGHE!"
    r_th1.font.name = "Arial"
    r_th1.font.size = Pt(18)
    r_th1.font.bold = True
    r_th1.font.color.rgb = C_SKY

    p_th2 = tf_th.add_paragraph()
    p_th2.alignment = PP_ALIGN.CENTER
    p_th2.space_before = Pt(8)
    r_th2 = p_th2.add_run()
    r_th2.text = (
        "Nhóm sinh viên thực hiện: Lê Trọng Phúc Hậu (123000926 - Trưởng nhóm)  &  Lê Trần Tiến Luật (123001237)  •  Lớp 23CT112\n"
        "Nhóm rất mong nhận được những ý kiến nhận xét, góp ý và câu hỏi từ Thầy Cô (Q&A)"
    )
    r_th2.font.name = "Arial"
    r_th2.font.size = Pt(13)
    r_th2.font.color.rgb = C_WHITE

    prs.save(str(OUT_PPTX))
    print(f"[OK] Đã tạo bộ Slide thuyết trình (15 slides) tại: {OUT_PPTX}")
    return OUT_PPTX


if __name__ == "__main__":
    build_slides()


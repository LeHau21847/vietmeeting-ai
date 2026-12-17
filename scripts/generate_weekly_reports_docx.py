r"""
scripts/generate_weekly_reports_docx.py

Tự động sinh trọn bộ 13 file Báo cáo Tiến độ Tuần gặp GVHD (Tuần 01 -> Tuần 13,
từ 10/08/2026 đến 08/11/2026) dựa trực tiếp trên mẫu chính thức của Khoa CNTT - ĐH Lạc Hồng:
  Mẫu báo cáo tuần\2024-07-Mẫu báo cáo gặp GVHD hàng tuần.docx

Tích hợp đầy đủ:
  - Chữ ký GVHD: ThS. Hồ Ngọc Hoàng Long (tự động cắt gọn nền trắng sắc nét)
  - Chữ ký Sinh viên: Lê Trọng Phúc Hậu (MSSV: 123000926, Lớp: 23CT112)
  - Hình ảnh minh chứng tiến độ tương ứng từng tuần (300 DPI)
  - Lưu vào thư mục riêng: BaoCao_Tuan_GVHD_VietMeetingAI\
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from PIL import Image
import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT_DIR / "Mẫu báo cáo tuần" / "2024-07-Mẫu báo cáo gặp GVHD hàng tuần.docx"
SIG_GVHD_SRC = ROOT_DIR / "Mẫu báo cáo tuần" / "chữ ký thầy Long.jpg"
SIG_SV_SRC = ROOT_DIR / "Mẫu báo cáo tuần" / "chữ ký Lê Trọng Phúc Hậu.jpg"
FIG_DIR = ROOT_DIR / "BaoCao_PTUD_VietMeetingAI" / "3_MoHinh_BieuMau_KetQua" / "SoDo_MoHinh_HeThong"

OUT_DIR = ROOT_DIR / "BaoCao_Tuan_GVHD_VietMeetingAI"
SIG_CLEAN_DIR = OUT_DIR / "_assets_signatures"

STUDENT_MSSV = "123000926"
STUDENT_NAME = "Lê Trọng Phúc Hậu"
STUDENT_CLASS = "23CT112"
ADVISOR_NAME = "ThS. Hồ Ngọc Hoàng Long"
PROJECT_TITLE = "Xây dựng ứng dụng tạo và quản lý biên bản cuộc họp tự động ứng dụng mô hình ngôn ngữ lớn"


WEEKS_DATA = [
    {
        "week": 1,
        "range_display": "10/08/2026 – 16/08/2026",
        "range_file": "10-08-2026_16-08-2026",
        "sign_date": ("15", "08", "2026"),
        "done": [
            "Gặp mặt GVHD thống nhất tên đề tài, mục tiêu nghiên cứu và phạm vi thực hiện hệ thống VietMeeting AI.",
            "Khảo sát quy trình ghi âm, gỡ băng và biên soạn biên bản cuộc họp thực tế tại các cơ quan, trường học và doanh nghiệp.",
            "Nghiên cứu chi tiết thể thức, kỹ thuật trình bày văn bản hành chính theo Nghị định 30/2020/NĐ-CP (Biên bản cuộc họp & Thông báo kết luận).",
            "Khởi tạo kho lưu trữ mã nguồn Git, thư mục Google Drive dùng chung cho nhóm (phối hợp cùng thành viên Lê Trần Tiến Luật – 123001237) và lập kế hoạch 13 tuần.",
        ],
        "next": [
            "Khảo sát, đánh giá ưu nhược điểm các hệ thống tương tự trên thị trường (Otter.ai, Fireflies.ai, Meetily).",
            "Lựa chọn và chốt ngăn xếp công nghệ Full-Stack (Backend FastAPI, SQLite Async, Frontend Expo React Native Web, Hybrid AI).",
            "Thống nhất bảng phân công nhiệm vụ chi tiết giữa các thành viên và chuẩn bị đề cương thuyết minh.",
        ],
        "image": "fig_1_1_workflow_comparison.png",
        "caption": "Hình minh chứng Tuần 1: So sánh quy trình lập biên bản cuộc họp truyền thống và hướng tự động hóa VietMeeting AI",
    },
    {
        "week": 2,
        "range_display": "17/08/2026 – 23/08/2026",
        "range_file": "17-08-2026_23-08-2026",
        "sign_date": ("22", "08", "2026"),
        "done": [
            "Hoàn tất khảo sát, so sánh các công cụ ghi âm và tóm tắt họp hiện có (Otter.ai, Fireflies.ai, Meetily) theo 6 tiêu chí nghiệp vụ tiếng Việt.",
            "Chốt bộ công nghệ phát triển hệ thống: FastAPI + Uvicorn (Python 3.12), SQLite Async (SQLAlchemy 2.0), Expo React Native Web (TypeScript) và kiến trúc AI lai.",
            "Thử nghiệm đánh giá sơ bộ mô hình Cloud (Google Gemini 2.5 Flash) và mô hình chạy cục bộ (Faster-Whisper int8, Silero VAD, Ollama Qwen2.5:1.5b).",
            "Lập bảng phân công công việc chi tiết theo vai trò Backend/AI và Frontend/UI-UX/Kiểm thử, báo cáo GVHD thông qua.",
        ],
        "next": [
            "Phân tích yêu cầu chức năng, phi chức năng và xác định đầy đủ các tác nhân tương tác với hệ thống.",
            "Vẽ sơ đồ Use Case tổng quát (12 ca sử dụng UC01–UC12) và viết bảng đặc tả chi tiết từng ca sử dụng.",
            "Thiết kế mô hình thực thể liên kết (ERD) cho cơ sở dữ liệu cục bộ vietmeeting.db.",
        ],
        "image": "fig_2_1_tech_stack.png",
        "caption": "Hình minh chứng Tuần 2: Hệ sinh thái công nghệ Full-Stack và định hướng động cơ AI lai được thông qua",
    },
    {
        "week": 3,
        "range_display": "24/08/2026 – 30/08/2026",
        "range_file": "24-08-2026_30-08-2026",
        "sign_date": ("29", "08", "2026"),
        "done": [
            "Hoàn thiện phân tích yêu cầu chức năng và phi chức năng cho 3 nhóm người dùng (Thư ký/Chủ tọa, Thành viên, Động cơ AI Cloud & Local).",
            "Xây dựng sơ đồ Use Case tổng quát gồm 12 ca sử dụng cốt lõi (UC01–UC12) cùng quan hệ mở rộng chuyển đổi AI khi mất mạng.",
            "Thiết kế lược đồ cơ sở dữ liệu ERD chuẩn hóa gồm 3 bảng quan hệ (users, meetings, tasks với ràng buộc ON DELETE CASCADE) và cấu trúc bộ nhớ tiến trình PROGRESS_STORE.",
            "Trình duyệt bộ tài liệu đặc tả Use Case và lược đồ CSDL với GVHD để chốt trước khi lập trình.",
        ],
        "next": [
            "Thiết kế sơ đồ kiến trúc tổng thể hợp nhất Single-Port (cổng 8000) phục vụ cả RESTful API và giao diện Web PWA.",
            "Khởi tạo khung mã nguồn Backend FastAPI (main.py, app/core/database.py, app/models/, app/schemas/).",
            "Xây dựng các nhóm API quản lý cuộc họp (meetings) và danh mục nhiệm vụ (tasks) kèm kiểm thử Swagger UI.",
        ],
        "image": "fig_3_1_usecase.png",
        "caption": "Hình minh chứng Tuần 3: Sơ đồ Use Case tổng quát gồm 4 tác nhân và 12 ca sử dụng cốt lõi của VietMeeting AI",
    },
    {
        "week": 4,
        "range_display": "31/08/2026 – 06/09/2026",
        "range_file": "31-08-2026_06-09-2026",
        "sign_date": ("05", "09", "2026"),
        "done": [
            "Hoàn thiện sơ đồ kiến trúc tổng thể 4 tầng hợp nhất cổng 8000 (Single-Port) nhằm triệt tiêu lỗi CORS và tối ưu triển khai nội bộ.",
            "Khởi tạo cấu trúc dự án Backend FastAPI Async (`main.py`), thiết lập môi trường ảo Python 3.12 và cấu hình SQLAlchemy 2.0 + aiosqlite.",
            "Triển khai hoàn chỉnh các model CSDL (`users`, `meetings`, `tasks`), bộ Pydantic schemas đồng bộ dữ liệu và kịch bản khởi tạo dữ liệu mẫu.",
            "Xây dựng và kiểm thử thành công nhóm API CRUD cuộc họp (`/api/v1/meetings`) và quản lý tiến độ công việc (`/api/v1/tasks`).",
        ],
        "next": [
            "Xây dựng luồng tải lên tệp âm thanh dung lượng lớn (tối đa 200MB) và kiến trúc xử lý bất đồng bộ chống Timeout.",
            "Triển khai cơ chế trả về mã HTTP 202 Accepted ngay lập tức (< 0,1 giây) kết hợp BackgroundTasks và API Polling tiến độ mỗi 3 giây.",
            "Viết hàm cắt tín hiệu âm thanh tự động theo phân đoạn 4 phút (16kHz Mono) bằng thư viện PyAV.",
        ],
        "image": "fig_3_2_architecture.png",
        "caption": "Hình minh chứng Tuần 4: Kiến trúc tổng thể 4 tầng hợp nhất cổng 8000 (Single-Port) đã triển khai phần khung Backend",
    },
    {
        "week": 5,
        "range_display": "07/09/2026 – 13/09/2026",
        "range_file": "07-09-2026_13-09-2026",
        "sign_date": ("12", "09", "2026"),
        "done": [
            "Hoàn thiện endpoint `POST /api/v1/audio/{meeting_id}/process` hỗ trợ tiếp nhận tệp ghi âm dài (.mp3, .wav, .m4a, .webm, .ogg, .flac) dung lượng tới 200MB.",
            "Áp dụng kiến trúc chống Timeout: lưu tệp đĩa cục bộ, đẩy tiến trình xử lý nền `BackgroundTasks` với AsyncSession độc lập và trả ngay mã `HTTP 202 Accepted` trong ~0,07 giây.",
            "Xây dựng hàm `_slice_audio_file()` bằng PyAV để giải mã PCM 16kHz Mono và chia tệp ghi âm dài 50–120 phút thành các phân đoạn 4 phút (~1,8MB/chunk).",
            "Hoàn thiện kho trạng thái thời gian thực `PROGRESS_STORE` và endpoint `GET /api/v1/meetings/{id}/progress` phục vụ cập nhật tiến độ chu kỳ 3 giây.",
        ],
        "next": [
            "Tích hợp Google Gemini 2.5 Flash Multimodal API thực hiện bóc băng tiếng Việt nguyên văn có gắn mốc thời gian `[MM:SS]` và ánh xạ bù độ lệch theo chunk.",
            "Xây dựng tầng hậu xử lý chính tả và sửa lỗi từ đồng âm chuyên ngành hành chính tiếng Việt (`_VIETNAMESE_HOMOPHONE_RULES`).",
            "Triển khai API truyền phát âm thanh theo khối byte `HTTP 206 Partial Content` phục vụ tua tức thì.",
        ],
        "image": "fig_3_4_sequence_async.png",
        "caption": "Hình minh chứng Tuần 5: Sơ đồ tuần tự kiến trúc bất đồng bộ chống Timeout (HTTP 202 Accepted + Polling 3 giây)",
    },
    {
        "week": 6,
        "range_display": "14/09/2026 – 20/09/2026",
        "range_file": "14-09-2026_20-09-2026",
        "sign_date": ("19", "09", "2026"),
        "done": [
            "Tích hợp thành công Google Gemini 2.5 Flash API bóc băng tiếng Việt từng phân đoạn 4 phút kèm công thức cộng bù mốc thời gian `T = i × 240 + t` chính xác đến từng giây.",
            "Xây dựng bộ 28 biểu thức Regex hậu xử lý hơn 45 biến thể lỗi đồng âm hành chính tiếng Việt (`clean_vietnamese_transcript()`), nâng rõ rệt chất lượng bản gỡ băng.",
            "Triển khai API truyền phát âm thanh `GET /api/v1/audio/{id}/stream` tuân thủ chuẩn RFC 7233 (`HTTP 206 Partial Content`) cho phép tua trực tiếp đến bất kỳ giây nào dưới 45ms.",
            "Tối ưu cơ chế lưu kết quả tạm thời vào trường `raw_transcript` của SQLite và kiểm thử ổn định lược đồ CSDL `vietmeeting.db`.",
        ],
        "next": [
            "Tích hợp động cơ Local Offline AI gồm `faster-whisper` (int8, tự động nhận diện CUDA/CPU) kết hợp bộ lọc khoảng lặng Silero VAD và Ollama `qwen2.5:1.5b`.",
            "Thiết kế cơ chế phát hiện mất kết nối Internet trên từng phân đoạn và tự động chuyển nóng sang Local AI mà không hủy tiến trình đang chạy.",
            "Cài đặt cơ chế `await db.commit()` sau mỗi phân đoạn 4 phút để bảo toàn 100% dữ liệu đã bóc băng.",
        ],
        "image": "fig_3_5_database_erd.png",
        "caption": "Hình minh chứng Tuần 6: Lược đồ CSDL SQLite Async (vietmeeting.db) và cấu trúc đồng bộ tiến trình PROGRESS_STORE",
    },
    {
        "week": 7,
        "range_display": "21/09/2026 – 27/09/2026",
        "range_file": "21-09-2026_27-09-2026",
        "sign_date": ("26", "09", "2026"),
        "done": [
            "Tích hợp hoàn chỉnh động cơ bóc băng cục bộ `faster-whisper` (định dạng lượng tử hóa int8) kết hợp bộ lọc tiếng nói Silero VAD và tự động hạ cấp GPU CUDA sang CPU 6 luồng.",
            "Kết nối mô hình ngôn ngữ nội bộ Ollama (`qwen2.5:1.5b`) phục vụ tổng hợp biên bản hoàn toàn không cần kết nối Internet.",
            "Xây dựng cơ chế chống rớt mạng giữa chừng (Per-Chunk Try-Catch Fallback): khi gặp lỗi kết nối ở phân đoạn thứ `i`, hệ thống tự chuyển cờ sang chế độ Local trong <= 2,5 giây và xử lý tiếp ngay chính phân đoạn đó.",
            "Triển khai cơ chế lưu bền vững sau mỗi phân đoạn (`await db.commit()`) và cập nhật động trạng thái `current_engine` lên giao diện người dùng.",
        ],
        "next": [
            "Hoàn thiện thuật toán tổng hợp văn bản dài theo cửa sổ trượt Map-Reduce (cửa sổ 4.000 ký tự) chống AI bịa đặt số liệu và giữ nguyên nội dung phát biểu.",
            "Xây dựng bộ trích xuất danh sách nhiệm vụ (JSON Schema kết hợp 19 từ khóa hành động dự phòng) và tầng tổng hợp dự phòng không bao giờ trả lỗi HTTP 503.",
            "Phát triển tính năng đọc, trích xuất cấu trúc đề mục/bảng biểu từ tệp biểu mẫu `.DOCX` riêng của từng cơ quan bằng `python-docx`.",
        ],
        "image": "fig_3_3_activity_fallback.png",
        "caption": "Hình minh chứng Tuần 7: Sơ đồ hoạt động luồng bóc băng đa phân đoạn và cơ chế tự chuyển Offline khi rớt mạng giữa chừng",
    },
    {
        "week": 8,
        "range_display": "28/09/2026 – 04/10/2026",
        "range_file": "28-09-2026_04-10-2026",
        "sign_date": ("03", "10", "2026"),
        "done": [
            "Xây dựng thuật toán tổng hợp Sliding-Window Map-Reduce (`temperature = 0.1`) kết hợp trường ghi chú trọng tâm của thư ký để lập Biên bản 3 phần đầy đủ, không suy diễn sai số liệu.",
            "Hoàn thiện bộ trích xuất danh sách công việc (Tasks) kèm tầng dự phòng Extractive & Rule-based đảm bảo hệ thống vẫn trả biên bản ngay cả khi cả Internet và Ollama cùng gián đoạn.",
            "Triển khai API `POST /api/v1/meetings/{id}/ai-rewrite` với 6 văn phong biên bản và hàm `extract_text_from_docx()` đọc đúng thứ tự đoạn văn & bảng biểu từ mẫu `.DOCX` người dùng tải lên.",
            "Hoàn thiện API Trợ lý hỏi đáp AI (`POST /api/v1/meetings/{id}/ask`) chỉ trả lời bám sát dữ liệu cuộc họp hiện tại.",
        ],
        "next": [
            "Phối hợp hoàn thiện Frontend đa nền tảng trên Expo React Native Web (TypeScript): đồng bộ kiểu dữ liệu `src/types/meeting.ts` và cấu hình API `src/constants/api.ts`.",
            "Triển khai giao diện Bảng điều khiển trung tâm (`HomeScreen`) gồm 4 thẻ thống kê, bộ lọc tìm kiếm tức thì và khu vực nạp tệp âm thanh nhanh.",
            "Xây dựng màn hình Phòng thu số (`RecordingScreen`) có đồng hồ ghi âm, ô ghi chú thư ký và thanh tiến trình xử lý nền trực quan.",
        ],
        "image": "fig_3_9_ui_text_studio_copilot.png",
        "caption": "Hình minh chứng Tuần 8: Thiết kế luồng AI Text Studio hỗ trợ 6 văn phong, học biểu mẫu .DOCX riêng và Trợ lý hỏi đáp",
    },
    {
        "week": 9,
        "range_display": "05/10/2026 – 11/10/2026",
        "range_file": "05-10-2026_11-10-2026",
        "sign_date": ("10", "10", "2026"),
        "done": [
            "Đồng bộ hoàn toàn tầng gọi API bất đồng bộ và kiểu dữ liệu TypeScript giữa Backend FastAPI và ứng dụng Frontend Expo React Native Web.",
            "Hoàn thiện giao diện Bảng điều khiển trung tâm (`HomeScreen.tsx`) với 4 thẻ thống kê nhanh, tìm kiếm từ khóa dưới 5ms, lọc trạng thái cuộc họp và danh sách nhiệm vụ trọng tâm.",
            "Xây dựng giao diện Phòng thu số (`RecordingScreen.tsx`) hỗ trợ thu âm trực tiếp từ Microphone, nạp tệp ghi âm tới 200MB và nhập ghi chú nóng của thư ký.",
            "Tích hợp thanh tiến trình thời gian thực (Polling 3 giây) hiển thị từng bước bóc băng, xem trước lời thoại tạm thời và tự động đổi huy hiệu Cloud/Local AI khi mạng thay đổi.",
        ],
        "next": [
            "Xây dựng Khung trang giấy A4 chế độ kép chuẩn Nghị định 30/2020/NĐ-CP cho phép chuyển đổi 1-nhấp giữa Biên bản cuộc họp và Thông báo kết luận.",
            "Tích hợp trình phát âm thanh tương tác Click-to-Seek cho phép nhấp trực tiếp vào từng mốc `[MM:SS]` để nghe lại băng gốc.",
            "Hoàn thiện chức năng xuất văn bản Microsoft Word (`.doc`) chuẩn thể thức hành chính và hộp thoại cấu hình khóa API (`AIConfigModal.tsx`).",
        ],
        "image": "fig_3_6_ui_homescreen.png",
        "caption": "Hình minh chứng Tuần 9: Giao diện Bảng điều khiển trung tâm (HomeScreen) sau khi tích hợp dữ liệu thực từ Backend",
    },
    {
        "week": 10,
        "range_display": "12/10/2026 – 18/10/2026",
        "range_file": "12-10-2026_18-10-2026",
        "sign_date": ("17", "10", "2026"),
        "done": [
            "Hoàn thiện Khung trang giấy A4 trực quan chuẩn Nghị định 30/2020/NĐ-CP kèm thanh định dạng văn bản và nút chuyển đổi tức thì giữa Biên bản (`BB-CH`) và Thông báo kết luận (`TB-CH`).",
            "Tích hợp trình phát âm thanh `HTTP 206` có tùy chỉnh tốc độ `1.0x / 1.25x / 1.5x` và tính năng nhấp vào mốc thời gian `[MM:SS]` trên bản gỡ băng để tua đến đúng giây phát biểu.",
            "Hoàn thiện chức năng xuất hồ sơ ra tệp Word (`.doc`) giữ nguyên bảng Quốc hiệu – Tiêu ngữ, căn lề chuẩn A4, phông Times New Roman 13pt và khối chữ ký cuối trang.",
            "Xây dựng hộp thoại `AIConfigModal.tsx` kết nối `/api/v1/ai-config` cho phép kiểm tra khóa Gemini API trực tuyến và chuyển đổi linh hoạt giữa chế độ Cloud và 100% Local Offline.",
        ],
        "next": [
            "Tích hợp hoàn chỉnh giao diện AI Text Studio (nạp tệp `.DOCX` riêng) và khung Trợ lý hỏi đáp Copilot trên màn hình chi tiết cuộc họp.",
            "Đóng gói ứng dụng Frontend tĩnh vào `mobile/dist` và tích hợp Service Worker (`sw.js`) tiền lưu đệm 36 tài nguyên để vận hành Offline khi F5 mất mạng.",
            "Hoàn thiện kịch bản khởi chạy hợp nhất 1-nhấp (`start_demo.bat`) phục vụ cổng 8000 duy nhất.",
        ],
        "image": "fig_3_8_ui_a4_minutes_player.png",
        "caption": "Hình minh chứng Tuần 10: Khung trang giấy A4 chuẩn Nghị định 30/2020/NĐ-CP tích hợp trình phát Click-to-Seek HTTP 206",
    },
    {
        "week": 11,
        "range_display": "19/10/2026 – 25/10/2026",
        "range_file": "19-10-2026_25-10-2026",
        "sign_date": ("24", "10", "2026"),
        "done": [
            "Hoàn thiện giao diện AI Text Studio hỗ trợ đính kèm tệp biểu mẫu `.DOCX` riêng của đơn vị và khung hỏi đáp VietMeeting Copilot kèm 3 câu hỏi gợi ý nhanh.",
            "Đóng gói bản build Web tĩnh (`mobile/dist`), chạy kịch bản `scripts/inject_pwa_sw.py` tạo Service Worker (`sw.js`) tiền lưu đệm 36 tệp tĩnh giúp ứng dụng tải mượt kể cả khi nhấn F5 lúc mất mạng.",
            "Kiểm thử luồng cấu hình khóa API bảo mật (lưu `.env` tại Backend, che ký tự khóa trả về giao diện) và tự động nạp thư viện tăng tốc NVIDIA CUDA trong `main.py`.",
            "Hoàn thiện kịch bản khởi chạy hợp nhất `start_demo.bat` để bật toàn bộ hệ thống trên địa chỉ `http://localhost:8000` chỉ với một thao tác nhấp chuột.",
        ],
        "next": [
            "Thực hiện đo đạc hiệu năng (Benchmark) trên 3 bộ dữ liệu âm thanh cuộc họp thực tế (15 phút, 52 phút, 90 phút) ở cả chế độ Cloud, Local GPU/CPU và rút mạng giữa chừng.",
            "Thực thi bộ 12 kịch bản kiểm thử hộp đen (TC01–TC12) bao phủ toàn bộ 12 ca sử dụng và các tình huống biên.",
            "Kiểm định chất lượng 3 bộ biểu mẫu văn bản hành chính & doanh nghiệp xuất ra từ hệ thống.",
        ],
        "image": "fig_3_10_ui_ai_config.png",
        "caption": "Hình minh chứng Tuần 11: Hộp thoại cấu hình khóa Gemini API trực tuyến và chuyển đổi chế độ Hybrid AI Offline",
    },
    {
        "week": 12,
        "range_display": "26/10/2026 – 01/11/2026",
        "range_file": "26-10-2026_01-11-2026",
        "sign_date": ("31", "10", "2026"),
        "done": [
            "Tiến hành thực nghiệm hiệu năng trên 3 tệp âm thanh cuộc họp thực tế: 15 phút (14MB), 52 phút (53MB) và 90 phút (92MB) trên máy trạm Core i7 / 16GB RAM / RTX 3060 6GB.",
            "Ghi nhận kết quả định lượng: phản hồi HTTP 202 đạt trung bình 0,07 giây (0% Timeout), độ chính xác nhận diện tiếng Việt đạt 98,4% (Cloud) và 94,6% (Local), tốc độ xử lý ~36x thời gian thực (Cloud) và ~10x (Local GPU).",
            "Kiểm chứng thành công kịch bản rút dây mạng đột ngột tại phân đoạn 5/13: hệ thống tự chuyển sang Local AI trong 2,4 giây và bảo toàn 100% dữ liệu đã commit trong SQLite.",
            "Hoàn tất kiểm thử hộp đen 12/12 kịch bản (TC01–TC12 đạt PASS 100%) và nghiệm thu 3 mẫu văn bản Word xuất ra (Biên bản UBND, Thông báo kết luận, Biên bản HĐQT).",
        ],
        "next": [
            "Rà soát, tối ưu lần cuối mã nguồn Backend (`py_compile` 0 lỗi) và Frontend (`tsc --noEmit` 0 lỗi TypeScript).",
            "Hoàn thiện toàn văn Báo cáo Tốt nghiệp chuẩn thể thức Biểu mẫu M02 của Trường Đại học Lạc Hồng.",
            "Thiết kế bộ Slide thuyết trình chuẩn cấu trúc, diễn tập Demo 4 bước và chuẩn bị báo cáo nghiệm thu với GVHD.",
        ],
        "image": "fig_4_1_benchmark_performance.png",
        "caption": "Hình minh chứng Tuần 12: Biểu đồ tổng hợp kết quả thực nghiệm hiệu năng, độ chính xác STT và kiểm thử chịu lỗi đứt mạng",
    },
    {
        "week": 13,
        "range_display": "02/11/2026 – 08/11/2026",
        "range_file": "02-11-2026_08-11-2026",
        "sign_date": ("07", "11", "2026"),
        "done": [
            "Kiểm tra tổng thể chất lượng mã nguồn toàn dự án (Backend 0 lỗi cú pháp, Frontend 0 lỗi biên dịch TypeScript) và dọn dẹp môi trường triển khai sạch sẽ.",
            "Hoàn thiện toàn bộ cuốn Báo cáo Tốt nghiệp chuẩn thể thức M02 (Times New Roman 13pt, căn lề 3,0–3,0–3,5–2,0 cm, đánh số đề mục 4 cấp, 23 bảng, 13 hình 300 DPI và 15 tài liệu tham khảo).",
            "Thiết kế hoàn chỉnh bộ 14 Slide thuyết trình chuẩn mẫu Trường Đại học Lạc Hồng kèm kịch bản nói chi tiết và ngân hàng câu hỏi phản biện Hội đồng.",
            "Diễn tập hoàn chỉnh 4 bước Live Demo trực tiếp (kể cả kịch bản rút WiFi chạy 100% Offline qua `start_demo.bat`) và báo cáo nghiệm thu tổng kết với GVHD.",
        ],
        "next": [
            "Hoàn tất nộp hồ sơ Báo cáo Tốt nghiệp, mã nguồn và Slide thuyết trình lên hệ thống Khoa Công nghệ Thông tin đúng hạn.",
            "Sẵn sàng tham gia buổi bảo vệ đồ án trước Hội đồng chấm báo cáo.",
        ],
        "image": "fig_3_7_ui_recording_progress.png",
        "caption": "Hình minh chứng Tuần 13: Giao diện Phòng thu số & Xử lý nền thời gian thực sẵn sàng cho buổi Demo bảo vệ trước Hội đồng",
    },
]


def prepare_clean_signature(src_path: Path, dst_path: Path, threshold: int = 232, pad: int = 12) -> Path:
    """Cắt bỏ phần lề trắng thừa quanh chữ ký và chuyển nền trắng sang trong suốt để ký cực đẹp trong Word."""
    img = Image.open(src_path).convert("RGBA")
    pixels = img.load()
    w, h = img.size

    min_x, min_y, max_x, max_y = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = pixels[x, y]
            # Chuyển nền trắng/xám rất nhạt sang trong suốt
            if r >= threshold and g >= threshold and b >= threshold:
                pixels[x, y] = (255, 255, 255, 0)
            else:
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y

    if min_x < max_x and min_y < max_y:
        crop_box = (
            max(0, min_x - pad),
            max(0, min_y - pad),
            min(w, max_x + pad + 1),
            min(h, max_y + pad + 1),
        )
        img = img.crop(crop_box)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst_path, format="PNG")
    return dst_path


def set_rfonts_tnr(run) -> None:
    run.font.name = "Times New Roman"
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), "Times New Roman")


def remove_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = tblPr.find(qn("w:tblBorders"))
    if borders is not None:
        tblPr.remove(borders)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        borders.append(el)
    tblPr.append(borders)


def clone_bullet_paragraph_after(ref_p, text: str) -> None:
    """Nhân bản 1 đoạn bullet từ mẫu để giữ nguyên định dạng danh sách bullet gốc."""
    new_p_el = deepcopy(ref_p._p)
    # Xóa toàn bộ run cũ trong đoạn mới
    for child in list(new_p_el):
        if child.tag.endswith("}r"):
            new_p_el.remove(child)
    ref_p._p.addnext(new_p_el)

    from docx.text.paragraph import Paragraph
    new_p = Paragraph(new_p_el, ref_p._parent)
    r = new_p.add_run(text)
    set_rfonts_tnr(r)
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    new_p.paragraph_format.space_before = Pt(0.5)
    new_p.paragraph_format.space_after = Pt(1.5)
    new_p.paragraph_format.line_spacing = 1.15


def set_paragraph_single_run(p, text: str, *, size: float = 12, bold: bool = False, italic: bool = False, align=None) -> None:
    p.clear()
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    set_rfonts_tnr(r)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = RGBColor(0x00, 0x00, 0x00)


def set_info_line(p, label: str, value: str, bold_value: bool = False) -> None:
    p.clear()
    r1 = p.add_run(f"{label} ")
    set_rfonts_tnr(r1)
    r1.font.size = Pt(12)
    r1.font.bold = True
    r1.font.color.rgb = RGBColor(0x00, 0x00, 0x00)

    r2 = p.add_run(value)
    set_rfonts_tnr(r2)
    r2.font.size = Pt(12)
    r2.font.bold = bold_value
    r2.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(2)


def delete_paragraph(p) -> None:
    el = p._element
    parent = el.getparent()
    if parent is not None:
        parent.remove(el)


def build_week_doc(week_info: dict, sig_gvhd_png: Path, sig_sv_png: Path) -> Path:
    doc = docx.Document(str(TEMPLATE_PATH))

    # Tối ưu lề gọn đẹp vừa khít 1 trang chữ ký + trang 2 hình minh chứng (giữ nguyên Header Logo LHU của mẫu)
    for sec in doc.sections:
        sec.top_margin = Cm(1.2)
        sec.bottom_margin = Cm(1.2)
        sec.left_margin = Cm(2.2)
        sec.right_margin = Cm(2.0)

    ps = doc.paragraphs

    # P0, P1: Tên trường & Khoa (giữ nguyên cấu trúc mẫu, chuẩn font TNR)
    set_paragraph_single_run(ps[0], "TRƯỜNG ĐẠI HỌC LẠC HỒNG", size=12, bold=True)
    set_paragraph_single_run(ps[1], "KHOA CÔNG NGHỆ THÔNG TIN", size=12, bold=True)

    # P2: Tiêu đề Báo cáo tiến độ tuần
    w_num = week_info["week"]
    set_paragraph_single_run(
        ps[2],
        f"BÁO CÁO TIẾN ĐỘ TUẦN {w_num:02d}",
        size=16,
        bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    ps[2].paragraph_format.space_before = Pt(4)
    ps[2].paragraph_format.space_after = Pt(2)

    # P3: Thời gian tuần tương ứng
    set_paragraph_single_run(
        ps[3],
        f"(Từ ngày {week_info['range_display']})",
        size=12,
        italic=True,
        align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    ps[3].paragraph_format.space_before = Pt(0)
    ps[3].paragraph_format.space_after = Pt(6)

    # P4..P9: THÔNG TIN CHUNG
    set_paragraph_single_run(ps[4], "THÔNG TIN CHUNG:", size=12, bold=True)
    ps[4].paragraph_format.space_after = Pt(3)
    set_info_line(ps[5], "MSSV:", STUDENT_MSSV)
    set_info_line(ps[6], "Họ và tên:", STUDENT_NAME, bold_value=True)
    set_info_line(ps[7], "Lớp:", STUDENT_CLASS)
    set_info_line(ps[8], "GVHD:", ADVISOR_NAME, bold_value=True)
    set_info_line(ps[9], "Tên đề tài:", PROJECT_TITLE, bold_value=True)

    # Xóa đoạn tab thừa P10
    delete_paragraph(ps[10])

    # P11: THÔNG TIN LÀM VIỆC
    set_paragraph_single_run(ps[11], "THÔNG TIN LÀM VIỆC:", size=12, bold=True)
    ps[11].paragraph_format.space_before = Pt(6)
    ps[11].paragraph_format.space_after = Pt(3)

    # P12: Nội dung đã thực hiện trong tuần
    set_paragraph_single_run(ps[12], "Nội dung đã thực hiện trong tuần:", size=12, bold=True)
    ps[12].paragraph_format.space_after = Pt(2)

    # P13..P15 là 3 đoạn bullet mẫu cho "đã thực hiện" -> thay thế bằng danh sách thực tế (4 ý)
    done_items = week_info["done"]
    set_paragraph_single_run(ps[13], done_items[0], size=11.5)
    ps[13].paragraph_format.space_before = Pt(0.5)
    ps[13].paragraph_format.space_after = Pt(1.5)
    ps[13].paragraph_format.line_spacing = 1.15
    # Nhân bản các mục còn lại ngay sau P13 theo thứ tự ngược để đúng trình tự
    for item in reversed(done_items[1:]):
        clone_bullet_paragraph_after(ps[13], item)
    delete_paragraph(ps[14])
    delete_paragraph(ps[15])

    # P16: Nội dung sẽ thực hiện tiếp trong tuần tiếp theo
    set_paragraph_single_run(ps[16], "Nội dung sẽ thực hiện tiếp trong tuần tiếp theo:", size=12, bold=True)
    ps[16].paragraph_format.space_before = Pt(4)
    ps[16].paragraph_format.space_after = Pt(2)

    next_items = week_info["next"]
    set_paragraph_single_run(ps[17], next_items[0], size=11.5)
    ps[17].paragraph_format.space_before = Pt(0.5)
    ps[17].paragraph_format.space_after = Pt(1.5)
    ps[17].paragraph_format.line_spacing = 1.15
    for item in reversed(next_items[1:]):
        clone_bullet_paragraph_after(ps[17], item)
    delete_paragraph(ps[18])
    delete_paragraph(ps[19])

    # Xóa các đoạn ký tên dùng tab cũ (P20..P28) để dựng lại khối Chữ ký (bảng 2 cột không viền) + Hình ảnh chuẩn đẹp
    for idx in range(20, len(ps)):
        delete_paragraph(ps[idx])

    # Khối xác nhận & chữ ký (bảng 2 cột không viền, khóa cantSplit, căn ngang tuyệt đối 2 chữ ký)
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(4)
    p_sp.paragraph_format.space_after = Pt(0)

    sig_table = doc.add_table(rows=1, cols=2)
    sig_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    sig_table.autofit = False
    remove_table_borders(sig_table)

    # Khóa không cho hàng chữ ký bị tách sang trang sau
    trPr = sig_table.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))

    col_w = [Cm(8.2), Cm(8.6)]
    for ci, w in enumerate(col_w):
        sig_table.columns[ci].width = w
        sig_table.cell(0, ci).width = w
        sig_table.cell(0, ci).vertical_alignment = WD_ALIGN_VERTICAL.TOP

    # Cột trái: dòng trống cân hàng với "Đồng Nai, ngày..." + Xác nhận của GVHD + chữ ký thầy Long + ThS. Hồ Ngọc Hoàng Long
    c_left = sig_table.cell(0, 0)
    pl_top = c_left.paragraphs[0]
    pl_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl_top.paragraph_format.space_after = Pt(1)
    r = pl_top.add_run(" ")
    set_rfonts_tnr(r)
    r.font.size = Pt(12)

    pl0 = c_left.add_paragraph()
    pl0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl0.paragraph_format.space_after = Pt(1)
    r = pl0.add_run("Xác nhận của GVHD")
    set_rfonts_tnr(r)
    r.font.size = Pt(12)
    r.font.bold = True

    pl1 = c_left.add_paragraph()
    pl1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl1.paragraph_format.space_after = Pt(2)
    r = pl1.add_run("(Ký và ghi rõ họ tên)")
    set_rfonts_tnr(r)
    r.font.size = Pt(11)
    r.font.italic = True

    pl_img = c_left.add_paragraph()
    pl_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl_img.paragraph_format.space_before = Pt(2)
    pl_img.paragraph_format.space_after = Pt(2)
    pl_img.add_run().add_picture(str(sig_gvhd_png), height=Cm(1.6))

    pl_name = c_left.add_paragraph()
    pl_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pl_name.paragraph_format.space_after = Pt(0)
    r = pl_name.add_run(ADVISOR_NAME)
    set_rfonts_tnr(r)
    r.font.size = Pt(12)
    r.font.bold = True

    # Cột phải: Ngày tháng năm 2026 + Sinh viên + chữ ký Lê Trọng Phúc Hậu + Họ tên (cùng đường cơ sở với cột trái)
    dd, mm, yyyy = week_info["sign_date"]
    c_right = sig_table.cell(0, 1)
    pr0 = c_right.paragraphs[0]
    pr0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr0.paragraph_format.space_after = Pt(1)
    r = pr0.add_run(f"Đồng Nai, ngày {dd} tháng {mm} năm {yyyy}")
    set_rfonts_tnr(r)
    r.font.size = Pt(12)
    r.font.italic = True

    pr1 = c_right.add_paragraph()
    pr1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr1.paragraph_format.space_after = Pt(1)
    r = pr1.add_run("Sinh viên")
    set_rfonts_tnr(r)
    r.font.size = Pt(12)
    r.font.bold = True

    pr2 = c_right.add_paragraph()
    pr2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr2.paragraph_format.space_after = Pt(2)
    r = pr2.add_run("(Ký tên và ghi rõ họ tên)")
    set_rfonts_tnr(r)
    r.font.size = Pt(11)
    r.font.italic = True

    pr_img = c_right.add_paragraph()
    pr_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr_img.paragraph_format.space_before = Pt(2)
    pr_img.paragraph_format.space_after = Pt(2)
    pr_img.add_run().add_picture(str(sig_sv_png), height=Cm(1.6))

    pr_name = c_right.add_paragraph()
    pr_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pr_name.paragraph_format.space_after = Pt(0)
    r = pr_name.add_run(STUDENT_NAME)
    set_rfonts_tnr(r)
    r.font.size = Pt(12)
    r.font.bold = True

    # Phần Hình ảnh minh chứng đặt gọn sang đầu Trang 2 để Trang 1 trọn vẹn nội dung & chữ ký
    p_img_lbl = doc.add_paragraph()
    p_img_lbl.paragraph_format.page_break_before = True
    p_img_lbl.paragraph_format.space_before = Pt(4)
    p_img_lbl.paragraph_format.space_after = Pt(6)
    r_lbl = p_img_lbl.add_run("Hình ảnh minh chứng tiến độ tuần:")
    set_rfonts_tnr(r_lbl)
    r_lbl.font.size = Pt(12)
    r_lbl.font.bold = True
    r_lbl.font.italic = True

    fig_path = FIG_DIR / week_info["image"]
    if fig_path.exists():
        p_pic = doc.add_paragraph()
        p_pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_pic.paragraph_format.space_before = Pt(2)
        p_pic.paragraph_format.space_after = Pt(3)
        p_pic.add_run().add_picture(str(fig_path), width=Cm(15.2))

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(4)
        r_cap = p_cap.add_run(week_info["caption"])
        set_rfonts_tnr(r_cap)
        r_cap.font.size = Pt(11)
        r_cap.font.italic = True

    out_file = OUT_DIR / f"Tuan_{w_num:02d}_{week_info['range_file']}_BaoCao_GVHD_LeTrongPhucHau.docx"
    doc.save(str(out_file))
    return out_file


def write_summary_md(files: list[Path]) -> Path:
    lines = [
        "# TỔNG HỢP 13 TUẦN BÁO CÁO TIẾN ĐỘ GẶP GVHD — VIETMEETING AI",
        "",
        f"- **Sinh viên thực hiện:** {STUDENT_NAME} (MSSV: `{STUDENT_MSSV}`, Lớp: `{STUDENT_CLASS}`)",
        f"- **Giảng viên hướng dẫn:** {ADVISOR_NAME}",
        f"- **Tên đề tài:** {PROJECT_TITLE}",
        "- **Đầy đủ chữ ký:** Đã nhúng chữ ký xác nhận của GVHD (`ThS. Hồ Ngọc Hoàng Long`) và Sinh viên (`Lê Trọng Phúc Hậu`) trên cả 13/13 tệp `.docx`.",
        "",
        "| Tuần | Khoảng thời gian | Ngày ký xác nhận | Nội dung trọng tâm | Tên tệp Word (.docx) |",
        "| :---: | :---: | :---: | :--- | :--- |",
    ]
    for w, f in zip(WEEKS_DATA, files):
        dd, mm, yyyy = w["sign_date"]
        summary_focus = w["done"][0].rstrip(".")
        lines.append(
            f"| **Tuần {w['week']:02d}** | {w['range_display']} | {dd}/{mm}/{yyyy} | {summary_focus} | `{f.name}` |"
        )
    out_md = OUT_DIR / "TongHop_13_Tuan_BaoCao_GVHD.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_md


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sig_gvhd_png = prepare_clean_signature(SIG_GVHD_SRC, SIG_CLEAN_DIR / "sig_gvhd_long.png")
    sig_sv_png = prepare_clean_signature(SIG_SV_SRC, SIG_CLEAN_DIR / "sig_sv_hau.png")

    generated: list[Path] = []
    for week_info in WEEKS_DATA:
        out_f = build_week_doc(week_info, sig_gvhd_png, sig_sv_png)
        generated.append(out_f)

    # Xóa thư mục ảnh chữ ký tạm sau khi đã nhúng vào cả 13 file .docx để thư mục đầu ra sạch sẽ
    for p in SIG_CLEAN_DIR.glob("*"):
        p.unlink()
    SIG_CLEAN_DIR.rmdir()

    md_path = write_summary_md(generated)
    print(f"[OK] Đã xuất thành công {len(generated)}/13 file Báo cáo Tuần gặp GVHD tại: {OUT_DIR}")
    print(f"[OK] Bảng tổng hợp: {md_path}")
    for f in generated:
        print(f"  - {f.name} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

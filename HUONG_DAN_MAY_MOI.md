# Hướng dẫn Triển khai & Chạy Live Demo trên Laptop Windows Mới (VietMeeting AI)

Tài liệu dành cho thành viên nhóm khi tải mã nguồn từ GitHub về **một máy tính Windows mới** để chạy Live Demo bảo vệ.
> **Điểm tiện lợi:** Giao diện Web PWA (`mobile/dist/`) và cơ sở dữ liệu mẫu (`vietmeeting.db` chứa sẵn Meeting ID=1 + tệp ghi âm chuẩn 52 phút) đã được đóng gói sẵn trong repo — **KHÔNG cần cài Node.js hay build lại Expo**.

---

## 1. Yêu cầu Tiên quyết trên Máy mới
1. **Python 3.10 – 3.12** (khuyến nghị Python 3.12):
   - Tải tại: https://www.python.org/downloads/
   - Khi cài đặt, **bắt buộc tích chọn `"Add python.exe to PATH"`**.
2. **Git for Windows** (để clone repo): https://git-scm.com/download/win
3. **Ollama cho Windows** *(khuyến nghị cài để Demo rút mạng chạy Local LLM `qwen2.5:1.5b`)*:
   - Tải tại: https://ollama.com/download/windows
   - *(Nếu máy không cài Ollama, hệ thống vẫn chạy Offline an toàn 100% bằng `Faster-Whisper` + tầng `Zero-503 Pure Extractive` không lỗi)*.

---

## 2. Quy trình Cài đặt & Chạy trong 5 Phút

### Bước 1: Tải mã nguồn về máy mới
Mở PowerShell / Command Prompt tại ổ bất kỳ (`C:\`, `D:\`, `E:\` đều chạy được) và chạy:
```powershell
git clone https://github.com/LeHau21847/vietmeeting-ai.git
cd vietmeeting-ai
```

### Bước 2: Chạy cài đặt tự động 1 lần duy nhất
Nhấn đúp chuột vào tệp:
- **`1_CAI_DAT_LAN_DAU.bat`**

Script sẽ tự động làm toàn bộ 5 việc:
1. Tạo môi trường ảo `venv` và cài đầy đủ thư viện từ `requirements.txt`.
2. Tạo sẵn file `.env` từ `.env.example`.
3. Tải trước trọng số **Faster-Whisper (`small` & `base` int8)** + **Silero VAD ONNX** xuống đĩa để sẵn sàng chạy Offline.
4. Nếu máy có cài Ollama, tự động bật dịch vụ và tải sẵn model **`qwen2.5:1.5b`** (~986 MB).

### Bước 3: Nhập Khóa Google Gemini API (cho chế độ Cloud Hybrid)
1. Mở tệp `.env` vừa tạo bằng Notepad.
2. Thay dòng:
   ```env
   GEMINI_API_KEY=DAN_KHOA_GEMINI_API_CUA_BAN_VAO_DAY
   ```
   bằng khóa Gemini API thật của nhóm, rồi nhấn `Ctrl + S` để lưu lại.
   *(Cũng có thể nhập trực tiếp trên giao diện Web qua nút **Cấu hình AI** ở góc trên bên phải).*

### Bước 4: Khởi động hệ thống Live Demo bằng 1 cú nhấp chuột
Nhấn đúp chuột vào tệp:
- **`2_CHAY_DEMO_1CLICK.bat`**

Trình duyệt sẽ tự động mở địa chỉ **`http://localhost:8000`**.
> **Mẹo:** Lần đầu mở trên trình duyệt, nhấn **`Ctrl + Shift + R`** một lần để Service Worker PWA nạp sạch phiên bản mới nhất.

---

## 3. Kịch bản Live Demo 5 Bước Trước Hội đồng

| Bước | Thao tác Demo | Tệp mẫu sử dụng sẵn trong Repo | Điểm nhấn kỹ thuật chứng minh |
| :---: | :--- | :--- | :--- |
| **1** | Tạo cuộc họp mới & nạp tệp ghi âm dài | `uploads\audio\meeting_1_84adb61e1a854012928492e6e34c476b.mp3` *(52 phút, 52,88 MB)* hoặc `DEMO_FILES\demo_14MB_nhanh.mp3` *(14 MB)* | Phản hồi tức thì **HTTP 202 Accepted** (`< 0,11s`), **0% Timeout**, thanh tiến trình Polling real-time. |
| **2** | **Tắt WiFi / rút cáp mạng đột ngột** giữa chừng | Đang chạy từ Bước 1 | **Network Watchdog** cắt socket treo trong `<= 2,2s`, chuyển nóng sang **Local Faster-Whisper (int8)** + `local_files_only=True`, commit SQLite từng phân đoạn. |
| **3** | Mở phiên họp mẫu **ID=1** (*Kỳ họp Quốc hội khóa XVI*), xem Khung A4 & nạp Biểu mẫu riêng | `DEMO_FILES\Mau_03_BienBanHopDoanhNghiep_HDQT.docx` (hoặc `Mau_01_BienBanCuocHop_NghiDinh30.docx`) | Hiển thị chuẩn **Nghị định 30/2020/NĐ-CP** (Quốc hiệu 40%/60%, 3 mục `I.–II.–III.`), tự động học cấu trúc bảng & đề mục `.docx`. |
| **4** | Bấm vào bất kỳ mốc `[MM:SS]` trong Bản gỡ băng | Meeting ID=1 (đã gắn sẵn audio 52 phút) | Trình phát **HTTP 206 Partial Content** tua âm thanh tức thì (`Click-to-Seek < 45ms`). |
| **5** | Hỏi đáp Trợ lý Copilot & Xuất file Word (`.doc`) | Hỏi: *"Trong phiên họp có đề cập nội dung gì về khí N2O và Luật Hải quan?"* | Grounded Q&A bám sát 100% băng họp, không ảo giác; xuất file `.doc` mở trực tiếp trên Microsoft Word với đầy đủ bảng công việc & Đơn vị phụ trách. |

---

## 4. Xử lý Sự cố Nhanh
- **Cổng 8000 bị chiếm:** `2_CHAY_DEMO_1CLICK.bat` đã tự động giải phóng cổng `8000` trước khi khởi động.
- **Máy mới không có GPU NVIDIA:** Hệ thống tự động hạ cấp mượt mà sang **CPU int8** (`Faster-Whisper`) mà không crash.
- **Mất mạng khi đang xem danh sách cuộc họp:** Nhờ PWA Service Worker (`mobile/dist/sw.js`), bấm `F5` trình duyệt vẫn tải giao diện tức thì không mất trang.
- **Cần gửi file `.env` qua Zalo/USB riêng:** Tuyệt đối **KHÔNG** đẩy tệp `.env` lên GitHub (`.gitignore` đã chặn sẵn để bảo vệ API Key).


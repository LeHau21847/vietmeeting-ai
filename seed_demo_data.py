#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
seed_demo_data.py – Nạp dữ liệu mẫu chất lượng cao phục vụ báo cáo / demo VietMeeting AI
Tuân thủ chuẩn thể thức hành chính Nghị định 30/2020/NĐ-CP và hệ thống bảng công việc.
Đồng bộ chuẩn SQLAlchemy Enum Name trong SQLite (COMPLETED, PENDING, IN_PROGRESS, DONE).
Không xóa bất kỳ cuộc họp nào đã tạo trước đó.
"""

import sys
import sqlite3
from datetime import datetime

# Đảm bảo in tiếng Việt chuẩn trên Windows
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "vietmeeting.db"

MEETING_1_TITLE = "Họp giao ban đánh giá tiến độ Chuyển đổi số Quý IV/2026"
MEETING_1_DESC = "Đánh giá tiến độ số hóa tài liệu, triển khai ký số điện tử và chuẩn hóa quy trình xử lý văn bản hành chính."

MEETING_1_TRANSCRIPT = """[00:00:05] Đ/c Nguyễn Văn An (Chủ trì): Kính thưa các đồng chí lãnh đạo phòng, ban và toàn thể thành viên tham dự cuộc họp. Hôm nay chúng ta tổ chức phiên họp giao ban chuyên đề đánh giá tiến độ thực hiện Đề án Chuyển đổi số trong Quý IV/2026.
[00:00:32] Đ/c Lê Hoàng Nam (Cục CNTT): Kính báo cáo đồng chí Chủ trì, về tiến độ số hóa hồ sơ giai đoạn 1 đã hoàn thành 92% khối lượng công việc, giảm 70% thời gian tổng hợp báo cáo hành chính.
[00:01:15] Đ/c Trần Thị Mai (Thư ký): Thưa đồng chí, về phía Văn phòng, các chuyên viên đánh giá cao việc chuẩn hóa văn bản theo Nghị định 30/2020/NĐ-CP và đề nghị bổ sung hướng dẫn phân công nhiệm vụ để các phòng ban tiếp nhận đầu việc nhanh hơn.
[00:01:48] Đ/c Phạm Quốc Huy (Ban ATTT): Báo cáo đồng chí Chủ trì, về mặt an toàn thông tin, cơ sở dữ liệu nội bộ đã được sao lưu định kỳ và mã hóa đường truyền. Chúng tôi đã lên kế hoạch kiểm tra đánh giá an toàn thông tin cấp độ 3 trong tháng 11/2026.
[00:02:20] Đ/c Nguyễn Văn An (Chủ trì): Tôi đánh giá cao nỗ lực của Cục CNTT và Văn phòng. Yêu cầu Cục CNTT hoàn thiện quy chế vận hành trước 15/11. Phòng Quản trị nâng cấp hạ tầng máy chủ trước 20/11. Văn phòng tổ chức tập huấn cho chuyên viên trước 25/11. Ban ATTT hoàn tất kiểm thử trước 30/11."""

MEETING_1_MINUTES = """I. THÔNG TIN CHUNG
- Thời gian: Ngày 03/11/2026
- Địa điểm: (Chưa đề cập trong bản ghi âm)
- Chủ trì: Đ/c Nguyễn Văn An
- Thư ký: Đ/c Trần Thị Mai
- Thành phần tham dự: Lãnh đạo các phòng, ban; Cục CNTT (Đ/c Lê Hoàng Nam); Ban ATTT (Đ/c Phạm Quốc Huy).

II. NỘI DUNG DIỄN BIẾN CUỘC HỌP
1. Tiến độ số hóa hồ sơ tài liệu:
- Đ/c Lê Hoàng Nam (Cục CNTT) báo cáo giai đoạn 1 đã số hóa thành công 92% khối lượng tài liệu lưu trữ, rút ngắn 70% thời gian tổng hợp văn bản.
2. Chuẩn hóa văn bản theo Nghị định 30/2020/NĐ-CP:
- Đ/c Trần Thị Mai (Thư ký) đề nghị bổ sung hướng dẫn phân công nhiệm vụ để các phòng ban tiếp nhận đầu việc nhanh hơn.
3. Công tác bảo đảm an toàn thông tin:
- Đ/c Phạm Quốc Huy (Ban ATTT) báo cáo kế hoạch kiểm tra, đánh giá an toàn thông tin cấp độ 3 trong tháng 11/2026.

III. KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ
- Yêu cầu Cục CNTT hoàn thiện quy chế vận hành trước 15/11/2026.
- Giao Phòng Quản trị nâng cấp hạ tầng máy chủ trước 20/11/2026.
- Giao Văn phòng tổ chức tập huấn cho chuyên viên trước 25/11/2026.
- Giao Ban ATTT hoàn tất kiểm thử an toàn thông tin trước 30/11/2026."""

MEETING_1_TASKS = [
    {
        "title": "Hoàn thiện quy chế vận hành và phân quyền khai thác hệ thống",
        "description": "Soạn thảo dự thảo quy chế khai thác, phân quyền tài khoản và trình Lãnh đạo phê duyệt ban hành.",
        "status": "DONE",
        "due_date": "2026-11-15 17:00:00",
        "assignee_name": "Cục CNTT - Đ/c Lê Hoàng Nam",
    },
    {
        "title": "Nâng cấp cụm máy chủ nội bộ phục vụ xử lý văn bản",
        "description": "Bổ sung tài nguyên hạ tầng để đảm bảo năng lực xử lý đồng thời nhiều phiên họp.",
        "status": "IN_PROGRESS",
        "due_date": "2026-11-20 17:00:00",
        "assignee_name": "Phòng Quản trị Hạ tầng",
    },
    {
        "title": "Tổ chức tập huấn quy trình lập biên bản chuẩn Nghị định 30",
        "description": "Hướng dẫn thực hành trực tiếp cho 100% chuyên viên tổng hợp và thư ký các phòng ban.",
        "status": "PENDING",
        "due_date": "2026-11-25 17:00:00",
        "assignee_name": "Văn phòng Cơ quan",
    },
    {
        "title": "Kiểm tra đánh giá an toàn thông tin cấp độ 3",
        "description": "Rà quét lỗ hổng bảo mật, kiểm thử mã độc và lập hồ sơ đề xuất phê duyệt cấp độ an toàn.",
        "status": "PENDING",
        "due_date": "2026-11-30 17:00:00",
        "assignee_name": "Ban An toàn Thông tin",
    },
]


def seed():
    print("=" * 65)
    print("🚀 BẮT ĐẦU ĐỒNG BỘ VÀ NẠP DỮ LIỆU MẪU VIETMEETING AI")
    print("=" * 65)

    # Đảm bảo schema cơ sở dữ liệu đã được khởi tạo
    try:
        import asyncio
        from app.core.database import init_db
        asyncio.run(init_db())
    except Exception as e:
        print(f"⚠️ Khởi tạo schema (init_db): {e}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Bước 1: Chuẩn hóa toàn bộ Enum trong DB theo đúng định nghĩa SQLAlchemy Enum Name (UPPERCASE)
    print("🔧 Chuẩn hóa các giá trị Enum trong SQLite về chuẩn SQLAlchemy Enum Names...")
    try:
        cur.execute("UPDATE meetings SET status = 'COMPLETED' WHERE LOWER(status) = 'completed' OR status = 'COMPLETED'")
        cur.execute("UPDATE meetings SET status = 'CREATED' WHERE LOWER(status) = 'created' OR status = 'CREATED'")
        cur.execute("UPDATE meetings SET status = 'PROCESSING' WHERE LOWER(status) = 'processing' OR status = 'PROCESSING'")
        cur.execute("UPDATE meetings SET status = 'FAILED' WHERE LOWER(status) = 'failed' OR status = 'FAILED'")

        cur.execute("UPDATE tasks SET status = 'PENDING' WHERE LOWER(status) = 'pending' OR status = 'PENDING'")
        cur.execute("UPDATE tasks SET status = 'IN_PROGRESS' WHERE LOWER(status) = 'in_progress' OR status = 'IN_PROGRESS'")
        cur.execute("UPDATE tasks SET status = 'DONE' WHERE LOWER(status) = 'done' OR status = 'DONE'")
        cur.execute("UPDATE tasks SET status = 'CANCELLED' WHERE LOWER(status) = 'cancelled' OR status = 'CANCELLED'")
        conn.commit()
    except Exception as e:
        print(f"ℹ️ Bỏ qua chuẩn hóa enum nếu bảng chưa có dữ liệu: {e}")

    # Bước 2: Kiểm tra số cuộc họp hiện có
    cur.execute("SELECT id, title, status FROM meetings")
    existing_meetings = cur.fetchall()
    print(f"📊 Số lượng cuộc họp hiện có trong cơ sở dữ liệu: {len(existing_meetings)}")
    for m in existing_meetings:
        print(f"   - [ID: #{m[0]}] {m[1]} (Trạng thái: {m[2]})")

    existing_titles = [m[1] for m in existing_meetings]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Seed Meeting 1
    if MEETING_1_TITLE not in existing_titles:
        print(f"\n➕ Đang thêm cuộc họp mẫu 1: '{MEETING_1_TITLE}'...")
        cur.execute(
            """
            INSERT INTO meetings (title, description, audio_file_url, raw_transcript, final_minutes, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                MEETING_1_TITLE,
                MEETING_1_DESC,
                "uploads/audio/demo_chuyen_doi_so.wav",
                MEETING_1_TRANSCRIPT,
                MEETING_1_MINUTES,
                "COMPLETED",
                now_str,
                now_str,
            ),
        )
        meeting_1_id = cur.lastrowid
        print(f"   ✅ Đã tạo cuộc họp ID #{meeting_1_id}")

        for task in MEETING_1_TASKS:
            cur.execute(
                """
                INSERT INTO tasks (meeting_id, title, description, status, due_date, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    meeting_1_id,
                    task["title"],
                    f"{task['description']} (Người phụ trách: {task['assignee_name']})",
                    task["status"],
                    task["due_date"],
                    now_str,
                    now_str,
                ),
            )
        print(f"   ✅ Đã nạp {len(MEETING_1_TASKS)} công việc chi tiết cho cuộc họp 1")
    else:
        print(f"\nℹ️ Cuộc họp 1 đã tồn tại trong DB.")

    conn.commit()

    # Tổng kết lại
    cur.execute("SELECT COUNT(*) FROM meetings")
    total_meetings = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM tasks")
    total_tasks = cur.fetchone()[0]

    cur.execute("SELECT DISTINCT status FROM meetings")
    print(f"✅ Trạng thái Meeting sau chuẩn hóa: {cur.fetchall()}")
    cur.execute("SELECT DISTINCT status FROM tasks")
    print(f"✅ Trạng thái Task sau chuẩn hóa: {cur.fetchall()}")

    conn.close()

    # Bước 3: Đồng bộ Meeting #1 (Phiên họp Quốc hội 6 diễn giả) chuẩn Thư ký Hành chính
    try:
        from scripts.update_meeting_1_perfect import update_meeting_1
        update_meeting_1()
    except Exception as qh_err:
        print(f"ℹ️ Không thể đồng bộ Meeting 1 Quốc hội: {qh_err}")

    print("\n" + "=" * 65)
    print(f"🎉 HOÀN THÀNH ĐỒNG BỘ DỮ LIỆU MẪU!")
    print(f"   - Tổng số cuộc họp trong cơ sở dữ liệu: {total_meetings}")
    print(f"   - Tổng số nhiệm vụ công việc: {total_tasks}")
    print("=" * 65)


if __name__ == "__main__":
    seed()

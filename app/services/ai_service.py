"""
app/services/ai_service.py

Module xử lý AI Hybrid cao cấp cho VietMeeting AI.

Hỗ trợ 2 chế độ xử lý linh hoạt:
  1. Google Gemini Multimodal Cloud AI (Chủ lực, nhanh, độ chính xác 99% tiếng Việt, 0% VRAM):
     - Gemini File API (resumable upload) cho file âm thanh lớn (>8MB, hỗ trợ file 1-2 tiếng)
     - Inline Base64 cho file âm thanh nhỏ (<8MB)
     - Pha 1: Chuyển đổi giọng nói thành văn bản (Speech-to-Text) chuẩn chính tả, tên riêng, địa danh
     - Pha 2: Phân tích cấu trúc biên bản hành chính 3 phần và trích xuất danh sách công việc (Tasks)
     - Tự động fallback model: gemini-2.5-flash -> gemini-2.0-flash -> gemini-1.5-flash -> gemini-flash-latest

  2. Local AI 100% Offline (Dự phòng Zero-Crash):
     - faster-whisper (small int8 trên GPU, tự hạ CPU int8 khi thiếu VRAM)
     - Ollama Qwen2.5 Map-Reduce chunking cho file dài
     - Smart Extractive Summarization & Rule-based Task Extractor đảm bảo không bao giờ văng HTTP 503

Kiến trúc Progress Tracking:
  - PROGRESS_STORE: In-memory dictionary theo dõi tiến trình xử lý từng meeting
  - Cập nhật liên tục % tiến độ, bước hiện tại, và partial transcript
  - Frontend polling GET /progress mỗi 1.5s để hiển thị real-time
"""

from __future__ import annotations

import asyncio
import base64
import difflib
import gc
import io
import json
import logging
import mimetypes
import os
import re
import socket
import sys
import time
import traceback
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

try:
    import av
    HAS_AV = True
except ImportError:
    av = None
    HAS_AV = False

# Tự động nạp thư mục DLL của NVIDIA (cublas, cudnn) trong virtualenv trên Windows
if sys.platform == "win32":
    try:
        _venv_base = Path(sys.executable).parent.parent
        for _sub in ["cublas", "cudnn"]:
            _bin_dir = _venv_base / "Lib" / "site-packages" / "nvidia" / _sub / "bin"
            if _bin_dir.exists():
                try:
                    os.add_dll_directory(str(_bin_dir))
                except Exception:
                    pass
                os.environ["PATH"] = str(_bin_dir) + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass

import httpx

try:
    import ollama
    HAS_LOCAL_OLLAMA = True
except ImportError:
    ollama = None
    HAS_LOCAL_OLLAMA = False

# ---------------------------------------------------------------------------
# Logger
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Thread Pool Executor cho các tác vụ blocking (Whisper, Ollama)
# ---------------------------------------------------------------------------
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ai_worker")

# ---------------------------------------------------------------------------
# Hằng số cấu hình Local AI
# ---------------------------------------------------------------------------
WHISPER_MODEL_PRIMARY = "small"     # Ưu tiên small: Nghe tiếng Việt chính xác hơn base nhiều lần
WHISPER_MODEL_FALLBACK = "base"     # Fallback nếu máy chưa tải hoặc lỗi VRAM
WHISPER_COMPUTE_TYPE_GPU = "int8"   # int8 chỉ tốn ~500MB VRAM trên GTX 1650
WHISPER_LANGUAGE = "vi"             # Ngôn ngữ cố định: Tiếng Việt

OLLAMA_MODEL = "qwen2.5:1.5b"      # Model LLM nhỏ gọn, phù hợp 4GB VRAM
OLLAMA_TIMEOUT = 900                # 15 phút – hỗ trợ file dài 1 tiếng

# Prompt mồi ban đầu cho Whisper để định hình từ vựng tiếng Việt
WHISPER_INITIAL_PROMPT = (
    "Biên bản cuộc họp hành chính, doanh nghiệp, chính phủ tại Việt Nam. "
    "Chủ trì, thư ký, đại biểu, Tổng Bí thư, Chủ tịch nước, Thủ tướng, Phó Thủ tướng, "
    "Quốc hội, Ban Bí thư, Ủy ban Kiểm tra Trung ương, Bộ Quốc phòng, kế hoạch, triển khai, "
    "đề nghị, yêu cầu, hoàn thành, chuyển đổi số, kinh tế vĩ mô, giải ngân đầu tư công, "
    "Lào, Campuchia, Hoa Kỳ, Trung Quốc."
)

# Ngưỡng kích hoạt Map-Reduce: ~3000 ký tự (~600 từ / ~4-5 phút nói)
CHUNK_THRESHOLD_CHARS = 3000
CHUNK_MAX_SIZE_CHARS = 2800         # Mỗi chunk ~2.500 - 3.000 ký tự
CHUNK_OVERLAP_CHARS = 200          # Đoạn gối đầu giữa các chunk

# Ngưỡng tối thiểu ký tự nội dung thực (sau khi bỏ mốc [MM:SS]) để coi là transcript hợp lệ
MIN_VALID_TRANSCRIPT_CHARS = 50

# Câu chuẩn bắt buộc khi dữ liệu không có trong bản ghi âm (cấm tự bịa)
NOT_MENTIONED_TEXT = "(Chưa đề cập trong bản ghi âm)"

# Bộ luật chống ảo giác nghiêm ngặt (Strict Grounding) áp dụng cho mọi System Prompt
_STRICT_GROUNDING_RULES = (
    "NGUYÊN TẮC CHỐNG ẢO GIÁC BẮT BUỘC (STRICT GROUNDING):\n"
    "1. CHỈ sử dụng dữ kiện có thật trong bản gỡ băng (raw_transcript) và ghi chú thư ký (nếu có). "
    "TUYỆT ĐỐI KHÔNG tự bịa đặt bối cảnh, tên người, chức danh, đơn vị hay số liệu không có trong bản ghi âm.\n"
    "2. CẤM TUYỆT ĐỐI nhắc tới các từ khóa kỹ thuật phần mềm như 'VietMeeting AI', 'Whisper', 'faster-whisper', "
    "'Silero VAD', 'Ollama', 'Map-Reduce', 'Gemini' trừ khi chính bản ghi âm có phát biểu nguyên văn các từ đó.\n"
    "3. BẮT BUỘC giữ nguyên chính xác 100% tên riêng, chức danh, tên văn bản/dự án luật/tờ trình/nghị định "
    "và mọi số liệu cụ thể (tỷ lệ %, điều khoản, số hiệu, ngày tháng, kinh phí) xuất hiện trong lời thoại; không gộp chung chung.\n"
    "4. Đối với các trường Thông tin chung (Thời gian họp, Địa điểm, Chủ trì, Thư ký, Thành phần tham dự): "
    "CHỈ điền thông tin trích được từ bản gỡ băng hoặc ghi chú thư ký. Nếu không có trong dữ liệu đầu vào, "
    f"BẮT BUỘC ghi đúng nguyên văn chuỗi '{NOT_MENTIONED_TEXT}'. "
    "CẤM tự bịa 'Phòng họp số 1', 'Ban Giám đốc', 'Thư ký cấp cao' hay tự lấy giờ hệ thống làm giờ họp."
)

# ---------------------------------------------------------------------------
# Hằng số & Cấu hình Google Gemini API
# ---------------------------------------------------------------------------
# Danh sách model Google Gemini ưu tiên model phản hồi nhanh, ổn định nhất trên API v1beta hiện hành
GEMINI_PRIORITY_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
]

GEMINI_AUDIO_MODELS = GEMINI_PRIORITY_MODELS
GEMINI_TEXT_MODELS = GEMINI_PRIORITY_MODELS
GEMINI_MODELS = GEMINI_PRIORITY_MODELS

GEMINI_API_BASE = "https://generativelanguage.googleapis.com"

# Đường dẫn file .env (tương đối theo thư mục gốc dự án, chạy được trên mọi máy/ổ đĩa)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE_PATH = BASE_DIR / ".env"


def _read_env_value(key: str, default: str = "") -> str:
    """Đọc giá trị từ file .env nếu có, fallback os.environ."""
    if ENV_FILE_PATH.exists():
        try:
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        if k.strip() == key:
                            val = v.strip().strip('"').strip("'")
                            if val:
                                return val
        except Exception:
            pass
    return os.environ.get(key, default)


# Biến runtime lưu cấu hình AI
_GEMINI_API_KEY: str = _read_env_value("GEMINI_API_KEY", "")
_PREFERRED_AI_ENGINE: str = _read_env_value("PREFERRED_AI_ENGINE", "gemini")

# Cache lưu kết quả dò model động & trạng thái mạng
_discovered_gemini_models: list[str] = []
_discovered_models_timestamp: float = 0.0
_internet_status_cache: bool = True
_internet_check_ts: float = 0.0


def _mark_network_offline() -> None:
    """Đánh dấu mất kết nối mạng tức thì và log ra terminal."""
    global _internet_status_cache, _internet_check_ts
    _internet_status_cache = False
    _internet_check_ts = time.time()
    logger.warning("No WiFi detected. Falling back to Local Whisper & Ollama")


def check_internet_available(timeout_sec: float = 2.0) -> bool:
    """
    Kiểm tra kết nối Internet siêu tốc trong <= 2 giây.
    Nếu không có WiFi / Internet, trả về False ngay lập tức để kích hoạt Local AI.
    """
    global _internet_status_cache, _internet_check_ts
    now = time.time()
    if now - _internet_check_ts < 4.0:
        return _internet_status_cache

    is_online = False
    for host, port in [("generativelanguage.googleapis.com", 443), ("8.8.8.8", 53)]:
        try:
            with socket.create_connection((host, port), timeout=timeout_sec):
                is_online = True
                break
        except OSError:
            continue

    _internet_status_cache = is_online
    _internet_check_ts = now
    if not is_online:
        logger.warning("No WiFi detected. Falling back to Local Whisper & Ollama")
    return is_online


async def _persist_partial_transcript_safe(meeting_id: int, partial_text: str) -> None:
    """
    Lưu an toàn bản gỡ băng thô của các chunk đã hoàn thành vào SQLite.
    Đảm bảo kể cả khi Local AI bị tràn RAM ở các chunk sau, dữ liệu của các chunk trước vẫn được bảo toàn 100%.
    """
    if meeting_id <= 0 or not partial_text or not partial_text.strip():
        return
    try:
        from app.core.database import async_session_maker
        from app.models.models import Meeting

        async with async_session_maker() as session:
            try:
                meeting_obj = await session.get(Meeting, meeting_id)
                if meeting_obj is not None:
                    meeting_obj.raw_transcript = partial_text
                    await session.flush()
                    await session.commit()
            except Exception as commit_err:
                await session.rollback()
                logger.warning("⚠️ Rollback khi lưu partial transcript meeting %d: %s", meeting_id, commit_err)
    except Exception as db_err:
        logger.debug("⚠️ Không thể lưu tạm partial transcript: %s", db_err)


def extract_text_from_docx(file_input: bytes | str | Path) -> str:
    """
    Trích xuất toàn bộ nội dung văn bản và cấu trúc bảng biểu từ tệp mẫu Word (.docx).
    Dùng cho tính năng Custom Template Learner giúp AI học 100% hệ thống đề mục,
    cách kẻ bảng và văn phong biểu mẫu riêng của cơ quan/doanh nghiệp.
    """
    try:
        import docx
        from docx.oxml.text.paragraph import CT_P
        from docx.oxml.table import CT_Tbl
        from docx.text.paragraph import Paragraph
        from docx.table import Table
    except ImportError as exc:
        raise RuntimeError(
            "Thư viện 'python-docx' chưa được cài đặt. Vui lòng chạy: pip install python-docx"
        ) from exc

    if isinstance(file_input, (bytes, bytearray)):
        doc = docx.Document(io.BytesIO(file_input))
    else:
        doc = docx.Document(str(file_input))

    blocks: list[str] = []

    # Duyệt tuần tự theo đúng thứ tự xuất hiện của đoạn văn và bảng biểu trong tài liệu
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if text:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            table_lines: list[str] = []
            for r_idx, row in enumerate(table.rows):
                cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                if any(cells):
                    table_lines.append("| " + " | ".join(cells) + " |")
                    if r_idx == 0:
                        table_lines.append("| " + " | ".join(["---"] * len(cells)) + " |")
            if table_lines:
                blocks.append("\n".join(table_lines))

    extracted = "\n".join(blocks).strip()
    if not extracted:
        raise ValueError("Tệp biểu mẫu (.docx) rỗng hoặc không chứa văn bản hợp lệ.")
    return extracted


def _get_available_gemini_model(api_key: str | None = None) -> str:
    """
    Tự động dò và chọn model Google Gemini mạnh nhất khả dụng với API Key.
    Gọi GET https://generativelanguage.googleapis.com/v1beta/models?key={api_key}
    """
    key = api_key or _GEMINI_API_KEY
    if not key:
        return "gemini-2.5-flash"

    global _discovered_gemini_models, _discovered_models_timestamp
    if _discovered_gemini_models and (time.time() - _discovered_models_timestamp < 600.0):
        return _discovered_gemini_models[0]

    if not check_internet_available(timeout_sec=2.0):
        return "gemini-2.5-flash"

    try:
        with httpx.Client(timeout=httpx.Timeout(3.0, connect=2.0)) as client:
            res = client.get(f"{GEMINI_API_BASE}/v1beta/models?key={key}")
            if res.status_code == 200:
                data = res.json()
                avail = {
                    m.get("name", "").replace("models/", "")
                    for m in data.get("models", [])
                    if "generateContent" in m.get("supportedGenerationMethods", [])
                }
                matched = [m for m in GEMINI_PRIORITY_MODELS if m in avail]
                if matched:
                    _discovered_gemini_models = matched
                    _discovered_models_timestamp = time.time()
                    return matched[0]
    except (httpx.ConnectError, httpx.TimeoutException) as net_exc:
        _mark_network_offline()
        logger.debug("⚠️ Lỗi mạng khi dò model Gemini đồng bộ: %s", net_exc)
    except Exception as exc:
        logger.debug("⚠️ Lỗi dò model Gemini đồng bộ: %s", exc)

    return "gemini-2.5-flash"


async def _get_available_gemini_models_async(api_key: str | None = None) -> list[str]:
    """
    Dò danh sách tất cả các model Google Gemini mà API Key của người dùng được phép truy cập.
    Bắt lỗi mất mạng ngay trong 2 giây đầu tiên.
    """
    key = api_key or _GEMINI_API_KEY
    if not key:
        return list(GEMINI_PRIORITY_MODELS)

    global _discovered_gemini_models, _discovered_models_timestamp
    if _discovered_gemini_models and (time.time() - _discovered_models_timestamp < 600.0):
        return _discovered_gemini_models

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=2.0)) as client:
            res = await client.get(f"{GEMINI_API_BASE}/v1beta/models?key={key}")
            if res.status_code == 200:
                data = res.json()
                avail = {
                    m.get("name", "").replace("models/", "")
                    for m in data.get("models", [])
                    if "generateContent" in m.get("supportedGenerationMethods", [])
                }
                matched = [m for m in GEMINI_PRIORITY_MODELS if m in avail]
                for extra in sorted(avail):
                    if extra not in matched and ("flash" in extra or "pro" in extra):
                        matched.append(extra)
                if matched:
                    _discovered_gemini_models = matched
                    _discovered_models_timestamp = time.time()
                    logger.info("✨ [Gemini Dynamic Discovery] Đã dò thấy %d models. Model số 1: %s", len(matched), matched[0])
                    return matched
    except (httpx.ConnectError, httpx.TimeoutException) as net_err:
        _mark_network_offline()
        raise ConnectionError("No WiFi detected. Falling back to Local Whisper & Ollama") from net_err
    except Exception as exc:
        logger.warning("⚠️ Lỗi dò danh sách Gemini models: %s. Dùng danh sách ưu tiên.", exc)

    return list(GEMINI_PRIORITY_MODELS)


def is_valid_gemini_key(key: str | None) -> bool:
    """Kiểm tra tính hợp lệ về mặt hình thức của Gemini API Key."""
    if not key:
        return False
    k = key.strip()
    if len(k) < 30:
        return False
    if "vietmeeting" in k.lower():
        return False
    return True


def get_ai_config() -> dict[str, Any]:
    """Lấy thông tin cấu hình AI hiện tại cho client (kèm phát hiện mất mạng tức thì)."""
    has_key = is_valid_gemini_key(_GEMINI_API_KEY)
    masked_key = ""
    if has_key:
        k = _GEMINI_API_KEY.strip()
        if len(k) > 12:
            masked_key = f"{k[:6]}...{k[-4:]}"
        else:
            masked_key = "***"

    is_online = check_internet_available(timeout_sec=1.5)
    is_offline_fallback = False

    if has_key and _PREFERRED_AI_ENGINE != "local":
        if is_online:
            active_engine = "gemini"
        else:
            active_engine = "local"
            is_offline_fallback = True
    else:
        active_engine = "local"

    return {
        "has_gemini_key": has_key,
        "gemini_api_key_masked": masked_key,
        "preferred_engine": _PREFERRED_AI_ENGINE,
        "active_engine": active_engine,
        "engine_used": active_engine,
        "is_offline_fallback": is_offline_fallback,
        "active_model": (
            _discovered_gemini_models[0]
            if (_discovered_gemini_models and active_engine == "gemini")
            else (GEMINI_PRIORITY_MODELS[0] if active_engine == "gemini" else "whisper-small + qwen2.5:1.5b")
        ),
        "supported_models": GEMINI_MODELS,
    }


def update_ai_config(api_key: str | None = None, preferred_engine: str | None = None) -> dict[str, Any]:
    """
    Cập nhật Gemini API Key và Preferred Engine ngay trong runtime,
    đồng thời ghi đè vào file .env để lưu vĩnh viễn.
    Kiểm tra tính hợp lệ thật sự của API Key bằng live probe.
    """
    global _GEMINI_API_KEY, _PREFERRED_AI_ENGINE

    if api_key is not None:
        key_cleaned = api_key.strip()
        if key_cleaned:
            if not is_valid_gemini_key(key_cleaned):
                raise ValueError("Khóa Gemini API không đúng định dạng (phải có tối thiểu 30 ký tự và không chứa tên dự án).")
            # Live probe to Google Gemini API
            try:
                with httpx.Client(timeout=8.0) as test_client:
                    test_url = f"{GEMINI_API_BASE}/v1beta/models?key={key_cleaned}"
                    test_res = test_client.get(test_url)
                    if test_res.status_code != 200:
                        raise ValueError(f"Khóa Gemini API không hợp lệ hoặc đã bị Google từ chối (Mã HTTP {test_res.status_code}).")
            except httpx.RequestError as net_err:
                logger.warning("⚠️ Không thể kết nối tới Google API để kiểm tra khóa: %s", net_err)

            _GEMINI_API_KEY = key_cleaned
            os.environ["GEMINI_API_KEY"] = _GEMINI_API_KEY
        else:
            _GEMINI_API_KEY = ""
            os.environ["GEMINI_API_KEY"] = ""

    if preferred_engine is not None and preferred_engine.lower() in ("gemini", "local"):
        _PREFERRED_AI_ENGINE = preferred_engine.lower()
        os.environ["PREFERRED_AI_ENGINE"] = _PREFERRED_AI_ENGINE

    # Ghi vào file .env
    try:
        env_dict: dict[str, str] = {}
        if ENV_FILE_PATH.exists():
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_dict[k.strip()] = v.strip()

        env_dict["GEMINI_API_KEY"] = _GEMINI_API_KEY
        env_dict["PREFERRED_AI_ENGINE"] = _PREFERRED_AI_ENGINE

        with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
            for k, v in env_dict.items():
                f.write(f"{k}={v}\n")
        logger.info("💾 Đã cập nhật file .env với cấu hình AI mới.")
    except Exception as exc:
        logger.warning("⚠️ Không thể ghi vào file .env: %s", exc)

    return get_ai_config()


# ===========================================================================
# PROGRESS STORE – Theo dõi tiến trình xử lý real-time
# ===========================================================================
PROGRESS_STORE: dict[int, dict[str, Any]] = {}


def init_progress(meeting_id: int) -> None:
    """Khởi tạo progress tracking cho một meeting."""
    initial_engine = (
        "gemini"
        if (_PREFERRED_AI_ENGINE != "local" and is_valid_gemini_key(_GEMINI_API_KEY) and check_internet_available(timeout_sec=1.5))
        else "local"
    )
    PROGRESS_STORE[meeting_id] = {
        "status": "uploading",
        "progress_percent": 0,
        "current_step_detail": "Đang chuẩn bị xử lý file audio...",
        "partial_transcript": "",
        "current_engine": initial_engine,
        "engine_used": initial_engine,
    }


def update_progress(
    meeting_id: int,
    *,
    status: str | None = None,
    progress_percent: int | None = None,
    current_step_detail: str | None = None,
    partial_transcript: str | None = None,
    engine_used: str | None = None,
    current_engine: str | None = None,
) -> None:
    """Cập nhật tiến trình cho một meeting (đồng bộ current_engine & engine_used)."""
    if meeting_id not in PROGRESS_STORE:
        init_progress(meeting_id)
    store = PROGRESS_STORE[meeting_id]
    if status is not None:
        store["status"] = status
    if progress_percent is not None:
        store["progress_percent"] = min(max(progress_percent, 0), 100)
    if current_step_detail is not None:
        store["current_step_detail"] = current_step_detail
    if partial_transcript is not None:
        store["partial_transcript"] = partial_transcript
    resolved_engine = current_engine or engine_used
    if resolved_engine is not None:
        store["current_engine"] = resolved_engine
        store["engine_used"] = resolved_engine


def get_progress(meeting_id: int) -> dict[str, Any]:
    """Lấy tiến trình hiện tại của meeting."""
    return PROGRESS_STORE.get(meeting_id, {
        "status": "unknown",
        "progress_percent": 0,
        "current_step_detail": "Không có dữ liệu tiến trình.",
        "partial_transcript": "",
        "current_engine": "gemini",
        "engine_used": "gemini",
    })


def cleanup_progress(meeting_id: int) -> None:
    """Xóa progress data sau khi hoàn tất."""
    PROGRESS_STORE.pop(meeting_id, None)


# ===========================================================================
# TẦNG HẬU XỬ LÝ SỬA LỖI NGỮ ÂM TIẾNG VIỆT (Vietnamese ASR Post-Correction)
# ===========================================================================
_VIETNAMESE_HOMOPHONE_RULES: list[tuple[re.Pattern, str]] = [
    # Quốc hiệu, Khóa họp & Cơ quan Trung ương (ưu tiên cụm dài trước)
    (re.compile(r"\b(?:cộng\s+hòa\s+sầu\s+chủ\s+như|cộng\s+hòa\s+xã\s+hội\s+chủ\s+nước|sau\s+chủy\s+nghia|xã\s+hội\s+chủ\s+nước)\b", re.IGNORECASE), "Cộng hòa xã hội chủ nghĩa"),
    (re.compile(r"\bsâu\s+chử\s+nghĩa\b", re.IGNORECASE), "xã hội chủ nghĩa"),
    (re.compile(r"\b(?:quá|phá)\s*14\b", re.IGNORECASE), "Khóa XIV"),
    (re.compile(r"\b(?:quá|phá)\s*16\b", re.IGNORECASE), "Khóa XVI"),
    (re.compile(r"\bkhông\s+cường\s+lệ\b", re.IGNORECASE), "không thường lệ"),
    (re.compile(r"\bkỳ\s+hợp\b", re.IGNORECASE), "kỳ họp"),
    (re.compile(r"\b(?:cố\s+hội|quân\s+hội)\b", re.IGNORECASE), "Quốc hội"),
    (re.compile(r"\bngười\s+bán\s+nhân\s+dân\b", re.IGNORECASE), "Ủy ban nhân dân"),
    (re.compile(r"\bủy\s+ban\s+thường\s+mũ\b", re.IGNORECASE), "Ủy ban Thường vụ"),
    (re.compile(r"\bthường\s+trưởng\b", re.IGNORECASE), "Thường trực"),
    (re.compile(r"\bban\s+(?:chép|trọc)\s+hành\b", re.IGNORECASE), "Ban Chấp hành"),
    (re.compile(r"\btổng\s+vỹ\s+thư\b", re.IGNORECASE), "Tổng Bí thư"),
    (re.compile(r"\b(?:quỳ|uỷ)\s+viên\b", re.IGNORECASE), "Ủy viên"),
    (re.compile(r"\bbộ\s+(?:dĩnh\s+trị|trính\s+chị|chính\s+chị|chính\s+trị)\b", re.IGNORECASE), "Bộ Chính trị"),
    (re.compile(r"\bbộnh\s+chị\b", re.IGNORECASE), "Bộ Chính trị"),
    (re.compile(r"\bbộ\s+tại\s+chính\b", re.IGNORECASE), "Bộ Tài chính"),
    (re.compile(r"\bchủ\s+thịch\b", re.IGNORECASE), "Chủ tịch"),
    (re.compile(r"\bbí\s+thư\s+(?:châu\s+uân|chuân)\s+đảng\b", re.IGNORECASE), "Bí thư Trung ương Đảng"),
    (re.compile(r"\b(?:mật\s+trận\s+tổ\s+quốc|mặt\s+trợ\s+tổ\s+quốc)\b", re.IGNORECASE), "Mặt trận Tổ quốc"),

    # Nghi thức, thuật ngữ hành chính & lập pháp hay bị Faster-Whisper nhận nhầm
    (re.compile(r"\bkính\s+thừa\b", re.IGNORECASE), "Kính thưa"),
    (re.compile(r"\bChân\s+trọng\b"), "Trân trọng"),
    (re.compile(r"\bchân\s+trọng\b", re.IGNORECASE), "trân trọng"),
    (re.compile(r"\b(?:kinh\s+tra\s+thiệu|kính\s+chứ\s+thiệu)\b", re.IGNORECASE), "kính giới thiệu"),
    (re.compile(r"\bvấn\s+đề\s+thực\s+kiến\b", re.IGNORECASE), "vấn đề thực tiễn"),
    (re.compile(r"\bchủ\s+chương\b", re.IGNORECASE), "chủ trương"),
    (re.compile(r"\bHồng\s+tâm\b"), "Trọng tâm"),
    (re.compile(r"\bhồng\s+tâm\b", re.IGNORECASE), "trọng tâm"),
    (re.compile(r"\bcan\s+cứ\b", re.IGNORECASE), "Căn cứ"),
    (re.compile(r"\bnhóm\s+luận\s+dung\b", re.IGNORECASE), "nhóm nội dung"),
    (re.compile(r"\b(?:giãn\s+luật|dự\s+án\s+lượt)\b", re.IGNORECASE), "dự án luật"),
    (re.compile(r"\bgiữ\s+thảo\s+luật\b", re.IGNORECASE), "dự thảo luật"),
    (re.compile(r"\bluật\s+tố\s+thuật\b", re.IGNORECASE), "Luật Tố tụng"),
    (re.compile(r"\bquản\s+lý\s+dùi\s+do\b", re.IGNORECASE), "Quản lý rủi ro"),
    (re.compile(r"\bvi\s+phạm\s+pháp\s+lượt\b", re.IGNORECASE), "quy phạm pháp luật"),
    (re.compile(r"\b15\s+lượt\b", re.IGNORECASE), "15 luật"),
    (re.compile(r"\bhạt\s+động\s+tố\s+tục\b", re.IGNORECASE), "hoạt động tố tụng"),
    (re.compile(r"\bthể\s+nhán\s+hình\s+sự\b", re.IGNORECASE), "thi hành án hình sự"),
    (re.compile(r"\bhai\s+bác\s+có\s+thẩm\s+tra\b", re.IGNORECASE), "hai báo cáo thẩm tra"),
    (re.compile(r"\bthảo\s+lượng\s+xôi\s+nổi\b", re.IGNORECASE), "thảo luận sôi nổi"),
    (re.compile(r"\bthảo\s+lượng,\s*tranh\s+lượng\b", re.IGNORECASE), "thảo luận, tranh luận"),
    (re.compile(r"\bchí\s+phí\s+tương\s+thủ\b", re.IGNORECASE), "chi phí tuân thủ"),
    (re.compile(r"\bđối\s+(?:tượng\s+đặt\s+thù|triêu\s+đặc\s+khó)\b", re.IGNORECASE), "đối tượng đặc thù"),
    (re.compile(r"\bVên\s+cạnh\s+đó\b"), "Bên cạnh đó"),
    (re.compile(r"\bvên\s+cạnh\s+đó\b", re.IGNORECASE), "bên cạnh đó"),
    (re.compile(r"\bgia\s+chính\s+phủ\b", re.IGNORECASE), "giao Chính phủ"),
    (re.compile(r"\bsự\s+đổi\b", re.IGNORECASE), "sửa đổi"),
    (re.compile(r"\bchính\s+lý\b", re.IGNORECASE), "chỉnh lý"),
    (re.compile(r"\bBộ\s+xung\b"), "Bổ sung"),
    (re.compile(r"\bbộ\s+xung\b", re.IGNORECASE), "bổ sung"),
    (re.compile(r"\blập\s+phát\b", re.IGNORECASE), "lập pháp"),
    (re.compile(r"\btài\s+trình\b", re.IGNORECASE), "tờ trình"),
    (re.compile(r"\bquán\s+kẹt\b", re.IGNORECASE), "quán triệt"),
    (re.compile(r"\bkết\s+lượng\b", re.IGNORECASE), "kết luận"),
    (re.compile(r"\bbảo\s+đảng\b", re.IGNORECASE), "bảo đảm"),
    (re.compile(r"\bcây\s+thiện\b", re.IGNORECASE), "cải thiện"),
    (re.compile(r"\bngàn\s+nghề\b", re.IGNORECASE), "ngành nghề"),
    (re.compile(r"\btrạc\s+tự\b", re.IGNORECASE), "trật tự"),
    (re.compile(r"\bdanh\s+nghiệp\b", re.IGNORECASE), "doanh nghiệp"),
    (re.compile(r"\blãi\s+nạo\b", re.IGNORECASE), "lãnh đạo"),
    (re.compile(r"\btoàn\s+quất\b", re.IGNORECASE), "toàn quốc"),
    (re.compile(r"\bra\s+(?:xoát|sót)\b", re.IGNORECASE), "rà soát"),
    (re.compile(r"\bsọn\s+thảo\b", re.IGNORECASE), "soạn thảo"),
    (re.compile(r"\bđầu\s+tư\s+kinh\s+danh\b", re.IGNORECASE), "đầu tư kinh doanh"),
    (re.compile(r"\bnước\s+nước\b", re.IGNORECASE), "đất nước"),
    (re.compile(r"\btiếp\s+thua\b", re.IGNORECASE), "tiếp thu"),
    (re.compile(r"\bthẩm\s+cha\b", re.IGNORECASE), "thẩm tra"),
    (re.compile(r"\bthầm\s+quyền\b", re.IGNORECASE), "thẩm quyền"),

    # Lãnh đạo cấp cao & Chức danh
    (re.compile(r"\bphó\s+thử\s+tướng\b", re.IGNORECASE), "Phó Thủ tướng"),
    (re.compile(r"\bthử\s+tướng\b", re.IGNORECASE), "Thủ tướng"),
    (re.compile(r"\btổng\s+bí\s+thư\b", re.IGNORECASE), "Tổng Bí thư"),
    (re.compile(r"\bchủ\s+tịch\s+nước\b", re.IGNORECASE), "Chủ tịch nước"),
    (re.compile(r"\bquốc\s+hội\b", re.IGNORECASE), "Quốc hội"),
    (re.compile(r"\bban\s+bí\s+thư\b", re.IGNORECASE), "Ban Bí thư"),
    (re.compile(r"\b(ủy\s+ban\s+kiểm\s+tra\s+trung\s+ương|ubkt\s+trung\s+ương)\b", re.IGNORECASE), "Ủy ban Kiểm tra Trung ương"),
    (re.compile(r"\bbộ\s+quốc\s+phòng\b", re.IGNORECASE), "Bộ Quốc phòng"),

    # Tên riêng nhân vật chính trị hay bị nhận diện nhầm
    (re.compile(r"\b(trên|trình|chần)\s+cẩm\s+(?:tố|tú)\b", re.IGNORECASE), "Trần Cẩm Tú"),
    (re.compile(r"\b(trần|trên)\s+thành\s+(?:bánh|mạnh|bản|mẫn)\b", re.IGNORECASE), "Trần Thanh Mẫn"),
    (re.compile(r"\b(lấy|lê)\s+minh\s+(?:hương|hưng)\b", re.IGNORECASE), "Lê Minh Hưng"),
    (re.compile(r"\b(phạm\s+minh\s+chính|phạm\s+minh\s+chính)\b", re.IGNORECASE), "Phạm Minh Chính"),
    (re.compile(r"\btô\s+lâm\b", re.IGNORECASE), "Tô Lâm"),

    # Quốc gia & Địa danh quốc tế
    (re.compile(r"\b(tác\s+mạng\s+lao|cách\s+mạng\s+lao)\b", re.IGNORECASE), "Cách mạng Lào"),
    (re.compile(r"\bđẳng\s+nhân\s+dân\b", re.IGNORECASE), "Đảng Nhân dân"),
    (re.compile(r"\b(?:cápú|campo|campu|căm\s*pu)\s*chia\b", re.IGNORECASE), "Campuchia"),
    (re.compile(r"\b(diên\s+an|diên\s+ang)\b", re.IGNORECASE), "Diên An"),
    (re.compile(r"\b(ham\s*buốc|hăm\s*buốc|hambua|hamburg)\b", re.IGNORECASE), "Hamburg"),

    # Thuật ngữ kinh tế - xã hội - công nghệ
    (re.compile(r"\b(truyền\s+đổi\s+rô|chuyên\s+đối\s+xố|truyền\s+đủ\s+số|truyền\s+đổi\s+số)\b", re.IGNORECASE), "chuyển đổi số"),
    (re.compile(r"\bthăng\s+những\b", re.IGNORECASE), "tham nhũng"),
    (re.compile(r"\b(đổi\s+mời|đủ\s+mé|trở\s+mở)\s+sáng\s+tạo\b", re.IGNORECASE), "đổi mới sáng tạo"),
    (re.compile(r"\bgiải\s+gân\s+vốn\s+(?:đủ|đầu)\s+tư\s+công\b", re.IGNORECASE), "giải ngân vốn đầu tư công"),
    (re.compile(r"\bgiải\s+gân\b", re.IGNORECASE), "giải ngân"),
    (re.compile(r"\bkinh\s+tế\s+vĩ\s+mô\b", re.IGNORECASE), "kinh tế vĩ mô"),
    (re.compile(r"\bchính\s+phủ\s+điện\s+tử\b", re.IGNORECASE), "Chính phủ điện tử"),
    (re.compile(r"\bdữ\s+liệu\s+dân\s+cư\b", re.IGNORECASE), "dữ liệu dân cư"),
    (re.compile(r"\bcông\s+tác\s+cán\s+bộ\b", re.IGNORECASE), "công tác cán bộ"),
]

# Bộ lọc câu lễ tân / chào hỏi không đưa vào diễn biến chính và bảng nhiệm vụ
_PROTOCOL_GREETING_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bkính\s+thưa\b", re.IGNORECASE),
    re.compile(r"\b(?:xin\s+)?trân\s+trọng\s+kính\s+mời\b", re.IGNORECASE),
    re.compile(r"\b(?:xin\s+)?trân\s+trọng\s+kính\s+giới\s+thiệu\b", re.IGNORECASE),
    re.compile(r"\bkính\s+giới\s+thiệu\b", re.IGNORECASE),
    re.compile(r"\b(?:xin\s+)?kính\s+chúc\b", re.IGNORECASE),
    re.compile(r"\bnhiệt\s+liệt\s+chào\s+mừng\b", re.IGNORECASE),
    re.compile(r"\bchào\s+mừng\b", re.IGNORECASE),
    re.compile(r"\bchào\s+cờ\b", re.IGNORECASE),
    re.compile(r"\bkính\s+mời\b", re.IGNORECASE),
]


_LLM_META_LINE_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bchú\s+thích\s+gạch\s+đầu\s+dòng\b", re.IGNORECASE),
    re.compile(r"\bgạch\s+đầu\s+dòng\s*:", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*•]\s*)?(?:\*\*)?dưới\s+đây\s+là\b", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*•]\s*)?(?:\*\*)?lưu\s+ý\s*:", re.IGNORECASE),
    re.compile(r"^\s*(?:[-*•]\s*)?(?:\*\*)?(?:tóm\s+tắt\s+đoạn|kết\s+quả\s+tóm\s+tắt|ghi\s+chú\s+của\s+ai)\b", re.IGNORECASE),
]

_ABSURD_OR_BOILERPLATE_PATTERNS: list[re.Pattern] = [
    re.compile(r"gửi\s+lời\s+chúc\s+tới\s+tổng\s+bí\s+thư", re.IGNORECASE),
    re.compile(r"rất\s+vui\s+lòng\s+có\s+mặt\s+trong\s+ngày\s+hôm\s+nay", re.IGNORECASE),
    re.compile(r"rất\s+hân\s+hạnh\s+được\s+có\s+mặt", re.IGNORECASE),
    re.compile(r"gửi\s+lời\s+chào\s+trân\s+trọng", re.IGNORECASE),
]

_DOC_CODE_PATTERN = re.compile(r"\b\d{1,4}/\d{4}/[A-ZĐ][A-ZĐ0-9\-]{1,16}\b", re.IGNORECASE)


def _strip_ungrounded_and_meta_lines(summary_text: str, raw_transcript: str) -> str:
    """
    Hậu kiểm chống ảo giác bắt buộc cho đầu ra Ollama Qwen2.5:1.5b:
      1. Xóa mọi dòng meta-text của LLM ('Chú thích gạch đầu dòng', 'Gạch Đầu Dòng:', 'Dưới đây là', 'Lưu ý:').
      2. Kiểm tra mọi mã văn bản dạng \\d+/\\d{4}/[A-ZĐ-]+ (vd: 05/2023/QĐ-BGDĐT, 05/2022/QĐ-TCHQ):
         nếu mã đó KHÔNG tồn tại trong raw_transcript -> xóa bỏ dòng bịa đặt ngay lập tức.
      3. Kiểm tra tên người bịa đặt trong ngoặc dạng '(cụ thể: <Họ Tên>)' không có trong transcript -> xóa bỏ.
      4. Lọc lời thoại vô nghĩa/lệch vai ('gửi lời chúc tới Tổng Bí thư') và câu sáo rỗng ('rất vui lòng có mặt...').
    """
    if not summary_text or not summary_text.strip():
        return ""

    cleaned_ref = clean_vietnamese_transcript(raw_transcript or "")
    ref_upper = cleaned_ref.upper()
    ref_lower = cleaned_ref.lower()

    kept_lines: list[str] = []
    for raw_ln in summary_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            if kept_lines and kept_lines[-1] != "":
                kept_lines.append("")
            continue

        # 1. Xóa mọi dòng meta-text của LLM
        if any(p.search(ln) for p in _LLM_META_LINE_PATTERNS):
            continue

        # 2. Xóa mọi câu vô nghĩa / lệch vai / sáo rỗng
        if any(p.search(ln) for p in _ABSURD_OR_BOILERPLATE_PATTERNS):
            continue

        # 3. Kiểm chứng mọi mã văn bản dạng \d+/\d{4}/[A-ZĐ-]+ đối chiếu với raw_transcript
        doc_codes = _DOC_CODE_PATTERN.findall(ln)
        if doc_codes:
            ungrounded_code = any(code.upper() not in ref_upper for code in doc_codes)
            if ungrounded_code:
                logger.warning("🛡️ [Anti-Hallucination] Xóa dòng chứa mã văn bản bịa không có trong băng: %s", doc_codes)
                continue

        # 4. Kiểm chứng tên người cụ thể trong ngoặc "(cụ thể: Nguyễn Văn A)" có thật trong raw_transcript
        fabricated_person = False
        for m_name in re.finditer(
            r"\(\s*cụ\s+thể\s*:\s*([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,4})\s*\)",
            ln,
        ):
            person = m_name.group(1).strip()
            if person.lower() not in ref_lower:
                logger.warning("🛡️ [Anti-Hallucination] Xóa dòng chứa tên người bịa không có trong băng: %s", person)
                fabricated_person = True
                break
        if fabricated_person:
            continue

        kept_lines.append(ln)

    return "\n".join(kept_lines).strip()


def _extract_extractive_anchors(clean_transcript: str, current_text: str, max_anchors: int = 8) -> list[str]:
    """
    Extractive Anchor cho chế độ Local Offline (qwen2.5:1.5b):
    Bảo đảm các thực thể/tên diễn giả/tên dự án luật/số liệu trọng tâm có thật trong raw_transcript
    không bị model nhỏ xóa mất khi nén tóm tắt.
    """
    if not clean_transcript:
        return []
    sentences = _split_real_sentences(clean_transcript)
    if not sentences:
        return []

    cur_lower = (current_text or "").lower()
    # Thu thập danh sách cụm neo trọng tâm có thật trong transcript (tên luật, chất/số hiệu đặc thù, chức danh + tên riêng)
    anchor_probes: list[str] = []
    # 1. Các tên dự án Luật có thật trong transcript
    for m in re.finditer(r"\bLuật\s+[A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[a-zà-ỹA-ZÀ-Ỹ]+){0,3}", clean_transcript):
        term = m.group(0).strip(" ,.:;")
        if len(term) >= 8 and term.lower() not in {a.lower() for a in anchor_probes}:
            anchor_probes.append(term)
    # 2. Các mã / thuật ngữ / số liệu nổi bật có thật trong transcript
    for m in re.finditer(r"\b(?:N2O|198|141|\d{2,3}\s*(?:luật|nghị\s+quyết|điều|đại\s+biểu|%))\b", clean_transcript, re.IGNORECASE):
        term = m.group(0).strip()
        if term.lower() not in {a.lower() for a in anchor_probes}:
            anchor_probes.append(term)
    # 3. Các chức danh + tên riêng xuất hiện trong transcript
    for m in re.finditer(
        r"\b(?:Tổng\s+Bí\s+thư|Chủ\s+tịch\s+Quốc\s+hội|Phó\s+Chủ\s+tịch(?:\s+Thường\s+trực)?\s+Quốc\s+hội|"
        r"Bộ\s+trưởng|Chủ\s+nhiệm|Tổng\s+Kiểm\s+toán)\s+([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,3})",
        clean_transcript,
    ):
        person = m.group(1).strip()
        if len(person) >= 6 and person.lower() not in {a.lower() for a in anchor_probes}:
            anchor_probes.append(person)

    missing_probes = [a for a in anchor_probes if a.lower() not in cur_lower]
    if not missing_probes:
        return []

    scored_sents = _score_sentences_extractive(sentences)
    scored_sents.sort(key=lambda x: x[0], reverse=True)

    anchors_out: list[str] = []
    covered: set[str] = set()
    for _, _, sent in scored_sents:
        if len(anchors_out) >= max_anchors:
            break
        s_low = sent.lower()
        hits = [p for p in missing_probes if p.lower() not in covered and p.lower() in s_low]
        if not hits:
            continue
        if len(sent.split()) > 55:
            continue
        anchors_out.append(f"- {sent}")
        for h in hits:
            covered.add(h.lower())

    return anchors_out


def _is_protocol_or_greeting_line(text: str) -> bool:
    """Kiểm tra dòng/câu thuần lễ tân, chào hỏi, kính mời, chào cờ."""
    if not text or not text.strip():
        return True
    s = text.strip()
    return any(pat.search(s) for pat in _PROTOCOL_GREETING_PATTERNS)


def _normalize_line_for_dedup(line: str) -> str:
    """Chuẩn hóa chữ thường, bỏ dấu đầu dòng, markdown và dấu câu để so sánh trùng lặp."""
    s = line.strip()
    s = re.sub(r"^\s*(?:[-*•+–—]|(?:\d+\.){1,3})\s*", "", s)
    s = re.sub(r"[#*`_~\"'“”‘’()\[\]{}:;,.!?/\\|]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _trim_tail_phrase_repetition(line: str) -> str:
    """Phát hiện và cắt gọn mẫu cụm từ ngắn lặp quá 2 lần liên tiếp (lỗi token loop của LLM nhỏ)."""
    if not line or len(line) < 24:
        return line
    # Cắt cụm lặp theo dấu phẩy/chấm phẩy hoặc lặp nguyên cụm 3-14 từ >= 3 lần liên tiếp
    cleaned = re.sub(
        r"(\b[\wÀ-ỹĐđ]+(?:\s+[\wÀ-ỹĐđ]+){2,13}\b)(?:[.,;:\s]+\1){2,}",
        r"\1",
        line,
        flags=re.IGNORECASE,
    )
    # Cắt câu lặp liên tiếp trên cùng 1 dòng (tách theo dấu chấm)
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", cleaned) if p.strip()]
    if len(parts) > 1:
        kept_parts: list[str] = []
        seen_norms: list[str] = []
        for p in parts:
            np = _normalize_line_for_dedup(p)
            if not np:
                continue
            if any(
                np == prev or difflib.SequenceMatcher(None, np, prev).ratio() >= 0.85
                for prev in seen_norms
            ):
                continue
            seen_norms.append(np)
            kept_parts.append(p)
        cleaned = " ".join(kept_parts)
    return cleaned.strip()


def _deduplicate_minutes_lines(text: str) -> str:
    """
    Hậu xử lý bắt buộc cho MỌI đầu ra biên bản (Gemini, Ollama, Pure Extractive):
      1. Xóa sạch mọi nhãn nội bộ 'Phần X/Y:' / 'Nội dung đoạn X/Y:' và tiểu mục lặp cứng của pha Map.
      2. Tách các bullet bị dính trên cùng dòng và cắt gọn cụm từ lặp ở cuối chuỗi.
      3. Khử toàn bộ dòng trùng lặp nguyên văn (toàn văn) và dòng tương đồng >= 0.80
         (SequenceMatcher hoặc Jaccard token overlap) trong cùng mục.
      4. Loại bỏ câu lễ tân/chào hỏi rỗng nghĩa khỏi Phần II và Phần III.
    """
    if not text or not text.strip():
        return ""

    # Áp lại chuẩn chính tả đồng âm nhẹ nhàng để không sót lỗi Whisper
    work = text
    for pattern, replacement in _VIETNAMESE_HOMOPHONE_RULES:
        work = pattern.sub(replacement, work)

    # Xóa nhãn nội bộ "### Phần 1/21:", "Phần 1/21:", "Nội dung đoạn 1/21:"
    work = re.sub(
        r"(?im)^\s*(?:#+\s*)?(?:\*\*)?(?:Phần|Nội\s+dung\s+đoạn)\s+\d+\s*/\s*\d+\s*:?(?:\*\*)?\s*$",
        "",
        work,
    )
    work = re.sub(
        r"(?im)^\s*(?:#+\s*)?(?:\*\*)?(?:Phần|Nội\s+dung\s+đoạn)\s+\d+\s*/\s*\d+\s*:\s*(?:\*\*)?",
        "",
        work,
    )
    # Tách bullet bị LLM nối liền trên 1 dòng (vd: "• A • B • C")
    work = re.sub(r"\s+([•])\s+", r"\n- ", work)

    # Nhận diện các tiêu đề lặp cứng do pha Map lỡ sinh
    rigid_map_header_re = re.compile(
        r"^(?:[-*•]\s*)?(?:\*\*)?(?:\d+[.)]\s*)?(?:"
        r"(?:ai\s+phát\s+biểu|chủ\s+trì(?:\s*/\s*phát\s+biểu)?|"
        r"nội\s+dung\s+(?:báo\s+cáo|thảo\s+luận|chính)[^:\n]{0,40}|"
        r"các\s+(?:yêu\s+cầu|đề\s+nghị|kiến\s+nghị|nhiệm\s+vụ)[^:\n]{0,40})"
        r")(?:\*\*)?\s*:?\s*$",
        re.IGNORECASE,
    )
    roman_header_re = re.compile(r"^(?:#+\s*|\*\*\s*)?(?:I|II|III)\.\s+", re.IGNORECASE)
    sub_header_re = re.compile(r"^(?:\*\*)?\d+\.\s+[^\n]{4,120}(?:\*\*)?$")

    raw_lines = work.splitlines()
    out_lines: list[str] = []
    current_section = 0  # 1, 2, 3
    global_seen_exact: set[str] = set()
    section_seen: list[tuple[str, set[str]]] = []

    for raw_ln in raw_lines:
        ln = raw_ln.strip()
        if not ln:
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
            continue

        # Xóa mốc thời gian [MM:SS] thô nếu còn sót trong biên bản
        ln = re.sub(r"^\s*\[\d{1,2}:\d{2}(?::\d{2})?\]\s*", "", ln).strip()
        if not ln:
            continue

        # Tiêu đề mục La Mã chính (I., II., III.) -> reset bộ nhớ trùng lặp theo mục
        if roman_header_re.match(ln):
            clean_h = re.sub(r"^#+\s*", "", ln).strip()
            clean_h = re.sub(r"^\*\*(.+)\*\*$", r"\1", clean_h).strip()
            if re.match(r"^I\.\s+", clean_h, re.IGNORECASE):
                current_section = 1
            elif re.match(r"^II\.\s+", clean_h, re.IGNORECASE):
                current_section = 2
            elif re.match(r"^III\.\s+", clean_h, re.IGNORECASE):
                current_section = 3
            h_norm = _normalize_line_for_dedup(clean_h)
            if h_norm in global_seen_exact:
                continue
            global_seen_exact.add(h_norm)
            section_seen = []
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
            out_lines.append(clean_h)
            continue

        # Bỏ tiểu mục cứng lặp lại từ pha Map
        if rigid_map_header_re.match(ln):
            continue

        # Cắt mẫu lặp cụm từ ngắn trong cùng 1 dòng
        ln = _trim_tail_phrase_repetition(ln)
        if not ln:
            continue

        # Không lọc câu lễ tân ở Phần I (vì Thành phần tham dự có thể nêu danh sách đại biểu)
        if current_section in (2, 3) and _is_protocol_or_greeting_line(ln):
            continue

        norm = _normalize_line_for_dedup(ln)
        if not norm or len(norm) < 4:
            continue

        # Chặn tuyệt đối dòng trùng lặp nguyên văn trên toàn biên bản
        if norm in global_seen_exact:
            continue

        # So sánh độ tương đồng >= 0.80 trong cùng mục (trừ các trường metadata ngắn ở Phần I)
        is_meta_field = current_section == 1 and bool(
            re.match(r"^(?:[-*•]\s*)?(?:thời\s+gian|địa\s+điểm|chủ\s+trì|thư\s+ký|thành\s+phần)\s*:", ln, re.IGNORECASE)
        )
        tokens = set(re.findall(r"[a-zà-ỹ0-9]{2,}", norm))

        is_dup = False
        if not is_meta_field and not sub_header_re.match(ln):
            for prev_norm, prev_tokens in section_seen:
                if prev_tokens and tokens:
                    union_len = len(tokens | prev_tokens)
                    if union_len > 0 and (len(tokens & prev_tokens) / union_len) >= 0.80:
                        is_dup = True
                        break
                # Chỉ chạy SequenceMatcher khi độ dài hai chuỗi tương đương để tối ưu tốc độ
                len_ratio = min(len(norm), len(prev_norm)) / max(len(norm), len(prev_norm), 1)
                if len_ratio >= 0.72 and difflib.SequenceMatcher(None, norm, prev_norm).ratio() >= 0.80:
                    is_dup = True
                    break

        if is_dup:
            continue

        global_seen_exact.add(norm)
        section_seen.append((norm, tokens))
        out_lines.append(ln)

    result = "\n".join(out_lines).strip()
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result


def clean_vietnamese_transcript(text: str) -> str:
    """Tầng hậu xử lý sửa lỗi phát âm và chính tả ngữ âm tiếng Việt."""
    if not text or not text.strip():
        return ""

    cleaned = text
    for pattern, replacement in _VIETNAMESE_HOMOPHONE_RULES:
        cleaned = pattern.sub(replacement, cleaned)

    # Chuẩn hóa khoảng trắng trước dấu câu
    cleaned = re.sub(r"\s+([.,!?:;])", r"\1", cleaned)
    # Đảm bảo có khoảng trắng sau dấu câu
    cleaned = re.sub(r"([.,!?:;])([^\s0-9.,!?:;])", r"\1 \2", cleaned)
    # Loại bỏ khoảng trắng thừa
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)

    # Viết hoa ký tự đầu tiên sau dấu chấm kết câu
    def _capitalize_match(match: re.Match) -> str:
        prefix = match.group(1)
        char = match.group(2)
        return prefix + char.upper()

    cleaned = re.sub(r"(^|[.!?]\s+)([a-zà-ỹ])", _capitalize_match, cleaned)
    return cleaned.strip()


# ===========================================================================
# GOOGLE GEMINI MULTIMODAL API (REST VIA HTTPX)
# ===========================================================================

def _detect_audio_mime_type(file_path: str) -> str:
    """Xác định MIME type chuẩn cho audio file."""
    ext = Path(file_path).suffix.lower()
    mapping = {
        ".mp3": "audio/mp3",
        ".wav": "audio/wav",
        ".ogg": "audio/ogg",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".webm": "audio/webm",
        ".flac": "audio/flac",
        ".aac": "audio/aac",
    }
    return mapping.get(ext, "audio/mp3")


async def _upload_to_gemini_files_api(
    file_path: str,
    mime_type: str,
    api_key: str,
    meeting_id: int = 0,
) -> dict[str, Any]:
    """
    Upload file âm thanh lớn lên Gemini File API sử dụng Resumable Upload protocol.
    Hỗ trợ file âm thanh lớn tới vài trăm MB (1-2 tiếng ghi âm).
    Đợi trạng thái ACTIVE trước khi trả về file_uri.
    """
    path_obj = Path(file_path)
    file_size = path_obj.stat().st_size
    file_name = path_obj.name

    logger.info("🚀 [Gemini File API] Bắt đầu upload file: %s (%d MB)", file_name, file_size // (1024 * 1024))
    if meeting_id > 0:
        update_progress(
            meeting_id,
            status="transcribing",
            progress_percent=8,
            current_step_detail=f"Đang tải file âm thanh ({file_size // (1024*1024)}MB) lên Google Gemini File API...",
        )

    async with httpx.AsyncClient(timeout=600.0) as client:
        # BƯỚC 1: Khởi tạo Resumable Upload Session
        init_url = f"{GEMINI_API_BASE}/upload/v1beta/files?key={api_key}"
        init_headers = {
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(file_size),
            "X-Goog-Upload-Header-Content-Type": mime_type,
            "Content-Type": "application/json",
        }
        init_body = json.dumps({"file": {"display_name": file_name}})

        init_res = await client.post(init_url, headers=init_headers, content=init_body)
        if init_res.status_code != 200:
            raise RuntimeError(f"Không thể khởi tạo Gemini File upload: {init_res.status_code} - {init_res.text}")

        upload_url = init_res.headers.get("X-Goog-Upload-URL")
        if not upload_url:
            raise RuntimeError("Gemini File API không trả về upload URL trong header.")

        # BƯỚC 2: Upload File Bytes
        if meeting_id > 0:
            update_progress(
                meeting_id,
                progress_percent=15,
                current_step_detail="Đang truyền dữ liệu âm thanh đến Google AI...",
            )

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        upload_headers = {
            "Content-Length": str(file_size),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        }

        upload_res = await client.post(upload_url, headers=upload_headers, content=file_bytes)
        if upload_res.status_code not in (200, 201):
            raise RuntimeError(f"Lỗi khi upload dữ liệu âm thanh: {upload_res.status_code} - {upload_res.text}")

        file_info = upload_res.json().get("file", {})
        gemini_file_name = file_info.get("name")  # vd: "files/123456"
        file_uri = file_info.get("uri")
        state = file_info.get("state", "ACTIVE")

        logger.info("✅ [Gemini File API] File đã upload thành công: %s (State: %s)", gemini_file_name, state)

        # BƯỚC 3: Polling nếu file đang ở trạng thái PROCESSING
        poll_count = 0
        while state == "PROCESSING" and poll_count < 30:
            poll_count += 1
            await asyncio.sleep(2.0)
            check_url = f"{GEMINI_API_BASE}/v1beta/{gemini_file_name}?key={api_key}"
            check_res = await client.get(check_url)
            if check_res.status_code == 200:
                file_info = check_res.json()
                state = file_info.get("state", "ACTIVE")
                if state == "ACTIVE":
                    file_uri = file_info.get("uri", file_uri)
                    break
                elif state == "FAILED":
                    raise RuntimeError(f"Gemini File API xử lý file thất bại: {file_info}")

        if state != "ACTIVE":
            logger.warning("⚠️ File state hiện tại là %s, vẫn thử tiếp tục generateContent.", state)

        return {
            "file_uri": file_uri,
            "name": gemini_file_name,
            "mime_type": mime_type,
        }


async def _probe_single_tcp(host: str, port: int, timeout_sec: float) -> bool:
    """Kiểm tra kết nối TCP nhẹ tới một host:port bằng asyncio.open_connection."""
    writer = None
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout_sec,
        )
        return True
    except Exception:
        return False
    finally:
        if writer is not None:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass


async def _tcp_connectivity_probe(timeout_sec: float = 1.2) -> bool:
    """
    Kiểm tra song song TCP tới generativelanguage.googleapis.com:443 và 1.1.1.1:443.
    Trả về True ngay khi một host phản hồi; trả False nếu cả hai thất bại trong timeout_sec.
    """
    tasks = [
        asyncio.create_task(_probe_single_tcp("generativelanguage.googleapis.com", 443, timeout_sec)),
        asyncio.create_task(_probe_single_tcp("1.1.1.1", 443, timeout_sec)),
    ]
    try:
        pending = set(tasks)
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                try:
                    if t.result():
                        for p in pending:
                            p.cancel()
                        if pending:
                            await asyncio.gather(*pending, return_exceptions=True)
                        return True
                except Exception:
                    pass
        return False
    finally:
        for t in tasks:
            if not t.done():
                t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _network_watchdog(
    interval_sec: float = 0.8,
    probe_timeout: float = 1.2,
    max_consecutive_failures: int = 2,
) -> None:
    """
    Coroutine watchdog chạy song song với HTTP request gửi tới Gemini.
    Lặp kiểm tra TCP mỗi 0.8s (timeout 1.2s). Nếu thất bại 2 lần liên tiếp (tổng <= 2.2s),
    kết thúc ngay để caller cancel() request half-open socket và chuyển nóng sang Local AI.
    """
    consecutive_failures = 0
    while True:
        # Lần xác nhận thứ 2 dùng timeout gọn (0.9s) để tổng thời gian phát hiện luôn <= 2.2s
        effective_timeout = probe_timeout if consecutive_failures == 0 else min(probe_timeout, 0.9)
        is_alive = await _tcp_connectivity_probe(timeout_sec=effective_timeout)
        if is_alive:
            consecutive_failures = 0
            await asyncio.sleep(interval_sec)
        else:
            consecutive_failures += 1
            logger.warning(
                "⚠️ [Network Watchdog] TCP probe thất bại lần %d/%d",
                consecutive_failures,
                max_consecutive_failures,
            )
            if consecutive_failures >= max_consecutive_failures:
                return
            await asyncio.sleep(0.1)


async def _post_with_watchdog(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
    meeting_id: int = 0,
) -> httpx.Response:
    """
    Gửi POST tới Gemini song song với Network Watchdog chống treo half-open socket 150s khi tắt WiFi.
    - Nếu watchdog lỗi 2 lần liên tiếp (<= 2.2s): cancel() task HTTP, đánh dấu offline,
      cập nhật PROGRESS_STORE[meeting_id]['current_engine'] = 'local' và ném ConnectionError.
    - Nếu watchdog vẫn online mà Gemini bị ReadTimeout: để nguyên exception để chuyển model kế tiếp.
    """
    req_task = asyncio.create_task(client.post(url, json=payload))
    wd_task = asyncio.create_task(
        _network_watchdog(interval_sec=0.8, probe_timeout=1.2, max_consecutive_failures=2)
    )
    try:
        done, _ = await asyncio.wait(
            {req_task, wd_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        if wd_task in done and not req_task.done():
            req_task.cancel()
            try:
                await req_task
            except (asyncio.CancelledError, Exception):
                pass
            _mark_network_offline()
            if meeting_id > 0:
                update_progress(
                    meeting_id,
                    current_engine="local",
                    engine_used="local",
                    current_step_detail="Network Watchdog phát hiện mất kết nối Internet — đang chuyển nóng sang Local AI...",
                )
            raise ConnectionError(
                "Network Watchdog phát hiện mất kết nối Internet (2 lần kiểm tra TCP liên tiếp thất bại) — chuyển nóng sang Local AI."
            )

        if not wd_task.done():
            wd_task.cancel()
            try:
                await wd_task
            except (asyncio.CancelledError, Exception):
                pass
        return req_task.result()
    finally:
        for t in (req_task, wd_task):
            if not t.done():
                t.cancel()
        await asyncio.gather(req_task, wd_task, return_exceptions=True)


async def _call_gemini_generate_content(
    parts: list[dict[str, Any]],
    system_instruction: str | None = None,
    response_mime_type: str | None = None,
    api_key: str | None = None,
    models_override: list[str] | None = None,
    meeting_id: int = 0,
) -> str:
    """
    Gọi Gemini generateContent với cơ chế tự động dò model, fallback qua danh sách model
    và Network Watchdog chống treo half-open socket khi mất WiFi giữa chừng (<= 2.2s).
    Tự động áp dụng maxOutputTokens 65536 cho các model 2.5/3.x và temperature 0.1.
    """
    key = api_key or _GEMINI_API_KEY
    if not key:
        raise ValueError("Chưa cấu hình GEMINI_API_KEY.")

    if not check_internet_available(timeout_sec=2.0):
        if meeting_id > 0:
            update_progress(meeting_id, current_engine="local", engine_used="local")
        raise ConnectionError("No WiFi detected. Falling back to Local Whisper & Ollama")

    if models_override:
        model_list = models_override
    else:
        discovered = await _get_available_gemini_models_async(key)
        model_list = discovered if discovered else list(GEMINI_PRIORITY_MODELS)

    # Connect timeout 4.0s để phát hiện mất mạng nhanh, Read timeout 150.0s được bảo vệ bởi Network Watchdog (<= 2.2s)
    api_timeout = httpx.Timeout(150.0, connect=4.0, write=30.0)
    async with httpx.AsyncClient(timeout=api_timeout) as client:
        last_error = None
        for model in model_list:
            # Quy chuẩn maxOutputTokens: 65536 cho dòng 2.5/3.x/latest, 8192 cho 2.0/1.5
            if any(ver in model for ver in ["2.5", "3.", "latest"]):
                max_tokens = 65536
            else:
                max_tokens = 8192

            url = f"{GEMINI_API_BASE}/v1beta/models/{model}:generateContent?key={key}"
            body: dict[str, Any] = {
                "contents": [
                    {
                        "role": "user",
                        "parts": parts,
                    }
                ],
                "generationConfig": {
                    "temperature": 0.1,
                    "maxOutputTokens": max_tokens,
                },
            }
            if system_instruction:
                body["systemInstruction"] = {
                    "parts": [{"text": system_instruction}]
                }
            if response_mime_type:
                body["generationConfig"]["responseMimeType"] = response_mime_type

            try:
                logger.info("🤖 [Gemini API] Gửi yêu cầu tới model: %s (maxTokens: %d, temp: 0.1)...", model, max_tokens)
                res = await _post_with_watchdog(client, url, body, meeting_id=meeting_id)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates and "content" in candidates[0]:
                        parts_out = candidates[0]["content"].get("parts", [])
                        text_parts = [p.get("text", "") for p in parts_out if "text" in p and not p.get("thought")]
                        output_text = "".join(text_parts).strip()
                        if output_text:
                            logger.info("✅ [Gemini API] Model '%s' phản hồi thành công (%d ký tự).", model, len(output_text))
                            return output_text
                    logger.error(
                        "❌ [Gemini API] Model '%s' trả HTTP 200 nhưng không có nội dung text hợp lệ. Response body: %s",
                        model,
                        res.text[:600],
                    )
                    last_error = f"HTTP 200 empty/blocked on {model}: {res.text[:300]}"
                elif res.status_code == 400 and "JSON mode is not enabled" in res.text:
                    logger.info("🔄 [Gemini API] Model '%s' không hỗ trợ ép JSON mode. Chuyển sang plain text...", model)
                    body_no_json = dict(body)
                    body_no_json["generationConfig"] = {
                        "temperature": 0.1,
                        "maxOutputTokens": max_tokens,
                    }
                    res_retry = await _post_with_watchdog(client, url, body_no_json, meeting_id=meeting_id)
                    if res_retry.status_code == 200:
                        data = res_retry.json()
                        candidates = data.get("candidates", [])
                        if candidates and "content" in candidates[0]:
                            parts_out = candidates[0]["content"].get("parts", [])
                            text_parts = [p.get("text", "") for p in parts_out if "text" in p and not p.get("thought")]
                            output_text = "".join(text_parts).strip()
                            if output_text:
                                return output_text
                    logger.error(
                        "❌ [Gemini API] Retry plain text model '%s' thất bại | HTTP %d | Body: %s",
                        model,
                        res_retry.status_code,
                        res_retry.text[:600],
                    )
                    last_error = f"HTTP {res_retry.status_code}: {res_retry.text[:300]}"
                else:
                    logger.error(
                        "❌ [Gemini API] Model '%s' lỗi | HTTP %d | Response body: %s",
                        model,
                        res.status_code,
                        res.text[:600],
                    )
                    last_error = f"HTTP {res.status_code}: {res.text[:300]}"
                    if res.status_code in (429, 503):
                        await asyncio.sleep(1.0)
            except (httpx.ConnectError, httpx.ConnectTimeout) as net_err:
                logger.error(
                    "❌ [Gemini API] Mất kết nối mạng (ConnectError/ConnectTimeout) tới model '%s': %s\n%s",
                    model,
                    net_err,
                    traceback.format_exc(),
                )
                _mark_network_offline()
                if meeting_id > 0:
                    update_progress(meeting_id, current_engine="local", engine_used="local")
                raise ConnectionError(f"Mất kết nối tới Google Gemini API: {net_err}") from net_err
            except ConnectionError:
                raise
            except httpx.TimeoutException as read_timeout_err:
                # ReadTimeout/WriteTimeout khi watchdog vẫn thông mạng -> chỉ đổi model kế tiếp (KHÔNG đánh dấu mất mạng)
                logger.error(
                    "⚠️ [Gemini API] Model '%s' bị timeout (%s) dù mạng vẫn thông. Thử model dự phòng tiếp theo...\n%s",
                    model,
                    type(read_timeout_err).__name__,
                    traceback.format_exc(),
                )
                last_error = f"{type(read_timeout_err).__name__} on {model}: {read_timeout_err}"
                continue
            except Exception as exc:
                logger.error(
                    "❌ [Gemini API] Lỗi ngoại lệ khi gọi model '%s': %s\n%s",
                    model,
                    exc,
                    traceback.format_exc(),
                )
                last_error = str(exc)

        raise RuntimeError(f"Tất cả các Gemini model đều thất bại: {last_error}")


def _slice_audio_file(file_path: str, chunk_duration_sec: int = 240) -> list[dict[str, Any]]:
    """
    Cắt tệp âm thanh thành các chunk 240 giây (4 phút), chuyển đổi sang mono 16kHz MP3 (~1.5-2MB/chunk).
    Sử dụng PyAV (av) xử lý trực tiếp tín hiệu PCM, giải quyết triệt để bài toán file âm thanh dài (1-2 tiếng)
    mà không bị giới hạn 20MB hay lỗi File API của Google Gemini.
    """
    path_obj = Path(file_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {file_path}")

    if not HAS_AV or av is None:
        # Fallback nếu môi trường không có PyAV (chạy raw bytes)
        with open(file_path, "rb") as f:
            raw_data = f.read()
        return [{
            "chunk_idx": 0,
            "start_sec": 0.0,
            "end_sec": 0.0,
            "audio_bytes": raw_data,
            "size_kb": len(raw_data) // 1024,
            "mime_type": _detect_audio_mime_type(file_path),
        }]

    input_container = av.open(str(path_obj))
    if not input_container.streams.audio:
        raise ValueError("Tệp không chứa stream âm thanh hợp lệ.")

    input_stream = input_container.streams.audio[0]
    resampler = av.AudioResampler(format="s16p", layout="mono", rate=16000)

    chunks: list[dict[str, Any]] = []
    chunk_idx = 0
    current_chunk_frames: list[Any] = []
    current_samples = 0
    samples_per_chunk = chunk_duration_sec * 16000

    def encode_mp3_chunk(frames: list[Any], c_idx: int, start_s: float, end_s: float) -> dict[str, Any]:
        out_buf = io.BytesIO()
        out_container = av.open(out_buf, mode="w", format="mp3")
        out_stream = out_container.add_stream("libmp3lame", rate=16000)
        out_stream.bit_rate = 64000
        out_stream.layout = "mono"
        for f in frames:
            for p in out_stream.encode(f):
                out_container.mux(p)
        for p in out_stream.encode(None):
            out_container.mux(p)
        out_container.close()
        audio_data = out_buf.getvalue()
        return {
            "chunk_idx": c_idx,
            "start_sec": start_s,
            "end_sec": end_s,
            "audio_bytes": audio_data,
            "size_kb": len(audio_data) // 1024,
            "mime_type": "audio/mp3",
        }

    chunk_start_sec = 0.0
    try:
        for packet in input_container.demux(input_stream):
            if packet.dts is None:
                continue
            try:
                decoded_frames = packet.decode()
            except Exception as pkt_err:
                logger.warning("⚠️ [PyAV] Bỏ qua audio packet lỗi tại %.1fs: %s", chunk_start_sec, pkt_err)
                continue
            for frame in decoded_frames:
                resampled_frames = resampler.resample(frame)
                for rf in resampled_frames:
                    current_chunk_frames.append(rf)
                    current_samples += rf.samples
                    if current_samples >= samples_per_chunk:
                        chunk_end_sec = chunk_start_sec + (current_samples / 16000.0)
                        chunks.append(encode_mp3_chunk(current_chunk_frames, chunk_idx, chunk_start_sec, chunk_end_sec))
                        chunk_idx += 1
                        chunk_start_sec = chunk_end_sec
                        current_chunk_frames = []
                        current_samples = 0
    finally:
        # Flush decoder buffer
        try:
            for rf in resampler.resample(None):
                current_chunk_frames.append(rf)
                current_samples += rf.samples
        except Exception:
            pass
        if current_chunk_frames:
            chunk_end_sec = chunk_start_sec + (current_samples / 16000.0)
            chunks.append(encode_mp3_chunk(current_chunk_frames, chunk_idx, chunk_start_sec, chunk_end_sec))
        input_container.close()
    return chunks


# Cấu hình Silero VAD dịu nhẹ: không cắt nhầm giọng nói sau đoạn nhạc mở đầu (Quốc ca/nhạc hiệu) hoặc khoảng lặng 20-40s
_GENTLE_VAD_PARAMS: dict[str, Any] = {
    "threshold": 0.35,
    "min_silence_duration_ms": 1200,
    "speech_pad_ms": 500,
    "min_speech_duration_ms": 200,
}


def _strip_timestamps_for_length_check(text: str) -> str:
    """Loại bỏ các mốc thời gian [MM:SS] / [HH:MM:SS] để đo đúng độ dài nội dung lời thoại thực."""
    if not text:
        return ""
    no_ts = re.sub(r"\[\d{1,2}:\d{2}(?::\d{2})?\]", " ", text)
    return re.sub(r"\s+", " ", no_ts).strip()


def _transcribe_chunk_whisper(chunk_bytes: bytes) -> str:
    """Fallback gỡ băng một chunk âm thanh bằng faster-whisper cục bộ (chống cắt nhầm khi có nhạc mở đầu/khoảng lặng dài)."""
    global _whisper_model_instance
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
        tf.write(chunk_bytes)
        tf_path = tf.name
    try:
        for attempt in (1, 2):
            try:
                if attempt == 1:
                    model = _get_whisper_model(force_cpu=False)
                    beam_size = 3
                    vad_configs = [(True, _GENTLE_VAD_PARAMS), (False, None)]
                else:
                    logger.warning("🛡️ [Whisper Chunk Fallback] Hạ cấp sang CPU int8 cho phân đoạn âm thanh...")
                    _whisper_model_instance = None
                    gc.collect()
                    model = _get_whisper_model(force_cpu=True, model_size_override=WHISPER_MODEL_FALLBACK)
                    beam_size = 2
                    vad_configs = [(False, None)]

                lines: list[str] = []
                for use_vad, vad_params in vad_configs:
                    segments, _ = model.transcribe(
                        tf_path,
                        language="vi",
                        beam_size=beam_size,
                        condition_on_previous_text=False,
                        vad_filter=use_vad,
                        vad_parameters=vad_params,
                        initial_prompt=WHISPER_INITIAL_PROMPT,
                    )
                    lines = []
                    for s in segments:
                        txt = s.text.strip()
                        if txt:
                            lines.append(f"[{int(s.start)//60:02d}:{int(s.start)%60:02d}] {txt}")
                    content_len = len(_strip_timestamps_for_length_check("\n".join(lines)))
                    if content_len >= 15 or not use_vad:
                        break
                    logger.warning(
                        "⚠️ [Whisper Chunk] VAD lọc ra quá ít thoại (%d ký tự — nghi có nhạc mở đầu/khoảng lặng dài). Thử lại với vad_filter=False...",
                        content_len,
                    )
                gc.collect()
                return "\n".join(lines)
            except Exception as attempt_err:
                logger.error(
                    "⚠️ [Whisper Chunk] Lỗi lượt %d: %s\n%s",
                    attempt,
                    attempt_err,
                    traceback.format_exc(),
                )
                if attempt == 1:
                    continue
                raise attempt_err
        return ""
    finally:
        try:
            os.remove(tf_path)
        except Exception:
            pass


async def _gemini_transcribe_audio(file_path: str, meeting_id: int = 0) -> dict[str, Any]:
    """
    Pha 1: Bóc băng giọng nói tiếng Việt qua Multi-Chunk Slicing (4 phút/chunk, 16kHz mono).
    Hỗ trợ bảo vệ chống rớt mạng giữa chừng (Mid-Process Seamless Swapping):
      - Bọc gọi Gemini trong try...except (httpx.ConnectError, httpx.TimeoutException, Exception) trên TỪNG chunk.
      - Nếu mất mạng đột ngột ở chunk thứ i: chuyển nóng current_engine = "local", bóc ngay chính chunk i bằng faster-whisper,
        và các chunk (i+1 .. N) tự động chạy Local Whisper không chờ mạng.
      - Cập nhật PROGRESS_STORE kèm cờ current_engine liên tục và commit SQLite sau MỖI chunk.
    """
    start_time = time.perf_counter()
    path_obj = Path(file_path)
    file_size = path_obj.stat().st_size

    logger.info("🎙️ [Hybrid STT] Bắt đầu xử lý âm thanh: %s (%d KB)", path_obj.name, file_size // 1024)

    current_engine = "gemini" if check_internet_available(timeout_sec=2.0) else "local"
    if current_engine == "local":
        logger.warning("No WiFi detected. Falling back to Local Whisper & Ollama")

    if meeting_id > 0:
        update_progress(
            meeting_id,
            status="transcribing",
            progress_percent=10,
            current_step_detail="Đang phân tích và chia nhỏ tín hiệu âm thanh thành các phân đoạn 4 phút (16kHz mono)...",
            current_engine=current_engine,
            engine_used=current_engine,
        )

    # Cắt file âm thanh thành các chunk 4 phút
    chunks = await asyncio.to_thread(_slice_audio_file, file_path, 240)
    total_chunks = len(chunks)
    logger.info("✂️ [Hybrid STT] Đã phân đoạn thành %d chunk (4 phút/chunk)", total_chunks)

    all_transcript_lines: list[str] = []
    total_duration_sec = chunks[-1]["end_sec"] if chunks else 0.0

    stt_prompt = (
        "Bạn là chuyên gia gỡ băng âm thanh tiếng Việt trình độ cao.\n"
        "Hãy nghe kỹ đoạn âm thanh này và chép lại NGUYÊN VĂN 100% từng câu chữ tiếng Việt đã nói trong băng.\n"
        "Quy tắc bắt buộc:\n"
        "1. Giữ nguyên văn toàn bộ lời thoại, không bỏ sót bất kỳ từ nào, giữ đúng danh xưng, chức danh, tên người, cơ quan, số liệu.\n"
        "2. Mỗi khi người nói bắt đầu một câu hoặc một ý mới, ghi kèm mốc thời gian tương đối ở đầu dòng theo đúng định dạng [MM:SS].\n"
        "   Ví dụ:\n"
        "   [00:00] Kính thưa các đồng chí...\n"
        "   [00:15] Về nội dung kế hoạch...\n"
        "3. Tuyệt đối KHÔNG tóm tắt, KHÔNG giải thích, KHÔNG thêm lời chào hay bình luận. CHỈ TRẢ VỀ CÁC DÒNG [MM:SS] Lời thoại."
    )

    for c_idx, chunk in enumerate(chunks):
        chunk_start_sec = chunk["start_sec"]
        chunk_end_sec = chunk["end_sec"]

        pct = 15 + int((c_idx / max(total_chunks, 1)) * 45)
        step_label = (
            f"Local Whisper (Offline) đang gỡ băng phân đoạn {c_idx + 1}/{total_chunks} ({chunk_start_sec/60:.0f}m - {chunk_end_sec/60:.0f}m)..."
            if current_engine == "local"
            else f"Gemini Multimodal đang gỡ băng phân đoạn {c_idx + 1}/{total_chunks} ({chunk_start_sec/60:.0f}m - {chunk_end_sec/60:.0f}m)..."
        )
        if meeting_id > 0:
            update_progress(
                meeting_id,
                status="transcribing",
                progress_percent=pct,
                current_step_detail=step_label,
                current_engine=current_engine,
                engine_used=current_engine,
            )

        chunk_raw = ""
        if current_engine == "gemini":
            b64_audio = base64.b64encode(chunk["audio_bytes"]).decode("utf-8")
            audio_part = {
                "inline_data": {
                    "mime_type": "audio/mp3",
                    "data": b64_audio,
                }
            }
            try:
                chunk_raw = await _call_gemini_generate_content(
                    parts=[audio_part, {"text": stt_prompt}],
                    api_key=_GEMINI_API_KEY,
                    models_override=GEMINI_AUDIO_MODELS,
                    meeting_id=meeting_id,
                )
            except (httpx.ConnectError, httpx.ConnectTimeout, ConnectionError) as net_err:
                # Chỉ đánh dấu mất mạng khi thực sự là lỗi kết nối mạng
                _mark_network_offline()
                current_engine = "local"
                logger.error(
                    "🔄 [Mid-Process Fallback] Mất kết nối mạng tại chunk %d/%d (%s). "
                    "Chuyển nóng current_engine='local' và bóc băng phân đoạn %d bằng faster-whisper.\n%s",
                    c_idx + 1,
                    total_chunks,
                    net_err,
                    c_idx + 1,
                    traceback.format_exc(),
                )
                if meeting_id > 0:
                    update_progress(
                        meeting_id,
                        status="transcribing",
                        progress_percent=pct,
                        current_step_detail=(
                            f"Mất kết nối mạng tại phân đoạn {c_idx + 1}/{total_chunks} — "
                            "Đang chuyển nóng sang Local Whisper (Offline)..."
                        ),
                        current_engine="local",
                        engine_used="local",
                    )
                try:
                    chunk_raw = await asyncio.to_thread(_transcribe_chunk_whisper, chunk["audio_bytes"])
                except Exception as w_err:
                    logger.error(
                        "❌ Cả Gemini và Local Whisper đều thất bại trên chunk %d/%d: %s\n%s",
                        c_idx + 1,
                        total_chunks,
                        w_err,
                        traceback.format_exc(),
                    )
                    chunk_raw = ""
            except Exception as chunk_err:
                # Lỗi API/model trên riêng chunk này -> log đầy đủ traceback, fallback Whisper cho chunk này nhưng giữ Gemini nếu mạng còn
                logger.error(
                    "⚠️ [Gemini Chunk Error] Lỗi Gemini tại chunk %d/%d (%s). Fallback Local Whisper cho chunk này.\n%s",
                    c_idx + 1,
                    total_chunks,
                    chunk_err,
                    traceback.format_exc(),
                )
                try:
                    chunk_raw = await asyncio.to_thread(_transcribe_chunk_whisper, chunk["audio_bytes"])
                except Exception as w_err:
                    logger.error(
                        "❌ Cả Gemini và Local Whisper đều thất bại trên chunk %d/%d: %s\n%s",
                        c_idx + 1,
                        total_chunks,
                        w_err,
                        traceback.format_exc(),
                    )
                    chunk_raw = ""
        else:
            # Đã chuyển sang Local AI ở chunk trước -> dùng trực tiếp faster-whisper cho các chunk i+1..N
            try:
                chunk_raw = await asyncio.to_thread(_transcribe_chunk_whisper, chunk["audio_bytes"])
            except Exception as w_err:
                logger.error(
                    "❌ Local Whisper thất bại trên chunk %d/%d: %s\n%s",
                    c_idx + 1,
                    total_chunks,
                    w_err,
                    traceback.format_exc(),
                )
                chunk_raw = ""

        # Chuẩn hóa mốc thời gian [MM:SS] offset theo chunk_start_sec
        chunk_lines = [line.strip() for line in chunk_raw.split("\n") if line.strip()]
        for line in chunk_lines:
            if re.search(r"^(chào bạn|dưới đây là|hy vọng|nếu cần hỗ trợ|bản gỡ băng)", line, re.IGNORECASE):
                continue

            ts_match = re.match(r"^\[(\d{1,2}):(\d{2})\]\s*(.*)", line)
            if ts_match:
                rel_min = int(ts_match.group(1))
                rel_sec = int(ts_match.group(2))
                rel_total = rel_min * 60 + rel_sec
                abs_total = int(chunk_start_sec + rel_total)
                abs_min = abs_total // 60
                abs_sec = abs_total % 60
                content = ts_match.group(3).strip()
                all_transcript_lines.append(f"[{abs_min:02d}:{abs_sec:02d}] {content}")
            else:
                start_m = int(chunk_start_sec) // 60
                start_s = int(chunk_start_sec) % 60
                all_transcript_lines.append(f"[{start_m:02d}:{start_s:02d}] {line}")

        # Bảo vệ Dữ liệu Thành phần (Partial Persistence): Commit SQLite ngay sau MỖI chunk
        if all_transcript_lines:
            await _persist_partial_transcript_safe(meeting_id, "\n".join(all_transcript_lines))
            if meeting_id > 0:
                preview_text = "\n".join(all_transcript_lines[-6:])
                update_progress(
                    meeting_id,
                    partial_transcript=preview_text,
                    current_engine=current_engine,
                    engine_used=current_engine,
                )

    if not all_transcript_lines:
        raise RuntimeError("Tệp âm thanh không chứa giọng nói có thể nhận diện được.")

    full_transcript = "\n".join(all_transcript_lines)
    cleaned_transcript = clean_vietnamese_transcript(full_transcript)
    if len(_strip_timestamps_for_length_check(cleaned_transcript)) < MIN_VALID_TRANSCRIPT_CHARS:
        raise ValueError(
            f"Bản gỡ băng quá ngắn ({len(_strip_timestamps_for_length_check(cleaned_transcript))} ký tự < {MIN_VALID_TRANSCRIPT_CHARS} ký tự). "
            "Tệp âm thanh có thể bị hỏng, quá nhỏ hoặc chỉ chứa nhạc nền/khoảng lặng."
        )
    elapsed = time.perf_counter() - start_time
    final_engine = current_engine

    # Tạo segments list cho trình phát âm thanh và click-to-seek
    segments: list[dict[str, Any]] = []
    for line in cleaned_transcript.split("\n"):
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^\[(\d{1,2}):(\d{2})\]\s*(.*)", line)
        if m:
            s_val = int(m.group(1)) * 60 + int(m.group(2))
            segments.append({
                "start": float(s_val),
                "end": float(s_val + 5.0),
                "text": line,
            })
        else:
            segments.append({
                "start": 0.0,
                "end": 5.0,
                "text": line,
            })

    if meeting_id > 0:
        update_progress(
            meeting_id,
            progress_percent=60,
            current_step_detail="Gỡ băng 100% âm thanh thực tế hoàn tất! Bắt đầu tổng hợp biên bản chuyên sâu...",
            partial_transcript=cleaned_transcript[:1200] + ("..." if len(cleaned_transcript) > 1200 else ""),
            current_engine=final_engine,
            engine_used=final_engine,
        )

    logger.info("✅ [STT] Hoàn tất gỡ băng %d dòng trong %.2fs (%d ký tự, current_engine=%s)", len(all_transcript_lines), elapsed, len(cleaned_transcript), final_engine)

    return {
        "text": cleaned_transcript,
        "language": "vi",
        "segments": segments,
        "duration": round(total_duration_sec, 2),
        "processing_time_seconds": round(elapsed, 2),
        "engine": final_engine,
        "current_engine": final_engine,
        "engine_used": final_engine,
    }


async def _gemini_generate_minutes_and_tasks(
    transcript_text: str,
    meeting_id: int = 0,
    template_text: str | None = None,
    secretary_notes: str | None = None,
) -> dict[str, Any]:
    """
    Pha 2: Fabric Sliding-Window Map-Reduce Narrative Engine
    - Map Step: Chia transcript thành các phân đoạn 4,000 - 5,000 ký tự.
      Mỗi phân đoạn gọi Gemini để soạn thảo tường thuật chi tiết (400 - 800 từ) bảo toàn 100% diễn giả,
      số liệu, tờ trình, nghị định, ý kiến tranh luận.
    - Reduce Step: Ghép toàn bộ các đoạn tường thuật vào Phần II (không nén mất mát), hoặc điền chuẩn xác
      100% theo BIỂU MẪU MẪU (.docx) nếu người dùng cung cấp template_text.
    """
    start_time = time.perf_counter()

    if meeting_id > 0:
        update_progress(
            meeting_id,
            status="synthesizing",
            progress_percent=65,
            current_step_detail="Đang tổng hợp biên bản...",
        )

    # 1. Chia transcript thành các đoạn 4,000 - 5,000 ký tự
    lines = [l.strip() for l in transcript_text.split("\n") if l.strip()]
    segments: list[str] = []
    current_segment_lines: list[str] = []
    current_char_count = 0

    for line in lines:
        current_segment_lines.append(line)
        current_char_count += len(line)
        if current_char_count >= 4000:
            segments.append("\n".join(current_segment_lines))
            current_segment_lines = []
            current_char_count = 0

    if current_segment_lines:
        segments.append("\n".join(current_segment_lines))

    if not segments:
        segments = [transcript_text]

    total_segments = len(segments)
    logger.info("📑 [Fabric Engine] Chia thành %d phân đoạn để tường thuật chi tiết (Zero Lossy)", total_segments)

    # 2. MAP STEP: Soạn thảo tường thuật chi tiết từng phân đoạn
    narrative_sections: list[str] = []
    for s_idx, segment_content in enumerate(segments):
        pct = 65 + int((s_idx / total_segments) * 20)
        if meeting_id > 0:
            update_progress(
                meeting_id,
                status="synthesizing",
                progress_percent=pct,
                current_step_detail=f"Đang tổng hợp biên bản (phân đoạn {s_idx + 1}/{total_segments})...",
            )

        segment_system = (
            "Bạn là Thư ký cấp cao lập biên bản cuộc họp tại Việt Nam theo Nghị định 30/2020/NĐ-CP.\n"
            f"{_STRICT_GROUNDING_RULES}\n"
            "5. KHÔNG tự sinh tiêu đề mục La Mã 'I.', 'II.', 'III.', KHÔNG ghi nhãn 'Phần X/Y:' và KHÔNG lặp lại "
            "các tiêu đề cứng '1. Chủ trì / 2. Nội dung / 3. Yêu cầu'.\n"
            "6. CẤM chép lại câu chào hỏi, lễ tân ('Kính thưa...', 'Xin trân trọng kính giới thiệu...', 'Xin kính chúc...', 'nhiệt liệt chào mừng...')."
        )
        segment_prompt = f"""Dưới đây là một phân đoạn lời thoại bóc băng nguyên văn từ cuộc họp:
---
{segment_content}
---

Yêu cầu tóm tắt cô đọng, súc tích (chỉ bám sát 100% lời thoại trên):
1. Xuất đúng **3 đến 5 gạch đầu dòng cô đọng nhất** (tổng tối đa 120–150 từ cho phân đoạn này).
2. Bảo toàn chính xác mọi tên riêng, chức danh, cơ quan, tên dự án luật/tờ trình/nghị định và số liệu cụ thể (tỷ lệ %, số lượng, điều khoản, ngày tháng).
3. Bỏ qua hoàn toàn lời chào hỏi, kính thưa, giới thiệu lễ tân. Không lặp lại ý đã nêu.
4. Chỉ trả về các gạch đầu dòng (`- ...`), không in tiêu đề phụ hay lời bình."""

        try:
            narrative_text = await _call_gemini_generate_content(
                parts=[{"text": segment_prompt}],
                system_instruction=segment_system,
                api_key=_GEMINI_API_KEY,
                models_override=GEMINI_TEXT_MODELS,
                meeting_id=meeting_id,
            )
            # Gỡ bỏ các tiêu đề La Mã đầu dòng nếu LLM lỡ sinh để tránh lồng đề mục
            cleaned_narrative = re.sub(r"(?m)^\s*(?:#+\s*)?(?:I|II|III)\.\s+.*$", "", narrative_text).strip()
            narrative_sections.append(cleaned_narrative or narrative_text.strip())
        except (httpx.ConnectError, httpx.ConnectTimeout, ConnectionError) as conn_err:
            _mark_network_offline()
            if meeting_id > 0:
                update_progress(
                    meeting_id,
                    status="synthesizing",
                    current_step_detail="Mất kết nối mạng khi tổng hợp — Đang chuyển nóng sang Local Ollama / Extractive...",
                    current_engine="local",
                    engine_used="local",
                )
            logger.error("🔄 [Gemini Map] Mất kết nối mạng ở phân đoạn %d/%d: %s\n%s", s_idx + 1, total_segments, conn_err, traceback.format_exc())
            raise conn_err
        except Exception as seg_err:
            logger.error(
                "⚠️ [Gemini Map] Lỗi biên soạn phân đoạn %d/%d: %s\n%s",
                s_idx + 1,
                total_segments,
                seg_err,
                traceback.format_exc(),
            )
            narrative_sections.append(_extractive_chunk_summary(segment_content, max_sentences=8))

    # 3. REDUCE STEP: Lắp ghép Phần II không mất mát
    section_2_text = "\n\n".join(narrative_sections)

    if meeting_id > 0:
        update_progress(
            meeting_id,
            status="synthesizing",
            progress_percent=88,
            current_step_detail="Đang hoàn thiện cấu trúc biên bản và danh mục phân công nhiệm vụ...",
        )

    notes_block = (
        f"\n\nGHI CHÚ TRỌNG TÂM CỦA THƯ KÝ (Cần làm nổi bật trong kết luận):\n{secretary_notes.strip()}\n"
        if secretary_notes and secretary_notes.strip()
        else ""
    )

    # Nếu có BIỂU MẪU TÙY CHỈNH (.docx), bơm thẳng vào System Prompt bước Reduce
    if template_text and template_text.strip():
        template_system_prompt = (
            "BẮT BUỘC viết biên bản tuân thủ CHÍNH XÁC 100% hệ thống đề mục (I, II, III...), "
            "cách kẻ bảng và văn phong của BIỂU MẪU MẪU sau đây. "
            "Trích xuất thông tin có thật từ Bản gỡ băng để điền vào biểu mẫu này.\n\n"
            f"{_STRICT_GROUNDING_RULES}\n\n"
            f"=== BIỂU MẪU MẪU ===\n{template_text.strip()}\n=== HẾT BIỂU MẪU MẪU ==="
        )
        template_user_prompt = f"""Dưới đây là toàn bộ diễn biến thảo luận chi tiết từ Bản gỡ băng cuộc họp:
---
{section_2_text[:20000]}
---{notes_block}

Hãy điền đầy đủ, chính xác 100% dữ liệu từ Bản gỡ băng vào BIỂU MẪU MẪU đã cung cấp và trích xuất danh sách nhiệm vụ.
Trả về DUY NHẤT một JSON Object hợp lệ theo mẫu:
{{
  "minutes": "Toàn văn biên bản tuân thủ chính xác 100% cấu trúc đề mục, bảng biểu và văn phong của BIỂU MẪU MẪU...",
  "tasks": [
    {{
      "title": "Tên công việc hoặc chỉ đạo cụ thể",
      "description": "Yêu cầu chi tiết",
      "assignee": "Cơ quan, đơn vị hoặc người chịu trách nhiệm",
      "deadline": "Thời hạn hoặc kế hoạch hoàn thành",
      "priority": "High"
    }}
  ]
}}"""
        gemini_tpl_raw = await _call_gemini_generate_content(
            parts=[{"text": template_user_prompt}],
            system_instruction=template_system_prompt,
            response_mime_type="application/json",
            api_key=_GEMINI_API_KEY,
            models_override=GEMINI_TEXT_MODELS,
            meeting_id=meeting_id,
        )
        final_minutes = ""
        tasks_list: list[dict[str, Any]] = []
        try:
            tpl_data = json.loads(gemini_tpl_raw)
            final_minutes = str(tpl_data.get("minutes", "")).strip()
            for item in tpl_data.get("tasks", []):
                if isinstance(item, dict) and item.get("title"):
                    tasks_list.append({
                        "title": str(item.get("title")).strip(),
                        "description": item.get("description") or str(item.get("title")).strip(),
                        "assignee_name": item.get("assignee") or item.get("assignee_name") or "Đơn vị phụ trách",
                        "due_date": item.get("deadline") or item.get("due_date") or "Theo kế hoạch",
                        "priority": item.get("priority", "Medium"),
                    })
        except Exception as tpl_err:
            logger.warning("⚠️ Lỗi parse JSON Custom Template: %s", tpl_err)
            final_minutes = gemini_tpl_raw
            tasks_list = _parse_tasks_json(gemini_tpl_raw)

        if not final_minutes:
            final_minutes = section_2_text

        elapsed = time.perf_counter() - start_time
        return {
            "minutes": final_minutes,
            "tasks": tasks_list,
            "_llm_processing_time_seconds": round(elapsed, 2),
            "engine": "gemini",
            "engine_used": "gemini",
        }

    # 4. TARGETED PASS: Tạo Phần I, Phần III và Trích xuất Tasks JSON
    synthesis_system = (
        "Bạn là Thư ký trưởng tổng hợp biên bản cuộc họp chuẩn Nghị định 30/2020/NĐ-CP.\n"
        f"{_STRICT_GROUNDING_RULES}"
    )
    synthesis_prompt = f"""Dưới đây là toàn bộ diễn biến thảo luận chi tiết của cuộc họp:
---
{section_2_text[:16000]}
---{notes_block}

Dựa TRỰC TIẾP trên diễn biến trên (tuyệt đối không bịa thêm dữ kiện bên ngoài), hãy:
1. Soạn thảo PHẦN I: THÔNG TIN CHUNG theo đúng 5 dòng chuẩn:
   - Thời gian: (chỉ điền nếu có trong lời thoại/ghi chú, nếu không có ghi đúng '{NOT_MENTIONED_TEXT}')
   - Địa điểm: (chỉ điền nếu có trong lời thoại/ghi chú, nếu không có ghi đúng '{NOT_MENTIONED_TEXT}')
   - Chủ trì: (chỉ điền tên/chức danh có trong lời thoại/ghi chú, nếu không có ghi đúng '{NOT_MENTIONED_TEXT}')
   - Thư ký: (chỉ điền nếu có trong lời thoại/ghi chú, nếu không có ghi đúng '{NOT_MENTIONED_TEXT}')
   - Thành phần tham dự: (chỉ liệt kê các đại biểu/cơ quan có trong lời thoại/ghi chú, nếu không có ghi đúng '{NOT_MENTIONED_TEXT}')
2. Soạn thảo PHẦN III: KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ (tổng hợp các kết luận, nghị quyết, chỉ đạo có thật trong cuộc họp).
3. Trích xuất danh sách công việc (Action Items) có thật từ cuộc họp thành mảng JSON gồm 4 đến 12 nhiệm vụ, mỗi nhiệm vụ ghi rõ tên công việc, đơn vị/người phụ trách (hoặc '{NOT_MENTIONED_TEXT}' nếu không nêu), thời hạn (nếu có) và độ ưu tiên.

Trả về DUY NHẤT một JSON Object hợp lệ theo mẫu:
{{
  "section_1": "I. THÔNG TIN CHUNG\\n- Thời gian: ...\\n- Địa điểm: ...\\n- Chủ trì: ...\\n- Thư ký: ...\\n- Thành phần tham dự: ...",
  "section_3": "III. KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ\\n- ...",
  "tasks": [
    {{
      "title": "Tên công việc hoặc chỉ đạo cụ thể",
      "description": "Yêu cầu chi tiết",
      "assignee": "Cơ quan, đơn vị hoặc người chịu trách nhiệm",
      "deadline": "Thời hạn hoặc {NOT_MENTIONED_TEXT}",
      "priority": "High"
    }}
  ]
}}"""

    gemini_synth_raw = await _call_gemini_generate_content(
        parts=[{"text": synthesis_prompt}],
        system_instruction=synthesis_system,
        response_mime_type="application/json",
        api_key=_GEMINI_API_KEY,
        models_override=GEMINI_TEXT_MODELS,
        meeting_id=meeting_id,
    )

    section_1_text = (
        "I. THÔNG TIN CHUNG\n"
        f"- Thời gian: {NOT_MENTIONED_TEXT}\n"
        f"- Địa điểm: {NOT_MENTIONED_TEXT}\n"
        f"- Chủ trì: {NOT_MENTIONED_TEXT}\n"
        f"- Thư ký: {NOT_MENTIONED_TEXT}\n"
        f"- Thành phần tham dự: {NOT_MENTIONED_TEXT}"
    )
    section_3_text = ""
    tasks_list: list[dict[str, Any]] = []

    try:
        synth_data = json.loads(gemini_synth_raw)
        if synth_data.get("section_1"):
            section_1_text = str(synth_data["section_1"]).strip()
        if synth_data.get("section_3"):
            section_3_text = str(synth_data["section_3"]).strip()

        raw_tasks = synth_data.get("tasks", [])
        if isinstance(raw_tasks, list):
            for item in raw_tasks:
                if isinstance(item, dict) and item.get("title"):
                    tasks_list.append({
                        "title": str(item.get("title")).strip(),
                        "description": item.get("description") or str(item.get("title")).strip(),
                        "assignee_name": item.get("assignee") or item.get("assignee_name") or NOT_MENTIONED_TEXT,
                        "due_date": item.get("deadline") or item.get("due_date") or NOT_MENTIONED_TEXT,
                        "priority": item.get("priority", "Medium"),
                    })
    except Exception as parse_err:
        logger.error("⚠️ Lỗi parse JSON tổng hợp: %s\nRaw output: %s\n%s", parse_err, gemini_synth_raw[:500], traceback.format_exc())
        tasks_list = _parse_tasks_json(gemini_synth_raw)

    if not section_3_text:
        conclusion_bullets = _extract_conclusion_sentences(transcript_text)
        section_3_text = "III. KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ\n" + (
            "\n".join(f"- {c}" for c in conclusion_bullets) if conclusion_bullets else f"- {NOT_MENTIONED_TEXT}"
        )

    # Đảm bảo không lồng tiêu đề La Mã kép khi lắp ghép 3 phần
    if not re.match(r"^I\.\s+", section_1_text, re.IGNORECASE):
        section_1_text = f"I. THÔNG TIN CHUNG\n{section_1_text}"
    if not re.match(r"^III\.\s+", section_3_text, re.IGNORECASE):
        section_3_text = f"III. KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ\n{section_3_text}"

    # Lắp ghép biên bản hoàn chỉnh 3 phần chuẩn Nghị định 30 & chạy khử trùng lặp bắt buộc
    raw_final_minutes = f"{section_1_text}\n\nII. NỘI DUNG DIỄN BIẾN CUỘC HỌP\n\n{section_2_text}\n\n{section_3_text}"
    final_minutes = _deduplicate_minutes_lines(raw_final_minutes)

    # Làm sạch & đảm bảo số lượng tasks tối thiểu
    tasks_list = _sanitize_and_filter_tasks(tasks_list, transcript_text)
    if len(tasks_list) < 4:
        logger.info("🔍 Bổ sung thêm nhiệm vụ từ Rule-based Extractor...")
        rule_tasks = _rule_based_task_extractor(transcript_text)
        tasks_list = _sanitize_and_filter_tasks(tasks_list + rule_tasks, transcript_text)

    elapsed = time.perf_counter() - start_time
    logger.info("✅ [Fabric Narrative Engine] Biên bản hoàn tất: %d ký tự | Tasks: %d trong %.2fs", len(final_minutes), len(tasks_list), elapsed)

    return {
        "minutes": final_minutes,
        "tasks": tasks_list,
        "_llm_processing_time_seconds": round(elapsed, 2),
        "engine": "google-gemini",
    }


# ===========================================================================
# PHẦN 1: SPEECH-TO-TEXT – faster-whisper (Local Offline Fallback)
# ===========================================================================

_whisper_model_instance = None
_current_loaded_model_size = ""
_is_cpu_fallback = False


def _get_whisper_model(force_cpu: bool = False, model_size_override: str | None = None) -> Any:
    """
    Tải WhisperModel với chiến lược Zero-Crash, Offline-First & Graceful Degradation:
    - Ưu tiên nạp trực tiếp từ bộ nhớ đệm trên đĩa (local_files_only=True) để tuyệt đối không gửi HTTP
      request ra HuggingFace khi mất mạng.
    - Chỉ cho phép tải trực tuyến (local_files_only=False) nếu chưa có cache và máy đang có Internet.
    """
    global _whisper_model_instance, _current_loaded_model_size, _is_cpu_fallback

    if _whisper_model_instance is not None:
        if not force_cpu or _is_cpu_fallback:
            return _whisper_model_instance

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        logger.warning("⚠️ faster-whisper chưa được cài đặt (Môi trường Cloud). Tự động dùng Google Gemini API.")
        raise RuntimeError("faster-whisper is not installed in cloud lightweight mode.")

    is_offline = not check_internet_available(timeout_sec=1.2)
    # Luôn thử local_files_only=True trước; chỉ thử tải mạng nếu đang online
    local_only_modes = [True] if is_offline else [True, False]
    model_candidates = [model_size_override] if model_size_override else [WHISPER_MODEL_PRIMARY, WHISPER_MODEL_FALLBACK]

    if not force_cpu and not _is_cpu_fallback:
        for model_size in model_candidates:
            for local_only in local_only_modes:
                try:
                    logger.info(
                        "🎙️ [Whisper] Đang tải model='%s' trên CUDA (compute_type='%s', local_files_only=%s)...",
                        model_size,
                        WHISPER_COMPUTE_TYPE_GPU,
                        local_only,
                    )
                    model = WhisperModel(
                        model_size_or_path=model_size,
                        device="cuda",
                        compute_type=WHISPER_COMPUTE_TYPE_GPU,
                        cpu_threads=2,
                        num_workers=1,
                        local_files_only=local_only,
                    )
                    logger.info("✅ [Whisper] Model '%s' đã tải thành công trên CUDA (GPU, local_only=%s).", model_size, local_only)
                    _whisper_model_instance = model
                    _current_loaded_model_size = model_size
                    _is_cpu_fallback = False
                    return model
                except Exception as cuda_exc:
                    logger.warning(
                        "⚠️ [Whisper] Không tải được '%s' trên CUDA (local_only=%s): %s",
                        model_size,
                        local_only,
                        cuda_exc,
                    )

        logger.warning("⚠️ Không thể tải Whisper trên GPU CUDA. Chuyển sang CPU...")
        _is_cpu_fallback = True

    cpu_candidates = [model_size_override] if model_size_override else [WHISPER_MODEL_PRIMARY, WHISPER_MODEL_FALLBACK]
    for model_size in cpu_candidates:
        for local_only in local_only_modes:
            try:
                logger.info(
                    "🎙️ [Whisper] Đang tải model='%s' trên CPU (compute_type='int8', cpu_threads=6, local_files_only=%s)...",
                    model_size,
                    local_only,
                )
                model = WhisperModel(
                    model_size_or_path=model_size,
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=6,
                    num_workers=1,
                    local_files_only=local_only,
                )
                logger.info("✅ [Whisper] Model '%s' đã tải thành công trên CPU (local_only=%s).", model_size, local_only)
                _whisper_model_instance = model
                _current_loaded_model_size = model_size
                _is_cpu_fallback = True
                return model
            except Exception as cpu_exc:
                logger.warning(
                    "⚠️ [Whisper] Không tải được '%s' trên CPU (local_only=%s): %s",
                    model_size,
                    local_only,
                    cpu_exc,
                )

    raise RuntimeError("Không thể khởi tạo bất kỳ Whisper model nào trên hệ thống.")


def _run_transcription(file_path: str, meeting_id: int = 0) -> dict[str, Any]:
    """Bóc băng giọng nói tiếng Việt bằng faster-whisper (Local Offline)."""
    global _whisper_model_instance, _current_loaded_model_size, _is_cpu_fallback

    logger.info("🔄 [Whisper Local] Bắt đầu transcribe file: %s", file_path)
    start_time = time.perf_counter()

    if meeting_id > 0:
        update_progress(
            meeting_id,
            status="transcribing",
            progress_percent=10,
            current_step_detail="Đang chuẩn bị bóc băng giọng nói bằng Local Whisper...",
        )

    segments: list[dict] = []
    cleaned_text_parts: list[str] = []
    partial_transcript_parts: list[str] = []
    audio_duration: float = 1.0
    detected_lang: str = WHISPER_LANGUAGE

    for attempt in (1, 2):
        try:
            if attempt == 1:
                model = _get_whisper_model(force_cpu=False)
                use_beam = 5
                vad_configs = [(True, _GENTLE_VAD_PARAMS), (False, None)]
            else:
                logger.warning("🛡️ [Whisper Fallback] Kích hoạt chế độ bóc băng an toàn trên CPU...")
                _whisper_model_instance = None
                gc.collect()
                model = _get_whisper_model(force_cpu=True, model_size_override=WHISPER_MODEL_FALLBACK)
                use_beam = 2
                vad_configs = [(False, None)]

            device_label = "GPU" if not _is_cpu_fallback else "CPU"
            if meeting_id > 0:
                update_progress(
                    meeting_id,
                    current_step_detail=f"Đang bóc băng bằng Local Whisper ({_current_loaded_model_size} int8 - {device_label})...",
                )

            for use_vad, vad_params in vad_configs:
                segments_gen, info = model.transcribe(
                    audio=file_path,
                    language=WHISPER_LANGUAGE,
                    beam_size=use_beam,
                    best_of=use_beam,
                    temperature=0.0,
                    condition_on_previous_text=False,
                    vad_filter=use_vad,
                    vad_parameters=vad_params,
                    initial_prompt=WHISPER_INITIAL_PROMPT,
                    word_timestamps=False,
                )

                audio_duration = info.duration or 1.0
                detected_lang = info.language

                segments.clear()
                cleaned_text_parts.clear()
                partial_transcript_parts.clear()

                for seg in segments_gen:
                    raw_seg_text = seg.text.strip()
                    if not raw_seg_text:
                        continue

                    cleaned_seg_text = clean_vietnamese_transcript(raw_seg_text)
                    if not cleaned_seg_text:
                        continue

                    segments.append({
                        "start": round(seg.start, 2),
                        "end": round(seg.end, 2),
                        "text": cleaned_seg_text,
                    })
                    cleaned_text_parts.append(cleaned_seg_text)

                    mm = int(seg.start // 60)
                    ss = int(seg.start % 60)
                    timestamped_line = f"[{mm:02d}:{ss:02d}] {cleaned_seg_text}"
                    partial_transcript_parts.append(timestamped_line)

                    if meeting_id > 0:
                        whisper_progress = min(int((seg.end / audio_duration) * 50) + 10, 60)
                        processed_min = int(seg.end // 60)
                        total_min = int(audio_duration // 60)
                        update_progress(
                            meeting_id,
                            progress_percent=whisper_progress,
                            current_step_detail=f"Đang bóc băng: {processed_min}p/{total_min}p ({device_label})",
                            partial_transcript="\n".join(partial_transcript_parts[-30:]),
                        )

                extracted_len = len(_strip_timestamps_for_length_check("\n".join(partial_transcript_parts)))
                if extracted_len >= MIN_VALID_TRANSCRIPT_CHARS or not use_vad:
                    break
                logger.warning(
                    "⚠️ [Whisper Local] Silero VAD chỉ thu được %d ký tự (nghi có nhạc mở đầu/Quốc ca hoặc khoảng lặng dài). "
                    "Chạy lại với vad_filter=False để không bỏ sót lời thoại...",
                    extracted_len,
                )

            break

        except Exception as exc:
            logger.error("❌ Lỗi ở lượt transcribe %d: %s", attempt, str(exc), exc_info=True)
            if attempt == 1:
                logger.info("🔄 Đang tự động hạ cấp an toàn sang CPU model...")
                continue
            else:
                raise RuntimeError(f"Whisper transcription failed after fallback: {exc}") from exc

    if partial_transcript_parts:
        full_text = "\n".join(partial_transcript_parts)
    else:
        full_text = clean_vietnamese_transcript(" ".join(cleaned_text_parts))
    elapsed = time.perf_counter() - start_time
    gc.collect()

    if meeting_id > 0:
        update_progress(
            meeting_id,
            progress_percent=60,
            current_step_detail="Bóc băng hoàn tất! Đang chuẩn bị phân tích AI...",
            partial_transcript="\n".join(
                [f"[{int(s['start']//60):02d}:{int(s['start']%60):02d}] {s['text']}" for s in segments[-50:]]
            ),
        )

    return {
        "text": full_text,
        "language": detected_lang,
        "segments": segments,
        "duration": round(audio_duration, 2),
        "processing_time_seconds": round(elapsed, 2),
        "engine": "local",
        "engine_used": "local",
    }


async def transcribe_audio(file_path: str, meeting_id: int = 0) -> dict[str, Any]:
    """
    Entry point bóc băng âm thanh – Kiến trúc Hybrid Zero-503:
      1. Nếu có GEMINI_API_KEY hợp lệ, có WiFi và preferred != 'local': Ưu tiên chạy Google Gemini API (nhanh, chuẩn 99%).
      2. Nếu mất mạng hoặc không có key: Tự động fallback sang Local Whisper an toàn tuyệt đối.
    """
    audio_path = Path(file_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"File audio không tồn tại: {file_path}")
    if not audio_path.is_file():
        raise ValueError(f"Đường dẫn không phải là file: {file_path}")
    if audio_path.stat().st_size == 0:
        raise ValueError(f"File audio rỗng (0 bytes): {file_path}")

    # Ưu tiên Google Gemini API nếu khả dụng
    has_gemini = is_valid_gemini_key(_GEMINI_API_KEY)
    if has_gemini and _PREFERRED_AI_ENGINE != "local":
        try:
            logger.info("✨ [Hybrid AI] Đang chạy bóc băng bằng Google Gemini Multimodal Audio API...")
            gemini_res = await _gemini_transcribe_audio(str(audio_path.resolve()), meeting_id)
            if gemini_res.get("text", "").strip():
                return gemini_res
            logger.warning("⚠️ Gemini trả về transcript rỗng, chuyển sang Local Whisper...")
        except Exception as gemini_err:
            logger.error(
                "❌ [Hybrid AI STT] Gemini STT thất bại (%s). Chuyển sang Local Whisper.\n%s",
                gemini_err,
                traceback.format_exc(),
            )
            if meeting_id > 0:
                update_progress(meeting_id, engine_used="local")

    # Chạy Local Faster-Whisper
    logger.info("💻 [Hybrid AI] Chạy bóc băng bằng Local Whisper...")
    if meeting_id > 0:
        update_progress(meeting_id, engine_used="local")
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        _executor,
        _run_transcription,
        str(audio_path.resolve()),
        meeting_id,
    )

    cleaned_len = len(_strip_timestamps_for_length_check(result.get("text", "")))
    if cleaned_len < MIN_VALID_TRANSCRIPT_CHARS:
        logger.error("❌ Transcript rỗng hoặc quá ngắn (%d ký tự) cho file: %s.", cleaned_len, file_path)
        raise ValueError(
            f"Không phát hiện đủ nội dung giọng nói trong tệp âm thanh (chỉ nhận diện được {cleaned_len} ký tự, "
            f"tối thiểu cần {MIN_VALID_TRANSCRIPT_CHARS} ký tự). Vui lòng kiểm tra lại chất lượng tệp ghi âm."
        )

    await _persist_partial_transcript_safe(meeting_id, result["text"])
    result["engine"] = "local"
    result["engine_used"] = "local"
    return result


# ===========================================================================
# PHẦN 2: TẠO BIÊN BẢN & TRÍCH XUẤT CÔNG VIỆC (Local Ollama / Extractive Fallback)
# ===========================================================================

def _chunk_transcript(
    text: str,
    max_chunk_chars: int = CHUNK_MAX_SIZE_CHARS,
    overlap_chars: int = CHUNK_OVERLAP_CHARS,
) -> list[str]:
    """Chia transcript dài thành các đoạn ~2.500 - 3.000 ký tự."""
    if len(text) <= max_chunk_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + max_chunk_chars, text_len)
        if end < text_len:
            best_break = -1
            for separator in ["\n\n", ".\n", ". ", "? ", "! "]:
                idx = text.rfind(separator, start + max_chunk_chars // 2, end)
                if idx != -1:
                    best_break = idx + len(separator)
                    break
            if best_break != -1:
                end = best_break

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break
        start = max(start + 1, end - overlap_chars)

    return chunks


def _call_ollama_raw(
    system_prompt: str,
    user_content: str,
    num_predict: int = 600,
    temperature: float = 0.2,
) -> str:
    """Gọi Ollama chat API Plain Text với chống lặp token (repeat_penalty=1.25, repeat_last_n=128)."""
    if ollama is None:
        raise RuntimeError("Ollama không khả dụng trong môi trường Cloud.")
    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        options={
            "temperature": temperature,
            "top_p": 0.9,
            "repeat_penalty": 1.25,
            "repeat_last_n": 128,
            "num_predict": num_predict,
            "num_ctx": 4096,
        },
    )
    return response.get("message", {}).get("content", "").strip()


def _call_ollama_json(
    system_prompt: str,
    user_content: str,
    num_predict: int = 1200,
    temperature: float = 0.2,
) -> str:
    """Gọi Ollama chat API JSON với chống lặp token (repeat_penalty=1.25, repeat_last_n=128)."""
    if ollama is None:
        raise RuntimeError("Ollama không khả dụng trong môi trường Cloud.")
    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        options={
            "temperature": temperature,
            "top_p": 0.9,
            "repeat_penalty": 1.25,
            "repeat_last_n": 128,
            "num_predict": num_predict,
            "num_ctx": 4096,
        },
        format="json",
    )
    return response.get("message", {}).get("content", "").strip()


_ACTION_KEYWORDS = [
    "đề nghị", "yêu cầu", "khẳng định", "thống nhất", "triển khai",
    "hoàn thành", "mục tiêu", "giao", "chỉ đạo", "phối hợp",
    "nhiệm vụ", "kết luận", "cần nỗ lực", "tập trung", "chủ trì",
    "quyết tâm", "chú trọng", "thực hiện", "đôn đốc", "kiến nghị",
    "thông qua", "trình bày", "thẩm tra", "dự thảo", "nghị quyết",
]

_ENTITY_TITLE_PATTERNS = [
    "tổng bí thư", "chủ tịch", "phó chủ tịch", "thủ tướng", "phó thủ tướng",
    "bộ trưởng", "chủ nhiệm", "tổng kiểm toán", "viện trưởng", "chánh án",
    "đại biểu", "đồng chí", "ủy ban", "quốc hội", "chính phủ", "tờ trình",
    "luật ", "nghị quyết", "nghị định", "dự án luật", "dự thảo",
]

_VIETNAMESE_STOPWORDS = {
    "và", "của", "các", "là", "có", "trong", "được", "cho", "về", "với",
    "một", "những", "này", "đã", "đang", "sẽ", "để", "khi", "theo", "tại",
    "từ", "đến", "như", "trên", "cũng", "nhưng", "hoặc", "không", "rằng",
    "thì", "mà", "nên", "vì", "do", "bởi", "còn", "rất", "nhiều", "hơn",
    "người", "việc", "chúng", "ta", "tôi", "ông", "bà", "xin", "kính", "thưa",
}


def _clean_sentence_for_extractive(s: str) -> str:
    """Làm sạch mốc thời gian ở đầu câu khi trích xuất văn bản thực tế từ raw_transcript."""
    cleaned = re.sub(r"^\s*\[\d{1,2}:\d{2}(?::\d{2})?\]\s*", "", s).strip()
    cleaned = re.sub(r"\s*\[\d{1,2}:\d{2}(?::\d{2})?\]\s*", " ", cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _split_real_sentences(text: str) -> list[str]:
    """Tách các câu có thật từ raw_transcript, chuẩn hóa đồng âm và bỏ qua lời Quốc ca / lễ tân chào hỏi."""
    if not text or not text.strip():
        return []
    cleaned_full = clean_vietnamese_transcript(text)
    raw_lines = [line.strip() for line in cleaned_full.split("\n") if line.strip()]
    sentences: list[str] = []
    for line in raw_lines:
        clean_line = _clean_sentence_for_extractive(line)
        if not clean_line:
            continue
        # Bỏ qua lời Quốc ca nếu lỡ lọt vào bản gỡ băng
        if any(anthem in clean_line.lower() for anthem in ["đoàn quân việt nam đi", "cờ in máu chiến thắng", "súng ngoài xa chen khúc quân hành"]):
            continue
        parts = re.split(r"(?<=[.!?])\s+", clean_line)
        for p in parts:
            p_clean = p.strip()
            if len(p_clean) < 20:
                continue
            if _is_protocol_or_greeting_line(p_clean):
                continue
            sentences.append(p_clean)
    return sentences


def _score_sentences_extractive(sentences: list[str]) -> list[tuple[float, int, str]]:
    """
    Chấm điểm câu thuần Extractive dựa 100% trên dữ liệu thật của raw_transcript:
      - Tần suất từ khóa (TF) trong chính cuộc họp
      - Sự xuất hiện của số liệu (%, số điều/luật, số văn bản, năm)
      - Chức danh, cơ quan, tên dự án luật / tờ trình
      - Động từ kết luận, chỉ đạo, kiến nghị
    """
    if not sentences:
        return []

    word_freq: Counter[str] = Counter()
    for s in sentences:
        tokens = re.findall(r"[a-zà-ỹ0-9]{2,}", s.lower())
        for tok in tokens:
            if tok not in _VIETNAMESE_STOPWORDS and not tok.isdigit():
                word_freq[tok] += 1

    max_freq = max(word_freq.values(), default=1)
    scored: list[tuple[float, int, str]] = []
    for idx, s in enumerate(sentences):
        s_lower = s.lower()
        tokens = re.findall(r"[a-zà-ỹ0-9]{2,}", s_lower)
        tf_score = sum(word_freq[t] / max_freq for t in tokens if t in word_freq) / max(len(tokens), 1) * 6.0
        action_score = sum(2.5 for kw in _ACTION_KEYWORDS if kw in s_lower)
        entity_score = sum(2.0 for pat in _ENTITY_TITLE_PATTERNS if pat in s_lower)
        number_score = 3.0 if re.search(r"\b\d+(?:[.,]\d+)?\s*(?:%|điều|khoản|luật|nghị quyết|ngày|tháng|năm|tỷ|triệu|đại biểu|ngành)\b", s_lower) else (1.5 if re.search(r"\b\d{2,}\b", s) else 0.0)
        proper_noun_score = min(len(re.findall(r"(?<!^)\b[A-ZÀ-Ỹ][a-zà-ỹ]+\s+[A-ZÀ-Ỹ][a-zà-ỹ]+", s)) * 1.2, 4.0)
        length_bonus = 1.0 if 45 <= len(s) <= 280 else 0.0
        total = tf_score + action_score + entity_score + number_score + proper_noun_score + length_bonus
        scored.append((total, idx, s))

    return scored


def _extractive_chunk_summary(chunk_text: str, max_sentences: int = 5) -> str:
    """
    Thuật toán trích xuất câu quan trọng thuần Extractive (Zero-Hallucination).
    CHỈ trích xuất câu có thật từ raw_transcript; TUYỆT ĐỐI không trả về câu mẫu viết cứng.
    """
    sentences = _split_real_sentences(chunk_text)
    if not sentences:
        raw_clean = _clean_sentence_for_extractive(chunk_text)
        return f"- {raw_clean}" if raw_clean else ""

    scored = _score_sentences_extractive(sentences)
    scored.sort(key=lambda x: x[0], reverse=True)
    # Giữ nguyên thứ tự thời gian gốc của các câu được chọn để văn bản mạch lạc
    selected = sorted(scored[:max_sentences], key=lambda x: x[1])
    seen: set[str] = set()
    bullet_points: list[str] = []
    for _, _, sent in selected:
        key = sent[:60].lower()
        if key not in seen:
            seen.add(key)
            bullet_points.append(f"- {sent}")
    return "\n".join(bullet_points)


def _extract_conclusion_sentences(full_transcript: str, max_items: int = 8) -> list[str]:
    """Trích xuất các câu kết luận / kiến nghị / chỉ đạo có thật từ raw_transcript."""
    sentences = _split_real_sentences(full_transcript)
    conclusion_kws = [
        "kết luận", "chỉ đạo", "yêu cầu", "thống nhất", "giao ", "đề nghị",
        "kiến nghị", "thông qua", "quyết định", "biểu quyết", "tán thành",
    ]
    candidates = [s for s in sentences if any(kw in s.lower() for kw in conclusion_kws)]
    if not candidates:
        return []
    scored = _score_sentences_extractive(candidates)
    scored.sort(key=lambda x: x[0], reverse=True)
    selected = sorted(scored[:max_items], key=lambda x: x[1])
    seen: set[str] = set()
    out: list[str] = []
    for _, _, s in selected:
        key = s[:60].lower()
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


def _dedup_short_phrases(items: list[str], threshold: float = 0.72) -> list[str]:
    """Khử trùng lặp tên/chức danh gần giống nhau (vd: biến thể viết hoa/dài ngắn của cùng một chức danh)."""
    kept: list[str] = []
    kept_norms: list[str] = []
    for raw in items:
        item = re.sub(r"\s+", " ", raw).strip(" ,.:;-")
        if len(item) < 5:
            continue
        norm = _normalize_line_for_dedup(item)
        if not norm:
            continue
        duplicate_idx = -1
        for idx, prev_norm in enumerate(kept_norms):
            if norm == prev_norm or norm in prev_norm or prev_norm in norm:
                duplicate_idx = idx
                break
            if difflib.SequenceMatcher(None, norm, prev_norm).ratio() >= threshold:
                duplicate_idx = idx
                break
        if duplicate_idx >= 0:
            # Giữ bản đầy đủ hơn nếu bản mới chi tiết hơn (không vượt quá 70 ký tự)
            if len(item) > len(kept[duplicate_idx]) and len(item) <= 70:
                kept[duplicate_idx] = item
                kept_norms[duplicate_idx] = norm
            continue
        kept.append(item)
        kept_norms.append(norm)
    return kept


def _extract_metadata_from_transcript(full_transcript: str, secretary_notes: str | None = None) -> dict[str, str]:
    """
    Trích xuất thông tin chung (Thời gian, Địa điểm, Chủ trì, Thư ký, Thành phần) CHỈ từ dữ liệu thật.
    Chạy SAU khi đã chuẩn hóa đồng âm tiếng Việt và khử trùng lặp tên/chức danh ở Chủ trì & Thành phần.
    """
    combined = clean_vietnamese_transcript(f"{secretary_notes or ''}\n{full_transcript[:8000]}")
    clean = _clean_sentence_for_extractive(combined)

    # 1. Thời gian họp (chỉ trích ngày/tháng/năm hoặc sáng/chiều nêu rõ trong băng)
    time_match = re.search(
        r"((?:sáng|chiều|tối|hôm nay,?\s*)?ngày\s+\d{1,2}\s+tháng\s+\d{1,2}(?:\s+năm\s+\d{4})?|\d{1,2}/\d{1,2}/\d{4})",
        clean,
        re.IGNORECASE,
    )
    time_val = time_match.group(1).strip() if time_match else NOT_MENTIONED_TEXT

    # 2. Địa điểm họp (chỉ trích khi có địa danh/hội trường/nhà họp nêu trong băng)
    loc_match = re.search(
        r"((?:Hội trường|Nhà Quốc hội|Trụ sở|Phòng họp|Trung tâm Hội nghị|Hội nghị tại)\s+[A-ZÀ-Ỹa-zà-ỹ0-9,\s-]{3,70}?)(?=[.;,\n]|$)",
        clean,
    )
    loc_val = loc_match.group(1).strip(" ,.") if loc_match else NOT_MENTIONED_TEXT

    # 3. Chủ trì / Điều hành (cắt gọn trước động từ / cụm cơ quan và khử trùng lặp chức danh/tên)
    chair_raw = re.findall(
        r"(?:Chủ tịch Quốc hội|Phó Chủ tịch(?:\s+Thường trực)?\s+Quốc hội|Tổng Bí thư|Thủ tướng(?:\s+Chính phủ)?|Chủ tọa|Chủ trì)"
        r"(?:\s+(?:đồng chí\s+)?(?:(?!(?:Ban|Nước|Cộng|Đảng|Quốc|Ủy|Hội|Bộ)\b)[A-ZÀ-Ỹ][a-zà-ỹ]+\s*){1,4})?",
        clean,
    )
    chair_cleaned: list[str] = []
    for cm in chair_raw:
        # Cắt bỏ cụm động từ đi sau nếu bị dính
        c = re.split(r"\b(?:đã|đang|sẽ|cùng|phát biểu|tham dự|trình bày|điều hành|khai mạc|tuyên bố|về|và|của)\b", cm, maxsplit=1, flags=re.IGNORECASE)[0]
        c = re.sub(r"\s+", " ", c).strip(" ,.:;-")
        if len(c) > 6:
            chair_cleaned.append(c)
    chair_list = _dedup_short_phrases(chair_cleaned, threshold=0.72)[:3]
    chair_val = "; ".join(chair_list) if chair_list else NOT_MENTIONED_TEXT

    # 4. Thư ký (chỉ khi có nêu tên/chức danh thư ký cụ thể)
    sec_match = re.search(r"(?:Thư ký(?:\s+cuộc họp|\s+phiên họp|\s+kỳ họp)?|Tổng Thư ký)\s*[:\-]?\s*([A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,4})", clean)
    sec_val = sec_match.group(0).strip(" ,.:") if sec_match else NOT_MENTIONED_TEXT

    # 5. Thành phần tham dự (trích danh xưng/cơ quan có thật và khử trùng lặp)
    att_matches = re.findall(
        r"(?:Kính thưa|Tham dự(?: phiên họp| kỳ họp| hội nghị| cuộc họp)?\s*(?:có|gồm)?)([^.\n]{15,220})",
        clean,
        re.IGNORECASE,
    )
    att_clauses: list[str] = []
    for am in att_matches[:4]:
        for part in re.split(r"[;,]+", am):
            p = re.sub(r"^(?:các\s+)?(?:đồng\s+chí\s+)", "Các đồng chí ", part.strip(), flags=re.IGNORECASE)
            p = p.strip(" ,.:;-")
            if len(p) >= 8 and not re.search(r"\b(?:xin\s+chào|kính\s+chúc|cảm\s+ơn)\b", p, re.IGNORECASE):
                att_clauses.append(p)
    att_dedup = _dedup_short_phrases(att_clauses, threshold=0.72)[:5]
    att_val = "; ".join(att_dedup) if att_dedup else NOT_MENTIONED_TEXT
    if len(att_val) > 260:
        att_val = att_val[:257].rsplit(" ", 1)[0] + "..."

    return {
        "time": time_val,
        "location": loc_val,
        "chair": chair_val,
        "secretary": sec_val,
        "attendees": att_val,
    }


def infer_meeting_title_if_temporary(
    current_title: str | None,
    minutes_text: str | None = None,
    transcript_text: str | None = None,
) -> str:
    """
    Chuẩn hóa tiêu đề cuộc họp cho trích yếu biên bản:
      - Chạy SAU khi đã áp _VIETNAMESE_HOMOPHONE_RULES (clean_vietnamese_transcript).
      - Ưu tiên khớp regex tên sự kiện chính theo thứ tự:
        1. (Phiên khai mạc )?Kỳ họp ... (Quốc hội khóa [IVX0-9]+)?
        2. (Hội nghị|Phiên họp|Cuộc họp) ... (tránh câu bắt đầu bằng 'nghị quyết Hội nghị...' hay 'trọng tâm là nghị quyết...')
    """
    title_clean = clean_vietnamese_transcript((current_title or "").strip())
    temp_names = {"demo", "test", "testing", "nhap", "nháp", "temp", "tmp", "untitled", "new", "moi", "mới", "cuộc họp mới"}
    is_temp = (not title_clean) or (title_clean.lower() in temp_names) or (len(title_clean) < 5)

    def _normalize_event_title(cand: str) -> str:
        c = re.sub(r"\s{2,}", " ", cand).strip(" ,.:;-")
        c = re.sub(r"\bkỳ\s+họp\b", "Kỳ họp", c, flags=re.IGNORECASE)
        c = re.sub(r"(?<!,)\s+quốc\s+hội\s+khóa\s+", ", Quốc hội khóa ", c, flags=re.IGNORECASE)
        c = re.sub(r",\s*quốc\s+hội\s+khóa\s+", ", Quốc hội khóa ", c, flags=re.IGNORECASE)
        if c:
            c = c[0].upper() + c[1:]
        return c

    if is_temp:
        source_raw = f"{transcript_text or ''}\n{minutes_text or ''}"
        source = clean_vietnamese_transcript(source_raw[:15000])
        skip_line_re = re.compile(
            r"^(?:biên\s+bản\s+cuộc\s+họp|i+\.\s+|thời\s+gian\s*:|địa\s+điểm\s*:|chủ\s+trì\s*:|thư\s+ký\s*:)",
            re.IGNORECASE,
        )
        citation_noise_re = re.compile(
            r"\b(?:nghị\s+quyết\s+số|nghị\s+quyết\s+hội\s+nghị|trọng\s+tâm\s+là\s+nghị\s+quyết|"
            r"căn\s+cứ|điều\s+\d+|khoản\s+\d+|luật\s+số|theo\s+quy\s+định)\b",
            re.IGNORECASE,
        )

        clean_lines: list[str] = []
        for raw_ln in source.split("\n"):
            ln = _clean_sentence_for_extractive(re.sub(r"[#*`_]", "", raw_ln)).strip()
            if len(ln) >= 12 and not skip_line_re.match(ln):
                clean_lines.append(ln)

        # Ưu tiên 1a: Khớp trọn cụm "(Phiên khai mạc )?Kỳ họp ... Quốc hội khóa [IVX0-9]+"
        pat_qh_full = re.compile(
            r"((?:Phiên\s+khai\s+mạc\s+)?Kỳ\s+họp\s+[^.;\n]{5,70}?(?:,\s*)?Quốc\s+hội\s+khóa\s+[IVX0-9]+)",
            re.IGNORECASE,
        )
        best_qh = ""
        for ln in clean_lines:
            if citation_noise_re.search(ln):
                continue
            for m in pat_qh_full.finditer(ln):
                cand = _normalize_event_title(m.group(1))
                # Ưu tiên bản có "Phiên khai mạc Kỳ họp..." nếu xuất hiện
                if len(cand) <= 105:
                    if not best_qh or (
                        cand.lower().startswith("phiên khai mạc") and not best_qh.lower().startswith("phiên khai mạc")
                    ) or (
                        cand.lower().startswith("phiên khai mạc") == best_qh.lower().startswith("phiên khai mạc")
                        and len(cand) > len(best_qh)
                    ):
                        best_qh = cand
        if best_qh:
            return best_qh

        # Ưu tiên 1b: "(Phiên khai mạc )?Kỳ họp [^.,;\n]{5,80}"
        pat_ky_hop = re.compile(
            r"((?:Phiên\s+khai\s+mạc\s+)?Kỳ\s+họp\s+[^.,;\n]{5,80})",
            re.IGNORECASE,
        )
        for ln in clean_lines:
            if citation_noise_re.search(ln):
                continue
            m = pat_ky_hop.search(ln)
            if m:
                cand = _normalize_event_title(m.group(1))
                if len(cand) >= 14 and not citation_noise_re.search(cand):
                    return cand

        # Ưu tiên 2: "(Hội nghị|Phiên họp|Cuộc họp) [^.,;\n]{5,80}" (tránh câu 'nghị quyết Hội nghị...' / 'trọng tâm là nghị quyết...')
        pat_general = re.compile(
            r"(?<!nghị\s+quyết\s)\b((?:Hội\s+nghị|Phiên\s+họp|Cuộc\s+họp)\s+[^.,;\n]{5,80})",
            re.IGNORECASE,
        )
        for ln in clean_lines:
            if citation_noise_re.search(ln):
                continue
            m = pat_general.search(ln)
            if m:
                prefix = ln[:m.start()].lower()
                if re.search(r"(?:nghị\s+quyết|trọng\s+tâm\s+là)\s*$", prefix):
                    continue
                cand = _normalize_event_title(m.group(1))
                cand_lower = cand.lower()
                if (
                    len(cand) >= 14
                    and "thông tin chung" not in cand_lower
                    and "nội dung diễn biến" not in cand_lower
                    and not citation_noise_re.search(cand)
                ):
                    if len(cand) > 105:
                        cand = cand[:102].rsplit(" ", 1)[0] + "..."
                    return cand

    if not title_clean:
        return "Biên bản cuộc họp"
    return _normalize_event_title(title_clean)


_DIRECTIVE_VERBS = [
    "tiếp tục rà soát", "xem xét thông qua", "quy định rõ",
    "đề nghị", "yêu cầu", "giao ", "hoàn thiện", "triển khai",
    "rà soát", "chỉ đạo", "chủ trì", "phối hợp", "thẩm tra",
    "tiếp thu", "chỉnh lý", "hoàn thành", "thực hiện", "thống nhất",
]

_FORBIDDEN_TASK_PHRASES = [
    "kính mời", "kính thưa", "kính chúc", "chào mừng",
    "chào cờ", "kính giới thiệu", "xin trân trọng cảm ơn",
    "rất vui lòng có mặt", "gửi lời chúc tới tổng bí thư",
]

# Danh mục cơ quan/đơn vị phụ trách thực tế (xếp cụm dài trước để khớp chính xác nhất)
_COMMON_ASSIGNEES = [
    "Ủy ban Pháp luật và Tư pháp",
    "Ủy ban Kinh tế và Tài chính",
    "Ủy ban Quốc phòng, An ninh và Đối ngoại",
    "Ủy ban Khoa học, Công nghệ và Môi trường",
    "Ủy ban Văn hóa và Xã hội",
    "Ủy ban Dân nguyện và Giám sát",
    "Ủy ban Thường vụ Quốc hội",
    "Ủy ban Kiểm tra Trung ương",
    "Ủy ban Công tác đại biểu",
    "Cơ quan chủ trì soạn thảo",
    "Cơ quan trình dự án luật",
    "Cơ quan soạn thảo",
    "Cơ quan thẩm tra",
    "Tổng Kiểm toán Nhà nước",
    "Kiểm toán Nhà nước",
    "Tòa án nhân dân tối cao",
    "Viện kiểm sát nhân dân tối cao",
    "Mặt trận Tổ quốc Việt Nam",
    "Thường trực Chính phủ",
    "Các cơ quan của Quốc hội",
    "Các vị đại biểu Quốc hội",
    "Các đại biểu Quốc hội",
    "Các bộ, ngành, địa phương",
    "Ủy ban nhân dân các tỉnh, thành phố",
    "Ủy ban nhân dân",
    "Bộ Nông nghiệp và Môi trường",
    "Bộ Thông tin và Truyền thông",
    "Bộ Khoa học và Công nghệ",
    "Bộ Kế hoạch và Đầu tư",
    "Bộ Giao thông Vận tải",
    "Bộ Giáo dục và Đào tạo",
    "Hai Bộ Quốc phòng",
    "Bộ Quốc phòng",
    "Bộ Tài chính",
    "Bộ Tư pháp",
    "Bộ Công Thương",
    "Bộ Công an",
    "Bộ Xây dựng",
    "Bộ Nội vụ",
    "Bộ Y tế",
    "Bộ Chính trị",
    "Ban Quản lý dự án",
    "Tổ công tác chuyên trách",
    "Các cơ quan tham mưu",
    "Chính phủ",
    "Quốc hội",
]

_TIMEFRAME_PATTERNS = [
    r"từ\s+ngày\s+\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}",
    r"trước\s+ngày\s+\d{1,2}(?:[/\-.]\d{1,2}(?:[/\-.]\d{4})?|\s+tháng\s+\d{1,2}(?:\s+năm\s+\d{4})?)",
    r"(?:vào\s+)?ngày\s+\d{1,2}\s+tháng\s+\d{1,2}\s+năm\s+\d{4}",
    r"tại\s+đợt\s+\d+",
    r"tại\s+kỳ\s+họp\s+thứ\s+[a-zà-ỹ0-9]+",
    r"(?:trong|tại)\s+kỳ\s+họp\s+này",
    r"(?:trong\s+)?quý\s+[1-4ivx]+(?:\s+năm\s+\d{4})?",
    r"(?:trong\s+)?tháng\s+\d{1,2}(?:\s+năm\s+\d{4})?",
    r"năm\s+202\d",
    r"(?:tại\s+phiên\s+họp|sớm\s+triển\s+khai|khẩn\s+trương|trong\s+năm\s+nay|ngay\s+trong\s+tuần|kịp\s+thời)",
]


def _is_forbidden_task_text(text: str) -> bool:
    """Chặn tuyệt đối câu chào hỏi/lễ tân lọt vào bảng Nhiệm vụ."""
    low = (text or "").lower()
    return any(bad in low for bad in _FORBIDDEN_TASK_PHRASES)


def _trim_task_title_cleanly(title: str, max_len: int = 128) -> str:
    """
    Cắt gọn tiêu đề Task theo ranh giới câu/mệnh đề trọn nghĩa:
    TUYỆT ĐỐI không kết thúc bằng dấu phẩy ',', chấm phẩy ';' hoặc từ nối lửng lơ.
    """
    s = re.sub(r"\s+", " ", (title or "")).strip()
    if not s:
        return ""
    if len(s) > max_len:
        window = s[:max_len]
        # Ưu tiên ngắt tại dấu chấm/chấm phẩy/hai chấm/phẩy gần cuối nhất (trên 55 ký tự)
        cut_pos = -1
        for sep in [". ", "; ", ": ", ", "]:
            idx = window.rfind(sep)
            if idx >= 55:
                cut_pos = idx
                break
        if cut_pos > 0:
            s = window[:cut_pos].strip()
        else:
            s = window.rsplit(" ", 1)[0].strip()

    # Loại bỏ dấu phẩy/chấm phẩy/hai chấm/gạch ngang ở cuối
    s = s.rstrip(" ,;:-–—")
    # Loại bỏ từ nối/giới từ lửng lơ ở cuối câu
    dangling_re = re.compile(
        r"\s+\b(?:và|để|với|của|về|các|cho|trong|tại|nhằm|nhưng|hoặc|thì|là|đến|từ|trên|theo|như|mà|nên|khi)\b$",
        re.IGNORECASE,
    )
    for _ in range(3):
        new_s = dangling_re.sub("", s).rstrip(" ,;:-–—")
        if new_s == s:
            break
        s = new_s

    if s and not s.endswith((".", "!", "?")):
        s = s + "."
    return s


def _detect_assignee_from_text(text: str, matched_verb: str | None = None) -> str | None:
    """Tự động nhận diện Đơn vị / Cơ quan / Người phụ trách thực tế ngay trong câu chỉ đạo."""
    if not text:
        return None
    s_clean = clean_vietnamese_transcript(text)
    s_lower = s_clean.lower()

    for org in _COMMON_ASSIGNEES:
        if org.lower() in s_lower:
            return org

    if matched_verb:
        match_after = re.search(
            rf"{re.escape(matched_verb.strip())}\s+(?:cho\s+)?([A-ZÀ-Ỹ][\wÀ-ỹ\s,]{{2,55}}?)"
            r"(?:\s+(?:cần|phải|tiếp\s+tục|tập\s+trung|chủ\s+trì|thực\s+hiện|hoàn\s+thành|rà\s+soát|nghiên\s+cứu|phối\s+hợp))",
            s_clean,
        )
        if match_after:
            cand = match_after.group(1).strip(" ,.:;")
            if 4 <= len(cand) <= 60 and not _is_forbidden_task_text(cand):
                return cand
    return None


def _extract_assignee_and_deadline(task_text: str, matched_verb: str | None = None) -> tuple[str, str]:
    """
    Quét tự động cả Đơn vị/Người phụ trách và Thời hạn ngay trong nội dung Task:
      - Assignee: quét các cơ quan/chủ thể thực tế (Chính phủ, Quốc hội, Các vị đại biểu Quốc hội,
        Cơ quan chủ trì soạn thảo, Ủy ban Pháp luật và Tư pháp, Bộ Tài chính, Bộ Tư pháp, Bộ Chính trị...).
      - Deadline: quét mốc thời gian thực tế ('tại đợt 2', 'tại kỳ họp thứ 2', 'năm 2026',
        'từ ngày 01/03/2027', 'trước ngày ...', 'trong kỳ họp này'...).
      - Chỉ trả về '(Chưa đề cập trong bản ghi âm)' khi thực sự không có trong câu.
    """
    cleaned = clean_vietnamese_transcript(_clean_sentence_for_extractive(task_text or ""))
    assignee = _detect_assignee_from_text(cleaned, matched_verb=matched_verb) or NOT_MENTIONED_TEXT

    deadline = NOT_MENTIONED_TEXT
    low = cleaned.lower()
    for tf_regex in _TIMEFRAME_PATTERNS:
        m = re.search(tf_regex, low, re.IGNORECASE)
        if m:
            raw_dl = m.group(0).strip(" ,.;:")
            deadline = raw_dl[0].upper() + raw_dl[1:] if raw_dl else NOT_MENTIONED_TEXT
            break

    return assignee, deadline


def _sanitize_and_filter_tasks(tasks: list[dict[str, Any]], source_text: str = "") -> list[dict[str, Any]]:
    """
    Làm sạch danh sách Tasks từ mọi nguồn (Gemini, Ollama, Rule-based):
      - Xóa sạch nhãn [MM:SS] thô & sửa đồng âm Whisper.
      - Loại bỏ tuyệt đối câu chào hỏi/lễ tân ('kính mời', 'kính thưa', 'kính chúc', 'chào mừng', 'chào cờ').
      - Tự động điền Đơn vị phụ trách & Thời hạn từ chính nội dung câu qua _extract_assignee_and_deadline().
      - Cắt tiêu đề trọn nghĩa theo ranh giới câu/mệnh đề (không kết thúc bằng dấu phẩy ',').
      - Khử trùng lặp nhiệm vụ có độ tương đồng >= 0.80.
    """
    generic_assignees = {
        "", "chưa rõ", "đơn vị được giao", "đơn vị phụ trách", "đơn vị liên quan",
        "các đơn vị liên quan", NOT_MENTIONED_TEXT.lower(),
    }
    generic_deadlines = {
        "", "chưa rõ", "kế hoạch sắp tới", "trong kế hoạch sắp tới", "theo kế hoạch",
        NOT_MENTIONED_TEXT.lower(),
    }
    cleaned_tasks: list[dict[str, Any]] = []
    seen_norms: list[str] = []

    for item in tasks:
        if not isinstance(item, dict):
            continue
        raw_title = str(item.get("title") or "").strip()
        raw_desc = str(item.get("description") or "").strip()

        # Xóa sạch mốc [MM:SS] thô & sửa đồng âm
        title = clean_vietnamese_transcript(_clean_sentence_for_extractive(raw_title))
        desc = clean_vietnamese_transcript(_clean_sentence_for_extractive(raw_desc)) if raw_desc else title
        if not title or len(title) < 12:
            continue

        # Chặn tuyệt đối câu chào hỏi / lễ tân
        if _is_forbidden_task_text(title) or _is_forbidden_task_text(desc):
            continue

        title = _trim_task_title_cleanly(title, max_len=128)
        if not title or len(title) < 12:
            continue

        norm = _normalize_line_for_dedup(title)
        if not norm or any(
            norm == prev or difflib.SequenceMatcher(None, norm, prev).ratio() >= 0.80
            for prev in seen_norms
        ):
            continue

        auto_assignee, auto_deadline = _extract_assignee_and_deadline(f"{title} {desc}")

        assignee = str(item.get("assignee_name") or item.get("assignee") or "").strip()
        assignee = clean_vietnamese_transcript(_clean_sentence_for_extractive(assignee))
        if assignee.lower() in generic_assignees or _is_forbidden_task_text(assignee):
            assignee = auto_assignee

        due_date = str(item.get("due_date") or item.get("deadline") or "").strip()
        due_date = clean_vietnamese_transcript(_clean_sentence_for_extractive(due_date))
        if due_date.lower() in generic_deadlines:
            due_date = auto_deadline

        seen_norms.append(norm)
        cleaned_tasks.append({
            "title": title,
            "description": desc,
            "assignee_name": assignee,
            "due_date": due_date,
            "priority": item.get("priority", "Medium"),
        })

    return cleaned_tasks[:12]


def _rule_based_task_extractor(text: str) -> list[dict[str, Any]]:
    """
    Quét văn bản trích xuất nhiệm vụ chỉ đạo tiếng Việt:
      - Áp chuẩn đồng âm và xóa sạch nhãn [MM:SS].
      - Cấm tuyệt đối câu chào hỏi/lễ tân ('kính mời', 'kính thưa', 'kính chúc', 'chào mừng', 'chào cờ').
      - Trích xuất tự động Đơn vị phụ trách & Thời hạn thực tế qua _extract_assignee_and_deadline().
      - Cắt gọn tiêu đề theo ranh giới mệnh đề trọn nghĩa (không kết thúc bằng dấu phẩy ',').
    """
    cleaned_full = clean_vietnamese_transcript(text)
    sentences = _split_real_sentences(cleaned_full)
    candidates: list[tuple[int, dict[str, Any]]] = []

    for sentence in sentences:
        s_clean = _clean_sentence_for_extractive(sentence).strip()
        if len(s_clean) < 28 or len(s_clean) > 280:
            continue
        if _is_forbidden_task_text(s_clean):
            continue

        s_lower = s_clean.lower()
        matched_verb = None
        for verb in _DIRECTIVE_VERBS:
            if verb in s_lower:
                matched_verb = verb
                break
        if not matched_verb:
            continue

        found_assignee, found_deadline = _extract_assignee_and_deadline(s_clean, matched_verb=matched_verb)

        title = re.sub(
            r"^(?:theo\s+đó|mặt\s+khác|đồng\s+thời|ngoài\s+ra|kết\s+luận\s+hội\s+nghị|về\s+nội\s+dung\s+này|bên\s+cạnh\s+đó),?\s*",
            "",
            s_clean,
            flags=re.IGNORECASE,
        ).strip()
        if title:
            title = title[0].upper() + title[1:]
        title = _trim_task_title_cleanly(title, max_len=128)

        # Chấm điểm ưu tiên câu có rõ cơ quan phụ trách, thời hạn thực tế & động từ mạnh
        score = 0
        if found_assignee != NOT_MENTIONED_TEXT:
            score += 5
        if any(v in s_lower for v in ["đề nghị", "yêu cầu", "giao ", "tiếp tục rà soát", "hoàn thiện", "xem xét thông qua", "quy định rõ"]):
            score += 3
        if found_deadline != NOT_MENTIONED_TEXT:
            score += 2

        candidates.append((
            score,
            {
                "title": title,
                "description": s_clean,
                "assignee_name": found_assignee,
                "due_date": found_deadline,
                "priority": "High" if any(k in s_lower for k in ["yêu cầu", "khẩn trương", "quyết tâm", "xem xét thông qua"]) else "Medium",
            },
        ))

    candidates.sort(key=lambda x: x[0], reverse=True)
    raw_top = [c[1] for c in candidates[:20]]
    return _sanitize_and_filter_tasks(raw_top, cleaned_full)[:8]


_MAP_CHUNK_PROMPT = f"""Bạn là thư ký cuộc họp hành chính tại Việt Nam.
{_STRICT_GROUNDING_RULES}
Nhiệm vụ: Đọc đoạn gỡ băng dưới đây và rút trích đúng **3 đến 5 gạch đầu dòng cô đọng nhất** (tổng tối đa 120–150 từ).
QUY TẮC BẮT BUỘC:
- Bảo toàn chính xác mọi tên riêng, chức danh, tên dự án luật/tờ trình/nghị định và số liệu cụ thể (%, số lượng, điều khoản, ngày tháng).
- CẤM chép lại câu chào hỏi, kính thưa, kính mời, kính giới thiệu, chúc mừng ('Kính thưa...', 'Xin trân trọng kính giới thiệu...', 'Xin kính chúc...', 'nhiệt liệt chào mừng...').
- CẤM in các tiểu mục cứng lặp lại ('1. Chủ trì', '2. Nội dung', '3. Yêu cầu'), CẤM sinh đề mục La Mã 'I.', 'II.', 'III.', CẤM ghi nhãn 'Phần X/Y:'.
- Chỉ trả về 3–5 dòng bắt đầu bằng '- ', không lặp lại cùng một ý, không thêm lời bình."""


def _clean_map_chunk_output(raw_summary: str, max_bullets: int = 5, max_words: int = 160) -> str:
    """Làm sạch kết quả 1 chunk Map: bỏ nhãn 'Phần X/Y', bỏ lời chào, khử lặp và giới hạn 3-5 gạch đầu dòng cô đọng."""
    deduped = _deduplicate_minutes_lines(raw_summary)
    kept: list[str] = []
    word_total = 0
    for ln in deduped.splitlines():
        s = ln.strip()
        if not s:
            continue
        if re.match(r"^(?:I|II|III)\.\s+", s, re.IGNORECASE):
            continue
        if _is_protocol_or_greeting_line(s):
            continue
        if not s.startswith("- "):
            s = "- " + re.sub(r"^(?:[-*•+–—]|\d+[.)])\s*", "", s).strip()
        w_cnt = len(s.split())
        if w_cnt < 5:
            continue
        if kept and (word_total + w_cnt > max_words or len(kept) >= max_bullets):
            break
        kept.append(s)
        word_total += w_cnt
    return "\n".join(kept)


def _run_map_phase(chunks: list[str], meeting_id: int = 0) -> list[str]:
    """Bước Map tóm tắt cô đọng từng phân đoạn bằng Ollama (chống lặp token, không gắn nhãn Phần X/Y)."""
    total_chunks = len(chunks)
    chunk_summaries: list[str] = []

    for i, chunk in enumerate(chunks):
        progress_per_chunk = 23 // max(total_chunks, 1)
        current_progress = 62 + (i * progress_per_chunk)

        if meeting_id > 0:
            update_progress(
                meeting_id,
                progress_percent=current_progress,
                current_step_detail=f"Đang phân tích cô đọng phân đoạn {i + 1}/{total_chunks} (Local AI)...",
            )

        clean_chunk = clean_vietnamese_transcript(chunk)
        user_message = f"--- NỘI DUNG LỜI THOẠI ---\n{clean_chunk}\n--- HẾT ---"
        try:
            summary = _call_ollama_raw(_MAP_CHUNK_PROMPT, user_message, num_predict=600, temperature=0.2)
            summary = summary.replace("```markdown", "").replace("```", "").strip()
            summary = _strip_ungrounded_and_meta_lines(summary, clean_chunk)
            cleaned_summary = _clean_map_chunk_output(summary, max_bullets=5, max_words=155)
            if len(cleaned_summary) < 30:
                raise ValueError("Ollama trả về tóm tắt quá ngắn sau khi lọc nhiễu.")
            chunk_summaries.append(cleaned_summary)
        except Exception as chunk_err:
            logger.error(
                "⚠️ [Ollama Map] Lỗi Ollama ở chunk %d/%d: %s. Chuyển sang Pure Extractive...\n%s",
                i + 1,
                total_chunks,
                chunk_err,
                traceback.format_exc(),
            )
            extractive_summary = _extractive_chunk_summary(clean_chunk, max_sentences=4)
            cleaned_ext = _clean_map_chunk_output(extractive_summary, max_bullets=4, max_words=150)
            if cleaned_ext:
                chunk_summaries.append(cleaned_ext)

        gc.collect()

    return chunk_summaries


_THEMATIC_SECTION_TITLES = (
    "1. Khai mạc và thông qua chương trình làm việc",
    "2. Trình bày Tờ trình, Báo cáo và Thẩm tra các dự án luật, nội dung trọng tâm",
    "3. Thảo luận, kiến nghị và định hướng triển khai thực hiện",
)


def _group_bullets_thematically(chunk_summaries: list[str], max_total_words: int = 2100) -> list[tuple[str, list[str]]]:
    """
    Gộp các gạch đầu dòng từ pha Map thành 3 nhóm diễn biến logic (không có nhãn 'Phần X/Y'),
    khử trùng lặp toàn cục và khống chế độ dài gọn gàng (~1.200 – 2.200 từ cho Phần II).
    """
    merged_text = _deduplicate_minutes_lines("\n".join(chunk_summaries))
    bullets: list[str] = []
    for ln in merged_text.splitlines():
        s = ln.strip()
        if not s or re.match(r"^(?:I|II|III)\.\s+", s, re.IGNORECASE):
            continue
        if _is_protocol_or_greeting_line(s):
            continue
        if not s.startswith("- "):
            s = "- " + re.sub(r"^(?:[-*•+–—]|\d+[.)])\s*", "", s).strip()
        if len(s.split()) >= 5:
            bullets.append(s)

    if not bullets:
        return []

    n = len(bullets)
    g1: list[str] = []
    g2: list[str] = []
    g3: list[str] = []

    opening_re = re.compile(r"\b(?:khai\s+mạc|chương\s+trình\s+(?:kỳ\s+họp|làm\s+việc)|thông\s+qua\s+chương\s+trình|tuyên\s+bố\s+khai\s+mạc|diễn\s+văn\s+khai\s+mạc)\b", re.IGNORECASE)
    discuss_re = re.compile(r"\b(?:thảo\s+luận|kiến\s+nghị|đề\s+nghị|yêu\s+cầu|định\s+hướng|triển\s+khai|kết\s+luận|tiếp\s+thu|chỉnh\s+lý|bế\s+mạc|thống\s+nhất)\b", re.IGNORECASE)
    report_re = re.compile(r"\b(?:tờ\s+trình|thẩm\s+tra|dự\s+án\s+luật|dự\s+thảo|báo\s+cáo|luật\s+|nghị\s+quyết|sửa\s+đổi|bổ\s+sung|tỷ\s+lệ|điều\s+\d+)\b", re.IGNORECASE)

    for idx, b in enumerate(bullets):
        pos = idx / max(n, 1)
        if pos < 0.22 and (opening_re.search(b) or not report_re.search(b)):
            g1.append(b)
        elif pos >= 0.72 and discuss_re.search(b):
            g3.append(b)
        elif report_re.search(b):
            g2.append(b)
        elif discuss_re.search(b):
            g3.append(b)
        elif pos < 0.20:
            g1.append(b)
        elif pos > 0.78:
            g3.append(b)
        else:
            g2.append(b)

    # Cân bằng độ dài để tổng Phần II nằm gọn trong max_total_words (~1.200 – 2.100 từ)
    groups_raw = [
        (_THEMATIC_SECTION_TITLES[0], g1, int(max_total_words * 0.22)),
        (_THEMATIC_SECTION_TITLES[1], g2, int(max_total_words * 0.50)),
        (_THEMATIC_SECTION_TITLES[2], g3, int(max_total_words * 0.28)),
    ]
    result: list[tuple[str, list[str]]] = []
    for title, items, budget in groups_raw:
        if not items:
            continue
        selected: list[str] = []
        used_words = 0
        for it in items:
            w = len(it.split())
            if selected and used_words + w > budget:
                continue
            selected.append(it)
            used_words += w
        if selected:
            result.append((title, selected))
    return result


_REDUCE_SYNTHESIS_PROMPT = f"""Bạn là thư ký trưởng biên tập biên bản cuộc họp chuẩn Nghị định 30/2020/NĐ-CP tại Việt Nam.
{_STRICT_GROUNDING_RULES}
Nhiệm vụ: Gộp gọn các gạch đầu dòng diễn biến dưới đây thành một mục diễn biến mạch lạc, súc tích bằng tiếng Việt hành chính.
QUY TẮC BẮT BUỘC:
1. Gộp các ý cùng chủ đề/cùng diễn giả thành các gạch đầu dòng gọn rõ, TUYỆT ĐỐI KHÔNG lặp lại cùng một ý hoặc câu.
2. Bảo toàn 100% tên riêng, chức danh, cơ quan, tên dự án luật/tờ trình và mọi số liệu cụ thể (%, số hiệu, điều khoản).
3. TUYỆT ĐỐI KHÔNG ghi nhãn 'Phần X/Y:', KHÔNG sinh tiêu đề La Mã 'I.', 'II.', 'III.', KHÔNG chép lại câu chào hỏi/kính thưa.
4. Trả về trực tiếp các gạch đầu dòng ('- ...') súc tích (khoảng 350–550 từ cho mục này), không viết lời mở đầu hay kết thúc."""


def _run_reduce_phase(
    chunk_summaries: list[str],
    full_transcript: str,
    meeting_id: int = 0,
    secretary_notes: str | None = None,
) -> str:
    """
    Bước Reduce tổng hợp biên bản chuẩn 3 phần Nghị định 30 (1.200 – 2.500 từ, ~3–5 trang A4):
      - Phần I: Trích xuất chuẩn hóa từ transcript đã sửa đồng âm và khử trùng lặp chức danh.
      - Phần II: Gộp theo 3 mục diễn biến logic (không nhãn Phần X/Y), dùng Ollama Reduce
        với repeat_penalty=1.25, repeat_last_n=128, temperature=0.2, tổng num_predict <= 1800.
      - Phần III: Tổng hợp kết luận, kiến nghị và phân công thực tế.
      - Cuối cùng bắt buộc đi qua _deduplicate_minutes_lines().
    """
    if meeting_id > 0:
        update_progress(
            meeting_id,
            progress_percent=86,
            current_step_detail="Đang gộp nhóm chủ đề và hoàn thiện biên bản chuẩn Nghị định 30...",
        )

    clean_transcript = clean_vietnamese_transcript(full_transcript)
    meta = _extract_metadata_from_transcript(clean_transcript, secretary_notes=secretary_notes)
    # Hậu kiểm chống ảo giác trên toàn bộ chunk_summaries trước khi gộp nhóm
    grounded_chunks = [_strip_ungrounded_and_meta_lines(cs, clean_transcript) for cs in chunk_summaries]
    grouped_sections = _group_bullets_thematically(grounded_chunks, max_total_words=1750)

    if not grouped_sections:
        return _format_fallback_minutes(grounded_chunks, clean_transcript, secretary_notes=secretary_notes)

    section_2_blocks: list[str] = []
    # Phân bổ ngân sách tối đa 1800 token cho toàn bộ pha Reduce (600 token/nhóm cho 3 nhóm)
    per_group_predict = min(1800 // max(len(grouped_sections), 1), 600)

    for sec_title, bullets in grouped_sections:
        raw_group_text = "\n".join(bullets)
        # Cắt an toàn đầu vào <= 5500 ký tự để luôn nằm gọn trong num_ctx=4096 của Ollama
        prompt_input = raw_group_text[:5500]
        user_msg = (
            f"Chủ đề mục: {sec_title}\n"
            f"Các điểm diễn biến đã ghi nhận:\n{prompt_input}\n\n"
            "Hãy biên tập gọn lại thành các gạch đầu dòng mạch lạc, giữ đủ tên riêng, chức danh, tên luật và số liệu, "
            "TUYỆT ĐỐI KHÔNG tự bịa số hiệu văn bản hay tên người ngoài danh sách trên, không in chú thích hay lời dẫn."
        )
        synthesized = ""
        try:
            res_txt = _call_ollama_raw(
                _REDUCE_SYNTHESIS_PROMPT,
                user_msg,
                num_predict=per_group_predict,
                temperature=0.2,
            )
            res_txt = res_txt.replace("```markdown", "").replace("```", "").strip()
            res_txt = _strip_ungrounded_and_meta_lines(res_txt, clean_transcript)
            res_txt = _deduplicate_minutes_lines(res_txt)
            # Xóa tiêu đề La Mã nếu model lỡ sinh
            res_txt = re.sub(r"(?m)^\s*(?:I|II|III)\.\s+.*$", "", res_txt).strip()
            if len(res_txt.split()) >= 45:
                synthesized = res_txt
        except Exception as grp_err:
            logger.warning("⚠️ [Ollama Reduce] Lỗi gộp nhóm '%s': %s. Dùng bản đã khử trùng lặp trực tiếp.", sec_title, grp_err)

        # Nếu Ollama sinh quá ngắn hoặc lỗi, dùng trực tiếp các gạch đầu dòng đã khử trùng lặp của nhóm
        final_body = synthesized if synthesized else raw_group_text
        section_2_blocks.append(f"{sec_title}\n{final_body}")

    section_2_combined = "\n\n".join(section_2_blocks)

    # Extractive Anchor: Bổ sung các câu neo giàu thực thể/tên luật/số liệu có thật bị Ollama 1.5B bỏ sót
    anchors = _extract_extractive_anchors(clean_transcript, section_2_combined, max_anchors=8)
    if anchors:
        target_idx = 1 if len(section_2_blocks) >= 2 else 0
        section_2_blocks[target_idx] = section_2_blocks[target_idx] + "\n" + "\n".join(anchors)
        section_2_combined = "\n\n".join(section_2_blocks)

    # Bảo đảm độ dài mục tiêu (1.200 – 2.500 từ): bổ sung nếu quá ngắn (< 1.050 từ trên cuộc họp dài)
    if len(clean_transcript) > 15000 and len(section_2_combined.split()) < 1050:
        existing_low = section_2_combined.lower()
        cur_words = len(section_2_combined.split())
        supplement_blocks: list[str] = []
        for idx, (sec_title, bullets) in enumerate(grouped_sections):
            base_block = section_2_blocks[idx]
            extras: list[str] = []
            for b in bullets:
                if cur_words >= 1550:
                    break
                norm_b = _normalize_line_for_dedup(b)
                if norm_b and norm_b[:40] not in existing_low:
                    extras.append(b)
                    cur_words += len(b.split())
            if extras:
                supplement_blocks.append(base_block + "\n" + "\n".join(extras))
            else:
                supplement_blocks.append(base_block)
        section_2_combined = "\n\n".join(supplement_blocks)

    # Khống chế trần Phần II <= 2.000 từ để toàn văn (Phần I + II + III) luôn gọn trong 1.200 – 2.500 từ
    if len(section_2_combined.split()) > 2000:
        trimmed_lines: list[str] = []
        wc = 0
        for ln in section_2_combined.splitlines():
            s = ln.strip()
            if not s:
                if trimmed_lines and trimmed_lines[-1] != "":
                    trimmed_lines.append("")
                continue
            is_sub = bool(re.match(r"^\d+\.\s+", s))
            w = len(s.split())
            if not is_sub and wc + w > 2000:
                continue
            trimmed_lines.append(s)
            wc += w
        section_2_combined = "\n".join(trimmed_lines).strip()

    conclusion_candidates = _extract_conclusion_sentences(clean_transcript, max_items=6)
    if secretary_notes and secretary_notes.strip():
        conclusion_candidates.insert(0, f"Ghi chú trọng tâm của Thư ký: {secretary_notes.strip()}")
    conclusion_text = (
        "\n".join(f"- {c}" for c in conclusion_candidates)
        if conclusion_candidates
        else f"- {NOT_MENTIONED_TEXT}"
    )

    assembled = (
        "I. THÔNG TIN CHUNG\n"
        f"- Thời gian: {meta['time']}\n"
        f"- Địa điểm: {meta['location']}\n"
        f"- Chủ trì: {meta['chair']}\n"
        f"- Thư ký: {meta['secretary']}\n"
        f"- Thành phần tham dự: {meta['attendees']}\n\n"
        "II. NỘI DUNG DIỄN BIẾN CUỘC HỌP\n\n"
        f"{section_2_combined}\n\n"
        "III. KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ\n"
        f"{conclusion_text}"
    )
    return _deduplicate_minutes_lines(_strip_ungrounded_and_meta_lines(assembled, clean_transcript))


def _format_fallback_minutes(
    chunk_summaries: list[str],
    full_transcript: str,
    secretary_notes: str | None = None,
) -> str:
    """
    Tổ chức biên bản có cấu trúc 3 phần chuẩn Nghị định 30 dựa 100% trên dữ liệu trích xuất có thật từ raw_transcript.
    Gộp theo 3 nhóm diễn biến logic, xóa sạch 'Phần X/Y:', giới hạn 1.200 – 2.500 từ và khử trùng lặp hoàn toàn.
    """
    if len(_strip_timestamps_for_length_check(full_transcript)) < MIN_VALID_TRANSCRIPT_CHARS:
        raise ValueError(
            f"Bản gỡ băng quá ngắn (< {MIN_VALID_TRANSCRIPT_CHARS} ký tự), không thể lập biên bản."
        )

    clean_transcript = clean_vietnamese_transcript(full_transcript)
    meta = _extract_metadata_from_transcript(clean_transcript, secretary_notes=secretary_notes)

    source_chunks = chunk_summaries
    if not source_chunks:
        extracted = _extractive_chunk_summary(clean_transcript, max_sentences=18)
        source_chunks = [extracted] if extracted else []

    grouped = _group_bullets_thematically(source_chunks, max_total_words=1950)
    if grouped:
        section_2_text = "\n\n".join(f"{title}\n" + "\n".join(items) for title, items in grouped)
    else:
        section_2_text = _extractive_chunk_summary(clean_transcript, max_sentences=12) or f"- {NOT_MENTIONED_TEXT}"

    conclusion_candidates = _extract_conclusion_sentences(clean_transcript, max_items=8)
    if conclusion_candidates:
        conclusion_text = "\n".join(f"- {s}" for s in conclusion_candidates)
    else:
        conclusion_text = f"- {NOT_MENTIONED_TEXT}"

    assembled = (
        "I. THÔNG TIN CHUNG\n"
        f"- Thời gian: {meta['time']}\n"
        f"- Địa điểm: {meta['location']}\n"
        f"- Chủ trì: {meta['chair']}\n"
        f"- Thư ký: {meta['secretary']}\n"
        f"- Thành phần tham dự: {meta['attendees']}\n\n"
        "II. NỘI DUNG DIỄN BIẾN CUỘC HỌP\n\n"
        f"{section_2_text}\n\n"
        "III. KẾT LUẬN VÀ PHÂN CÔNG NHIỆM VỤ\n"
        f"{conclusion_text}"
    )
    return _deduplicate_minutes_lines(assembled)


_TASK_EXTRACTION_PROMPT = """Bạn là trợ lý AI chuyên trích xuất công việc (Action Items) từ nội dung cuộc họp tại Việt Nam.
Nhiệm vụ: Đọc kỹ biên bản cuộc họp và trích xuất 5 đến 10 nhiệm vụ, chỉ đạo, kiến nghị cụ thể có thật.
QUY TẮC BẮT BUỘC:
- CẤM tuyệt đối đưa câu chào hỏi, kính mời, kính thưa, kính chúc, chào mừng, chào cờ vào danh sách nhiệm vụ.
- KHÔNG chèn nhãn thời gian [MM:SS] vào tiêu đề.
- BẮT BUỘC điền rõ Đơn vị / Cơ quan phụ trách thực tế nêu trong câu (vd: Chính phủ, Quốc hội, Cơ quan chủ trì soạn thảo, Ủy ban Pháp luật và Tư pháp, Bộ Tài chính, Bộ Tư pháp...).
Chỉ trả về duy nhất JSON hợp lệ là một mảng (array) các object:
[
  {
    "title": "Tên nhiệm vụ cụ thể (dưới 110 ký tự)",
    "description": "Chi tiết yêu cầu thực hiện",
    "assignee": "Tên cơ quan/đơn vị hoặc người phụ trách thực tế",
    "deadline": "Thời hạn hoàn thành",
    "priority": "High"
  }
]
KHÔNG viết bất kỳ chữ nào bên ngoài JSON."""


def _run_task_extraction(
    minutes_text: str,
    full_transcript: str,
    meeting_id: int = 0,
) -> list[dict[str, Any]]:
    """Trích xuất danh sách công việc kết hợp LLM + Rule-based Extractor + bộ lọc sạch câu lễ tân & gán đơn vị phụ trách."""
    if meeting_id > 0:
        update_progress(
            meeting_id,
            progress_percent=92,
            current_step_detail="Đang trích xuất danh sách công việc & phân công...",
        )

    extracted_tasks: list[dict[str, Any]] = []

    try:
        # Cắt đầu vào vừa vặn trong num_ctx=4096 để Ollama không bị tràn/lặp
        compact_minutes = minutes_text[:6500]
        user_message = f"--- BIÊN BẢN VÀ DIỄN BIẾN CUỘC HỌP ---\n{compact_minutes}\n--- HẾT NỘI DUNG ---"
        raw_json_res = _call_ollama_json(_TASK_EXTRACTION_PROMPT, user_message, num_predict=1000, temperature=0.2)
        parsed = _parse_tasks_json(raw_json_res)
        if parsed and isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, dict) and item.get("title"):
                    extracted_tasks.append({
                        "title": str(item.get("title")).strip(),
                        "description": item.get("description") or None,
                        "assignee_name": item.get("assignee") or item.get("assignee_name") or "",
                        "due_date": item.get("deadline") or item.get("due_date") or "Theo kế hoạch kỳ họp",
                        "priority": item.get("priority", "Medium"),
                    })
    except Exception as llm_task_err:
        logger.error("⚠️ [Ollama Tasks] Lỗi trích xuất tasks: %s\n%s", llm_task_err, traceback.format_exc())

    extracted_tasks = _sanitize_and_filter_tasks(extracted_tasks, full_transcript)

    if len(extracted_tasks) < 5:
        logger.info("🔍 Bổ sung nhiệm vụ chính xác từ Smart Rule-based Extractor...")
        rule_tasks = _rule_based_task_extractor(full_transcript)
        extracted_tasks = _sanitize_and_filter_tasks(extracted_tasks + rule_tasks, full_transcript)

    return extracted_tasks[:10]


def _parse_tasks_json(raw: str) -> list[dict]:
    """Parse JSON an toàn cho mảng tasks."""
    try:
        val = json.loads(raw)
        if isinstance(val, list):
            return val
        if isinstance(val, dict):
            for k in ["tasks", "action_items", "data"]:
                if isinstance(val.get(k), list):
                    return val[k]
    except Exception:
        pass

    match = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass

    first_b = raw.find("[")
    last_b = raw.rfind("]")
    if first_b != -1 and last_b > first_b:
        try:
            return json.loads(raw[first_b:last_b + 1])
        except Exception:
            pass

    return []


def _run_single_pass(transcript_text: str, meeting_id: int = 0) -> dict[str, Any]:
    """Tạo biên bản và tasks cho file ngắn bằng 1 lần gọi trực tiếp."""
    if meeting_id > 0:
        update_progress(
            meeting_id,
            status="summarizing",
            progress_percent=65,
            current_step_detail="Đang phân tích và tạo biên bản cuộc họp...",
        )

    chunk_summaries = _run_map_phase([transcript_text], meeting_id=meeting_id)
    minutes = _run_reduce_phase(chunk_summaries, transcript_text, meeting_id=meeting_id)
    tasks = _run_task_extraction(minutes, transcript_text, meeting_id=meeting_id)

    return {
        "minutes": minutes,
        "tasks": tasks,
    }


def _run_llm_generation(
    transcript_text: str,
    meeting_id: int = 0,
    secretary_notes: str | None = None,
) -> dict[str, Any]:
    """Router xử lý bằng Local Ollama Map-Reduce / Pure Extractive."""
    start_time = time.perf_counter()
    chunks = _chunk_transcript(transcript_text)
    total_chunks = len(chunks)

    try:
        if total_chunks <= 1:
            chunk_summaries = _run_map_phase([transcript_text], meeting_id=meeting_id)
            minutes = _run_reduce_phase(chunk_summaries, transcript_text, meeting_id=meeting_id, secretary_notes=secretary_notes)
            tasks = _run_task_extraction(minutes, transcript_text, meeting_id=meeting_id)
            result = {"minutes": minutes, "tasks": tasks}
        else:
            chunk_summaries = _run_map_phase(chunks, meeting_id=meeting_id)
            minutes = _run_reduce_phase(chunk_summaries, transcript_text, meeting_id=meeting_id, secretary_notes=secretary_notes)
            tasks = _run_task_extraction(minutes, transcript_text, meeting_id=meeting_id)
            result = {
                "minutes": minutes,
                "tasks": tasks,
            }
    except Exception as exc:
        logger.error("⚠️ Local Ollama pipeline gặp lỗi: %s. Kích hoạt Pure Extractive Fallback...\n%s", exc, traceback.format_exc())
        chunk_summaries = [
            _clean_map_chunk_output(_extractive_chunk_summary(c, max_sentences=4), max_bullets=4, max_words=150)
            for c in chunks
        ]
        fallback_minutes = _format_fallback_minutes(chunk_summaries, transcript_text, secretary_notes=secretary_notes)
        fallback_tasks = _rule_based_task_extractor(transcript_text)
        result = {
            "minutes": fallback_minutes,
            "tasks": fallback_tasks,
        }

    elapsed = time.perf_counter() - start_time
    result["_llm_processing_time_seconds"] = round(elapsed, 2)
    return result


async def generate_minutes_and_tasks(
    text: str,
    meeting_id: int = 0,
    template_text: str | None = None,
    secretary_notes: str | None = None,
) -> dict[str, Any]:
    """
    Entry point tạo biên bản và trích xuất tasks – Kiến trúc Hybrid Grounded:
      1. Từ chối transcript rỗng hoặc quá ngắn (< 50 ký tự thực) -> không bao giờ bịa biên bản.
      2. Ưu tiên Google Gemini API (trích xuất cấu trúc 3 phần + tasks mảng 4-12 việc, hoặc theo Custom Template .docx).
      3. Nếu không có key hoặc lỗi: Tự động fallback sang Local Ollama / Pure Extractive Fallback (100% trích từ raw_transcript).
    """
    if not text or len(_strip_timestamps_for_length_check(text)) < MIN_VALID_TRANSCRIPT_CHARS:
        raise ValueError(
            f"Bản gỡ băng rỗng hoặc quá ngắn (dưới {MIN_VALID_TRANSCRIPT_CHARS} ký tự nội dung thực). "
            "Không đủ dữ liệu để lập biên bản cuộc họp."
        )

    # Luôn chuẩn hóa lỗi đồng âm tiếng Việt trước khi tổng hợp biên bản & trích xuất metadata/tasks
    text = clean_vietnamese_transcript(text)

    # Ưu tiên Google Gemini API nếu khả dụng và có kết nối Internet
    has_gemini = is_valid_gemini_key(_GEMINI_API_KEY)
    if has_gemini and _PREFERRED_AI_ENGINE != "local" and check_internet_available(timeout_sec=1.5):
        try:
            logger.info("✨ [Hybrid AI] Đang tạo biên bản & trích xuất tasks bằng Google Gemini API...")
            gemini_result = await _gemini_generate_minutes_and_tasks(
                text,
                meeting_id=meeting_id,
                template_text=template_text,
                secretary_notes=secretary_notes,
            )
            if gemini_result.get("minutes", "").strip():
                gemini_result["minutes"] = _deduplicate_minutes_lines(gemini_result["minutes"])
                gemini_result["tasks"] = _sanitize_and_filter_tasks(gemini_result.get("tasks", []), text)
                gemini_result["engine"] = "gemini"
                gemini_result["engine_used"] = "gemini"
                return gemini_result
            logger.error("❌ [Hybrid AI] Gemini trả về biên bản rỗng, chuyển sang Local Ollama / Pure Extractive...")
        except Exception as gemini_err:
            logger.error(
                "❌ [Hybrid AI] Gemini tổng hợp biên bản thất bại (%s). Chuyển sang Local Ollama / Pure Extractive.\n%s",
                gemini_err,
                traceback.format_exc(),
            )
            if meeting_id > 0:
                update_progress(meeting_id, engine_used="local")

    # Chạy Local Ollama / Pure Extractive
    logger.info("💻 [Hybrid AI] Chạy tạo biên bản bằng Local Ollama / Pure Extractive...")
    if meeting_id > 0:
        update_progress(meeting_id, engine_used="local")
    loop = asyncio.get_running_loop()
    try:
        result = await asyncio.wait_for(
            loop.run_in_executor(_executor, _run_llm_generation, text, meeting_id, secretary_notes),
            timeout=float(OLLAMA_TIMEOUT),
        )
    except Exception as exc:
        logger.error("⚠️ Local Ollama Timeout hoặc Executor Error: %s. Dùng Pure Extractive ngay...\n%s", exc, traceback.format_exc())
        chunks = _chunk_transcript(text)
        summaries = [
            _clean_map_chunk_output(_extractive_chunk_summary(c, max_sentences=4), max_bullets=4, max_words=150)
            for c in chunks
        ]
        fallback_minutes = _format_fallback_minutes(summaries, text, secretary_notes=secretary_notes)
        fallback_tasks = _rule_based_task_extractor(text)
        result = {
            "minutes": fallback_minutes,
            "tasks": fallback_tasks,
            "_llm_processing_time_seconds": 0.0,
        }

    result["minutes"] = _deduplicate_minutes_lines(
        _strip_ungrounded_and_meta_lines(result.get("minutes", ""), text)
    )
    result["tasks"] = _sanitize_and_filter_tasks(result.get("tasks", []), text)
    result["engine"] = "local"
    result["engine_used"] = "local"
    return result


async def rewrite_meeting_minutes_and_tasks(
    source_text: str,
    mode: str = "administrative",
    custom_instruction: str | None = None,
    template_text: str | None = None,
) -> dict[str, Any]:
    """
    Biến đổi, tái cấu trúc văn bản cuộc họp theo nhiều phong cách chuyên nghiệp:
      - 'administrative': Chuẩn văn bản hành chính Nghị định 30/2020/NĐ-CP
      - 'corporate': Biên bản Doanh nghiệp, HĐQT (KPI, Quyết định, Rủi ro, Next steps)
      - 'news_digest': Báo cáo / Bản tin Thời sự chia theo từng sự kiện trọng tâm
      - 'concise': Tóm tắt cô đọng 1 trang (Executive 1-Pager)
      - 'detailed': Phân tích chuyên sâu, toàn diện số liệu & phát biểu
      - 'custom': Theo yêu cầu tùy chỉnh người dùng hoặc BIỂU MẪU MẪU (.docx)
    """
    start_time = time.perf_counter()
    if not source_text or not source_text.strip():
        raise ValueError("Văn bản nguồn không được rỗng.")

    mode_normalized = mode.lower().strip() if mode else "administrative"

    mode_descriptions = {
        "administrative": (
            "PHONG CÁCH THƯ KÝ HÀNH CHÍNH CHUYÊN SÂU (Nghị định 30/2020/NĐ-CP):\n"
            "Văn phong chính luận đĩnh đạc, trang trọng, tường thuật mạch lạc diễn biến từng phiên làm việc (ví dụ: 'Mở đầu phiên làm việc...', 'Tiếp theo chương trình, thừa ủy quyền của...').\n"
            "Cấu trúc đúng 3 phần:\n"
            "I. THÔNG TIN CHUNG & BỐI CẢNH ĐIỀU HÀNH (Thời gian, địa điểm, thành phần, chủ tọa, mục tiêu bối cảnh)\n"
            "II. DIỄN BIẾN THẢO LUẬN CHI TIẾT (Chiếm 70% dung lượng, chia rõ 1. Nghi thức & thành phần; 2. Khai mạc Chủ tọa; 3. Báo cáo, Tờ trình & Thảo luận của từng đại biểu 3.1, 3.2... với a) Sự cần thiết; b) Bố cục & chính sách; c) Phương án & thẩm tra)\n"
            "III. KẾT LUẬN & GIAO NHIỆM VỤ TRỌNG TÂM (Nội dung thống nhất và phân công người/cơ quan chịu trách nhiệm)"
        ),
        "corporate": (
            "PHONG CÁCH DOANH NGHIỆP / DỰ ÁN (CORPORATE MINUTES):\n"
            "Văn phong hiện đại, trực diện, tập trung vào hiệu quả và hành động. Cấu trúc 4 phần:\n"
            "I. BỐI CẢNH VÀ MỤC TIÊU CUỘC HỌP (OBJECTIVES & CONTEXT)\n"
            "II. CÁC QUYẾT ĐỊNH QUAN TRỌNG & THẢO LUẬN TRỌNG TÂM (KEY DECISIONS & DISCUSSIONS)\n"
            "III. ĐÁNH GIÁ RỦI RO & VẤN ĐỀ TỒN ĐỌNG (RISKS & BLOCKERS)\n"
            "IV. KẾ HOẠCH HÀNH ĐỘNG TIẾP THEO (NEXT STEPS & ACTION PLAN)"
        ),
        "news_digest": (
            "PHONG CÁCH BẢN TIN TỔNG HỢP / BÁO CÁO THỜI SỰ (NEWS & EVENT DIGEST):\n"
            "Đặc biệt tối ưu khi nội dung gồm nhiều bản tin, sự kiện đối ngoại, kinh tế. Cấu trúc 3 phần:\n"
            "I. ĐIỂM TIN NỔI BẬT TRONG PHIÊN (KEY HIGHLIGHTS)\n"
            "II. CHI TIẾT CÁC SỰ KIỆN / BẢN TIN TRỌNG TÂM (chia rõ từng Sự kiện 1, Sự kiện 2... bối cảnh, nhân vật, phát biểu, số liệu cốt lõi)\n"
            "III. ĐÁNH GIÁ TỔNG QUAN & DỰ BÁO XU THẾ TIẾP THEO"
        ),
        "concise": (
            "PHONG CÁCH TÓM TẮT CÔ ĐỌNG 1 TRANG (EXECUTIVE 1-PAGER):\n"
            "Dành riêng cho lãnh đạo bận rộn, chỉ cô đọng các ý cốt lõi nhất. Cấu trúc 3 phần:\n"
            "I. THÔNG ĐIỆP CỐT LÕI (CORE MESSAGE)\n"
            "II. 3-5 QUYẾT ĐỊNH / NỘI DUNG QUAN TRỌNG NHẤT\n"
            "III. CHỈ ĐẠO HÀNH ĐỘNG NGAY LẬP TỨC (IMMEDIATE ACTIONS)"
        ),
        "detailed": (
            "PHONG CÁCH PHÂN TÍCH CHUYÊN SÂU & TOÀN DIỆN (IN-DEPTH COMPREHENSIVE REPORT):\n"
            "Phân tích sâu sắc, ghi nhận đầy đủ mọi ý kiến phát biểu, dẫn chứng số liệu, địa danh, tên riêng, giải pháp đề xuất."
        ),
        "custom": (
            f"PHONG CÁCH TÙY CHỈNH THEO YÊU CẦU NGƯỜI DÙNG:\n"
            f"{custom_instruction or 'Tối ưu hóa và làm rõ nét các thông tin quan trọng nhất.'}"
        ),
    }

    style_guide = mode_descriptions.get(mode_normalized, mode_descriptions["administrative"])
    if custom_instruction and mode_normalized != "custom":
        style_guide += f"\n\nLƯU Ý BỔ SUNG CỦA NGƯỜI DÙNG: {custom_instruction}"

    if template_text and template_text.strip():
        system_instruction = (
            "Bạn là chuyên gia biên tập và thư ký trưởng cao cấp tại Việt Nam.\n"
            f"{_STRICT_GROUNDING_RULES}\n"
            "BẮT BUỘC viết biên bản tuân thủ CHÍNH XÁC 100% hệ thống đề mục (I, II, III...), "
            "cách kẻ bảng và văn phong của BIỂU MẪU MẪU sau đây. "
            "Trích xuất thông tin có thật từ Bản gỡ băng để điền vào biểu mẫu này.\n\n"
            f"=== BIỂU MẪU MẪU (.DOCX) ===\n{template_text.strip()}\n=== HẾT BIỂU MẪU MẪU ==="
        )
        style_guide = (
            "BẮT BUỘC viết biên bản tuân thủ CHÍNH XÁC 100% hệ thống đề mục (I, II, III...), "
            "cách kẻ bảng và văn phong của BIỂU MẪU MẪU đã cung cấp trong System Prompt. "
            "Trích xuất toàn bộ dữ liệu thực tế từ Bản gỡ băng để điền đầy đủ vào biểu mẫu này."
            + (f"\n\nYÊU CẦU BỔ SUNG: {custom_instruction}" if custom_instruction else "")
        )
    else:
        system_instruction = (
            "Bạn là chuyên gia biên tập và thư ký trưởng cao cấp cho các cơ quan, doanh nghiệp hàng đầu tại Việt Nam. "
            "Nhiệm vụ của bạn là tái cấu trúc văn bản cuộc họp theo đúng định hướng phong cách được yêu cầu, "
            "đồng thời trích xuất danh sách công việc/chỉ đạo hành động đầy đủ và chính xác.\n\n"
            f"{_STRICT_GROUNDING_RULES}"
        )

    user_prompt = f"""Dưới đây là văn bản nội dung cuộc họp / bản gỡ băng:
---
{source_text}
---

YÊU CẦU ĐỊNH HƯỚNG BIÊN TẬP:
{style_guide}

Hãy biên tập lại toàn bộ nội dung và trích xuất danh sách công việc. Trả về DUY NHẤT một JSON Object hợp lệ theo cấu trúc:
{{
  "minutes": "Nội dung biên bản hoàn chỉnh theo đúng cấu trúc và phong cách đã chọn (viết bằng tiếng Việt chuẩn mực, mạch lạc, không dùng markdown thô dư thừa)...",
  "tasks": [
    {{
      "title": "Nội dung công việc hoặc chỉ đạo cụ thể (dưới 120 ký tự)",
      "assignee": "Đơn vị hoặc Người chịu trách nhiệm thực hiện",
      "deadline": "Thời hạn hoặc mốc thời gian hoàn thành"
    }}
  ]
}}

LƯU Ý BẮT BUỘC:
- Luôn trích xuất từ 5 đến 10 nhiệm vụ / chỉ đạo hành động thực tế từ nội dung.
- KHÔNG viết bất kỳ chữ nào bên ngoài JSON.
"""

    has_gemini = is_valid_gemini_key(_GEMINI_API_KEY)
    minutes_text = ""
    tasks_list: list[dict[str, Any]] = []

    if has_gemini and _PREFERRED_AI_ENGINE != "local":
        try:
            logger.info("✨ [AI Rewrite] Đang tái cấu trúc văn bản bằng Gemini API (Mode: %s)...", mode_normalized)
            raw_res = await _call_gemini_generate_content(
                parts=[{"text": user_prompt}],
                system_instruction=system_instruction,
                response_mime_type="application/json",
                api_key=_GEMINI_API_KEY,
                models_override=GEMINI_TEXT_MODELS,
            )
            parsed_data = json.loads(raw_res)
            minutes_text = str(parsed_data.get("minutes", "")).strip()
            raw_tasks = parsed_data.get("tasks", [])
            if isinstance(raw_tasks, list):
                for item in raw_tasks:
                    if isinstance(item, dict) and item.get("title"):
                        tasks_list.append({
                            "title": str(item.get("title")).strip(),
                            "description": item.get("description") or str(item.get("title")).strip(),
                            "assignee_name": item.get("assignee") or item.get("assignee_name") or "Đơn vị liên quan",
                            "due_date": item.get("deadline") or item.get("due_date") or "Kế hoạch sắp tới",
                            "priority": item.get("priority", "Medium"),
                        })
        except Exception as gemini_err:
            logger.error("⚠️ [AI Rewrite] Gemini API gặp lỗi (%s). Chuyển sang Local AI...\n%s", gemini_err, traceback.format_exc())

    # Fallback Local nếu chưa có kết quả
    if not minutes_text:
        try:
            logger.info("💻 [AI Rewrite] Dùng Local Ollama để tái cấu trúc...")
            raw_res = _call_ollama_json(system_instruction, user_prompt, num_predict=3000, temperature=0.1)
            parsed_data = json.loads(raw_res)
            minutes_text = str(parsed_data.get("minutes", "")).strip()
            raw_tasks = parsed_data.get("tasks", [])
            if isinstance(raw_tasks, list):
                for item in raw_tasks:
                    if isinstance(item, dict) and item.get("title"):
                        tasks_list.append({
                            "title": str(item.get("title")).strip(),
                            "description": item.get("description") or str(item.get("title")).strip(),
                            "assignee_name": item.get("assignee") or item.get("assignee_name") or NOT_MENTIONED_TEXT,
                            "due_date": item.get("deadline") or item.get("due_date") or NOT_MENTIONED_TEXT,
                            "priority": item.get("priority", "Medium"),
                        })
        except Exception as local_err:
            logger.error("⚠️ [AI Rewrite] Local Ollama gặp lỗi: %s. Chuyển sang Pure Extractive...\n%s", local_err, traceback.format_exc())

    if not minutes_text:
        chunks = _chunk_transcript(source_text)
        summaries = [
            _clean_map_chunk_output(_extractive_chunk_summary(c, max_sentences=4), max_bullets=4, max_words=150)
            for c in chunks
        ]
        minutes_text = _format_fallback_minutes(summaries, source_text)

    minutes_text = _deduplicate_minutes_lines(minutes_text)
    tasks_list = _sanitize_and_filter_tasks(tasks_list, source_text)
    if len(tasks_list) < 3:
        rule_tasks = _rule_based_task_extractor(source_text)
        tasks_list = _sanitize_and_filter_tasks(tasks_list + rule_tasks, source_text)

    elapsed = time.perf_counter() - start_time
    logger.info("✅ [AI Rewrite] Hoàn tất biên tập (Mode: %s) trong %.2fs", mode_normalized, elapsed)

    return {
        "minutes": minutes_text,
        "tasks": tasks_list,
        "_processing_time_seconds": round(elapsed, 2),
        "mode": mode_normalized,
    }


async def ask_meeting_assistant(
    question: str,
    minutes: str | None = None,
    transcript: str | None = None,
    tasks_info: list[dict[str, Any]] | None = None,
) -> dict[str, str]:
    """
    Trợ lý hỏi đáp bám sát nội dung cuộc họp (Grounded Meeting Copilot - NotebookLM Pattern).
    Sử dụng Gemini API hoặc fallback sang Local Ollama.
    """
    system_instruction = (
        "Bạn là Trợ lý Thư ký Cuộc họp AI (VietMeeting Copilot) thông minh, chuyên nghiệp và trung thực. "
        "Nhiệm vụ của bạn là giải đáp thắc mắc của người dùng dựa TRÊN NỘI DUNG CUỘC HỌP được cung cấp (gồm Biên bản, Bản gỡ băng và Danh sách công việc). "
        "NGUYÊN TẮC BẮT BUỘC:\n"
        "1. Chỉ trả lời dựa trên các dữ kiện có thật trong tài liệu được cung cấp. Tuyệt đối không bịa đặt, không suy diễn thông tin ngoài biên bản.\n"
        "2. Nếu tài liệu không đề cập đến thông tin được hỏi, hãy trả lời nhã nhặn rằng nội dung cuộc họp chưa đề cập hoặc chưa quyết định vấn đề này.\n"
        "3. Trình bày câu trả lời gãy gọn, mạch lạc, dùng các gạch đầu dòng rõ ràng, chuẩn phong cách hành chính/doanh nghiệp Việt Nam."
    )

    context_parts: list[str] = []
    if minutes and minutes.strip():
        context_parts.append(f"### BIÊN BẢN CUỘC HỌP:\n{minutes.strip()}")
    if tasks_info and len(tasks_info) > 0:
        task_lines: list[str] = []
        for idx, t in enumerate(tasks_info, 1):
            assignee = t.get("assignee_name") or "Chưa rõ"
            due = t.get("due_date") or "Kế hoạch sắp tới"
            st = t.get("status") or "pending"
            task_lines.append(f"- Nhiệm vụ {idx}: {t.get('title')} (Phụ trách: {assignee} | Hạn chót: {due} | Trạng thái: {st})")
        context_parts.append("### DANH SÁCH CÔNG VIỆC / CHỈ ĐẠO:\n" + "\n".join(task_lines))
    if transcript and transcript.strip():
        # Lấy tối đa 48000 ký tự transcript để không bỏ sót chi tiết cuối cuộc họp (như N2O, Luật Đầu tư...)
        context_parts.append(f"### BẢN GỠ BĂNG ÂM THANH GỐC (TRÍCH YẾU):\n{transcript.strip()[:48000]}")

    full_context = "\n\n".join(context_parts) if context_parts else "Chưa có nội dung biên bản hoặc bản gỡ băng cho cuộc họp này."

    user_prompt = f"""Dưới đây là toàn bộ dữ liệu của cuộc họp:
---
{full_context}
---

CÂU HỎI CỦA NGƯỜI DÙNG:
"{question}"

Hãy trả lời câu hỏi trên một cách chính xác, mạch lạc và bám sát tuyệt đối vào dữ liệu cuộc họp."""

    has_gemini = is_valid_gemini_key(_GEMINI_API_KEY)
    answer_text = ""
    engine_used = "gemini"

    if has_gemini and _PREFERRED_AI_ENGINE != "local":
        try:
            logger.info("🤖 [Copilot Q&A] Đang truy vấn câu trả lời qua Gemini API...")
            answer_text = await _call_gemini_generate_content(
                parts=[{"text": user_prompt}],
                system_instruction=system_instruction,
                api_key=_GEMINI_API_KEY,
                models_override=GEMINI_TEXT_MODELS,
            )
            answer_text = answer_text.strip()
            engine_used = "gemini"
        except Exception as gemini_err:
            logger.warning("⚠️ [Copilot Q&A] Gemini API lỗi (%s). Chuyển sang Local AI...", gemini_err)

    if not answer_text and ollama is not None:
        try:
            logger.info("💻 [Copilot Q&A] Đang truy vấn qua Local Ollama (%s)...", OLLAMA_MODEL)
            loop = asyncio.get_running_loop()
            res = await loop.run_in_executor(
                _executor,
                lambda: ollama.chat(
                    model=OLLAMA_MODEL,
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt[:8000]},
                    ],
                    options={"temperature": 0.2, "repeat_penalty": 1.25, "repeat_last_n": 128, "num_predict": 800},
                ),
            )
            answer_text = res.get("message", {}).get("content", "").strip()
            engine_used = "local"
        except Exception as local_err:
            logger.warning("⚠️ [Copilot Q&A] Local Ollama lỗi (%s). Fallback extractive...", local_err)

    if not answer_text:
        # Fallback heuristic
        matched_tasks = [t for t in (tasks_info or []) if any(w in t.get("title", "").lower() for w in question.lower().split())]
        if matched_tasks:
            summary = "\n".join([f"- {t.get('title')} (Phụ trách: {t.get('assignee_name') or 'Cơ quan liên quan'})" for t in matched_tasks])
            answer_text = f"Dựa trên dữ liệu cuộc họp, các nội dung liên quan trực tiếp đến câu hỏi gồm:\n{summary}"
        elif minutes:
            clean = re.sub(r'[#*`_>]', '', minutes)
            answer_text = f"Thông tin tóm tắt từ biên bản cuộc họp:\n{clean[:400]}..."
        else:
            answer_text = "Hiện chưa có đủ dữ liệu biên bản hoặc bản gỡ băng chi tiết để giải đáp câu hỏi này."
        engine_used = "local"

    return {
        "answer": answer_text,
        "engine": engine_used,
    }


def parse_decree30_minutes_structure(minutes_text: str | None) -> dict[str, Any]:
    """
    Phân tách biên bản thành đúng 3 phần duy nhất chuẩn Nghị định 30 (chống lồng đề mục La Mã kép):
      - meta: {time, location, chair, secretary, attendees} trích từ Phần I (mặc định '(Chưa đề cập trong bản ghi âm)')
      - section_1_extra_lines: các dòng bối cảnh bổ sung trong Phần I (nếu có)
      - section_2_lines: toàn bộ diễn biến thảo luận (không chứa tiêu đề I./II./III.)
      - section_3_lines: toàn bộ kết luận/chỉ đạo (không chứa tiêu đề III.)
      - has_roman_structure: True nếu minutes_text đã có cấu trúc I./II./III.
    """
    text = (minutes_text or "").strip()
    meta = {
        "time": NOT_MENTIONED_TEXT,
        "location": NOT_MENTIONED_TEXT,
        "chair": NOT_MENTIONED_TEXT,
        "secretary": NOT_MENTIONED_TEXT,
        "attendees": NOT_MENTIONED_TEXT,
    }
    if not text:
        return {
            "meta": meta,
            "section_1_extra_lines": [],
            "section_2_lines": [],
            "section_3_lines": [],
            "has_roman_structure": False,
        }

    re_sec1 = re.compile(r"^(?:#+\s*|\*\*\s*)?I\.\s+", re.IGNORECASE)
    re_sec2 = re.compile(r"^(?:#+\s*|\*\*\s*)?II\.\s+", re.IGNORECASE)
    re_sec3 = re.compile(r"^(?:#+\s*|\*\*\s*)?III\.\s+", re.IGNORECASE)

    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    has_roman = any(re_sec1.match(ln) for ln in lines) and any(re_sec2.match(ln) or re_sec3.match(ln) for ln in lines)

    sec1_lines: list[str] = []
    sec2_lines: list[str] = []
    sec3_lines: list[str] = []

    if not has_roman:
        sec2_lines = lines
    else:
        current = 0
        for ln in lines:
            if re_sec1.match(ln):
                current = 1
                continue
            if re_sec2.match(ln):
                current = 2
                continue
            if re_sec3.match(ln):
                current = 3
                continue
            if current == 1:
                sec1_lines.append(ln)
            elif current == 3:
                sec3_lines.append(ln)
            else:
                sec2_lines.append(ln)

    # Bóc tách 5 trường metadata có thật từ Phần I
    extra_sec1: list[str] = []
    field_patterns = [
        ("time", re.compile(r"^(?:[-*•]\s*|\d+\.\s*)?(?:\*\*)?(?:thời\s+gian(?:\s+họp)?)(?:\*\*)?\s*:\s*(.+)$", re.IGNORECASE)),
        ("location", re.compile(r"^(?:[-*•]\s*|\d+\.\s*)?(?:\*\*)?(?:địa\s+điểm(?:\s*/\s*hình\s+thức)?)(?:\*\*)?\s*:\s*(.+)$", re.IGNORECASE)),
        ("chair", re.compile(r"^(?:[-*•]\s*|\d+\.\s*)?(?:\*\*)?(?:chủ\s+trì(?:\s+cuộc\s+họp)?|chủ\s+tọa(?:\s+điều\s+hành)?)(?:\*\*)?\s*:\s*(.+)$", re.IGNORECASE)),
        ("secretary", re.compile(r"^(?:[-*•]\s*|\d+\.\s*)?(?:\*\*)?(?:thư\s+ký(?:\s+ghi\s+biên\s+bản)?)(?:\*\*)?\s*:\s*(.+)$", re.IGNORECASE)),
        ("attendees", re.compile(r"^(?:[-*•]\s*|\d+\.\s*)?(?:\*\*)?(?:thành\s+phần(?:\s+tham\s+dự)?)(?:\*\*)?\s*:\s*(.+)$", re.IGNORECASE)),
    ]
    for ln in sec1_lines:
        matched_field = False
        for key, pat in field_patterns:
            m = pat.match(ln)
            if m:
                val = re.sub(r"\*\*(.*?)\*\*", r"\1", m.group(1)).strip()
                if val:
                    meta[key] = val
                matched_field = True
                break
        if not matched_field:
            extra_sec1.append(ln)

    return {
        "meta": meta,
        "section_1_extra_lines": extra_sec1,
        "section_2_lines": sec2_lines,
        "section_3_lines": sec3_lines,
        "has_roman_structure": has_roman,
    }


def _strip_md_inline(text: str) -> str:
    return re.sub(r"\*\*(.*?)\*\*", r"\1", re.sub(r"^#+\s*", "", text)).strip()


# ===========================================================================
# BACKGROUND PIPELINE ORCHESTRATOR (ANTI-TIMEOUT ASYNC ARCHITECTURE)
# ===========================================================================
async def process_audio_pipeline(
    meeting_id: int,
    save_path_str: str,
    relative_url: str,
    file_size: int = 0,
    secretary_notes: str | None = None,
    template_text: str | None = None,
) -> None:
    """
    Tiến trình xử lý nền hoàn chỉnh cho file ghi âm dài (50-120 phút),
    được kích hoạt bởi FastAPI BackgroundTasks sau khi API đã trả HTTP 202 Accepted.
    Cập nhật liên tục PROGRESS_STORE ('transcribing' -> 'synthesizing' -> 'completed'/'failed')
    và lưu an toàn từng bước vào SQLite bằng session độc lập.
    """
    from app.core.database import async_session_maker
    from app.models.models import Meeting, MeetingStatus, Task, TaskStatus

    pipeline_start = time.perf_counter()
    logger.info(
        "🚀 [Background Pipeline] Khởi chạy xử lý ngầm cho meeting_id=%d (%d KB)",
        meeting_id,
        file_size // 1024,
    )

    update_progress(
        meeting_id,
        status="transcribing",
        progress_percent=6,
        current_step_detail="Đang bóc băng âm thanh (có thể mất 1-3 phút)...",
    )

    async with async_session_maker() as db:
        meeting = await db.get(Meeting, meeting_id)
        if meeting is None:
            logger.error("❌ [Background Pipeline] Không tìm thấy meeting_id=%d trong DB.", meeting_id)
            update_progress(
                meeting_id,
                status="failed",
                progress_percent=0,
                current_step_detail=f"Không tìm thấy cuộc họp ID={meeting_id}.",
            )
            return

        # BƯỚC 1: Bóc băng âm thanh (STT - Multi-chunk PyAV + Gemini / Local Whisper)
        try:
            transcription_result = await transcribe_audio(
                save_path_str,
                meeting_id=meeting_id,
            )
            raw_transcript = transcription_result.get("text", "").strip()
            real_transcript_len = len(_strip_timestamps_for_length_check(raw_transcript))
            if real_transcript_len < MIN_VALID_TRANSCRIPT_CHARS:
                raise ValueError(
                    f"Bản gỡ băng rỗng hoặc quá ngắn ({real_transcript_len} ký tự < {MIN_VALID_TRANSCRIPT_CHARS} ký tự). "
                    "Không phát hiện đủ nội dung tiếng Việt trong tệp âm thanh."
                )
            stt_engine = transcription_result.get("engine_used") or (
                "local" if "local" in str(transcription_result.get("engine", "")) else "gemini"
            )
        except Exception as stt_exc:
            err_msg = str(stt_exc)
            logger.error("❌ [Background Pipeline] Lỗi STT meeting_id=%d: %s\n%s", meeting_id, err_msg, traceback.format_exc())
            try:
                await db.refresh(meeting)
                saved_partial = PROGRESS_STORE.get(meeting_id, {}).get("partial_transcript", "")
                if saved_partial and not meeting.raw_transcript:
                    meeting.raw_transcript = saved_partial
                meeting.status = MeetingStatus.FAILED
                meeting.final_minutes = f"[PIPELINE FAILED] {err_msg}"
                await db.flush()
                await db.commit()
            except Exception:
                await db.rollback()
            update_progress(
                meeting_id,
                status="failed",
                progress_percent=0,
                current_step_detail=f"Lỗi bóc băng âm thanh: {err_msg}",
            )
            return

        # Lưu raw_transcript ngay lập tức vào SQLite
        try:
            meeting.raw_transcript = raw_transcript
            meeting.audio_file_url = relative_url
            await db.flush()
            await db.commit()
            logger.info("💾 [Background Pipeline] Đã lưu raw_transcript (%d ký tự) cho meeting %d", len(raw_transcript), meeting_id)
        except Exception as db_exc:
            await db.rollback()
            logger.warning("⚠️ [Background Pipeline] Lỗi lưu raw_transcript: %s", db_exc)

        # BƯỚC 2: Tổng hợp Biên bản & Trích xuất Nhiệm vụ (Fabric Sliding-Window Map-Reduce)
        update_progress(
            meeting_id,
            status="synthesizing",
            progress_percent=62,
            current_step_detail="Đang tổng hợp biên bản...",
            engine_used=stt_engine,
        )

        minutes_text = ""
        extracted_tasks_raw: list[dict[str, Any]] = []
        llm_engine = stt_engine

        try:
            llm_result = await generate_minutes_and_tasks(
                raw_transcript,
                meeting_id=meeting_id,
                template_text=template_text,
                secretary_notes=secretary_notes,
            )
            minutes_text = llm_result.get("minutes", "")
            extracted_tasks_raw = llm_result.get("tasks", [])
            llm_engine = llm_result.get("engine_used") or (
                "local" if "local" in str(llm_result.get("engine", "")) else "gemini"
            )
        except Exception as llm_exc:
            logger.error(
                "⚠️ [Background Pipeline] Lỗi tổng hợp LLM (%s). Kích hoạt Pure Extractive Fallback...\n%s",
                llm_exc,
                traceback.format_exc(),
            )
            chunks = _chunk_transcript(raw_transcript)
            summaries = [
                _clean_map_chunk_output(_extractive_chunk_summary(c, max_sentences=4), max_bullets=4, max_words=150)
                for c in chunks
            ]
            minutes_text = _format_fallback_minutes(summaries, raw_transcript, secretary_notes=secretary_notes)
            extracted_tasks_raw = _rule_based_task_extractor(raw_transcript)
            llm_engine = "local"

        engine_used = "local" if (stt_engine == "local" or llm_engine == "local") else "gemini"

        # Tự động chuẩn hóa tiêu đề nếu người dùng đặt tên tạm (vd: 'demo', 'test')
        resolved_title = infer_meeting_title_if_temporary(meeting.title, minutes_text, raw_transcript)

        # BƯỚC 3: Lưu biên bản + tasks & đánh dấu COMPLETED trong DB
        update_progress(
            meeting_id,
            status="synthesizing",
            progress_percent=96,
            current_step_detail="Đang lưu biên bản và danh sách công việc vào database...",
            engine_used=engine_used,
        )

        try:
            if resolved_title and resolved_title != meeting.title:
                logger.info("📝 [Background Pipeline] Chuẩn hóa tiêu đề tạm '%s' -> '%s'", meeting.title, resolved_title)
                meeting.title = resolved_title
            meeting.final_minutes = minutes_text
            meeting.status = MeetingStatus.COMPLETED
            await db.flush()
            await db.commit()
        except Exception as final_db_exc:
            await db.rollback()
            logger.error("❌ [Background Pipeline] Lỗi commit final_minutes: %s", final_db_exc, exc_info=True)

        saved_tasks = 0
        for task_data in extracted_tasks_raw:
            if not isinstance(task_data, dict) or not task_data.get("title"):
                continue
            try:
                t_title = str(task_data.get("title")).strip()
                t_desc = str(task_data.get("description") or "").strip()
                t_assignee = task_data.get("assignee_name") or task_data.get("assignee")
                t_due = task_data.get("due_date") or task_data.get("deadline")

                extras = []
                if t_assignee:
                    extras.append(f"Phụ trách: {t_assignee}")
                if t_due:
                    extras.append(f"Thời hạn: {t_due}")
                if extras:
                    extra_str = " | ".join(extras)
                    t_desc = f"[{extra_str}] {t_desc}" if t_desc else f"[{extra_str}]"

                db.add(
                    Task(
                        meeting_id=meeting_id,
                        assignee_id=None,
                        title=t_title,
                        description=t_desc or None,
                        status=TaskStatus.PENDING,
                        due_date=None,
                    )
                )
                saved_tasks += 1
            except Exception as t_exc:
                logger.warning("⚠️ Bỏ qua task không hợp lệ: %s", t_exc)

        if saved_tasks > 0:
            try:
                await db.flush()
                await db.commit()
            except Exception as t_commit_exc:
                await db.rollback()
                logger.error("❌ Lỗi commit tasks: %s", t_commit_exc)

        total_elapsed = time.perf_counter() - pipeline_start
        update_progress(
            meeting_id,
            status="completed",
            progress_percent=100,
            current_step_detail=f"Hoàn tất! Xử lý ngầm thành công trong {total_elapsed:.0f} giây.",
            engine_used=engine_used,
        )
        logger.info(
            "🎉 [Background Pipeline] Hoàn tất meeting_id=%d trong %.2fs | Biên bản: %d ký tự | Tasks: %d | Engine: %s",
            meeting_id,
            total_elapsed,
            len(minutes_text),
            saved_tasks,
            engine_used,
        )



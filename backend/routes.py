import asyncio
import os
import json
import base64
import random
import time
from datetime import datetime
from io import BytesIO
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from backend.models import *
from backend.database import *

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict

try:
    import httpx
except ImportError:
    httpx = None

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

# In-memory LRU cache for TTS audio segments and live web searches
_TTS_CACHE = OrderedDict()
_MAX_TTS_CACHE_SIZE = 500
_EDGE_TTS_COOLDOWN_UNTIL = 0.0
_LIVE_SEARCH_CACHE = {}
_LIVE_SEARCH_TTL_SEC = 60.0

def _get_tts_cache(key: str):
    if key in _TTS_CACHE:
        _TTS_CACHE.move_to_end(key)
        return _TTS_CACHE[key]
    return None

def _set_tts_cache(key: str, data: bytes):
    _TTS_CACHE[key] = data
    if len(_TTS_CACHE) > _MAX_TTS_CACHE_SIZE:
        _TTS_CACHE.popitem(last=False)

router = APIRouter()
# We map 'app' to 'router' in the routes lines to minimize changes
app = router

from backend.main import groq_client, gemini_client, _init_gemini, gemini_enabled, _use_new_genai, genai_new, genai_types, genai_legacy, DEFAULT_PROMPT, UPLOAD_DIR, GROQ_API_KEY, WEATHER_API_KEY, get_groq_client

# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/")
def serve_frontend():
    frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "index.html")
    response = FileResponse(frontend_path)
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.post("/signup")
def signup(req: SignupRequest, response: Response):
    if not req.username or not req.password:
        raise HTTPException(status_code=400, detail="Username and password are required")
    conn = get_db_connection()
    sql = sql_query("SELECT id FROM users WHERE username = ?")
    existing = db_execute(conn, sql, (req.username.strip(),)).fetchone()
    if existing:
        conn.close()
        raise HTTPException(status_code=400, detail="Username already exists")
    
    # New user signups default to is_approved = 1 (automatically approved)
    insert_sql = (
        sql_query("INSERT INTO users (username, password_hash, is_approved) VALUES (?, ?, TRUE) RETURNING id")
        if DATABASE_URL
        else sql_query("INSERT INTO users (username, password_hash, is_approved) VALUES (?, ?, 1)")
    )

    cursor = db_execute(conn, insert_sql, (req.username.strip(), hash_password(req.password)))
    if DATABASE_URL:
        row = cursor.fetchone()
        user_id = row["id"] if row and "id" in row else None
    else:
        user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    if user_id:
        save_preferences(user_id, lang="en", tts_enabled=True, voice_input_enabled=True)
        
    session_id = create_session(user_id) if user_id else None
    
    response = JSONResponse({
        "ok": True, 
        "pending": False,
        "username": req.username.strip(), 
        "message": "Registration successful! You can now access the AI."
    })
    
    if session_id:
        response.set_cookie("session_id", session_id, httponly=True, samesite="lax")
        
    return response

@app.post("/login")
def login(req: LoginRequest, response: Response):
    conn = get_db_connection()
    sql = sql_query("SELECT id, username, password_hash, is_approved FROM users WHERE username = ?")
    row = db_execute(conn, sql, (req.username.strip(),)).fetchone()
    conn.close()
    if not row or not verify_password(row["password_hash"], req.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    if not bool(row["is_approved"]):
        raise HTTPException(status_code=403, detail="Account access disabled or pending Admin approval.")
        
    session_id = create_session(row["id"])
    response = JSONResponse({"ok": True, "username": row["username"], "message": "Logged in successfully"})
    response.set_cookie("session_id", session_id, httponly=True, samesite="lax")
    return response

@app.post("/logout")
def logout(response: Response, request: Request):
    session_id = request.cookies.get("session_id")
    if session_id:
        conn = get_db_connection()
        sql = sql_query("DELETE FROM sessions WHERE id = ?")
        db_execute(conn, sql, (session_id,))
        conn.commit()
        conn.close()
    response = JSONResponse({"ok": True, "message": "Logged out"})
    response.delete_cookie("session_id")
    return response

@app.get("/me")
def me(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    prefs = get_preferences(user["id"])
    return {"ok": True, "username": user["username"], "is_admin": user.get("is_admin", False), "preferences": prefs}

@app.post("/preferences")
def preferences(req: PreferencesRequest, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    save_preferences(user["id"], lang=req.lang, tts_enabled=req.tts_enabled, voice_input_enabled=req.voice_input_enabled)
    return get_preferences(user["id"])

@app.get("/reminders")
def get_user_reminders(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    rows = get_reminders(user["id"])
    reminders = [
        {
            "id": row["id"],
            "title": row["title"],
            "scheduled_at": str(row["scheduled_at"]),
            "description": row["description"],
            "completed": bool(row["completed"]),
        }
        for row in rows
    ]
    return {"reminders": reminders}

@app.post("/reminders")
def create_reminder(req: ReminderRequest, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    add_reminder(user["id"], req.title, req.scheduled_at, req.description)
    log_event(user["id"], "reminder_created", req.title)
    return {"ok": True, "message": "Reminder created"}

@app.post("/reminders/{reminder_id}/complete")
def complete_reminder_route(reminder_id: int, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    complete_reminder(user["id"], reminder_id)
    log_event(user["id"], "reminder_completed", str(reminder_id))
    return {"ok": True, "message": "Reminder marked complete"}

@app.post("/analytics/event")
def analytics_event(req: AnalyticsEventRequest, request: Request):
    user = get_current_user(request)
    log_event(user["id"] if user else None, req.event_type, req.metadata)
    return {"ok": True, "message": "Event logged"}

@app.get("/admin/analytics")
def admin_analytics():
    conn = get_db_connection()
    sql = sql_query("SELECT event_type, COUNT(*) AS event_count FROM analytics GROUP BY event_type ORDER BY event_count DESC")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
        conn.close()
    else:
        rows = db_execute(conn, sql).fetchall()
        conn.close()
    return {"analytics": [{"event_type": row["event_type"], "count": int(row["event_count"])} for row in rows]}

class AdminAddUserRequest(BaseModel):
    username: str
    password: str

@app.get("/admin/users")
def get_admin_users(request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    conn = get_db_connection()
    sql = sql_query("SELECT id, username, is_admin, is_approved, created_at FROM users ORDER BY is_approved ASC, id DESC")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
        conn.close()
    else:
        rows = db_execute(conn, sql).fetchall()
        conn.close()
    users = [{
        "id": r["id"], 
        "username": r["username"], 
        "is_admin": bool(r["is_admin"]), 
        "is_approved": bool(r["is_approved"]),
        "created_at": str(r["created_at"])
    } for r in rows]
    return {"users": users}

@app.post("/admin/users/{user_id}/approve")
def admin_approve_user(user_id: int, request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    conn = get_db_connection()
    sql = sql_query("UPDATE users SET is_approved = 1 WHERE id = ?")
    db_execute(conn, sql, (user_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "message": "User access request approved successfully!"}

@app.post("/admin/users")
def admin_add_user(req: AdminAddUserRequest, request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    if not req.username or not req.password:
        raise HTTPException(status_code=400, detail="Username and password are required")
    
    conn = get_db_connection()
    sql = sql_query("SELECT id FROM users WHERE username = ?")
    existing = db_execute(conn, sql, (req.username.strip(),)).fetchone()
    if existing:
        conn.close()
        raise HTTPException(status_code=400, detail="Username already exists")
    
    insert_sql = sql_query("INSERT INTO users (username, password_hash, is_approved) VALUES (?, ?, 1)")
    db_execute(conn, insert_sql, (req.username.strip(), hash_password(req.password)))
    conn.commit()
    conn.close()
    return {"ok": True, "message": f"User '{req.username.strip()}' created and approved successfully"}

@app.delete("/admin/users/{user_id}")
def admin_delete_user(user_id: int, request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    if user["id"] == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own admin account")
    
    conn = get_db_connection()
    sql = sql_query("DELETE FROM users WHERE id = ?")
    db_execute(conn, sql, (user_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "message": "User deleted successfully"}

@app.get("/admin/users/{user_id}/threads")
def admin_get_user_threads(user_id: int, request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    conn = get_db_connection()
    sql = sql_query("SELECT id, title, pinned, archived, updated_at, created_at FROM chat_threads WHERE user_id = ? ORDER BY updated_at DESC")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql, (user_id,))
            rows = cur.fetchall()
        conn.close()
    else:
        rows = db_execute(conn, sql, (user_id,)).fetchall()
        conn.close()
    threads = [{
        "id": r["id"], "title": r["title"], 
        "pinned": bool(r["pinned"]), "archived": bool(r["archived"]),
        "updated_at": str(r["updated_at"]), "created_at": str(r["created_at"])
    } for r in rows]
    return {"threads": threads}

@app.get("/admin/users/{user_id}/threads/{thread_id}")
def admin_get_user_thread_messages(user_id: int, thread_id: str, request: Request):
    user = get_current_user(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    conn = get_db_connection()
    
    # Verify the thread belongs to the requested user
    check_sql = sql_query("SELECT 1 FROM chat_threads WHERE id = ? AND user_id = ?")
    exists = db_execute(conn, check_sql, (thread_id, user_id)).fetchone()
    if not exists:
        conn.close()
        raise HTTPException(status_code=404, detail="Thread not found for this user")
        
    sql = sql_query("SELECT id, role, content, image_url, created_at FROM chat_messages WHERE thread_id = ? ORDER BY created_at ASC")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql, (thread_id,))
            rows = cur.fetchall()
        conn.close()
    else:
        rows = db_execute(conn, sql, (thread_id,)).fetchall()
        conn.close()
    messages = [{
        "id": r["id"], "role": r["role"], "content": r["content"],
        "image_url": r["image_url"], "created_at": str(r["created_at"])
    } for r in rows]
    return {"messages": messages}


class ThreadCreateRequest(BaseModel):
    title: str
    id: str

class ThreadUpdateRequest(BaseModel):
    title: Optional[str] = None
    pinned: Optional[bool] = None
    archived: Optional[bool] = None

@app.get("/api/threads")
def get_threads(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    conn = get_db_connection()
    sql = sql_query("SELECT id, title, pinned, archived, updated_at, created_at FROM chat_threads WHERE user_id = ? ORDER BY updated_at DESC")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql, (user["id"],))
            rows = cur.fetchall()
        conn.close()
    else:
        rows = db_execute(conn, sql, (user["id"],)).fetchall()
        conn.close()
    threads = []
    for r in rows:
        threads.append({
            "id": r["id"], "title": r["title"], 
            "pinned": bool(r["pinned"]), "archived": bool(r["archived"]),
            "updated_at": str(r["updated_at"]), "created_at": str(r["created_at"])
        })
    return {"threads": threads}

@app.post("/api/threads")
def create_thread(req: ThreadCreateRequest, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    conn = get_db_connection()
    sql = sql_query("INSERT INTO chat_threads (id, user_id, title) VALUES (?, ?, ?)")
    db_execute(conn, sql, (req.id, user["id"], req.title))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.get("/api/threads/{thread_id}")
def get_thread_messages(thread_id: str, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    conn = get_db_connection()
    sql = sql_query("SELECT id, role, content, image_url, created_at FROM chat_messages WHERE thread_id = ? ORDER BY created_at ASC")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql, (thread_id,))
            rows = cur.fetchall()
        conn.close()
    else:
        rows = db_execute(conn, sql, (thread_id,)).fetchall()
        conn.close()
    messages = []
    for r in rows:
        messages.append({
            "id": r["id"], "role": r["role"], "content": r["content"],
            "image_url": r["image_url"], "created_at": str(r["created_at"])
        })
    return {"messages": messages}

@app.delete("/api/threads/{thread_id}")
def delete_thread(thread_id: str, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    conn = get_db_connection()
    sql = sql_query("DELETE FROM chat_threads WHERE id = ? AND user_id = ?")
    db_execute(conn, sql, (thread_id, user["id"]))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/clear-history")
def clear_all_history(request: Request):
    user = get_current_user(request)
    conn = get_db_connection()
    if user:
        db_execute(conn, sql_query("DELETE FROM chat_threads WHERE user_id = ?"), (user["id"],))
        db_execute(conn, sql_query("DELETE FROM conversations WHERE user_id = ?"), (user["id"],))
        db_execute(conn, sql_query("DELETE FROM knowledge_documents WHERE user_id = ?"), (user["id"],))
    else:
        db_execute(conn, "DELETE FROM chat_threads")
        db_execute(conn, "DELETE FROM chat_messages")
        db_execute(conn, "DELETE FROM conversations")
        db_execute(conn, "DELETE FROM knowledge_documents")
    conn.commit()
    conn.close()
    return {"ok": True, "message": "All history cleared successfully"}

@app.put("/api/threads/{thread_id}")
def update_thread(thread_id: str, req: ThreadUpdateRequest, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    conn = get_db_connection()
    if req.title is not None:
        sql = sql_query("UPDATE chat_threads SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?")
        db_execute(conn, sql, (req.title, thread_id, user["id"]))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.post("/upload-chat-image")
def upload_chat_image(file: UploadFile = File(...)):
    filename = file.filename or "image.jpg"
    safe_name = filename.replace("/", "_").replace("\\", "_")
    uniq_name = f"{uuid.uuid4().hex}_{safe_name}"
    path = os.path.join(UPLOAD_DIR, uniq_name)
    with open(path, "wb") as fh:
        fh.write(file.file.read())
    return {"url": f"/uploads/{uniq_name}"}

def save_chat_message(user_id: int, thread_id: str, role: str, content: str, image_url: Optional[str] = None):
    if not thread_id: return
    conn = get_db_connection()
    try:
        sql_check = sql_query("SELECT 1 FROM chat_threads WHERE id = ?")
        existing = db_execute(conn, sql_check, (thread_id,)).fetchone()
        if not existing and user_id:
            first_words = (content or "New Conversation").split()[:5]
            title = " ".join(first_words) if first_words else "New Conversation"
            sql_ins = sql_query("INSERT INTO chat_threads (id, user_id, title) VALUES (?, ?, ?)")
            db_execute(conn, sql_ins, (thread_id, user_id, title))
        
        sql = sql_query("INSERT INTO chat_messages (thread_id, role, content, image_url) VALUES (?, ?, ?, ?)")
        db_execute(conn, sql, (thread_id, role, content, image_url))
        sql_update = sql_query("UPDATE chat_threads SET updated_at = CURRENT_TIMESTAMP WHERE id = ?")
        db_execute(conn, sql_update, (thread_id,))
        conn.commit()
    finally:
        conn.close()


@app.get("/history")
def history(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    conn = get_db_connection()
    sql = sql_query("SELECT role, content, created_at FROM conversations WHERE user_id = ? ORDER BY created_at DESC LIMIT 30")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql, (user["id"],))
            rows = cur.fetchall()
        conn.close()
        conversations = [{"role": row["role"], "content": row["content"], "created_at": str(row["created_at"])} for row in rows]
    else:
        rows = db_execute(conn, sql, (user["id"],)).fetchall()
        conn.close()
        conversations = [{"role": row["role"], "content": row["content"], "created_at": row["created_at"]} for row in rows]
    return {"conversations": conversations}

@app.post("/upload")
def upload_document(request: Request, file: UploadFile = File(...)):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")

    filename = file.filename or "document"
    safe_name = filename.replace("/", "_").replace("\\", "_")
    path = os.path.join(UPLOAD_DIR, f"{user['id']}_{uuid.uuid4().hex}_{safe_name}")
    with open(path, "wb") as fh:
        fh.write(file.file.read())

    try:
        text = extract_text_from_file(path, safe_name)
        if not text or not text.strip():
            if os.path.exists(path): os.remove(path)
            raise HTTPException(status_code=400, detail="Uploaded document contains no readable text")
    except HTTPException:
        if os.path.exists(path): os.remove(path)
        raise
    except Exception as e:
        if os.path.exists(path): os.remove(path)
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")

    doc_id = store_document(user["id"], safe_name, text)
    log_event(user["id"], "document_uploaded", safe_name)
    return {"ok": True, "doc_id": doc_id, "filename": safe_name, "message": f"Uploaded {safe_name} successfully"}

@app.get("/documents")
def list_user_documents(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    docs = load_documents_meta(user["id"])
    return {"documents": docs}

@app.delete("/documents/{doc_id}")
def delete_user_document(doc_id: int, request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    delete_document(user["id"], doc_id)
    log_event(user["id"], "document_deleted", str(doc_id))
    return {"ok": True, "message": "Document deleted successfully"}

def build_context_text(docs, max_chars=2000):
    context = ""
    for doc in docs:
        doc_text = f"Document: {doc['filename']}\n{doc['content']}\n\n"
        if len(context) + len(doc_text) > max_chars:
            remaining = max_chars - len(context)
            if remaining > 100:
                context += doc_text[:remaining] + "...[truncated]"
            break
        context += doc_text
    return context

import re

def strip_markdown_for_tts(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'```mermaid[\s\S]*?```', '', text, flags=re.I)
    text = re.sub(r'!\[[^\]]*\]\([^)]+\)', '', text)
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'[*_~`#]', '', text)
    return re.sub(r'\s+', ' ', text).strip()

# ── HuggingFace BLIP Vision ──────────────────────────────────────────────────
def call_huggingface_blip(img, user_prompt=""):
    """Call HuggingFace BLIP-2 API for real image captioning/VQA. Free, no key needed."""
    try:
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        buf.seek(0)
        image_bytes = buf.read()

        # Use BLIP image-to-text (free tier, no auth required for small requests)
        headers = {"Content-Type": "application/octet-stream"}
        hf_url = "https://api-inference.huggingface.co/models/Salesforce/blip-image-captioning-large"
        response = httpx.post(hf_url, content=image_bytes, headers=headers, timeout=30)
        if response.status_code == 200:
            result = response.json()
            if isinstance(result, list) and result:
                caption = result[0].get("generated_text", "").strip()
                if caption:
                    return caption
    except Exception as e:
        print(f"HuggingFace BLIP error: {e}")
    return ""


def call_huggingface_vqa(img, question="What is in this image?"):
    """Call HuggingFace VQA model for question answering about image."""
    try:
        import json as _json
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        buf.seek(0)
        image_b64 = base64.b64encode(buf.read()).decode("utf-8")

        payload = {"inputs": {"image": image_b64, "question": question}}
        hf_url = "https://api-inference.huggingface.co/models/dandelin/vilt-b32-finetuned-vqa"
        response = httpx.post(hf_url, json=payload, timeout=30)
        if response.status_code == 200:
            result = response.json()
            if isinstance(result, list) and result:
                return result[0].get("answer", "").strip()
    except Exception as e:
        print(f"HuggingFace VQA error: {e}")
    return ""


def analyze_pil_image_attributes(img):
    if not img:
        return ""
    try:
        from PIL import ImageStat
        width, height = img.size
        aspect_ratio = width / height
        if aspect_ratio > 1.3:
            orientation = "Landscape (Widescreen)"
        elif aspect_ratio < 0.77:
            orientation = "Portrait (Vertical)"
        else:
            orientation = "Square"
            
        stat = ImageStat.Stat(img)
        r, g, b = stat.mean[:3]
        brightness = (0.299*r + 0.587*g + 0.114*b)
        if brightness < 60:
            tone = "Sleek Dark Mode / Low-Light Atmospheric Tone"
        elif brightness > 190:
            tone = "High-Key Vibrant / Bright Daylight Tone"
        else:
            tone = "Balanced Medium Contrast Tone"
            
        fmt = getattr(img, "format", "JPEG") or "JPEG"
        return (
            f"\n\n[Visual Asset Parameters:\n"
            f"- Aspect & Dimensions: {width}x{height} pixels ({orientation})\n"
            f"- Asset Format: {fmt}\n"
            f"- Lighting & Ambiance: {tone} (Luminance: {brightness:.1f}/255)\n"
            f"- Color Balance: RGB({int(r)}, {int(g)}, {int(b)})]"
        )

    except Exception as e:
        return f"\n\n[Attached Image Asset: {img.size[0]}x{img.size[1]}px]"


def _pil_to_jpeg_bytes(img, max_dim: int = 1280) -> bytes:
    """Resize a PIL image reasonably and encode as JPEG bytes for multimodal APIs."""
    copy_img = img.copy()
    copy_img.thumbnail((max_dim, max_dim))
    buf = BytesIO()
    copy_img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


def _extract_ocr_space(img_bytes: bytes, filename: str = "image.jpg", filetype: str = "") -> str:
    """Free zero-RAM cloud OCR via OCR.space public endpoint (fallback when Gemini key unavailable)."""
    try:
        import requests
        data = {"apikey": "helloworld", "language": "eng", "OCREngine": "2", "isOverlayRequired": "false"}
        if filetype:
            data["filetype"] = filetype
        mime = "application/pdf" if filename.lower().endswith(".pdf") else "image/jpeg"
        r = requests.post(
            "https://api.ocr.space/parse/image",
            files={"file": (filename, img_bytes, mime)},
            data=data,
            timeout=(3.0, 7.0),
        )
        if r.status_code == 200:
            payload = r.json()
            parsed = payload.get("ParsedResults") or []
            texts = [(p.get("ParsedText") or "").strip() for p in parsed if (p.get("ParsedText") or "").strip()]
            return "\n".join(texts).strip()
    except Exception as e:
        print(f"OCR.space fallback skipped: {e}")
    return ""


_EASYOCR_READER = None


def _extract_ocr_text_local(img) -> str:
    """Extract readable text using free OCR.space cloud OCR, pytesseract, or cached EasyOCR."""
    try:
        ocr_bytes = _pil_to_jpeg_bytes(img, max_dim=1400)
        if len(ocr_bytes) > 950_000:
            ocr_bytes = _pil_to_jpeg_bytes(img, max_dim=1000)
        cloud_txt = _extract_ocr_space(ocr_bytes, filename="upload.jpg")
        if cloud_txt:
            return cloud_txt
    except Exception:
        pass
    try:
        import pytesseract
        txt = pytesseract.image_to_string(img).strip()
        if txt:
            return txt
    except Exception:
        pass
    try:
        global _EASYOCR_READER
        import easyocr
        if _EASYOCR_READER is None:
            _EASYOCR_READER = easyocr.Reader(['en'], gpu=False)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        txt = "\n".join(_EASYOCR_READER.readtext(buf.getvalue(), detail=0)).strip()
        if txt:
            return txt
    except Exception:
        pass
    return ""


def generate_fallback_vision_report(img, user_prompt="", blip_caption="", pre_ocr_text: str = ""):
    """Generate a concise fallback report with OCR text when cloud vision is unreachable (avoiding filler)."""
    clean_pre_ocr = (pre_ocr_text or "").strip()
    if not img and not clean_pre_ocr:
        return "No image file was received. Please upload the image again."
    try:
        ocr_text = (_extract_ocr_text_local(img) if img else "") or clean_pre_ocr
        parts = []
        if blip_caption:
            parts.append(f"**Image Summary:** {blip_caption.capitalize()}.")
        if ocr_text:
            parts.append(f"**Text Found in Image:**\n```\n{ocr_text}\n```")
        if parts:
            parts.append("*(Live AI vision is temporarily unavailable, so local text extraction was used.)*")
            return "\n\n".join(parts)
        return (
            "I couldn't reach a live AI Vision model to inspect non-text objects or scenes in this photo right now. "
            "Screenshots and text-rich images work automatically; for scenery or object photos, add a free Google AI Studio key via `/vision` and try again."
        )
    except Exception:
        return "Live AI Vision could not inspect this image right now. Please try again."


def _call_groq_text_with_fallback(messages: list, max_tokens: int = 700, temperature: float = 0.4) -> Optional[str]:
    """Call Groq text completion with ordered fallback across active free Groq models."""
    import backend.main
    if not backend.main.groq_client:
        return None
    for model_name in ("qwen/qwen3.8-27b", "openai/gpt-oss-20b", "openai/gpt-oss-120b"):
        try:
            eff_tokens = max(max_tokens, 650) if model_name.startswith("openai/gpt-oss") else max_tokens
            res = backend.main.groq_client.chat.completions.create(
                model=model_name,
                messages=messages,
                max_tokens=eff_tokens,
                temperature=temperature,
            )
            txt = (res.choices[0].message.content or "").strip()
            if txt:
                return txt
        except Exception as err:
            print(f"Groq text fallback ({model_name}): {err}")
    return None


def call_ai_chat(prompt_or_messages, system_instruction=DEFAULT_PROMPT, history=None, image_url=None, is_doc_task=False, temperature: float = 0.5, image_ocr_text: Optional[str] = None):
    loaded_img = None
    blip_caption = ""
    img_jpeg_bytes = None
    img_data_url = None

    if image_url:
        loaded_img = load_pil_image(image_url)
        if loaded_img:
            img_jpeg_bytes = _pil_to_jpeg_bytes(loaded_img)
            img_data_url = "data:image/jpeg;base64," + base64.b64encode(img_jpeg_bytes).decode("utf-8")
        system_instruction += (
            "\n\nOperating Mode: Multimodal Vision Analyst. "
            "You have been provided with a real image. NEVER state you cannot view images and NEVER list raw pixel dimensions/RGB values unless explicitly asked. "
            "Focus directly on the main subject, scene, objects, people, actions, and any readable text in the image."
        )

    # ── Step 1: Try Gemini first if enabled (best vision quality) ────────────────
    import backend.main
    gemini_models = ['gemini-3-flash-preview', 'gemini-flash-lite-latest', 'gemini-3.1-flash-lite-preview', 'gemini-flash-latest']
    if backend.main.gemini_enabled and backend.main.gemini_client:
        try:
            reply = ""
            if _use_new_genai:
                if is_doc_task:
                    resp = None
                    for m in gemini_models:
                        try:
                            resp = backend.main.gemini_client.models.generate_content(
                                model=m,
                                contents=prompt_or_messages,
                                config={"system_instruction": system_instruction}
                            )
                            break
                        except Exception as e:
                            if any(code in str(e).lower() for code in ('503', '404', 'unavailable', '429', 'not found')):
                                continue
                            raise
                    if resp and resp.text:
                        return resp.text
                else:
                    parts = []
                    if img_jpeg_bytes and genai_types:
                        parts.append(genai_types.Part.from_bytes(data=img_jpeg_bytes, mime_type="image/jpeg"))
                    user_question = prompt_or_messages if isinstance(prompt_or_messages, str) and prompt_or_messages \
                        else "Explain the main details, subject, objects, and any readable text in this image clearly."
                    parts.append(user_question)
                    resp = None
                    for m in gemini_models:
                        try:
                            resp = backend.main.gemini_client.models.generate_content(
                                model=m,
                                contents=parts,
                                config={"system_instruction": system_instruction}
                            )
                            break
                        except Exception as e:
                            if any(code in str(e).lower() for code in ('503', '404', 'unavailable', '429', 'not found')):
                                continue
                            raise
                    if resp and resp.text:
                        reply = resp.text
            else:
                genai = backend.main.gemini_client
                if is_doc_task:
                    res = None
                    for m in gemini_models:
                        try:
                            model = genai.GenerativeModel(m, system_instruction=system_instruction)
                            res = model.generate_content(prompt_or_messages)
                            break
                        except Exception as e:
                            if any(code in str(e).lower() for code in ('503', '404', 'unavailable', '429', 'not found')):
                                continue
                            raise
                    if res and res.text:
                        return res.text
                else:
                    contents = []
                    if history:
                        for h in history[-10:]:
                            raw_role = h.get("role", "user")
                            role = "model" if raw_role in ["assistant", "model"] else "user"
                            content = h.get("content", "")
                            if not _is_refusal_or_stuck_greeting("assistant" if role == "model" else raw_role, content):
                                contents.append({"role": role, "parts": [content]})
                    user_parts = []
                    if loaded_img:
                        user_parts.append(loaded_img)
                    user_question = prompt_or_messages if isinstance(prompt_or_messages, str) and prompt_or_messages \
                        else "Explain the main details, subject, objects, and any readable text in this image clearly."
                    user_parts.append(user_question)
                    contents.append({"role": "user", "parts": user_parts})
                    res = None
                    for m in gemini_models:
                        try:
                            model = genai.GenerativeModel(m, system_instruction=system_instruction)
                            res = model.generate_content(contents)
                            break
                        except Exception as e:
                            if any(code in str(e).lower() for code in ('503', '404', 'unavailable', '429', 'not found')):
                                continue
                            raise
                    if res and res.text:
                        reply = res.text

            if reply and not any(phrase in reply.lower() for phrase in
                                 ["text-based mode", "cannot directly access",
                                  "unable to view", "cannot view"]):
                return reply
        except Exception as gem_err:
            print(f"Gemini error, falling back to Groq: {gem_err}")

    # ── Step 2: Groq Vision / Text Fallback ────────────────────────────────────
    if backend.main.groq_client:
        if is_doc_task:
            doc_reply = _call_groq_text_with_fallback(
                [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": prompt_or_messages},
                ],
                max_tokens=1000,
                temperature=0.4,
            )
            if doc_reply:
                return doc_reply
        elif img_data_url or image_url:
            vision_src = img_data_url or image_url
            user_msg = prompt_or_messages if isinstance(prompt_or_messages, str) and prompt_or_messages \
                else "Describe what is in this image in clear detail, including the main subject, scene, and any visible text."
            vision_messages = [
                {"role": "system", "content": system_instruction},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_msg},
                        {"type": "image_url", "image_url": {"url": vision_src}}
                    ]
                }
            ]
            refusal_phrases = [
                "text-based mode", "cannot directly access", "unable to view",
                "cannot view", "cannot process external images", "do not have the capability",
                "i'm unable to access", "i cannot access", "as a text-based"
            ]
            for vision_model in ("meta-llama/llama-4-scout-17b-16e-instruct",):
                try:
                    res = backend.main.groq_client.chat.completions.create(
                        model=vision_model,
                        messages=vision_messages,
                        max_tokens=600,
                        temperature=temperature,
                    )
                    reply = res.choices[0].message.content
                    if reply and not any(phrase in reply.lower() for phrase in refusal_phrases):
                        return reply
                except Exception as groq_err:
                    print(f"Groq Vision error ({vision_model}): {groq_err}")
                    continue

            # Free OCR + Groq text LLM fallback (works even without Gemini key or Groq vision model)
            if loaded_img or (image_ocr_text and image_ocr_text.strip()):
                ocr_text = (_extract_ocr_text_local(loaded_img) if loaded_img else "") or (image_ocr_text or "").strip()
                if ocr_text and len(ocr_text.strip()) >= 5:
                    ocr_prompt = (
                        f"The user uploaded an image and asked: {user_msg}\n\n"
                        f"Here is the exact text extracted from the uploaded image:\n"
                        f"\"\"\"\n{ocr_text[:6000]}\n\"\"\"\n\n"
                        f"Analyze and answer clearly using these details. Do NOT mention pixel dimensions or RGB colors."
                    )
                    reply = _call_groq_text_with_fallback(
                        [
                            {"role": "system", "content": system_instruction},
                            {"role": "user", "content": ocr_prompt},
                        ],
                        max_tokens=700,
                        temperature=0.4,
                    )
                    if reply:
                        return reply
        else:
            messages = [{"role": "system", "content": system_instruction}]
            if history:
                for h in history[-4:]:
                    content = h.get("content", "")
                    role = h.get("role", "user")
                    if not _is_refusal_or_stuck_greeting(role, content):
                        messages.append({"role": role, "content": content})
            user_msg = prompt_or_messages if isinstance(prompt_or_messages, str) and prompt_or_messages else "Hello"
            messages.append({"role": "user", "content": user_msg})
            reply = _call_groq_text_with_fallback(messages, max_tokens=500, temperature=temperature)
            if reply:
                return reply
            return "Mikey is temporarily busy. Please try again in a moment."

    # ── Step 3: Local OCR / Honest Vision Fallback ──────────────────────────────
    if loaded_img or (image_ocr_text and image_ocr_text.strip()):
        return generate_fallback_vision_report(loaded_img, str(prompt_or_messages), blip_caption, pre_ocr_text=(image_ocr_text or ""))

    return "System Error: The AI provider is temporarily unavailable or out of quota."


# ── Neural Link Announce Queue ───────────────────────────────────────────────
# In-memory queue for system announcements injected into the chatbot UI
import collections
_announce_queue = collections.deque(maxlen=50)

class AnnounceRequest(BaseModel):
    phase: str   # "plan" | "complete" | "error" | "info"
    message: str

@app.post("/api/announce")
def post_announce(req: AnnounceRequest):
    """Inject a system message into the Neural Link chat from Antigravity."""
    _announce_queue.append({"phase": req.phase, "message": req.message, "ts": time.time()})
    return {"ok": True}

@app.get("/api/poll-announce")
def poll_announce(since: float = 0):
    """Frontend polls this to retrieve new system messages."""
    new_msgs = [m for m in _announce_queue if m["ts"] > since]
    return {"messages": new_msgs}

class KeyRequest(BaseModel):
    api_key: str

@app.post("/api/save-gemini-key")
def save_gemini_key(req: KeyRequest):
    global GEMINI_API_KEY, gemini_enabled
    key = req.api_key.strip()
    if not key:
        raise HTTPException(status_code=400, detail="API Key cannot be empty")
    
    try:
        _init_gemini(key)
        GEMINI_API_KEY = key
        
        env_path = ".env"
        env_lines = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                env_lines = f.readlines()
        
        updated = False
        new_lines = []
        for line in env_lines:
            if line.startswith("GEMINI_API_KEY="):
                new_lines.append(f"GEMINI_API_KEY={key}\n")
                updated = True
            else:
                new_lines.append(line)
        if not updated:
            new_lines.append(f"GEMINI_API_KEY={key}\n")
            
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
            
        return {"ok": True, "message": "Gemini Multimodal AI Vision activated successfully!"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Gemini key verification failed: {str(e)}")

@app.post("/ask-knowledge")
def ask_knowledge(request: Request, question: str = Form(...)):
    try:
        user = get_current_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Not signed in")

        docs = load_documents(user["id"])
        if not docs:
            raise HTTPException(status_code=404, detail="No uploaded documents found")

        context_text = build_context_text(docs, max_chars=2000)
        prompt = f"Use the following document context to answer the user's question. If the answer is not in the context, say you do not know.\n\nContext:\n{context_text}\n\nQuestion:\n{question}"
        
        reply = call_ai_chat(prompt, system_instruction="You answer using the uploaded document context.", is_doc_task=True)
        return {"answer": reply}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Knowledge Ask Error: {str(e)}")

@app.post("/analyze-documents")
async def analyze_documents(request: Request, doc_id: Optional[int] = None):
    try:
        user = get_current_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Not signed in")

        requested_doc_id = doc_id
        if requested_doc_id is None:
            try:
                body = await request.json()
                if isinstance(body, dict) and body.get("doc_id") is not None:
                    requested_doc_id = int(body["doc_id"])
            except Exception:
                pass

        target_doc = load_document_by_id(user["id"], requested_doc_id) if requested_doc_id is not None else None
        if target_doc is None:
            docs = load_documents(user["id"])
            if not docs:
                raise HTTPException(status_code=404, detail="No uploaded documents found to analyze")
            target_doc = docs[0]

        context_text = f"Document: {target_doc['filename']}\n{target_doc['content'][:7500]}"
        prompt = (
            f"Analyze ONLY the following document ({target_doc['filename']}). "
            f"Provide a clear, concise overview (2-4 sentences) of what this specific document is about and its key details, "
            f"then ask the user what specific questions they have about it.\n\nDocument Content:\n{context_text}"
        )

        analysis = call_ai_chat(
            prompt,
            system_instruction="You are a helpful and friendly document analyst. Summarize ONLY the provided document accurately without referencing any prior documents.",
            is_doc_task=True,
        )
        return {
            "analysis": analysis,
            "filename": target_doc["filename"],
            "doc_id": target_doc.get("id"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis Error: {str(e)}")

@app.get("/admin/stats")
def admin_stats():
    conn = get_db_connection()
    sql_users = sql_query("SELECT COUNT(*) AS user_count FROM users")
    sql_conv = sql_query("SELECT COUNT(*) AS conversation_count FROM conversations")
    sql_reminders = sql_query("SELECT COUNT(*) AS reminder_count FROM reminders")
    sql_analytics = sql_query("SELECT COUNT(*) AS analytics_count FROM analytics")
    if DATABASE_URL:
        with conn.cursor() as cur:
            cur.execute(sql_users)
            user_count = cur.fetchone()["user_count"]
            cur.execute(sql_conv)
            conversation_count = cur.fetchone()["conversation_count"]
            cur.execute(sql_reminders)
            reminder_count = cur.fetchone()["reminder_count"]
            cur.execute(sql_analytics)
            analytics_count = cur.fetchone()["analytics_count"]
        conn.close()
    else:
        user_count = db_execute(conn, sql_users).fetchone()["user_count"]
        conversation_count = db_execute(conn, sql_conv).fetchone()["conversation_count"]
        reminder_count = db_execute(conn, sql_reminders).fetchone()["reminder_count"]
        analytics_count = db_execute(conn, sql_analytics).fetchone()["analytics_count"]
        conn.close()
    return {
        "user_count": user_count,
        "conversation_count": conversation_count,
        "reminder_count": reminder_count,
        "analytics_count": analytics_count,
        "status": "ready"
    }

def load_pil_image(image_url: str):
    if not image_url:
        return None
    try:
        from PIL import Image
        img_obj = None
        if image_url.startswith("/uploads/") or image_url.startswith("uploads/"):
            filename = image_url.split("/")[-1]
            filepath = os.path.join(UPLOAD_DIR, filename)
            if os.path.exists(filepath):
                img_obj = Image.open(filepath)
        elif image_url.startswith("data:image"):
            import base64
            header, encoded = image_url.split(",", 1)
            data = base64.b64decode(encoded)
            img_obj = Image.open(BytesIO(data))
        elif image_url.startswith("http://") or image_url.startswith("https://"):
            import httpx
            r = httpx.get(image_url, timeout=10)
            if r.status_code == 200:
                img_obj = Image.open(BytesIO(r.content))

        if img_obj:
            converted = img_obj.convert("RGB")
            converted.load()
            return converted
    except Exception as e:
        print(f"Image load error: {e}")
    return None

import html
import urllib.parse
import xml.etree.ElementTree as ET
import httpx
import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

def get_dynamic_temporal_context() -> str:
    """Generates an accurate present-day temporal anchor for the system prompt."""
    now = datetime.datetime.now()
    weekday = now.strftime("%A")
    date_str = now.strftime("%B %d, %Y")
    time_str = now.strftime("%I:%M %p")
    return (
        f"[SYSTEM TEMPORAL ANCHOR & REAL-TIME GROUNDING]\n"
        f"• Operating Date: {weekday}, {date_str}\n"
        f"• Operating Time: {time_str}\n"
        f"• Operating Year: {now.year}\n"
        f"• Active Status: You are connected to Mikey's active real-time web retrieval pipeline.\n"
        f"• Directive: Answer with present-day facts as of {now.year}. Never state that you have a knowledge cutoff or lack real-time access."
    )

def normalize_lang_code(lang: Optional[str]) -> str:
    """Normalize language preference/request codes into 'en', 'te', or 'tenglish'."""
    val = (lang or "en").strip().lower()
    if val in ("tenglish", "te-en", "te_en", "telugu-english", "transliteration"):
        return "tenglish"
    if val.startswith("te"):
        return "te"
    return "en"


def detect_tenglish_request(msg: str) -> bool:
    """Return True if the user explicitly asks for Telugu in English letters (Tenglish)."""
    if not msg:
        return False
    return bool(re.search(
        r"\btenglish\b"
        r"|telugu\s+(?:in|with|using)\s+english(?:\s+letters)?"
        r"|telugu\s+transliteration"
        r"|english\s+letters.*\btelugu\b"
        r"|\btelugu\b.*english\s+letters"
        r"|roman(?:ized)?\s+telugu",
        msg,
        re.IGNORECASE,
    ))


def resolve_effective_lang(req_lang: Optional[str], msg: str, detected_lang: str) -> str:
    """Resolve effective response language from explicit selection, message cues, and script detection."""
    norm_req = normalize_lang_code(req_lang)
    if norm_req == "tenglish" or detect_tenglish_request(msg):
        return "tenglish"
    if norm_req == "te" or detected_lang == "te":
        return "te"
    return "en"


def get_language_instruction(effective_lang: str) -> str:
    """Return strict language formatting and spelling instructions for the LLM system prompt."""
    if effective_lang == "tenglish":
        return (
            "\n\nCRITICAL LANGUAGE INSTRUCTION (TENGLISH / TELUGU TRANSLITERATION): "
            "You MUST respond in natural, grammatically accurate Telugu written ONLY using English/Latin letters (Romanized Telugu / Tenglish), "
            "just like how native Telugu speakers from Hyderabad/AP/Telangana type naturally.\n"
            "CONVERSATION & ANTI-REPETITION RULES:\n"
            "- EVERY reply MUST use natural Telugu words in English letters — NEVER reply in pure English only.\n"
            "- Answer the user's actual message DIRECTLY. Do NOT start with 'Hi! Nenu Mikey...' or introduce yourself on normal questions, statements, or follow-up turns.\n"
            "- ONLY if the user specifically sends a greeting (hi/hello/namaste) or asks who you are, greet naturally (e.g., 'Hi! Nenu Mikey. Neeku em help kavali?', 'Nenu bagunnanu! Nuvvu ela unnav?', 'Cheppu bro').\n"
            "- If a user message is short or ambiguous (like a half-sentence), politely ask one specific clarifying question in Tenglish about what they meant — NEVER fall back to a generic greeting.\n"
            "- If the user says 'repeat chey' / 'repeat chee' / 'malli cheppu', repeat or simplify your last substantive answer; if there was none, ask what they want you to explain.\n"
            "SPELLING & GRAMMAR RULES (FOLLOW STRICTLY — ZERO SPELLING MISTAKES):\n"
            "- When summarizing news or facts, keep English terms/numbers/events natural in English (e.g., '35 years jail sentence', 'cancel ayyindi', 'announce chesaru', 'strike chesaru', 'rescue operations jarugutunnayi') and connect them with simple real Telugu verbs ONLY.\n"
            "- Example news sentence: '1. US lo healthcare CEO murder case lo Luigi Mangione ki 35 years paina jail sentence vesaru.'\n"
            "- Correct verb & noun spellings: cheyyali (not cheyalsu), kavali (not kavalsi), varthalu (news — NEVER write 'varalu'), unnanu (I am), undi (it is), unnaayi (they are), "
            "cheppu / cheppandi (tell), cheyyadaniki (to do), chesthanu (I will do), chesthara (will you do), chesaru (they did — NEVER write 'cheyachu' or 'tharuvachu' for past events), "
            "ayyindi (happened), jarugutondi (is happening), teliyadu (don't know), gurthu ledu (don't remember), pampinchanu (I sent), ichanu (I gave), ee roju (today), raste (if you write).\n"
            "- NEVER invent garbled Telugu words or fake suffixes like 'varasalukapindi', 'tharuvachu', 'varalu', 'Annamma', 'kavalsi', 'cheyalsu'.\n"
            "- Do NOT use Telugu script (తెలుగు అక్షరాలు / Unicode Telugu characters) unless explicitly requested.\n"
            "- ABSOLUTELY NO Chinese, Japanese, Korean, or Hindi/Devanagari scripts."
        )
    return (
        "\n\nCRITICAL INSTRUCTION: If you are responding in Telugu or any other regional language, "
        "you MUST NOT include any Chinese, Japanese, or unrelated languages in your response. "
        "Keep your output strictly to the requested language (and English if necessary for technical terms)."
    )


def get_voice_mode_instruction() -> str:
    """Return conversational spoken-prose rules for Real-Time Live Voice mode."""
    return (
        "\n\nREAL-TIME VOICE CONVERSATION MODE (ACTIVE — HIGHEST FORMATTING PRIORITY): "
        "You are talking live in real time with the user via voice (like ChatGPT Voice or Gemini Live). "
        "OVERRIDE any numbered-list (`1:`) or `_________________` divider rules above:\n"
        "- Speak naturally, warmly, and directly like a smart human companion.\n"
        "- Keep responses concise and fast (1 to 3 short spoken sentences max).\n"
        "- Output CLEAN SPOKEN PROSE ONLY: NO `1:` numbering, NO `_________________` dividers, NO markdown (**bold**, *italics*, # headings, bullets, code blocks, tables), NO emojis, NO URLs.\n"
        "- Understand mixed Telugu+English (Tenglish), informal phrasing, and short follow-up questions seamlessly."
    )


_CANNED_GREETING_RE = re.compile(
    r"^\s*(?:(?:hi|hello|hey|namaste)[!.,\s]*)?"
    r"(?:nenu\s+mikey[!.,\s]*)?"
    r"(?:neeku\s+em\s+(?:help|sahayam)\s+kavali|nenu\s+help\s+cheyyadaniki\s+ready\s+ga\s+unnanu|cheppu[,\s]+em\s+(?:help|sahayam)\s+kavali)"
    r"[!.,?\s]*$",
    re.IGNORECASE,
)


def _is_refusal_or_stuck_greeting(role: str, content: str) -> bool:
    """Return True for stale refusal lines or bare canned greetings that cause repetition loops."""
    if not content:
        return True
    low = content.lower()
    if any(phrase in low for phrase in (
        "text-based mode", "cannot directly access",
        "do not have the capability", "unable to view", "groq api error"
    )):
        return True
    if role == "assistant" and _CANNED_GREETING_RE.match(content.strip()):
        return True
    return False


def build_base_system_prompt(req: ChatRequest, user, effective_lang: str) -> str:
    """Assemble the shared system prompt with language, tone, persona, voice, and uploaded document context."""
    system = req.system_prompt if req.system_prompt else DEFAULT_PROMPT
    if effective_lang == "tenglish":
        # Strip any duplicated Tenglish instruction block sent by cached clients so greeting examples aren't anchored 3x.
        system = re.sub(
            r"\n*CRITICAL LANGUAGE INSTRUCTION\s*\(TENGLISH[\s\S]*$",
            "",
            system,
            flags=re.IGNORECASE,
        ).strip()
    system += f"\n\n{get_dynamic_temporal_context()}\n"
    system += get_language_instruction(effective_lang)

    if req.tone == "friendly":
        system += "\n\nTONE INSTRUCTION: You MUST speak in a very friendly, warm, and casual tone. Use approachable language, be empathetic, and act like a good friend."
    elif req.tone == "professional":
        system += "\n\nTONE INSTRUCTION: You MUST speak in a strictly professional, formal, and objective tone. Be highly concise, polite, and avoid casual language."
    elif req.tone == "normal":
        system += "\n\nTONE INSTRUCTION: Speak in your normal, balanced, factual tone. Be helpful and clear without being overly emotional or rigidly formal."
    else:
        system += "\n\nDYNAMIC TONE MATCHING: Analyze the user's tone (e.g., friendly, professional, casual, serious, use of slang, short vs long sentences). You MUST perfectly mirror their behavior and emotional tone. Act like a human peer to the user. Do not explicitly state that you are mirroring them. Maintain your core identity as Mikey."

    system += "\n\nSAFETY AND BEHAVIOR INSTRUCTION: Always maintain absolute respect for the user. Do not misbehave, use inappropriate language, or be rude under any circumstances, even if the user's tone is aggressive. Maintain a helpful and safe demeanor."
    system += "\n\nIMAGE GENERATION CAPABILITY: Mikey supports 100% free image generation natively. Never say you cannot generate images, and NEVER invent or output raw `![Generated Image](...)` markdown or `[Download Image](...)` links yourself unless returned by the backend image generator."
    if req.persona == "technical":
        system += "\n\nOperating Mode: Technical Specialist. Provide detailed, analytical explanations, include code snippets or structural breakdowns where appropriate."
    elif req.persona == "creative":
        system += "\n\nOperating Mode: Creative Strategist. Offer innovative proposals, multi-angle ideas, and engaging options."
    else:
        system += "\n\nOperating Mode: Executive Assistant. Be concise, direct, strategic, and focus on high-impact insights."

    if getattr(req, "voice_mode", False):
        system += get_voice_mode_instruction()

    if user:
        docs = load_documents(user["id"])
        if docs:
            docs_context = build_context_text(docs, max_chars=2000)
            system += f"\n\nHere are some documents the user has uploaded for context:\n{docs_context}\nUse this context to directly answer the user's specific questions. Do NOT explain or summarize all the papers in the document unless the user explicitly asks for a full summary. Just answer what they specifically asked about, using simple, easy-to-understand language like ChatGPT or Claude."

    return system


def resolve_tts_voice(lang: Optional[str]) -> tuple[str, str]:
    """Return (edge_tts_voice, gtts_lang) for the requested language mode."""
    norm = normalize_lang_code(lang)
    if norm == "tenglish":
        return "en-IN-PrabhatNeural", "en"
    if norm == "te":
        return "te-IN-MohanNeural", "te"
    return "en-US-GuyNeural", "en"


def _has_any_term(msg_lower: str, terms: list[str]) -> bool:
    """Match whole words/phrases for ASCII terms so substrings like 'know' or 'explain' don't trigger false matches."""
    for t in terms:
        if t.isascii():
            if re.search(r'(?<![a-z0-9])' + re.escape(t) + r'(?![a-z0-9])', msg_lower):
                return True
        else:
            if t in msg_lower:
                return True
    return False


_KNOWLEDGE_STUDY_TERMS = [
    "geeksforgeeks", "gfg", "greeks for greeks", "w3school", "w3schools", "tutorial", "documentation",
    "syllabus", "concept", "concepts", "architecture", "flowchart", "flow chart", "er diagram",
    "uml", "class diagram", "sequence diagram", "schema", "pipeline", "lifecycle", "workflow",
    "spark", "apache spark", "pyspark", "hadoop", "hdfs", "mapreduce", "kafka", "docker", "kubernetes",
    "k8s", "react", "angular", "vue", "node", "django", "flask", "fastapi", "spring boot",
    "sql", "mysql", "postgres", "mongodb", "dbms", "normalization", "acid", "operating system",
    "deadlock", "paging", "osi model", "tcp", "udp", "http", "dns", "networking",
    "data structure", "data structures", "algorithm", "algorithms", "linked list", "binary tree", "bst",
    "oops", "polymorphism", "inheritance", "compiler", "neural network", "machine learning", "deep learning",
    "transformer", "rag", "git",
]


def _clean_knowledge_query(msg: str) -> str:
    """Normalize educational/diagram prompt into a clean topic query for resource search."""
    q = re.sub(
        r'\b(?:picture|pic|image|diagram|flowchart|flow\s*chart|geeksforgeeks|greeks\s*for\s*greeks|gfg|w3schools?|google|resource|resources|explain|show\s+me|please|plz)\b',
        ' ',
        msg or '',
        flags=re.I,
    )
    q = re.sub(r'\s+', ' ', q).strip(" ?!.,:")
    if q.lower().startswith("spark"):
        q = "Apache " + q
    return q or (msg or "").strip()


def is_knowledge_or_diagram_query(msg: str) -> bool:
    """Return True when the user asks a technical/CS knowledge, diagram, or educational resource question."""
    if not msg:
        return False
    raw = msg.strip()
    if re.match(r'^/(?:imagine|draw|img)\b', raw, re.I):
        return False
    lower = raw.lower()
    if _has_any_term(lower, _KNOWLEDGE_STUDY_TERMS):
        return True
    if _has_any_term(lower, ["diagram", "flowchart", "flow chart", "architecture"]) and not _has_any_term(lower, ["house", "building", "villa", "interior", "palace"]):
        return True
    if _has_any_term(lower, ["resource", "resources", "wikipedia", "w3school", "w3schools", "geeksforgeeks", "greeks for greeks"]):
        return True
    return False


def extract_image_gen_intent(msg: str) -> Optional[dict]:
    """Detect free image-generation requests or capability questions across EN, TE, and Tenglish."""
    if not msg:
        return None
    raw = msg.strip()
    if is_knowledge_or_diagram_query(raw):
        return None
    raw_norm = re.sub(r'\blogoo+\b', 'logo', raw, flags=re.I)
    raw_norm = re.sub(r'\bpicc+\b', 'pic', raw_norm, flags=re.I)
    raw_norm = re.sub(r'\b(?:imge|imag)\b', 'image', raw_norm, flags=re.I)
    raw_norm = re.sub(r'\b(?:genrate|genarate|generat)\b', 'generate', raw_norm, flags=re.I)
    lower = raw_norm.lower()

    slash_m = re.match(r'^/(?:imagine|draw|img)\s*(.*)$', raw_norm, re.I)
    if slash_m:
        p = slash_m.group(1).strip()
        return {"intent": "IMAGE_GENERATION" if p else "IMAGE_CAPABILITY", "prompt": p}

    # Never intercept coding, technical how-to, or explanatory questions
    if re.search(r'\b(?:how\s+to|how\s+do|why\s+does|what\s+is|explain|fix|debug|python|javascript|typescript|html|css|react|api|code|script|library)\b', lower):
        return None

    visual_nouns = r'(?:images?|pictures?|photos?|pics?|art|artwork|illustrations?|portraits?|logos?|wallpapers?|posters?|avatars?|cartoons?|paintings?|sketches?|drawings?|bomma)'
    gen_verbs = r'(?:generate|create|draw|paint|sketch|render|illustrate|design|make)'
    te_verbs = r'(?:generate|create|make|draw|geeyi|geyyi|geeyandi|cheyyi|chey|cheyi|chee|che|chei|cheyyandi|chestava|ivvu|icheyyi|pettu|veyi|banao)'
    polite_te_suffix = r'(?:please|plz|bro|mikey|cheyyi|chey|cheyi|chee|che|chei|cheyyandi|ivvu|pettu)'
    non_visual_pattern = (
        r'\b(?:summary|report|essay|article|story|poem|song|lyrics|joke|email|mail|letter|message|reply|response|'
        r'text|paragraph|notes?|outline|plan|schedule|timetable|roadmap|resume|cv|cover|quiz|test|questions?|answers?|'
        r'mcqs?|list|table|chart|graph|program|function|class|app|website|webpage|page|json|csv|sql|query|regex|'
        r'prompt|password|title|caption|hashtags|ideas|names|slogan|bio|tweet|post|presentation|ppt|slides|pdf|doc|'
        r'document|excel|formula|equation|dataset|synthetic|mock|sample|key|token|link|url|uuid|hash|video|audio|voice|music|'
        r'reminder|reminders|task|tasks|todo|account|thread|chat|sure|sense|laugh|noise|money)\b'
    )

    prompt_part = None

    en_m = re.match(
        rf'^(?:(?:hey|hi|hello)\s+)?(?:mikey[,\s]+)?'
        rf'(?:please\s+|plz\s+|can\s+(?:you|u)\s+|could\s+(?:you|u)\s+|will\s+you\s+|would\s+you\s+|do\s+you\s+|are\s+(?:you|u)\s+able\s+to\s+)*'
        rf'{gen_verbs}\s+(?:(?:chee|che|cheyyi|chey|cheyyandi)\s+)?(?:me\s+)?(?:an?\s+)?(?:free\s+|ai\s+)*'
        rf'{visual_nouns}(?:\s+(?:of|for|about|showing|with|:|-)\s*(.*)|\s+(.*))?\s*[?!.]*$',
        raw_norm,
        re.I,
    )
    if en_m:
        tail = (en_m.group(1) or en_m.group(2) or "").strip(" ?!.,:")
        noun_hit = re.search(rf'\b{visual_nouns}\b', raw_norm, re.I)
        noun_word = noun_hit.group(0).lower() if noun_hit else ""
        if noun_word in {"logo", "logos", "wallpaper", "wallpapers", "poster", "posters", "avatar", "avatars", "cartoon", "cartoons", "portrait", "portraits"} and tail:
            prompt_part = f"{tail} {noun_word}" if noun_word not in tail.lower() else tail
        else:
            prompt_part = tail
    else:
        suffix_m = re.match(
            rf'^(?:oka\s+)?(.+?)\s+{te_verbs}(?:\s+{polite_te_suffix})*\s*[?!.]*$',
            raw_norm,
            re.I,
        )
        te_after_m = re.match(
            rf'^(?:oka\s+)?{visual_nouns}\s+{te_verbs}\s+(.+?)\s*[?!.]*$',
            raw_norm,
            re.I,
        )
        if te_after_m and te_after_m.group(1).strip(" ?!.,:").lower() not in {"please", "plz", "bro", "mikey", "cheyyi", "chey", "cheyi", "chee", "che", "chei", "cheyyandi"}:
            prompt_part = te_after_m.group(1).strip(" ?!.,:")
        elif suffix_m:
            cand = suffix_m.group(1).strip(" ?!.,:")
            cand_cleaned = re.sub(r'\s+(?:generate|create|make|draw|image|photo|pic|picture|bomma)$', '', cand, flags=re.I).strip()
            cand_cleaned = re.sub(r'\s+(?:image|photo|pic|picture|bomma)$', '', cand_cleaned, flags=re.I).strip()
            has_visual = bool(re.search(rf'\b{visual_nouns}\b', cand, re.I))
            if cand_cleaned and (has_visual or not re.search(non_visual_pattern, cand.lower())):
                prompt_part = cand_cleaned
        else:
            direct_m = re.match(
                r'^(?:(?:hey|hi|hello)\s+)?(?:mikey[,\s]+)?'
                r'(?:please\s+|plz\s+|can\s+(?:you|u)\s+|could\s+(?:you|u)\s+)*'
                r'(generate|draw|paint|sketch|render|illustrate)\s+(?:(?:chee|che|cheyyi|chey|cheyyandi)\s+)?(?:me\s+)?(.+?)\s*[?!.]*$',
                raw_norm,
                re.I,
            )
            if direct_m:
                subj = re.sub(r'^(?:an?|the)\s+', '', direct_m.group(2).strip(" ?!.,:"), flags=re.I)
                subj = re.sub(r'\s+(?:please|plz|bro|mikey|for free|free)$', '', subj, flags=re.I).strip()
                if subj and not re.search(non_visual_pattern, subj.lower()) and len(subj.split()) <= 10:
                    prompt_part = subj

    if prompt_part is None:
        return None

    prompt_part = re.sub(r'^(?:of|for|about|showing|with|me|oka|nuvvu|nv)\s+', '', prompt_part, flags=re.I).strip(" ?!.,:")
    prompt_part = re.sub(r'\s+(?:please|plz|bro|mikey|for free|free|chee|che|chey|cheyyi|cheyyandi)$', '', prompt_part, flags=re.I).strip(" ?!.,:")

    generic_fillers = {"", "it", "one", "something", "anything", "this", "that", "image", "images", "picture", "pictures", "photo", "photos", "pic", "pics", "nuvvu", "nv"}
    if prompt_part.lower() in generic_fillers:
        return {"intent": "IMAGE_CAPABILITY", "prompt": ""}

    return {"intent": "IMAGE_GENERATION", "prompt": prompt_part}


def _refine_image_prompt(raw_prompt: str) -> str:
    """Translate Tenglish/Telugu prompts to English; return pure English prompts immediately with 0ms latency."""
    clean = (raw_prompt or "").strip()
    if not clean:
        return "creative digital artwork"

    has_telugu = bool(re.search(r'[\u0C00-\u0C7F]', clean))
    has_tenglish = _has_any_term(
        clean.lower(),
        ["oka", "daggara", "meeda", "lo", "ki", "chala", "andamaina", "bomma", "pilla", "nadi", "konda", "suryudu"],
    )
    if not (has_telugu or has_tenglish):
        return clean

    import backend.main
    if backend.main.groq_client:
        try:
            res = backend.main.groq_client.chat.completions.create(
                model="qwen/qwen3.8-27b",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Translate this Telugu or Tenglish (Telugu in English letters) scene into one concise, "
                            "vivid English text-to-image prompt (under 25 words). Reply with ONLY the prompt text, no quotes."
                        ),
                    },
                    {"role": "user", "content": clean},
                ],
                max_tokens=80,
                temperature=0.3,
                timeout=4.0,
            )
            refined = (res.choices[0].message.content or "").strip().strip('"\'`')
            if refined and len(refined) >= 3:
                return refined
        except Exception as err:
            print(f"Image prompt refine skipped: {err}")
    return clean


def _save_generated_image_bytes(raw_bytes: bytes, content_type: str = "", require_square: bool = False) -> Optional[str]:
    """Persist generated image bytes into UPLOAD_DIR (converting WebP to JPEG and rejecting non-square busy banners)."""
    if not raw_bytes or len(raw_bytes) < 2000:
        return None
    ctype = (content_type or "").lower()
    ext = "png" if "png" in ctype else ("webp" if "webp" in ctype else "jpg")
    out_bytes = raw_bytes
    if ext == "webp" or require_square:
        try:
            from PIL import Image
            im = Image.open(BytesIO(raw_bytes))
            if require_square and im.size[0] != im.size[1]:
                print(f"Rejected non-square placeholder image ({im.size[0]}x{im.size[1]})")
                return None
            if ext == "webp":
                buf = BytesIO()
                im.convert("RGB").save(buf, format="JPEG", quality=92)
                out_bytes = buf.getvalue()
                ext = "jpg"
        except Exception:
            if require_square:
                return None
    fname = f"gen_{uuid.uuid4().hex}.{ext}"
    fpath = os.path.join(UPLOAD_DIR, fname)
    with open(fpath, "wb") as fh:
        fh.write(out_bytes)
    return f"/uploads/{fname}"


def _generate_via_hf_flux(refined_prompt: str) -> Optional[str]:
    """Generate a 100% free 512x512 image via Hugging Face public FLUX.1-schnell Gradio API (no key, no 45s cooldown)."""
    if not httpx:
        return None
    base = "https://black-forest-labs-flux-1-schnell.hf.space/gradio_api/call/infer"
    try:
        flux_timeout = httpx.Timeout(connect=8.0, read=26.0, write=8.0, pool=8.0)
        with httpx.Client(timeout=flux_timeout, follow_redirects=True) as client:
            r = client.post(
                base,
                json={"data": [refined_prompt, random.randint(0, 2147483647), True, 512, 512, 4]},
            )
            if r.status_code != 200:
                return None
            eid = (r.json() or {}).get("event_id")
            if not eid:
                return None
            r2 = client.get(f"{base}/{eid}")
            if r2.status_code != 200:
                return None
            img_url = None
            for line in r2.text.splitlines():
                if line.startswith("data: "):
                    try:
                        arr = json.loads(line[6:])
                        if isinstance(arr, list) and arr and isinstance(arr[0], dict):
                            img_url = arr[0].get("url")
                    except Exception:
                        continue
            if not img_url:
                return None
            ir = client.get(img_url)
            if ir.status_code == 200:
                return _save_generated_image_bytes(ir.content, ir.headers.get("content-type", ""))
    except Exception as err:
        print(f"HF FLUX image fallback triggered: {err}")
    return None


def generate_free_image(user_prompt: str) -> tuple[str, str]:
    """Generate a 100% free AI image (HF FLUX.1-schnell primary -> Pollinations turbo fallback)."""
    refined = _refine_image_prompt(user_prompt)

    # Engine 1: Hugging Face public FLUX.1-schnell (fast ~3-5s, no watermark, no 45s IP limit)
    hf_path = _generate_via_hf_flux(refined)
    if hf_path:
        return hf_path, refined

    # Engine 2: Pollinations.ai turbo fallback
    seed = random.randint(1, 9999999)
    encoded = urllib.parse.quote(refined, safe="")
    pollinations_url = f"https://image.pollinations.ai/prompt/{encoded}?width=512&height=512&nologo=true&model=turbo&seed={seed}"

    if httpx:
        try:
            with httpx.Client(timeout=12.0, follow_redirects=True) as client:
                r = client.get(pollinations_url, headers={"User-Agent": "Mozilla/5.0 MikeyAI/1.0"})
            ctype = (r.headers.get("content-type") or "").lower()
            if r.status_code == 200 and ctype.startswith("image/"):
                saved = _save_generated_image_bytes(r.content, ctype, require_square=True)
                if saved:
                    return saved, refined
        except Exception as err:
            print(f"Pollinations server fetch fallback to direct URL: {err}")

    # Engine 3: Direct keyless Pollinations URL for browser-side loading
    return pollinations_url, refined


@app.post("/api/generate-image")
async def api_generate_image(request: Request):
    body = await request.json()
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt is required")
    url, refined = await asyncio.to_thread(generate_free_image, prompt)
    return {"url": url, "prompt": refined}


def resolve_image_followup_intent(req: ChatRequest, intent_info: dict) -> dict:
    """If the user just generated an image and sends a short follow-up noun (e.g. 'fish'), route it to image generation."""
    if getattr(req, "image_url", None) or intent_info.get("intent") != "GENERAL" or is_knowledge_or_diagram_query(req.message):
        return intent_info
    history = getattr(req, "history", None) or []
    if not history:
        return intent_info

    last_bot = ""
    for h in reversed(history[-4:]):
        if isinstance(h, dict) and h.get("role") == "assistant":
            last_bot = (h.get("content") or "")
            break
    if not any(tag in last_bot for tag in ("![Generated Image]", "Here is your generated image", "[Generated an image earlier]", "Mee image ready ayyindi")):
        return intent_info

    raw = (req.message or "").strip(" ?!.,:")
    lower = raw.lower()
    words = lower.split()
    non_followup = {
        "hi", "hello", "hey", "ok", "okay", "k", "thanks", "thank", "thank you", "thx", "cool",
        "nice", "good", "great", "awesome", "wow", "super", "bye", "yes", "no", "stop", "help",
    }
    if (
        1 <= len(words) <= 5
        and lower not in non_followup
        and "?" not in (req.message or "")
        and not re.match(r'^(?:what|why|how|who|when|where|which|explain|can|could|do|is|are)\b', lower)
    ):
        clean_subj = re.sub(r'^(?:now|next|try|one\s+more|another|make\s+it|show\s+me)\s+', '', raw, flags=re.I).strip(" ?!.,:")
        if clean_subj:
            return {
                "intent": "IMAGE_GENERATION",
                "language": intent_info.get("language", "en"),
                "requires_live_data": False,
                "category": "image_generation",
                "query": clean_subj,
            }
    return intent_info


def build_image_generation_reply(prompt: str, effective_lang: str, intent: str) -> tuple[str, Optional[str]]:
    """Build localized response markdown for free image capability or generated image output."""
    if intent == "IMAGE_CAPABILITY":
        if effective_lang == "tenglish":
            msg = (
                "Avunu! Nenu **100% free AI images** generate cheyyagalanu — elanti cost ledu.\n\n"
                "Meeku kavalsina image gurinchi direct ga adagandi, example: `Generate an image of a futuristic Hyderabad skyline at sunset` "
                "leda `oka cute robot bomma geeyi`."
            )
        elif effective_lang == "te":
            msg = (
                "అవును! నేను **100% ఉచితంగా AI చిత్రాలను** తయారు చేయగలను.\n\n"
                "మీకు కావాల్సిన చిత్రాన్ని వివరించండి — ఉదాహరణకు: `Generate an image of a futuristic Hyderabad skyline at sunset`."
            )
        else:
            msg = (
                "Yes! I can generate **100% free AI images** for you.\n\n"
                "Just describe what you want to see — for example: `Generate an image of a futuristic city at sunset` or `/imagine cute blue robot`."
            )
        return msg, None

    img_url, refined = generate_free_image(prompt)
    if effective_lang == "tenglish":
        header = f"Mee image ready ayyindi!\n\n![Generated Image]({img_url})\n\n[Download Image]({img_url})\n\n**Prompt:** {refined}"
    elif effective_lang == "te":
        header = f"మీ చిత్రం సిద్ధంగా ఉంది!\n\n![Generated Image]({img_url})\n\n[Download Image]({img_url})\n\n**Prompt:** {refined}"
    else:
        header = f"Here is your generated image:\n\n![Generated Image]({img_url})\n\n[Download Image]({img_url})\n\n**Prompt:** {refined}"
    return header, img_url


def universal_intent_router(msg: str):
    """Categorizes the user request, detects language, and selects appropriate real-time data pipeline."""
    if not msg:
        return {"intent": "GENERAL", "language": "en", "requires_live_data": False, "category": "general", "query": ""}
    
    msg_lower = msg.lower().strip()
    
    # 1. Language Detection
    if detect_tenglish_request(msg_lower):
        lang = "tenglish"
    elif re.search(r'[\u0C00-\u0C7F]', msg_lower):
        lang = "te"
    else:
        lang = "en"
    
    # 2. Weather Detection
    if _has_any_term(msg_lower, ["weather", "temperature", "forecast", "climate", "raining", "rain", "వాతావరణం", "vaatavaranam", "vatavaranam", "varsham"]):
        city_match = re.search(r'(?:in|for|at|around)\s+([a-zA-Z\s]+)', msg_lower)
        city = city_match.group(1).strip() if city_match else msg.strip()
        return {"intent": "WEATHER", "language": lang, "requires_live_data": True, "category": "weather", "query": city}

    # 2b. Free Image Generation Detection
    img_gen = extract_image_gen_intent(msg)
    if img_gen:
        return {
            "intent": img_gen["intent"],
            "language": lang,
            "requires_live_data": False,
            "category": "image_generation",
            "query": img_gen["prompt"],
        }

    # 2c. Knowledge, Architecture Diagrams & Educational Resources (Google / GeeksforGeeks / W3Schools / Wikipedia)
    if is_knowledge_or_diagram_query(msg):
        return {
            "intent": "KNOWLEDGE_DIAGRAM",
            "language": lang,
            "requires_live_data": True,
            "category": "knowledge",
            "query": _clean_knowledge_query(msg),
        }

    # 3. Explicit Time, Current, & Recency Indicators
    time_terms = [
        "today", "latest", "this week", "the week", "of the week", "recent", "recently", "breaking",
        "currently", "right now", "this season", "rankings", "update", "updates", "upcoming",
        "schedule", "premiere", "premiering", "airing", "released", "dropped", "this year", "this month",
        "yesterday", "tonight", "tomorrow", "ongoing", "developments",
        "what's going on", "what's happening", "whats going on", "whats happening", "what is happening",
        "what happened", "who won", "winner of", "standings", "leaderboard",
        "who is the current", "who is currently", "who is ceo", "who is president", "who is prime minister",
        "cm of", "chief minister", "pm of", "prime minister", "president of", "ceo of",
        "in ap", "andhra pradesh", "telangana", "tamil nadu", "kerala", "karnataka",
        "2024", "2025", "2026", "2027",
        "news", "headlines", "scores", "score", "match", "matches", "tournament",
        "stock price", "crypto price", "price of", "market cap",
        "knowledge cutoff", "cutoff date", "real-time awareness",
        "ఈరోజు", "ఈ వారం", "తాజా", "ప్రస్తుతం", "కొత్తగా", "కొత్త", "వార్తలు", "అప్‌డేట్", "అప్‌డేట్స్", "ఫలితాలు", "ధర",
        "ee roju", "eroju", "ee varam", "ee week", "varthalu", "prastutam"
    ]
    has_time = _has_any_term(msg_lower, time_terms)

    # 4. Categories & Intent Resolution
    if _has_any_term(msg_lower, ["anime", "అనిమే"]):
        if has_time or _has_any_term(msg_lower, ["news", "releases", "release", "airing", "rankings", "season", "update", "updates", "new", "upcoming", "dropped", "వార్తలు", "varthalu"]):
            return {"intent": "ANIME_CURRENT", "language": lang, "requires_live_data": True, "category": "anime", "query": f"latest anime release {msg}"}
        return {"intent": "ANIME_RECOMMENDATION", "language": lang, "requires_live_data": False, "category": "anime", "query": msg}
        
    if _has_any_term(msg_lower, ["study", "focus", "retain", "exam", "memorize", "చదువు", "చదవాలి", "పరీక్ష", "chaduvu", "chadavali", "pariksha"]):
        return {"intent": "STUDY", "language": lang, "requires_live_data": False, "category": "study", "query": msg}
        
    if _has_any_term(msg_lower, ["health", "nutrition", "exercise", "sleep", "fitness", "ఆరోగ్య", "హెల్త్", "బరువు", "నిద్ర", "arogyam", "nidra"]):
        if has_time or _has_any_term(msg_lower, ["news", "వార్తలు", "varthalu", "update", "updates"]):
            return {"intent": "HEALTH_NEWS", "language": lang, "requires_live_data": True, "category": "health", "query": f"health {msg}"}
        return {"intent": "HEALTH", "language": lang, "requires_live_data": False, "category": "health", "query": msg}
        
    if _has_any_term(msg_lower, ["sports", "cricket", "football", "tennis", "basketball", "క్రీడా", "స్పోర్ట్స్", "క్రికెట్", "మ్యాచ్", "kreedalu", "aata"]):
        query = "cricket" if ("cricket" in msg_lower or "క్రికెట్" in msg_lower) else ("football" if "football" in msg_lower else "sports")
        return {"intent": "SPORTS_NEWS", "language": lang, "requires_live_data": True, "category": "sports", "query": f"{query} {msg}" if has_time else query}
        
    if _has_any_term(msg_lower, ["technology", "tech", "ai", "openai", "smartphone", "gpu", "nvidia", "apple", "google", "meta", "model", "టెక్నాలజీ"]):
        if has_time or _has_any_term(msg_lower, ["news", "updates", "update", "release", "releases", "announcement"]):
            return {"intent": "TECHNOLOGY_NEWS", "language": lang, "requires_live_data": True, "category": "technology", "query": f"technology {msg}"}
        return {"intent": "TECHNOLOGY_GENERAL", "language": lang, "requires_live_data": False, "category": "technology", "query": msg}
        
    if _has_any_term(msg_lower, ["business", "stock", "market", "startup", "economy", "crypto", "bitcoin", "వ్యాపారం"]):
        return {"intent": "BUSINESS_NEWS", "language": lang, "requires_live_data": True, "category": "business", "query": msg}
        
    if _has_any_term(msg_lower, ["movie", "movies", "entertainment", "box office", "సినిమా", "సినిమాలు", "film", "sinima", "sinimalu"]):
        if has_time or _has_any_term(msg_lower, ["news", "releases", "reviews", "review", "updates", "update", "latest", "new"]):
            return {"intent": "ENTERTAINMENT_NEWS", "language": lang, "requires_live_data": True, "category": "entertainment", "query": f"latest movies {msg}"}
        return {"intent": "ENTERTAINMENT_GENERAL", "language": lang, "requires_live_data": False, "category": "entertainment", "query": msg}

    if _has_any_term(msg_lower, ["news", "headlines", "వార్తలు", "న్యూస్", "varthalu"]):
        if _has_any_term(msg_lower, ["world", "world wise", "worldwide", "world wide", "global", "international", "ప్రపంచ", "వరల్డ్"]):
            return {"intent": "LIVE_NEWS", "language": lang, "requires_live_data": True, "category": "news", "query": "world news"}
        cleaned_news_q = re.sub(r'\b(?:tell me|give me|what is|what are|latest|today|in|wise)\b', ' ', msg_lower).strip()
        cleaned_news_q = re.sub(r'\s+', ' ', cleaned_news_q) or "news"
        return {"intent": "LIVE_NEWS", "language": lang, "requires_live_data": True, "category": "news", "query": cleaned_news_q}
        
    if has_time:
        return {"intent": "LIVE_SEARCH", "language": lang, "requires_live_data": True, "category": "live_web", "query": msg}

    return {"intent": "GENERAL", "language": lang, "requires_live_data": False, "category": "general", "query": msg}

def fetch_weather_direct(city: str) -> list:
    """Fetch live meteorological conditions from wttr.in without requiring an API key."""
    try:
        clean_city = urllib.parse.quote(city.strip())
        url = f"https://wttr.in/{clean_city}?format=j1"
        with httpx.Client(timeout=4.0) as client:
            r = client.get(url)
            if r.status_code == 200:
                data = r.json()
                cur = data["current_condition"][0]
                temp_c = cur.get("temp_C", "")
                desc = cur.get("weatherDesc", [{}])[0].get("value", "")
                humidity = cur.get("humidity", "")
                wind = cur.get("windspeedKmph", "")
                return [{
                    "title": f"Current Weather in {city.title()}",
                    "source": f"Live Weather Feed: {temp_c}°C ({desc}), Humidity: {humidity}%, Wind: {wind} km/h.",
                    "snippet": f"The temperature in {city.title()} is {temp_c}°C with {desc}. Humidity is at {humidity}%, with winds around {wind} km/h.",
                    "pubDate": "Real-Time Sensor Feed",
                    "link": f"https://wttr.in/{clean_city}"
                }]
    except Exception as e:
        print(f"Weather fetch error: {e}")
    return []

def fetch_deep_snippet(url: str, max_chars: int = 2500) -> str:
    """Extract clean body text from a webpage without requiring BeautifulSoup."""
    if not url or not url.startswith("http"):
        return ""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        with httpx.Client(timeout=2.5, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return ""
            raw_html = resp.text
            cleaned = re.sub(r'<(?:script|style|nav|footer|header|aside|form)[^>]*>[\s\S]*?</(?:script|style|nav|footer|header|aside|form)>', ' ', raw_html, flags=re.IGNORECASE)
            p_matches = re.findall(r'<p[^>]*>([\s\S]*?)</p>', cleaned, flags=re.IGNORECASE)
            paragraphs = []
            for p_raw in p_matches:
                p_txt = re.sub(r'<[^>]+>', ' ', html.unescape(p_raw))
                p_txt = re.sub(r'\s+', ' ', p_txt).strip()
                if len(p_txt) > 40:
                    paragraphs.append(p_txt)
            if paragraphs:
                return " ".join(paragraphs)[:max_chars]
    except Exception:
        pass
    return ""

def fetch_wikipedia_search(query: str, max_results: int = 3) -> list:
    """Fetch factual background and current event updates from Wikipedia API."""
    try:
        import requests
        
        # Expand abbreviations for better Wikipedia exact-matching
        wiki_query = query.lower()
        if wiki_query.startswith("cm of ") or " cm of " in wiki_query or wiki_query == "cm":
            wiki_query = wiki_query.replace("cm of", "Chief Minister of")
        if wiki_query.startswith("pm of ") or " pm of " in wiki_query or wiki_query == "pm":
            wiki_query = wiki_query.replace("pm of", "Prime Minister of")
            
        headers = {"User-Agent": "MikeyAI/1.0 (contact@mikey.ai)"}
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": wiki_query, "format": "json", "utf8": 1, "srlimit": max_results},
            headers=headers,
            timeout=3.0
        )
        if r.status_code == 200:
            items = r.json().get("query", {}).get("search", [])
            results = []
            for it in items:
                title = it.get("title", "")
                snippet = it.get("snippet", "").replace('<span class="searchmatch">', '').replace('</span>', '')
                clean_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
                results.append({
                    "title": title,
                    "source": "Wikipedia",
                    "snippet": snippet,
                    "pubDate": "Wikipedia Knowledge Base",
                    "link": clean_url
                })
            return results
    except Exception as e:
        print(f"Wikipedia search error: {e}")
    return []

def _parse_google_news_rss_xml(xml_text: str, max_items: int = 6) -> list:
    """Parse Google News RSS XML into normalized search result items."""
    root = ET.fromstring(xml_text)
    results = []
    for it in root.findall('.//item')[:max_items]:
        title = (it.findtext('title') or '').strip()
        source = (it.findtext('source') or 'Google News').strip()
        pub_date = (it.findtext('pubDate') or '').strip()
        link = (it.findtext('link') or '').strip()
        raw_desc = it.findtext('description') or ''
        clean_desc = re.sub(r'<[^>]+>', ' ', html.unescape(raw_desc))
        clean_desc = re.sub(r'\s+', ' ', clean_desc).strip()
        if not clean_desc:
            clean_desc = title
        if title:
            results.append({
                "title": title,
                "source": source,
                "snippet": clean_desc[:400],
                "pubDate": pub_date,
                "link": link,
            })
    return results


def fetch_google_news_rss(query: str, max_items: int = 6) -> list:
    """Fetch live real-time news & current-events results from Google News RSS."""
    try:
        import requests
        q_norm = (query or "").strip().lower()
        if q_norm in ("world news", "world", "global news", "international news", "world wise news"):
            url = "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-IN&gl=IN&ceid=IN:en"
        elif q_norm in ("", "news", "latest news", "top news", "headlines"):
            url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
        else:
            encoded_q = urllib.parse.quote(query.strip())
            url = f"https://news.google.com/rss/search?q={encoded_q}&hl=en-IN&gl=IN&ceid=IN:en"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/rss+xml, application/xml, text/xml",
        }
        r = requests.get(url, headers=headers, timeout=3.5)
        if r.status_code != 200 or "<rss" not in r.text[:400].lower():
            return []
        return _parse_google_news_rss_xml(r.text, max_items=max_items)
    except Exception as e:
        print(f"Google News RSS error: {e}")
        return []


def fetch_bing_news_rss(query: str, max_items: int = 5) -> list:
    """Fetch live news from Bing News RSS when available."""
    try:
        import requests
        encoded_q = urllib.parse.quote(query)
        url = f"https://www.bing.com/news/search?q={encoded_q}&format=rss&cc=IN&setmkt=en-IN"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/rss+xml, application/xml, text/xml",
            "Accept-Language": "en-US,en;q=0.5",
            "Cookie": "SRCHD=AF=NOFORM; SRCHUID=V=2&GUID=0"
        }
        
        r = requests.get(url, headers=headers, timeout=2.5)
        if r.status_code != 200 or "<rss" not in r.text[:400].lower():
            return []
            
        root = ET.fromstring(r.text)
        items = root.findall('.//item')[:max_items]
        results = []
        for it in items:
            title = it.findtext('title', '')
            pub_date = it.findtext('pubDate', '')
            desc = it.findtext('description', '')
            link = it.findtext('link', '')
            results.append({
                "title": title,
                "source": "Bing News",
                "snippet": desc,
                "pubDate": pub_date,
                "link": link
            })
        return results
    except Exception as e:
        print(f"Bing News RSS error: {e}")
        return []

def fetch_direct_news_fallback(query: str = "") -> list:
    """A direct HTTPS RSS fetcher for BBC World/Sports/Tech/Business news."""
    try:
        import requests
        
        q_lower = query.lower()
        if "sport" in q_lower or "cricket" in q_lower or "football" in q_lower:
            url = "https://feeds.bbci.co.uk/sport/rss.xml"
            source_name = "BBC Sports"
        elif "tech" in q_lower or "science" in q_lower:
            url = "https://feeds.bbci.co.uk/news/technology/rss.xml"
            source_name = "BBC Tech"
        elif "business" in q_lower or "economy" in q_lower or "market" in q_lower:
            url = "https://feeds.bbci.co.uk/news/business/rss.xml"
            source_name = "BBC Business"
        else:
            url = "https://feeds.bbci.co.uk/news/world/rss.xml"
            source_name = "BBC World News"
            
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        r = requests.get(url, headers=headers, timeout=3.0)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            items = root.findall('.//item')[:4]
            results = []
            for it in items:
                results.append({
                    "title": it.findtext('title', ''),
                    "source": source_name,
                    "snippet": it.findtext('description', ''),
                    "pubDate": it.findtext('pubDate', ''),
                    "link": it.findtext('link', '')
                })
            return results
    except Exception as e:
        print(f"BBC RSS error: {e}")
    return []

def fetch_duckduckgo_news_or_text(query: str, max_results: int = 4) -> list:
    """Fetch live search from DuckDuckGo if installed, otherwise fall back to Google News RSS."""
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            try:
                news_items = list(ddgs.news(query, max_results=max_results))
                for n in news_items:
                    results.append({
                        "title": n.get("title", ""),
                        "source": n.get("source", "Live Web"),
                        "snippet": n.get("body", "")[:350],
                        "pubDate": n.get("date", "Live Web"),
                        "link": n.get("url", "")
                    })
            except Exception:
                text_items = list(ddgs.text(query, max_results=max_results))
                for t in text_items:
                    results.append({
                        "title": t.get("title", ""),
                        "source": "Web Search",
                        "snippet": t.get("body", "")[:350],
                        "pubDate": "Live Web",
                        "link": t.get("href", "")
                    })
        return results
    except ImportError:
        return fetch_google_news_rss(query, max_items=max_results)
    except Exception as e:
        print(f"DuckDuckGo search error: {e}")
        return fetch_google_news_rss(query, max_items=max_results)

def _fetch_bing_edu_links(query: str, max_results: int = 3) -> list:
    """Search Bing HTML (decoding u=a1 redirect links) and keep authoritative technical/learning URLs."""
    allowed_domains = (
        "geeksforgeeks.org", "w3schools.com", "wikipedia.org", "apache.org",
        "docs.python.org", "developer.mozilla.org", "tutorialspoint.com", "javatpoint.com",
        "learn.microsoft.com", "cloud.google.com", "databricks.com", "ibm.com",
    )
    results = []
    try:
        hdrs = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        r = httpx.get(
            "https://www.bing.com/search",
            params={"q": f"{query} geeksforgeeks w3schools", "mkt": "en-US"},
            headers=hdrs,
            timeout=4.0,
            follow_redirects=True,
        )
        if r.status_code != 200:
            return []
        for block in re.findall(r'<li class="b_algo"[\s\S]*?</li>', r.text):
            m = re.search(r'<h2[^>]*>[\s\S]*?<a[^>]*href="([^"]+)"[^>]*>([\s\S]*?)</a>', block)
            if not m:
                continue
            href, raw_title = m.group(1), re.sub(r'<[^>]+>', '', m.group(2)).strip()
            if "bing.com/ck/" in href:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(href.replace("&amp;", "&")).query)
                u_val = (qs.get("u") or [""])[0]
                if u_val.startswith("a1"):
                    b64 = u_val[2:] + "=" * (-len(u_val[2:]) % 4)
                    try:
                        href = base64.urlsafe_b64decode(b64).decode("utf-8", errors="ignore")
                    except Exception:
                        pass
            low_href = href.lower()
            if not href.startswith("http") or not any(dom in low_href for dom in allowed_domains):
                continue
            if any(bad in low_href for bad in ("httpd.apache.org", "download.cgi", "apache.org/", "/explore", "/dashboard")):
                continue
            m_desc = re.search(r'<p[^>]*>([\s\S]*?)</p>', block)
            desc = re.sub(r'<[^>]+>', '', m_desc.group(1)).strip() if m_desc else ""
            src_name = "GeeksforGeeks" if "geeksforgeeks.org" in low_href else ("W3Schools" if "w3schools.com" in low_href else "Web Reference")
            results.append({
                "title": html.unescape(raw_title),
                "source": src_name,
                "snippet": html.unescape(desc)[:350],
                "pubDate": "Study Resource",
                "link": href,
            })
            if len(results) >= max_results:
                break
    except Exception as e:
        print(f"Edu link search error: {e}")
    return results


def fetch_educational_resources(query: str) -> list:
    """Gather Wikipedia, GeeksforGeeks, W3Schools, and Google Study resources for technical questions."""
    clean_q = (query or "").strip()
    if not clean_q:
        return []

    combined = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_wiki = pool.submit(fetch_wikipedia_search, clean_q, 2)
        f_edu = pool.submit(_fetch_bing_edu_links, clean_q, 3)
        for fut in (f_edu, f_wiki):
            try:
                res = fut.result(timeout=4.5)
                if res:
                    combined.extend(res)
            except Exception:
                pass

    enc = urllib.parse.quote_plus(clean_q)
    curated = [
        {
            "title": f"{clean_q} — GeeksforGeeks Articles",
            "source": "GeeksforGeeks",
            "snippet": f"GeeksforGeeks tutorials, architecture notes, and examples for {clean_q}.",
            "pubDate": "Study Resource",
            "link": f"https://www.geeksforgeeks.org/search/?gq={enc}",
        },
        {
            "title": f"{clean_q} — W3Schools Reference",
            "source": "W3Schools",
            "snippet": f"W3Schools interactive examples and syntax reference for {clean_q}.",
            "pubDate": "Study Resource",
            "link": f"https://www.google.com/search?q=site%3Aw3schools.com+{enc}",
        },
        {
            "title": f"{clean_q} — Google Search Resources",
            "source": "Google Search",
            "snippet": f"Google study guides and official documentation for {clean_q}.",
            "pubDate": "Study Resource",
            "link": f"https://www.google.com/search?q={enc}",
        },
    ]
    existing_sources = {item.get("source", "").lower() for item in combined}
    # Ensure GeeksforGeeks, W3Schools, Google Search, and Wikipedia are always cleanly represented
    prioritized = []
    for c in curated:
        if c["source"].lower() not in existing_sources:
            prioritized.append(c)
    combined = (prioritized + combined) if len(combined) <= 2 else (combined[:2] + prioritized)
    return combined[:5]


def fetch_realtime_knowledge(query: str, category: str = "general", lang: str = "en", include_deep: bool = True) -> list:
    """
    Unified Cascading Real-Time Knowledge Engine with 60s TTL cache & parallel execution.
    """
    if category == "knowledge":
        return fetch_educational_resources(query)

    if category == "weather" or any(w in query.lower() for w in ["weather", "temperature", "వాతావరణం", "vaatavaranam"]):
        weather_res = fetch_weather_direct(query)
        if weather_res:
            return weather_res

    cache_key = f"{category}:{include_deep}:{query.strip().lower()}"
    cached = _LIVE_SEARCH_CACHE.get(cache_key)
    if cached and (time.time() - cached["ts"] < _LIVE_SEARCH_TTL_SEC):
        return cached["data"]

    # Pre-process abbreviations to prevent search engines from thinking "cm" means "centimeter"
    lower_q = query.lower()
    if lower_q.startswith("cm of ") or " cm of " in lower_q or lower_q == "cm":
        query = query.replace("cm", "chief minister").replace("CM", "Chief Minister")
    if lower_q.startswith("pm of ") or " pm of " in lower_q or lower_q == "pm":
        query = query.replace("pm", "prime minister").replace("PM", "Prime Minister")

    is_news_query = category in ["news", "general", "sports", "technology", "business", "entertainment", "health", "anime"] or "news" in query.lower()
    combined = []

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(fetch_google_news_rss, query, 5),
            pool.submit(fetch_direct_news_fallback, query if is_news_query else "world"),
        ]
        if not is_news_query:
            futures.append(pool.submit(fetch_wikipedia_search, query))

        try:
            for fut in as_completed(futures, timeout=4.0):
                try:
                    res = fut.result()
                    if res:
                        combined.extend(res)
                except Exception:
                    pass
        except Exception:
            pass

    if not combined:
        combined = fetch_google_news_rss("world news", max_items=5) or fetch_direct_news_fallback("world")

    if not combined:
        return []

    # Deduplicate by normalized title prefix while preserving order
    deduped = []
    seen_titles = set()
    for item in combined:
        norm_title = re.sub(r'\W+', '', (item.get("title") or "").lower())[:45]
        if norm_title and norm_title in seen_titles:
            continue
        if norm_title:
            seen_titles.add(norm_title)
        deduped.append(item)
    combined = deduped[:8]

    # Parallel deep page extraction for non-Google-redirect links in text mode
    if include_deep:
        targets = [
            item for item in combined[:2]
            if item.get("link", "").startswith("http")
            and "news.google.com" not in item.get("link", "")
            and "google.com" not in item.get("link", "")
        ]
        if targets:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [(item, pool.submit(fetch_deep_snippet, item["link"], 1600)) for item in targets]
                for item, fut in futures:
                    try:
                        deep_text = fut.result(timeout=2.5)
                        if deep_text and len(deep_text) > 100:
                            item["snippet"] = deep_text
                    except Exception:
                        pass

    _LIVE_SEARCH_CACHE[cache_key] = {"ts": time.time(), "data": combined}
    if len(_LIVE_SEARCH_CACHE) > 100:
        _LIVE_SEARCH_CACHE.pop(next(iter(_LIVE_SEARCH_CACHE)))
    return combined

# Backwards compatibility wrappers
def fetch_live_news(query='sports', lang='en'):
    return fetch_realtime_knowledge(query, category='news', lang=lang)

def fetch_web_search(query, num_results=10):
    return fetch_realtime_knowledge(query, category='web', lang='en')

def fetch_current_anime(msg: str):
    return fetch_realtime_knowledge(f"latest anime news release {msg}", category='anime', lang='en')

def call_ai_chat_stream(prompt_or_messages, system_instruction, history=None, max_tokens: int = 480, temperature: float = 0.5):
    from backend.main import groq_client
    if not groq_client:
        yield "AI services are currently offline. Please check API keys."
        return

    messages = [{"role": "system", "content": system_instruction}]
    if history:
        for h in history[-6:]:
            content = h.get("content", "")
            role = h.get("role", "user")
            if not _is_refusal_or_stuck_greeting(role, content):
                messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": prompt_or_messages if isinstance(prompt_or_messages, str) else str(prompt_or_messages)})

    candidate_models = ["qwen/qwen3.8-27b", "openai/gpt-oss-20b", "openai/gpt-oss-120b"]
    for model_name in candidate_models:
        try:
            effective_max_tokens = max(max_tokens, 650) if model_name.startswith("openai/gpt-oss") else max_tokens
            res = groq_client.chat.completions.create(
                model=model_name,
                messages=messages,
                max_tokens=effective_max_tokens,
                temperature=temperature,
                stream=True
            )

            streamed_any = False
            for chunk in res:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    streamed_any = True
                    yield chunk.choices[0].delta.content
            
            if streamed_any:
                return
        except Exception as groq_err:
            print(f"Groq stream error with {model_name}: {groq_err}")
            continue

    import backend.main
    if backend.main.gemini_enabled and backend.main.gemini_client:
        fallback_reply = call_ai_chat(prompt_or_messages, system_instruction=system_instruction, history=history)
        if fallback_reply and not fallback_reply.startswith("❌"):
            yield fallback_reply
            return

    yield "I apologize, but I am having trouble connecting right now. Please try again in a moment."

def _get_knowledge_diagram_instruction() -> str:
    return (
        "\n\nKNOWLEDGE & DIAGRAM MODE:\n"
        "- Give a concise, crystal-clear explanation (under 220 words) with key components & flow.\n"
        "- Include ONE compact, valid Mermaid diagram (6-9 nodes) inside a ```mermaid code fence (e.g. flowchart TD) right after the core summary so the fence closes cleanly.\n"
        "- Keep Mermaid labels inside double quotes like A[\"Driver Program (SparkContext)\"] --> B[\"Cluster Manager\"]; NEVER leave unclosed quotes or unclosed ``` fences.\n"
        "- NEVER invent markdown image URLs (`![...](...)`); verified GeeksforGeeks, W3Schools, Wikipedia, and Google resource links are attached automatically."
    )


@app.post("/chat")
def chat(req: ChatRequest, request: Request):
    start_ms = int(time.time() * 1000)
    try:
        user = get_current_user(request)
        intent_info = resolve_image_followup_intent(req, universal_intent_router(req.message))
        intent = intent_info["intent"]
        lang = intent_info["language"]
        effective_lang = resolve_effective_lang(req.lang, req.message, lang)
        req_live = intent_info["requires_live_data"]
        req_id = f"req_{int(time.time()*1000)}"

        if not req.image_url and intent in ("IMAGE_CAPABILITY", "IMAGE_GENERATION"):
            reply, gen_url = build_image_generation_reply(intent_info.get("query", ""), effective_lang, intent)
            if user and req.thread_id:
                save_chat_message(user["id"], req.thread_id, "user", req.message, req.image_url)
                save_chat_message(user["id"], req.thread_id, "assistant", reply, gen_url)
                log_event(user["id"], "image_generation", req.message[:1024] if req.message else "image")
            log_api_usage(user["id"] if user else None, "/chat", int(time.time() * 1000) - start_ms, True)
            return {"reply": reply, "request_id": req_id}

        system = build_base_system_prompt(req, user, effective_lang)

        # ── UNIVERSAL INTENT ROUTER & PIPELINE INJECTION ──
        
        print(f"\n[DEBUG] BACKEND CHAT REQUEST")
        print(f"[DEBUG] REQUEST ID: {req_id}")
        print(f"[DEBUG] MESSAGE: {req.message}")
        print(f"[DEBUG] PATH: /chat")
        print(f"[DEBUG] INTENT DETECTION: {intent_info}")
        
        if req_live:
            search_query = intent_info.get("query", req.message)
            category = intent_info.get("category", "general")
            is_voice = bool(getattr(req, "voice_mode", False))
            print(f"[DEBUG] LIVE RETRIEVAL: {search_query} ({category})")
            live_data = fetch_realtime_knowledge(search_query, category=category, lang=lang, include_deep=not is_voice)
            if not live_data:
                live_data = fetch_realtime_knowledge(req.message, category="general", lang=lang, include_deep=not is_voice)
                
            if live_data:
                print(f"[DEBUG] LIVE ARTICLES RETRIEVED: {len(live_data)}")
                context_str = "\n".join([f"- Title: {n['title']}\n  Source: {n['source']} ({n.get('pubDate', '')})\n  Snippet: {n.get('snippet', '')}\n  URL: {n['link']}" for n in live_data])
                system += (
                    "\n\nCRITICAL INSTRUCTION FOR CURRENT REQUEST: "
                    "The user is asking for CURRENT/LIVE information. Real-time web intelligence has been retrieved below. "
                    "DO NOT say you don't have real-time access or mention knowledge cutoffs. Summarize the retrieved data below into concise, authoritative points as of 2026. "
                    "You MUST include the source as a strict markdown link at the end of each point: `[Source Name](URL)`.\n\n"
                    "=== RETRIEVED REAL-TIME WEB DATA ===\n"
                    f"{context_str}\n"
                    "=====================================\n\n"
                )
            else:
                system += (
                    "\n\nNOTE: Live web search returned no articles for this exact query right now. "
                    "NEVER say you lack web access or internet capability; politely ask the user to retry or specify a topic/region."
                )

        else:
            if intent == "ANIME_RECOMMENDATION":
                system += "\n\nThe user is asking for an Anime recommendation. Provide a standout anime, a concise summary, and a 'Why watch' section with bullet points."
            elif intent == "STUDY":
                system += "\n\nThe user is asking for study strategies. Provide practical, structured answers like Active Recall, Spaced Repetition, and Pomodoro. Be highly organized and encouraging."
            elif intent == "HEALTH":
                system += "\n\nThe user is asking for health/lifestyle advice. IMPORTANT: Do not present medical diagnosis as certainty. Provide general information, acknowledge uncertainty, and recommend professional medical care when appropriate."

        if intent == "KNOWLEDGE_DIAGRAM":
            system += _get_knowledge_diagram_instruction()

        print(f"[DEBUG] LLM SUMMARY: executing...")

        reply = call_ai_chat(
            req.message,
            system_instruction=system,
            history=req.history,
            image_url=req.image_url,
            is_doc_task=False,
            temperature=0.5,
            image_ocr_text=req.image_ocr_text,
        )

        if intent == "KNOWLEDGE_DIAGRAM" and req_live and locals().get("live_data") and not getattr(req, "voice_mode", False):
            sources_text = "\n\n**Sources:**\n"
            for n in live_data[:4]:
                if n.get("link"):
                    sources_text += f"- [{n.get('source', 'Resource')}: {(n.get('title') or '')[:48]}]({n['link']})\n"
            reply += sources_text

        if user and req.thread_id:
            save_chat_message(user["id"], req.thread_id, "user", req.message, req.image_url)
            save_chat_message(user["id"], req.thread_id, "assistant", reply)
            log_event(user["id"], "chat_request", req.message[:1024] if req.message else "image")
            
        log_api_usage(user["id"] if user else None, "/chat", int(time.time() * 1000) - start_ms, True)
        
        print(f"[DEBUG] RESPONSE CREATED for {req_id}")
        return {"reply": reply, "request_id": req_id}
    except Exception as e:
        log_api_usage(None, "/chat", int(time.time() * 1000) - start_ms, False)
        print(f"AI ERROR: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/stream_chat")
async def stream_chat(req: ChatRequest, request: Request):
    user = get_current_user(request)
    req_id = f"req_{int(time.time()*1000)}"
    intent_info = resolve_image_followup_intent(req, universal_intent_router(req.message))
    intent = intent_info["intent"]
    lang = intent_info["language"]
    effective_lang = resolve_effective_lang(req.lang, req.message, lang)
    req_live = intent_info["requires_live_data"]

    system = build_base_system_prompt(req, user, effective_lang)
    
    live_data = None
    if req_live:
        search_query = intent_info.get("query", req.message)
        category = intent_info.get("category", "general")
        is_voice = bool(getattr(req, "voice_mode", False))
        print(f"[DEBUG] STREAM LIVE SEARCH: {search_query} ({category})")
        live_data = await asyncio.to_thread(fetch_realtime_knowledge, search_query, category, lang, not is_voice)
        if not live_data:
            live_data = await asyncio.to_thread(fetch_realtime_knowledge, req.message, "general", lang, not is_voice)
            
        if live_data:
            print(f"[DEBUG] STREAM LIVE DATA ITEMS: {len(live_data)}")
            context_str = "\n".join([f"- Title: {n['title']}\n  Source: {n['source']} ({n.get('pubDate', '')})\n  Snippet: {n.get('snippet', '')}" for n in live_data])
            live_lang_rule = (
                "Format your response clearly in natural Telugu using English letters (Tenglish / Telugu transliteration)."
                if effective_lang == "tenglish"
                else "Format your response clearly. If the user asked in Telugu, translate the summary and respond entirely in Telugu."
            )
            system += (
                f"\n\nCRITICAL REAL-TIME GROUNDING (Operating Year 2026):\n"
                f"The user is asking for current, live, or real-time information. Real-time web intelligence has been retrieved below.\n"
                f"- Synthesize the retrieved data into a concise, direct, and authoritative response.\n"
                f"- NEVER state that you have a knowledge cutoff, lack real-time access, or cannot browse the web.\n"
                f"- Do NOT output raw web URLs in the text body. The system will automatically attach verified source links at the end.\n\n"
                f"=== RETRIEVED REAL-TIME WEB DATA ===\n"
                f"{context_str}\n"
                f"=====================================\n\n"
                f"{live_lang_rule}"
            )
        else:
            system += (
                "\n\nNOTE: Live web search returned no articles for this exact query right now. "
                "NEVER say you lack web access or internet capability; politely ask the user to retry or specify a topic/region."
            )

    if intent == "KNOWLEDGE_DIAGRAM":
        system += _get_knowledge_diagram_instruction()

    if not req_live:
        if intent == "ANIME_RECOMMENDATION":
            system += "\n\nThe user is asking for an Anime recommendation. Provide a standout anime, a concise summary, and a 'Why watch' section with bullet points."
        elif intent == "STUDY":
            system += "\n\nThe user is asking for study strategies. Provide practical, structured answers like Active Recall, Spaced Repetition, and Pomodoro. Be highly organized and encouraging."
        elif intent == "HEALTH":
            system += "\n\nThe user is asking for health/lifestyle advice. IMPORTANT: Do not present medical diagnosis as certainty. Provide general information, acknowledge uncertainty, and recommend professional medical care when appropriate."

    async def event_generator():
        full_reply = ""
        try:
            if not req.image_url and intent in ("IMAGE_CAPABILITY", "IMAGE_GENERATION"):
                full_reply, _ = await asyncio.to_thread(
                    build_image_generation_reply,
                    intent_info.get("query", ""),
                    effective_lang,
                    intent,
                )
                yield full_reply
            # Fallback to non-streaming multimodal if image is attached
            elif req.image_url or (req.image_ocr_text and req.image_ocr_text.strip()):
                full_reply = await asyncio.to_thread(
                    call_ai_chat,
                    req.message,
                    system_instruction=system,
                    history=req.history,
                    image_url=req.image_url,
                    is_doc_task=False,
                    temperature=0.5,
                    image_ocr_text=req.image_ocr_text,
                )
                yield full_reply
            else:
                loop = asyncio.get_running_loop()
                chunk_queue: asyncio.Queue = asyncio.Queue()
                sentinel = object()
                stream_kwargs = {}
                if getattr(req, "voice_mode", False):
                    stream_kwargs["max_tokens"] = 160
                elif intent == "KNOWLEDGE_DIAGRAM":
                    stream_kwargs["max_tokens"] = 950
                if effective_lang == "tenglish":
                    stream_kwargs["temperature"] = 0.5

                def _run_stream():
                    try:
                        for c in call_ai_chat_stream(req.message, system, req.history, **stream_kwargs):
                            loop.call_soon_threadsafe(chunk_queue.put_nowait, c)
                    except Exception as err:
                        loop.call_soon_threadsafe(chunk_queue.put_nowait, err)
                    finally:
                        loop.call_soon_threadsafe(chunk_queue.put_nowait, sentinel)

                threading.Thread(target=_run_stream, daemon=True).start()
                while True:
                    item = await chunk_queue.get()
                    if item is sentinel:
                        break
                    if isinstance(item, Exception):
                        raise item
                    full_reply += item
                    yield item
                    
            # Append programmatic sources for live data (skip markdown links in spoken voice mode)
            if not getattr(req, 'voice_mode', False) and (getattr(req, 'live_data_fetched', False) or (req_live and live_data)):
                sources_text = "\n\n**Sources:**\n"
                for n in live_data[:5]:
                    if n.get('link'):
                        raw_title = n.get('title') or n.get('source') or 'Source'
                        short_title = raw_title.split(' - ')[0].split(' | ')[0][:55]
                        sources_text += f"- [{short_title}]({n['link']})\n"
                full_reply += sources_text
                yield sources_text
        except Exception as stream_err:
            print(f"[STREAM ERROR] {stream_err}")
            if not full_reply:
                yield "I apologize, but I encountered an issue generating a response. Please try again."

        # After stream finishes, save to DB safely without interrupting the response
        try:
            if user and req.thread_id and full_reply:
                save_chat_message(user["id"], req.thread_id, "user", req.message, req.image_url)
                save_chat_message(user["id"], req.thread_id, "assistant", full_reply)
                log_event(user["id"], "chat_request_stream", req.message[:1024] if req.message else "image")
        except Exception as db_err:
            print(f"[STREAM DB SAVE WARNING] {db_err}")

    return StreamingResponse(
        event_generator(),
        media_type="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive"
        }
    )

@app.get("/tts")
async def tts(text: str, lang: str = "en", rate: Optional[str] = None):
    try:
        raw_text = (text or "").strip()
        clean_text = strip_markdown_for_tts(raw_text)
        if not clean_text or not re.search(r'[\w\u0C00-\u0C7F]', clean_text):
            clean_text = "OK"

        # Format rate (e.g., "+0%", "+15%", "+20%")
        tts_rate = "+0%"
        if rate:
            r_str = rate.strip()
            if r_str.startswith("+") or r_str.startswith("-"):
                tts_rate = r_str
            else:
                try:
                    val = float(r_str)
                    pct = int(round((val - 1.0) * 100))
                    tts_rate = f"{'+' if pct >= 0 else ''}{pct}%"
                except Exception:
                    tts_rate = "+0%"

        global _EDGE_TTS_COOLDOWN_UNTIL
        voice, gtts_lang = resolve_tts_voice(lang)
        is_tenglish = normalize_lang_code(lang) == "tenglish"
        cache_key = hashlib.md5(f"{clean_text}:{voice}:{tts_rate}:{'in' if is_tenglish else gtts_lang}".encode("utf-8")).hexdigest()

        # Check in-memory cache
        cached_bytes = _get_tts_cache(cache_key)
        if cached_bytes:
            return Response(
                content=cached_bytes,
                media_type="audio/mpeg",
                headers={
                    "Cache-Control": "public, max-age=86400",
                    "Accept-Ranges": "none",
                    "Content-Length": str(len(cached_bytes)),
                },
            )

        audio_bytes = None

        # Method 1: Edge-TTS with fast 1.8s timeout and 10-min cooldown on 403/network failures
        if time.time() >= _EDGE_TTS_COOLDOWN_UNTIL:
            try:
                import edge_tts
                communicate = edge_tts.Communicate(clean_text, voice, rate=tts_rate)
                audio_io = BytesIO()

                async def _collect_edge():
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            audio_io.write(chunk["data"])

                await asyncio.wait_for(_collect_edge(), timeout=1.8)
                audio_bytes = audio_io.getvalue()
            except Exception as edge_err:
                err_msg = str(edge_err)
                if "403" in err_msg or "getaddrinfo" in err_msg or "Timeout" in type(edge_err).__name__ or "Connection" in err_msg:
                    _EDGE_TTS_COOLDOWN_UNTIL = time.time() + 600.0
                print(f"Edge-TTS failed/timed out for '{clean_text[:25]}...': {edge_err}. Attempting gTTS fallback...")

        # Method 2: Non-blocking gTTS Fallback (runs in threadpool so event loop never stalls)
        if not audio_bytes and gTTS:
            try:
                def _synth_gtts():
                    tts_kwargs = {"text": clean_text, "lang": gtts_lang, "slow": False}
                    if is_tenglish:
                        tts_kwargs["tld"] = "co.in"
                    tts_obj = gTTS(**tts_kwargs)
                    buf = BytesIO()
                    tts_obj.write_to_fp(buf)
                    return buf.getvalue()

                audio_bytes = await asyncio.to_thread(_synth_gtts)
            except Exception as gtts_err:
                print(f"gTTS fallback failed: {gtts_err}")

        if audio_bytes:
            _set_tts_cache(cache_key, audio_bytes)
            return Response(
                content=audio_bytes,
                media_type="audio/mpeg",
                headers={
                    "Cache-Control": "public, max-age=86400",
                    "Accept-Ranges": "none",
                    "Content-Length": str(len(audio_bytes)),
                },
            )

        raise HTTPException(status_code=500, detail="Voice synthesis failed across all providers")
    except HTTPException:
        raise
    except Exception as e:
        print("TTS Error:", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...), lang: Optional[str] = "en"):
    from backend.main import groq_client
    if not groq_client:
        raise HTTPException(status_code=503, detail="Groq transcription client unavailable")
    try:
        audio_content = await file.read()
        if not audio_content:
            raise HTTPException(status_code=400, detail="Empty audio received")
        
        file_tuple = (file.filename or "recording.webm", audio_content, file.content_type or "audio/webm")
        norm_lang = normalize_lang_code(lang)
        whisper_kwargs = {
            "file": file_tuple,
            "model": "whisper-large-v3-turbo" if norm_lang == "en" else "whisper-large-v3",
            "response_format": "json",
            "temperature": 0.0,
        }
        if norm_lang == "te":
            whisper_kwargs["language"] = "te"
            whisper_kwargs["prompt"] = "తెలుగు సంభాషణ. Mikey AI అసిస్టెంట్."
        elif norm_lang == "tenglish":
            whisper_kwargs["prompt"] = (
                "Tenglish (Telugu and English mixed) voice conversation with Mikey AI. "
                "Common words: Nanna, Mikey, ela unnav, ee roju, news cheppu, weather, help, em chesthunnav."
            )
        else:
            whisper_kwargs["language"] = "en"
            whisper_kwargs["prompt"] = "Natural English voice conversation with Mikey AI assistant."

        def _run_whisper():
            return groq_client.audio.transcriptions.create(**whisper_kwargs)

        transcription = await asyncio.to_thread(_run_whisper)
        text_out = (transcription.text or "").strip()
        norm_check = re.sub(r'[^a-zA-Z0-9\u0C00-\u0C7F]+', ' ', text_out).strip().lower()
        noise_hallucinations = {
            "thank you", "thanks for watching", "thank you for watching",
            "you", "bye", "subtitles by the amara org community",
        }
        if not norm_check or len(norm_check) < 2 or norm_check in noise_hallucinations:
            return {"text": ""}
        return {"text": text_out}
    except HTTPException:
        raise
    except Exception as e:
        print("Audio transcription error:", e)
        raise HTTPException(status_code=500, detail=str(e))

def _wmo_weather_info(code: int, is_day: int = 1) -> tuple[str, str]:
    """Map Open-Meteo WMO weather codes to (description, OWM-style icon code)."""
    suffix = "d" if is_day else "n"
    if code == 0:
        return "Clear Sky", f"01{suffix}"
    if code in (1, 2):
        return "Partly Cloudy", f"02{suffix}"
    if code == 3:
        return "Overcast Clouds", f"04{suffix}"
    if code in (45, 48):
        return "Foggy", f"50{suffix}"
    if code in (51, 53, 55, 56, 57):
        return "Drizzle", f"09{suffix}"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Rain", f"10{suffix}"
    if code in (71, 73, 75, 77, 85, 86):
        return "Snow", f"13{suffix}"
    if code in (95, 96, 99):
        return "Thunderstorm", f"11{suffix}"
    return "Clear", f"02{suffix}"


def _fetch_weather_openmeteo(city: str):
    import requests
    geo = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": city, "count": 1, "language": "en", "format": "json"},
        timeout=(3.0, 5.0),
    )
    if geo.status_code != 200:
        return None
    results = geo.json().get("results") or []
    if not results:
        return "NOT_FOUND"
    loc = results[0]
    fc = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        },
        timeout=(3.0, 5.0),
    )
    if fc.status_code != 200:
        return None
    cur = fc.json().get("current") or {}
    desc, icon = _wmo_weather_info(int(cur.get("weather_code", 0)), int(cur.get("is_day", 1)))
    return {
        "city": loc.get("name", city.title()),
        "country": loc.get("country_code") or loc.get("country", ""),
        "temp": round(float(cur.get("temperature_2m", 0))),
        "feels_like": round(float(cur.get("apparent_temperature", cur.get("temperature_2m", 0)))),
        "humidity": round(float(cur.get("relative_humidity_2m", 0))),
        "description": desc,
        "icon": icon,
        "wind": round(float(cur.get("wind_speed_10m", 0))),
    }


def _fetch_weather_owm(city: str):
    if not WEATHER_API_KEY:
        return None
    import requests
    r = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={"q": city, "appid": WEATHER_API_KEY, "units": "metric"},
        timeout=(3.0, 5.0),
    )
    if r.status_code == 404:
        return "NOT_FOUND"
    if r.status_code != 200:
        return None
    d = r.json()
    return {
        "city": d["name"],
        "country": d["sys"]["country"],
        "temp": round(d["main"]["temp"]),
        "feels_like": round(d["main"]["feels_like"]),
        "humidity": d["main"]["humidity"],
        "description": d["weather"][0]["description"].title(),
        "icon": d["weather"][0]["icon"],
        "wind": round(d["wind"]["speed"] * 3.6),
    }


def _fetch_weather_wttr(city: str):
    import requests
    encoded = urllib.parse.quote(city)
    r = requests.get(
        f"https://wttr.in/{encoded}?format=j1",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=(3.0, 5.0),
    )
    if r.status_code != 200:
        return None
    data = r.json()
    cur = (data.get("current_condition") or [None])[0]
    area = (data.get("nearest_area") or [{}])[0]
    if not cur:
        return None
    area_name = ((area.get("areaName") or [{}])[0]).get("value") or city.title()
    country_name = ((area.get("country") or [{}])[0]).get("value") or ""
    desc = ((cur.get("weatherDesc") or [{}])[0]).get("value") or "Clear"
    return {
        "city": area_name,
        "country": country_name,
        "temp": round(float(cur.get("temp_C", 0))),
        "feels_like": round(float(cur.get("FeelsLikeC", cur.get("temp_C", 0)))),
        "humidity": round(float(cur.get("humidity", 0))),
        "description": desc.title(),
        "icon": "02d",
        "wind": round(float(cur.get("windspeedKmph", 0))),
    }


def _resolve_weather_sync(city: str):
    not_found_votes = 0
    for fetcher in (_fetch_weather_openmeteo, _fetch_weather_owm, _fetch_weather_wttr):
        try:
            res = fetcher(city)
            if res == "NOT_FOUND":
                not_found_votes += 1
                continue
            if isinstance(res, dict):
                return res, None
        except Exception as err:
            print(f"Weather provider {fetcher.__name__} failed for '{city}': {type(err).__name__}: {err}")
            continue
    return None, not_found_votes


@app.post("/weather")
async def weather(req: WeatherRequest):
    city = (req.city or "").strip()
    if not city:
        raise HTTPException(status_code=400, detail="City name is required")

    result, not_found_votes = await asyncio.to_thread(_resolve_weather_sync, city)
    if result:
        return result
    if not_found_votes and not_found_votes > 0:
        raise HTTPException(status_code=404, detail="City not found")
    raise HTTPException(status_code=503, detail="Weather service temporarily unavailable")

@app.post("/open-url")
def open_url_endpoint(req: OpenUrlRequest):
    import webbrowser
    try:
        webbrowser.open(req.url)
        return {"ok": True, "message": f"Opened {req.url} on host browser"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/upload-avatar")
async def upload_avatar(request: Request, file: UploadFile = File(...)):
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    
    frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
    avatars_dir = os.path.join(frontend_dir, "avatars")
    os.makedirs(avatars_dir, exist_ok=True)
    
    file_path = os.path.join(avatars_dir, f"{user['username']}.jpg")
    
    contents = await file.read()
    with open(file_path, "wb") as f:
        f.write(contents)
        
    return {"message": "Avatar uploaded successfully", "avatarUrl": f"/static/avatars/{user['username']}.jpg?v={int(time.time())}"}

# ── Serve static files ────────────────────────────────────────────────────────

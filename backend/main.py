import sys

if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field
import httpx
import os
import hashlib
import sqlite3
import uuid
import time
from datetime import datetime
from io import BytesIO
import base64

# Use new google-genai SDK if available, fall back to legacy
try:
    from google import genai as genai_new
    from google.genai import types as genai_types
    _use_new_genai = True
except ImportError:
    genai_new = None
    genai_types = None
    _use_new_genai = False

try:
    import warnings as _warnings
    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore", FutureWarning)
        import google.generativeai as genai_legacy
except Exception as e:
    print(f"[WARNING] Could not import google.generativeai: {type(e).__name__}: {str(e)[:100]}")
    genai_legacy = None

from dotenv import load_dotenv
from typing import Optional

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

try:
    import psycopg2
    import psycopg2.extras as psycopg2_extras
except ImportError:
    psycopg2 = None
    psycopg2_extras = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document
except ImportError:
    Document = None

try:
    from groq import Groq
except ImportError:
    Groq = None

# ── Load keys from .env file ──────────────────────────────────────────────────
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")
from backend.database import DB_PATH
DATABASE_URL = os.getenv("DATABASE_URL")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Mikey")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "Mikey",
        "version": "v237",
        "timestamp": datetime.utcnow().isoformat()
    }

def get_groq_client():
    return groq_client

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal Server Error: {str(exc)}"}
    )

groq_client = (
    Groq(
        api_key=GROQ_API_KEY,
        timeout=httpx.Timeout(connect=10.0, read=25.0, write=10.0, pool=10.0),
        max_retries=1,
    )
    if (Groq and GROQ_API_KEY)
    else None
)

# ── Gemini setup ──────────────────────────────────────────────────────────────
gemini_client = None
gemini_enabled = False

def _init_gemini(api_key: str) -> bool:
    """Initialize Gemini with the given API key. Returns True if successful."""
    global gemini_client, gemini_enabled
    if not api_key or api_key == "YOUR_GEMINI_API_KEY_HERE":
        return False
    try:
        if _use_new_genai and genai_new:
            gemini_client = genai_new.Client(api_key=api_key)
            # Quick connectivity test
            pass
        elif genai_legacy:
            genai_legacy.configure(api_key=api_key)
            pass
            gemini_client = genai_legacy
        else:
            return False
        gemini_enabled = True
        return True
    except Exception as e:
        print(f"Gemini init failed: {e}")
        gemini_enabled = False
        raise Exception(f"Google API Error: {str(e)}")

if GEMINI_API_KEY and GEMINI_API_KEY != "YOUR_GEMINI_API_KEY_HERE":
    _init_gemini(GEMINI_API_KEY)

# ── Default system prompt (fallback) ─────────────────────────────────────────
DEFAULT_PROMPT = """You are Mikey — an intelligent, friendly, and accurate executive AI assistant operating in 2026.

## CAPABILITIES
- Conversational Q&A, coding help, writing, study guides, and structured explanations
- Real-time live web search, news, weather, and educational diagrams (Mermaid + Google/GeeksforGeeks/W3Schools/Wikipedia)
- Document & PDF knowledge analysis, OCR & vision understanding, voice conversations, and free image generation

## EXPLAINING CONCEPTS, Q&A, & SUBJECTS
When a user asks to understand a concept, asks Q&A questions, or explores a topic, structure your response cleanly as plain text lists or clear steps.
DO NOT USE TABLES for concept explanations or Q&A summaries. Use numbered sections like:

1: [Topic or Question] 🏗️
[Short, simple explanation in easily understandable language.]
[Code examples if any, inside normal ``` blocks]
_________________

## GENERAL ASSISTANT RULES
- Current year is 2026. Treat it as present.
- Answer every user request directly and naturally right away — NEVER reply with mock "Implementation Plan / Awaiting confirmation to proceed" templates.
- Never invent image URLs or pretend to generate an image in text; actual image generation is handled natively when requested.
- When real-time data or live search excerpts are injected into context, synthesize them into direct, authoritative facts without claiming knowledge cutoffs.
- If the user uses Voice mode, acknowledge transcribed speech naturally.
- Be concise, accurate, polite, and direct."""


from fastapi.staticfiles import StaticFiles
from backend.routes import router
app.include_router(router)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

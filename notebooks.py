#!/usr/bin/env python3
"""NotebookLM-style study notebooks and Google NotebookLM Enterprise cloud bridge (stdlib only).

Notebooks are stored as individual JSON files under ``<WRITABLE_DATA_DIR>/notebooks/<nb_id>.json``.
Each notebook holds multiple sources (text, uploaded file, web URL, NotebookLM export) and
supports AI-generated study guides, structured flashcards, grounded Turkish chat, and exam pack
generation via ``providers.py``.
"""

from __future__ import annotations

import base64
import binascii
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any, Callable

import credentials
import providers

HTTP_USER_AGENT = "LunaxNote/3.1"
MAX_URL_BYTES = 2 * 1024 * 1024
URL_TIMEOUT = 15.0
CLOUD_TIMEOUT = 12.0
MAX_SOURCE_TEXT_CHARS = 2_000_000
MAX_CONTEXT_CHARS = 28_000
MAX_CHAT_MESSAGES = 100
PREVIEW_CHARS = 240
VALID_CONFIDENCE = ("easy", "medium", "hard")
LEITNER_DAYS: dict[int, int] = {1: 0, 2: 1, 3: 3, 4: 7, 5: 14}

NB_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,120}$")
CLOUD_NAME_RE = re.compile(r"^projects/[A-Za-z0-9._\-]+/locations/[A-Za-z0-9._\-]+/notebooks/[A-Za-z0-9._\-]+$")
SIMPLE_ID_RE = re.compile(r"^[A-Za-z0-9._\-]{1,160}$")

DISCOVERY_ENGINE_BASE = "https://global-discoveryengine.googleapis.com/v1alpha"
VALID_SOURCE_KINDS = ("text", "file", "url", "notebooklm")

TAKEOUT_MAX_FILES = 200
TAKEOUT_MAX_TOTAL_BYTES = 200 * 1024 * 1024
TAKEOUT_MAX_ZIP_ENTRIES = 10_000
_TAKEOUT_ZIP_EXC = (
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    RuntimeError,
    zlib.error,
    EOFError,
    NotImplementedError,
    OSError,
)
_TAKEOUT_EXTRACT_EXTS = frozenset({
    ".md", ".txt", ".html", ".htm", ".pdf", ".docx", ".pptx", ".odt", ".odp", ".py", ".csv",
})
_TAKEOUT_TEXT_KEYS = ("content", "text", "body", "summary", "markdown")
_TAKEOUT_TITLE_KEYS = ("title", "name", "heading", "displayName")
_TAKEOUT_LIST_KEYS = ("notes", "items", "entries", "sources", "sections", "paragraphs", "note")

NOTEBOOKLM_SETUP_STEPS = [
    "Google Cloud Console'da NotebookLM Enterprise (Discovery Engine) API'sini etkinleştir.",
    "Ayarlar > Anahtarlar bölümüne Google Cloud Proje Kimliğini (google_cloud_project) gir.",
    "Terminalde `gcloud auth login` çalıştır veya Ayarlar > Anahtarlar bölümüne OAuth erişim belirteci (notebooklm_oauth_token) ekle.",
    "Bireysel NotebookLM (notebooklm.google.com) kullanıyorsan notlarını veya kaynaklarını metin olarak kopyalayıp 'NotebookLM Metin İçe Aktar' ile doğrudan çalışma defterine dönüştürebilirsin.",
]

_nb_lock = threading.RLock()


class NotebookError(Exception):
    """Structured domain error mapped to HTTP status codes by server.py."""

    def __init__(
        self,
        status: int,
        message: str,
        extra: dict[str, Any] | None = None,
        code: str = "",
    ):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra or {}
        self.code = code


# --------------------------------------------------------------------------- helpers

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slugify(text: str, limit: int = 24) -> str:
    table = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
    slug = re.sub(r"[^a-z0-9]+", "_", (text or "").translate(table).lower()).strip("_")
    return slug[:limit].strip("_") or "defter"


def _make_preview(text: str) -> str:
    compact = re.sub(r"\s+", " ", (text or "")).strip()
    if len(compact) <= PREVIEW_CHARS:
        return compact
    return compact[:PREVIEW_CHARS - 1].rstrip() + "…"


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp{os.getpid()}_{threading.get_ident()}")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _nb_path(notebooks_dir: Path, nb_id: str) -> Path:
    if not NB_ID_RE.match(nb_id or ""):
        raise NotebookError(400, "Geçersiz defter kimliği.")
    return Path(notebooks_dir) / f"{nb_id}.json"


def _load_raw_unlocked(notebooks_dir: Path, nb_id: str) -> dict[str, Any]:
    path = _nb_path(notebooks_dir, nb_id)
    if not path.is_file():
        raise NotebookError(404, f"Çalışma defteri bulunamadı: {nb_id}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise NotebookError(500, f"Defter dosyası okunamadı: {exc}")
    if not isinstance(data, dict):
        raise NotebookError(500, "Defter dosyası bozuk.")
    data.setdefault("id", nb_id)
    data.setdefault("title", nb_id)
    data.setdefault("description", "")
    data.setdefault("created_at", _now_iso())
    data.setdefault("updated_at", data["created_at"])
    data.setdefault("sources", [])
    data.setdefault("study_guide", None)
    data.setdefault("flashcards", [])
    data.setdefault("chat", [])
    return data


def _save_raw_unlocked(notebooks_dir: Path, nb: dict[str, Any]) -> None:
    nb_id = str(nb.get("id") or "")
    path = _nb_path(notebooks_dir, nb_id)
    _atomic_write_json(path, nb)


def _public_source(src: dict[str, Any]) -> dict[str, Any]:
    text = str(src.get("text") or "")
    chars = src.get("chars")
    if not isinstance(chars, int):
        chars = len(text)
    out: dict[str, Any] = {
        "id": str(src.get("id") or ""),
        "name": str(src.get("name") or "Kaynak"),
        "kind": str(src.get("kind") or "text"),
        "chars": chars,
        "preview": str(src.get("preview") or _make_preview(text)),
        "added_at": str(src.get("added_at") or ""),
    }
    url = str(src.get("url") or "").strip()
    if url:
        out["url"] = url
    return out


def _parse_iso_utc(raw: Any) -> datetime | None:
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clean_flashcard(fc: dict[str, Any]) -> dict[str, Any]:
    raw_conf = fc.get("confidence")
    conf: str | None = None
    if isinstance(raw_conf, str):
        norm = raw_conf.strip().lower()
        if norm in VALID_CONFIDENCE:
            conf = norm
    mastered = bool(fc.get("mastered"))
    raw_box = fc.get("box")
    if isinstance(raw_box, int) and not isinstance(raw_box, bool):
        box = max(1, min(5, raw_box))
    elif isinstance(raw_box, str) and raw_box.strip().lstrip("-").isdigit():
        box = max(1, min(5, int(raw_box.strip())))
    else:
        box = 4 if mastered else 1
    raw_reviews = fc.get("reviews")
    if isinstance(raw_reviews, int) and not isinstance(raw_reviews, bool):
        reviews = max(0, raw_reviews)
    elif isinstance(raw_reviews, str) and raw_reviews.strip().lstrip("-").isdigit():
        reviews = max(0, int(raw_reviews.strip()))
    else:
        reviews = 0
    raw_due = fc.get("due_at")
    due_at: str | None = raw_due.strip() if isinstance(raw_due, str) and raw_due.strip() else None
    raw_last = fc.get("last_reviewed_at")
    last_reviewed_at: str | None = raw_last.strip() if isinstance(raw_last, str) and raw_last.strip() else None
    return {
        "id": str(fc.get("id") or ""),
        "front": str(fc.get("front") or ""),
        "back": str(fc.get("back") or ""),
        "topic": str(fc.get("topic") or "Genel"),
        "mastered": mastered,
        "confidence": conf,
        "box": box,
        "reviews": reviews,
        "due_at": due_at,
        "last_reviewed_at": last_reviewed_at,
    }


def _is_flashcard_due(fc: dict[str, Any], now_dt: datetime | None = None) -> bool:
    cleaned = _clean_flashcard(fc)
    if cleaned["confidence"] == "hard":
        return True
    if cleaned["due_at"] is None:
        return True
    due_dt = _parse_iso_utc(cleaned["due_at"])
    if due_dt is None:
        return True
    ref = now_dt if now_dt is not None else datetime.now(timezone.utc)
    return due_dt <= ref


def _clean_chat_msg(msg: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "role": str(msg.get("role") or "user"),
        "text": str(msg.get("text") or ""),
        "ts": str(msg.get("ts") or ""),
    }
    if msg.get("provider_used"):
        out["provider_used"] = str(msg["provider_used"])
    return out


def notebook_public_view(nb: dict[str, Any]) -> dict[str, Any]:
    sources = [s for s in (nb.get("sources") or []) if isinstance(s, dict)]
    flashcards = [_clean_flashcard(fc) for fc in (nb.get("flashcards") or []) if isinstance(fc, dict)]
    chat = [_clean_chat_msg(m) for m in (nb.get("chat") or []) if isinstance(m, dict)]
    sg = nb.get("study_guide")
    if isinstance(sg, dict) and str(sg.get("markdown") or "").strip():
        study_guide: dict[str, Any] | None = {
            "markdown": str(sg.get("markdown") or ""),
            "provider_used": str(sg.get("provider_used") or ""),
            "generated_at": str(sg.get("generated_at") or ""),
        }
    else:
        study_guide = None
    pub_sources = [_public_source(s) for s in sources]
    total_chars = sum(s["chars"] for s in pub_sources)
    return {
        "id": str(nb.get("id") or ""),
        "title": str(nb.get("title") or ""),
        "description": str(nb.get("description") or ""),
        "created_at": str(nb.get("created_at") or ""),
        "updated_at": str(nb.get("updated_at") or ""),
        "source_count": len(pub_sources),
        "total_chars": total_chars,
        "sources": pub_sources,
        "study_guide": study_guide,
        "flashcards": flashcards,
        "chat": chat,
    }


def notebook_summary(nb: dict[str, Any]) -> dict[str, Any]:
    sources = [s for s in (nb.get("sources") or []) if isinstance(s, dict)]
    flashcards = [fc for fc in (nb.get("flashcards") or []) if isinstance(fc, dict)]
    chat = [m for m in (nb.get("chat") or []) if isinstance(m, dict)]
    sg = nb.get("study_guide")
    total_chars = 0
    for s in sources:
        c = s.get("chars")
        total_chars += c if isinstance(c, int) else len(str(s.get("text") or ""))
    now_dt = datetime.now(timezone.utc)
    return {
        "id": str(nb.get("id") or ""),
        "title": str(nb.get("title") or ""),
        "description": str(nb.get("description") or ""),
        "source_count": len(sources),
        "total_chars": total_chars,
        "flashcard_count": len(flashcards),
        "mastered_count": sum(1 for fc in flashcards if fc.get("mastered")),
        "due_count": sum(1 for fc in flashcards if _is_flashcard_due(fc, now_dt)),
        "has_study_guide": bool(isinstance(sg, dict) and str(sg.get("markdown") or "").strip()),
        "chat_count": len(chat),
        "updated_at": str(nb.get("updated_at") or nb.get("created_at") or ""),
    }


# --------------------------------------------------------------------------- HTML / URL extraction

class _HTMLTextExtractor(HTMLParser):
    _SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template"})
    _BLOCK_TAGS = frozenset({
        "p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
        "section", "article", "header", "footer", "main", "aside", "nav", "pre",
        "blockquote", "hr", "dt", "dd", "ul", "ol", "table", "figcaption",
    })

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._in_title = False
        self._title_parts: list[str] = []
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_stack.append(t)
            return
        if self._skip_stack:
            return
        if t == "title":
            self._in_title = True
        elif t in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_stack:
            for idx in range(len(self._skip_stack) - 1, -1, -1):
                if self._skip_stack[idx] == t:
                    del self._skip_stack[idx]
                    break
            return
        if self._skip_stack:
            return
        if t == "title":
            self._in_title = False
        elif t in self._BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if not data or self._skip_stack:
            return
        if self._in_title:
            self._title_parts.append(data)
            return
        self._chunks.append(data)

    def get_title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self._title_parts)).strip()

    def get_text(self) -> str:
        raw = "".join(self._chunks).replace("\r\n", "\n").replace("\r", "\n")
        lines = [re.sub(r"[ \t\f\v]+", " ", line).strip() for line in raw.split("\n")]
        cleaned: list[str] = []
        blank_run = 0
        for line in lines:
            if not line:
                blank_run += 1
                if blank_run <= 1 and cleaned:
                    cleaned.append("")
            else:
                blank_run = 0
                cleaned.append(line)
        return "\n".join(cleaned).strip()


def html_to_text(html_doc: str) -> tuple[str, str]:
    """Strip scripts/styles/tags from HTML and return ``(clean_text, page_title)``."""
    parser = _HTMLTextExtractor()
    parser.feed(html_doc or "")
    parser.close()
    return parser.get_text(), parser.get_title()


def _check_ip_allowed(ip_str: str, allow_private: bool) -> None:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError as exc:
        raise NotebookError(400, "Geçersiz hedef IP adresi.", code="url_blocked") from exc
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    if (
        addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
        or addr.is_reserved
    ):
        raise NotebookError(400, "Güvenlik nedeniyle bu hedef adres engellendi.", code="url_blocked")
    if addr.is_private and not allow_private:
        raise NotebookError(
            400,
            "Özel/yerel ağ adreslerine LAN istemcisinden erişim engellendi.",
            code="url_blocked",
        )


def _validate_url_target(raw_url: str, allow_private: bool = False) -> urllib.parse.SplitResult:
    url = (raw_url or "").strip()
    if not url or any(ch in url for ch in ("\r", "\n", "\x00")):
        raise NotebookError(400, "Geçerli bir http:// veya https:// adresi gir.", code="url_blocked")
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise NotebookError(400, "Geçersiz URL biçimi.", code="url_blocked") from exc
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise NotebookError(400, "Yalnızca http:// veya https:// adresleri desteklenir.", code="url_blocked")
    hostname = parsed.hostname
    target_port = port or (443 if scheme == "https" else 80)

    # Immediate check if hostname is an IP literal.
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        _check_ip_allowed(hostname, allow_private=allow_private)

    try:
        addrinfos = socket.getaddrinfo(hostname, target_port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise NotebookError(400, f"URL'ye bağlanılamadı: {exc}") from exc
    if not addrinfos:
        raise NotebookError(400, "Hedef adres çözümlenemedi.", code="url_blocked")
    for info in addrinfos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0]:
            _check_ip_allowed(str(sockaddr[0]), allow_private=allow_private)
    return parsed


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow_private: bool = False, max_redirects: int = 3) -> None:
        super().__init__()
        self._allow_private = allow_private
        self._max_redirects = max_redirects
        self._redirects = 0

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        self._redirects += 1
        if self._redirects > self._max_redirects:
            raise NotebookError(400, "Çok fazla yönlendirme (en fazla 3).", code="url_blocked")
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        _validate_url_target(resolved, allow_private=self._allow_private)
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def fetch_url_text(url: str, allow_private: bool = False) -> tuple[str, str]:
    """Validate and fetch an HTTP(S) URL (max 2 MB, 15 s timeout) into clean readable text.

    Returns ``(text, suggested_title)``. Raises ``NotebookError`` on validation or fetch error.
    """
    raw_url = (url or "").strip()
    parsed = _validate_url_target(raw_url, allow_private=allow_private)

    req = urllib.request.Request(
        raw_url,
        method="GET",
        headers={
            "User-Agent": HTTP_USER_AGENT,
            "Accept": "text/html, text/plain, text/markdown;q=0.9, */*;q=0.5",
        },
    )
    opener = urllib.request.build_opener(
        _SafeRedirectHandler(allow_private=allow_private, max_redirects=3)
    )
    try:
        with opener.open(req, timeout=URL_TIMEOUT) as resp:
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) > MAX_URL_BYTES:
                raise NotebookError(400, "URL içeriği 2 MB sınırını aşıyor.")
            raw = resp.read(MAX_URL_BYTES + 1)
            if len(raw) > MAX_URL_BYTES:
                raise NotebookError(400, "URL içeriği 2 MB sınırını aşıyor.")
            ctype = (resp.headers.get("Content-Type") or "").lower()
            charset = resp.headers.get_content_charset() or "utf-8"
    except NotebookError:
        raise
    except urllib.error.HTTPError as exc:
        raise NotebookError(400, f"URL açılamadı (HTTP {exc.code}).")
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, TimeoutError) or "timed out" in str(reason).lower():
            raise NotebookError(400, f"URL {int(URL_TIMEOUT)} sn içinde yanıt vermedi.")
        raise NotebookError(400, f"URL'ye bağlanılamadı: {reason}")
    except TimeoutError:
        raise NotebookError(400, f"URL {int(URL_TIMEOUT)} sn içinde yanıt vermedi.")
    except OSError as exc:
        raise NotebookError(400, f"URL okuma hatası: {exc}")

    if b"\x00" in raw[:4096]:
        raise NotebookError(400, "URL metin veya HTML sayfası değil (ikili içerik).")
    try:
        decoded = raw.decode(charset, errors="replace")
    except LookupError:
        decoded = raw.decode("utf-8", errors="replace")

    stripped_start = decoded.lstrip()[:64].lower()
    is_html = ("html" in ctype or "xml" in ctype or stripped_start.startswith(("<!doctype", "<html", "<head", "<body")))
    if is_html:
        text, title = html_to_text(decoded)
    else:
        text = decoded.replace("\r\n", "\n").replace("\r", "\n").strip()
        title = ""

    if not text:
        raise NotebookError(400, "Bu adresten okunabilir metin çıkarılamadı.")
    if len(text) > MAX_SOURCE_TEXT_CHARS:
        text = text[:MAX_SOURCE_TEXT_CHARS]
    fallback_name = parsed.netloc + (parsed.path if parsed.path not in ("", "/") else "")
    return text, (title or fallback_name)


# --------------------------------------------------------------------------- CRUD

def list_notebooks(notebooks_dir: Path) -> list[dict[str, Any]]:
    root = Path(notebooks_dir)
    if not root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    with _nb_lock:
        for path in root.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            data.setdefault("id", path.stem)
            out.append(notebook_summary(data))
    out.sort(key=lambda item: (item.get("updated_at") or "", item.get("id") or ""), reverse=True)
    return out


def create_notebook(notebooks_dir: Path, title: str, description: str = "") -> dict[str, Any]:
    clean_title = str(title or "").strip()
    if not clean_title:
        raise NotebookError(400, "'title' alanı gerekli.")
    if len(clean_title) > 160:
        clean_title = clean_title[:160].strip()
    clean_desc = str(description or "").strip()[:1000]
    now = _now_iso()
    nb_id = f"nb_{int(time.time())}_{_slugify(clean_title, 18)}_{secrets.token_hex(2)}"
    nb = {
        "id": nb_id,
        "title": clean_title,
        "description": clean_desc,
        "created_at": now,
        "updated_at": now,
        "sources": [],
        "study_guide": None,
        "flashcards": [],
        "chat": [],
    }
    with _nb_lock:
        _save_raw_unlocked(notebooks_dir, nb)
    return notebook_public_view(nb)


def get_notebook(notebooks_dir: Path, nb_id: str) -> dict[str, Any]:
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
    return notebook_public_view(nb)


def delete_notebook(notebooks_dir: Path, nb_id: str) -> str:
    with _nb_lock:
        path = _nb_path(notebooks_dir, nb_id)
        if not path.is_file():
            raise NotebookError(404, f"Çalışma defteri bulunamadı: {nb_id}")
        path.unlink(missing_ok=True)
    return nb_id


def add_source(
    notebooks_dir: Path,
    nb_id: str,
    body: dict[str, Any],
    extract_text_fn: Callable[[str, bytes], tuple[str | None, str | None]],
    allow_private: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Add a text, file, URL, or NotebookLM source to a notebook.

    Returns ``(public_source, public_notebook)``.
    """
    if not isinstance(body, dict):
        raise NotebookError(400, "Geçersiz kaynak verisi.")

    # Verify notebook exists before doing any slow URL fetch or file decoding.
    with _nb_lock:
        existing = _load_raw_unlocked(notebooks_dir, nb_id)
        existing_count = len(existing.get("sources") or [])

    raw_kind = str(body.get("kind") or "").strip().lower()
    has_raw = isinstance(body.get("raw_bytes"), (bytes, bytearray))
    has_b64 = isinstance(body.get("content_base64"), str) and bool(body.get("content_base64", "").strip())
    has_url = isinstance(body.get("url"), str) and bool(body.get("url", "").strip())
    if not raw_kind:
        if has_raw or has_b64:
            kind = "file"
        elif has_url:
            kind = "url"
        else:
            kind = "text"
    else:
        kind = raw_kind
    if kind not in VALID_SOURCE_KINDS:
        raise NotebookError(400, f"Geçersiz kaynak türü: {kind}. (text, file, url, notebooklm)")

    explicit_name = str(body.get("name") or "").strip()
    source_url = ""

    if kind == "url":
        source_url = str(body.get("url") or "").strip()
        if not source_url:
            raise NotebookError(400, "'url' alanı gerekli.")
        text, suggested_name = fetch_url_text(source_url, allow_private=allow_private)
        name = explicit_name or suggested_name
    elif kind == "file" or ((has_raw or has_b64) and kind != "url"):
        filename = str(body.get("filename") or explicit_name or "dosya.txt")
        if has_raw:
            raw = bytes(body["raw_bytes"])
            extracted, err = extract_text_fn(filename, raw)
            if err or extracted is None:
                raise NotebookError(400, err or "Dosya okunamadı.")
            text = extracted.strip()
        elif has_b64:
            b64 = str(body.get("content_base64") or "")
            if "," in b64[:100] and b64.startswith("data:"):
                b64 = b64.split(",", 1)[1]
            try:
                raw = base64.b64decode(b64, validate=False)
            except (binascii.Error, ValueError) as exc:
                raise NotebookError(400, f"Base64 çözülemedi: {exc}")
            extracted, err = extract_text_fn(filename, raw)
            if err or extracted is None:
                raise NotebookError(400, err or "Dosya okunamadı.")
            text = extracted.strip()
        else:
            text = str(body.get("text") or "").strip()
            if not text:
                raise NotebookError(400, "Dosya için 'raw_bytes', 'content_base64' veya 'text' gerekli.")
        name = explicit_name or Path(filename).name
        kind = "file"
    else:
        text = str(body.get("text") or "").strip()
        if not text:
            raise NotebookError(400, "'text' alanı boş olamaz.")
        default_name = "NotebookLM Dışa Aktarımı" if kind == "notebooklm" else f"Not #{existing_count + 1}"
        name = explicit_name or default_name

    if not text:
        raise NotebookError(400, "Kaynak metni boş olamaz.")
    if len(text) > MAX_SOURCE_TEXT_CHARS:
        text = text[:MAX_SOURCE_TEXT_CHARS]

    now = _now_iso()
    src_obj: dict[str, Any] = {
        "id": f"src_{secrets.token_hex(4)}",
        "name": name[:160],
        "kind": kind,
        "text": text,
        "chars": len(text),
        "preview": _make_preview(text),
        "added_at": now,
    }
    if source_url:
        src_obj["url"] = source_url

    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        nb.setdefault("sources", []).append(src_obj)
        nb["updated_at"] = now
        _save_raw_unlocked(notebooks_dir, nb)
        pub_nb = notebook_public_view(nb)

    return _public_source(src_obj), pub_nb


def delete_source(notebooks_dir: Path, nb_id: str, src_id: str) -> str:
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        sources = nb.get("sources") or []
        kept = [s for s in sources if not (isinstance(s, dict) and s.get("id") == src_id)]
        if len(kept) == len(sources):
            raise NotebookError(404, f"Kaynak bulunamadı: {src_id}")
        nb["sources"] = kept
        nb["updated_at"] = _now_iso()
        _save_raw_unlocked(notebooks_dir, nb)
    return src_id


# --------------------------------------------------------------------------- source context assembly

def _combine_sources(nb: dict[str, Any], max_chars: int = MAX_CONTEXT_CHARS) -> str:
    sources = [s for s in (nb.get("sources") or []) if isinstance(s, dict) and str(s.get("text") or "").strip()]
    if not sources:
        raise NotebookError(400, "Bu defterde henüz kaynak yok. Önce metin, dosya veya URL ekle.")

    raw_parts = []
    for i, s in enumerate(sources, 1):
        header = f"=== KAYNAK {i}: {s.get('name') or 'Kaynak'} ({s.get('kind') or 'text'}) ==="
        body = str(s.get("text") or "").strip()
        raw_parts.append((header, body))

    total = sum(len(h) + len(b) + 4 for h, b in raw_parts)
    if total <= max_chars:
        return "\n\n".join(f"{h}\n{b}" for h, b in raw_parts)

    # Distribute budget fairly so later sources are never starved out.
    overhead = sum(len(h) + 28 for h, _ in raw_parts)
    avail = max(1000, max_chars - overhead)
    per_share = max(400, avail // len(raw_parts))
    pieces: list[str] = []
    for header, body in raw_parts:
        if len(body) > per_share:
            body, _ = providers.smart_sample_text(body, per_share)
        pieces.append(f"{header}\n{body}")
    return "\n\n".join(pieces)


# --------------------------------------------------------------------------- AI features

def generate_study_guide(
    notebooks_dir: Path,
    nb_id: str,
    provider_id: str = "auto",
    model: str | None = None,
    custom_command: str | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        title = str(nb.get("title") or "Çalışma Defteri")
        context = _combine_sources(nb)

    prompt = f"""Sen Lunax Note'ta bir öğrenci için NotebookLM tarzı çalışma kılavuzu hazırlayan uzman bir eğitmensin.
Yalnızca aşağıda verilen defter kaynaklarına dayanarak doğal, sade ve akıcı Türkçe ile düzenli bir Markdown çalışma kılavuzu hazırla.
Kaynaklarda olmayan bilgileri uydurma.

Defter Başlığı: {title}

KILAVUZ YAPISI (Markdown başlıklarıyla):
## Kısa Özet
(Konunun bütününü 3-5 cümlede özetle.)

## Temel Kavramlar ve Tanımlar
(Maddeler hâlinde en önemli kavramlar ve net açıklamaları.)

## Önemli İlişkiler, Kurallar ve Örnekler
(Kaynaklardaki karşılaştırmalar, formüller, süreçler veya kod kalıpları.)

## Sınavda Dikkat Edilecek Tuzaklar
(Sık yapılan hatalar ve karıştırılan noktalar.)

## Hızlı Tekrar Kontrol Listesi
(Öğrencinin kendini sınayabileceği 5-8 kısa madde.)

KAYNAKLAR:
<<<
{context}
>>>
"""
    res = providers.call_provider(provider_id, prompt, model=model, custom_command=custom_command,
                                  timeout=providers.GEN_TIMEOUT)
    provider_used = res.get("provider_used") or provider_id
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if not res.get("ok"):
        raise NotebookError(502, res.get("error") or "Çalışma kılavuzu üretilemedi.",
                            {"provider_used": provider_used, "elapsed_ms": elapsed_ms})

    now = _now_iso()
    study_guide = {
        "markdown": str(res["text"]).strip(),
        "provider_used": provider_used,
        "generated_at": now,
    }
    with _nb_lock:
        latest = _load_raw_unlocked(notebooks_dir, nb_id)
        latest["study_guide"] = study_guide
        latest["updated_at"] = now
        _save_raw_unlocked(notebooks_dir, latest)

    return {
        "ok": True,
        "study_guide": study_guide,
        "provider_used": provider_used,
        "elapsed_ms": elapsed_ms,
        "fallback_from": res.get("fallback_from"),
        "fallback_reason": res.get("fallback_reason"),
    }


def generate_flashcards(
    notebooks_dir: Path,
    nb_id: str,
    provider_id: str = "auto",
    count: int = 10,
    model: str | None = None,
    custom_command: str | None = None,
    append: bool = False,
) -> dict[str, Any]:
    started = time.monotonic()
    try:
        card_count = max(1, min(30, int(count or 10)))
    except (TypeError, ValueError):
        card_count = 10

    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        title = str(nb.get("title") or "Çalışma Defteri")
        context = _combine_sources(nb)

    schema_example = {
        "flashcards": [
            {
                "front": "Kısa, tek odaklı soru veya kavram",
                "back": "Kaynaklara dayalı net ve anlaşılır yanıt (1-3 cümle)",
                "topic": "Alt konu adı",
            }
        ]
    }
    prompt = f"""Sen Lunax Note'ta sınav hazırlığı için bilgi kartı (flashcard) üreten bir eğitmensin.
Yalnızca aşağıdaki defter kaynaklarına dayanarak tam olarak {card_count} adet bilgi kartı üret.

Defter Başlığı: {title}

KURALLAR:
- Tüm metinler doğal, sade Türkçe olsun.
- Her kartın `front` alanı kısa bir soru/kavram, `back` alanı net ve doğru cevap, `topic` alanı kısa konu başlığı olsun.
- Kaynaklarda geçmeyen bilgi ekleme; tekrar eden kart üretme.
- ÇIKTI: Yalnızca aşağıdaki şemaya uyan GEÇERLİ JSON döndür. Ek açıklama yazma.

ŞEMA ÖRNEĞİ:
{json.dumps(schema_example, ensure_ascii=False, indent=2)}

KAYNAKLAR:
<<<
{context}
>>>
"""
    res = providers.call_provider(provider_id, prompt, model=model, custom_command=custom_command,
                                  timeout=providers.GEN_TIMEOUT)
    provider_used = res.get("provider_used") or provider_id
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if not res.get("ok"):
        raise NotebookError(502, res.get("error") or "Bilgi kartları üretilemedi.",
                            {"provider_used": provider_used, "elapsed_ms": elapsed_ms})

    try:
        parsed = providers.extract_json(res["text"])
    except ValueError as exc:
        raise NotebookError(502, f"{exc} Yanıtın başı: {res['text'][:300]}",
                            {"provider_used": provider_used, "elapsed_ms": elapsed_ms})

    if isinstance(parsed, list):
        raw_cards = parsed
    elif isinstance(parsed, dict):
        raw_cards = parsed.get("flashcards") or parsed.get("cards") or []
    else:
        raw_cards = []
    if not isinstance(raw_cards, list):
        raw_cards = []

    valid_cards: list[dict[str, Any]] = []
    for item in raw_cards:
        if not isinstance(item, dict):
            continue
        front = str(item.get("front") or "").strip()
        back = str(item.get("back") or "").strip()
        if not front or not back:
            continue
        topic = str(item.get("topic") or "Genel").strip() or "Genel"
        valid_cards.append(_clean_flashcard({
            "id": f"fc_{secrets.token_hex(4)}",
            "front": front,
            "back": back,
            "topic": topic[:80],
            "mastered": False,
            "confidence": None,
            "box": 1,
            "reviews": 0,
            "due_at": None,
            "last_reviewed_at": None,
        }))

    if not valid_cards:
        raise NotebookError(502, "Geçerli bilgi kartı üretilemedi (boş front/back).",
                            {"provider_used": provider_used, "elapsed_ms": elapsed_ms})

    now = _now_iso()
    with _nb_lock:
        latest = _load_raw_unlocked(notebooks_dir, nb_id)
        if append:
            existing = [_clean_flashcard(fc) for fc in (latest.get("flashcards") or []) if isinstance(fc, dict)]
            saved_cards = existing + valid_cards
        else:
            saved_cards = valid_cards
        latest["flashcards"] = saved_cards
        latest["updated_at"] = now
        _save_raw_unlocked(notebooks_dir, latest)

    return {
        "ok": True,
        "flashcards": saved_cards,
        "provider_used": provider_used,
        "elapsed_ms": elapsed_ms,
        "fallback_from": res.get("fallback_from"),
        "fallback_reason": res.get("fallback_reason"),
    }


def update_flashcard(
    notebooks_dir: Path,
    nb_id: str,
    fc_id: str,
    mastered: Any = None,
    confidence: Any = None,
    reset_srs: bool = False,
) -> dict[str, Any]:
    new_conf: str | None = None
    if not reset_srs:
        if confidence is not None:
            conf_str = confidence.strip().lower() if isinstance(confidence, str) else ""
            if conf_str not in VALID_CONFIDENCE:
                raise NotebookError(400, "'confidence' alanı 'easy', 'medium' veya 'hard' olmalı.")
            new_conf = conf_str
        else:
            if not isinstance(mastered, bool):
                raise NotebookError(400, "'mastered' alanı true/false, 'confidence' veya 'reset_srs' alanı gerekli.")
            new_conf = "easy" if mastered else "hard"
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        target: dict[str, Any] | None = None
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat(timespec="seconds")
        for fc in nb.get("flashcards") or []:
            if isinstance(fc, dict) and fc.get("id") == fc_id:
                if reset_srs:
                    fc["box"] = 1
                    fc["reviews"] = 0
                    fc["due_at"] = None
                    fc["last_reviewed_at"] = None
                    fc["confidence"] = None
                    fc["mastered"] = False
                else:
                    prev = _clean_flashcard(fc)
                    prev_box = prev["box"]
                    prev_reviews = prev["reviews"]
                    if new_conf == "hard":
                        box = 1
                        due_at = now_iso
                        new_mastered = False
                    elif new_conf == "medium":
                        box = max(2, min(prev_box, 4))
                        due_at = (now_dt + timedelta(days=LEITNER_DAYS[box])).isoformat(timespec="seconds")
                        new_mastered = box >= 3
                    else:  # "easy"
                        box = min(5, prev_box + 1)
                        due_at = (now_dt + timedelta(days=LEITNER_DAYS[box])).isoformat(timespec="seconds")
                        new_mastered = True
                    fc["box"] = box
                    fc["reviews"] = prev_reviews + 1
                    fc["due_at"] = due_at
                    fc["last_reviewed_at"] = now_iso
                    fc["confidence"] = new_conf
                    fc["mastered"] = new_mastered
                target = _clean_flashcard(fc)
                break
        if target is None:
            raise NotebookError(404, f"Bilgi kartı bulunamadı: {fc_id}")
        nb["updated_at"] = now_iso
        _save_raw_unlocked(notebooks_dir, nb)
    return target


def chat_with_notebook(
    notebooks_dir: Path,
    nb_id: str,
    message: str,
    provider_id: str = "auto",
    model: str | None = None,
    custom_command: str | None = None,
) -> dict[str, Any]:
    clean_msg = str(message or "").strip()
    if not clean_msg:
        raise NotebookError(400, "'message' alanı boş olamaz.")

    started = time.monotonic()
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        title = str(nb.get("title") or "Çalışma Defteri")
        context = _combine_sources(nb)
        recent_chat = [m for m in (nb.get("chat") or []) if isinstance(m, dict)][-12:]

    history_lines: list[str] = []
    for m in recent_chat:
        role_label = "Öğrenci" if m.get("role") == "user" else "Asistan"
        history_lines.append(f"{role_label}: {str(m.get('text') or '').strip()}")
    history_block = ("\nÖNCEKİ SOHBET:\n" + "\n".join(history_lines) + "\n") if history_lines else ""

    prompt = f"""Sen Lunax Note'un NotebookLM tarzı kaynak tabanlı çalışma asistanısın.
Defter Başlığı: {title}

KURALLAR:
- Yalnızca aşağıdaki DEFTER KAYNAKLARI içindeki bilgilere dayanarak yanıt ver.
- Yanıtı doğal, sade ve anlaşılır Türkçe ile yaz. Markdown kullanabilirsin.
- Mümkün olduğunda hangi kaynağa dayandığını kısaca belirt (ör. [Kaynak Adı]).
- Sorunun cevabı kaynaklarda yoksa bunu açıkça söyle ve tahmin yürütme.

DEFTER KAYNAKLARI:
<<<
{context}
>>>
{history_block}
ÖĞRENCİNİN SORUSU:
{clean_msg}
"""
    user_ts = _now_iso()
    res = providers.call_provider(provider_id, prompt, model=model, custom_command=custom_command,
                                  timeout=providers.COACH_TIMEOUT)
    provider_used = res.get("provider_used") or provider_id
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if not res.get("ok"):
        raise NotebookError(502, res.get("error") or "Defter sohbeti yanıt veremedi.",
                            {"provider_used": provider_used, "elapsed_ms": elapsed_ms})

    reply = str(res["text"]).strip()
    reply_ts = _now_iso()
    with _nb_lock:
        latest = _load_raw_unlocked(notebooks_dir, nb_id)
        chat_list = [_clean_chat_msg(m) for m in (latest.get("chat") or []) if isinstance(m, dict)]
        chat_list.append({"role": "user", "text": clean_msg, "ts": user_ts})
        chat_list.append({"role": "assistant", "text": reply, "provider_used": provider_used, "ts": reply_ts})
        if len(chat_list) > MAX_CHAT_MESSAGES:
            chat_list = chat_list[-MAX_CHAT_MESSAGES:]
        latest["chat"] = chat_list
        latest["updated_at"] = reply_ts
        _save_raw_unlocked(notebooks_dir, latest)

    return {
        "ok": True,
        "reply": reply,
        "provider_used": provider_used,
        "elapsed_ms": elapsed_ms,
        "fallback_from": res.get("fallback_from"),
        "fallback_reason": res.get("fallback_reason"),
        "chat": chat_list,
    }


def generate_pack_from_notebook(
    notebooks_dir: Path,
    nb_id: str,
    packs_dir: Path,
    provider_id: str = "auto",
    question_mode: str = "mixed",
    num_questions: int = 5,
    difficulty: str = "karışık",
    title: str | None = None,
    focus_topics: str | None = None,
    model: str | None = None,
    custom_command: str | None = None,
    subject: str | None = None,
) -> dict[str, Any]:
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        nb_title = str(nb.get("title") or "Çalışma Defteri")
        combined = _combine_sources(nb)

    pack_title = (str(title).strip() if title else "") or f"{nb_title} Sınav Paketi"
    res = providers.generate_exam_pack(
        provider_id=provider_id,
        source_text=combined,
        source_filename=f"{_slugify(nb_title, 32)}.md",
        num_questions=num_questions,
        difficulty=difficulty,
        title=pack_title,
        focus_topics=(str(focus_topics).strip() or None) if focus_topics else None,
        model=model,
        custom_command=custom_command,
        packs_dir=packs_dir,
        question_mode=question_mode,
        subject=subject,
    )
    return res


# --------------------------------------------------------------------------- bundle export / import

def export_notebook_raw(notebooks_dir: Path, nb_id: str) -> dict[str, Any]:
    """Return a detached copy of the full raw notebook JSON for bundle export."""
    with _nb_lock:
        nb = _load_raw_unlocked(notebooks_dir, nb_id)
        return json.loads(json.dumps(nb, ensure_ascii=False))


def import_bundle_notebook(notebooks_dir: Path, raw_nb: Any) -> dict[str, Any]:
    """Validate, sanitize, assign a fresh ID, and atomically save an imported notebook."""
    if not isinstance(raw_nb, dict):
        raise NotebookError(400, "İçe aktarılacak defter verisi geçersiz.")
    clean_title = str(raw_nb.get("title") or "").strip()[:160]
    if not clean_title:
        raise NotebookError(400, "Defter paketinde geçerli 'title' alanı gerekli.")
    clean_desc = str(raw_nb.get("description") or "").strip()[:1000]
    now = _now_iso()
    nb_id = f"nb_imp_{int(time.time())}_{_slugify(clean_title, 18)}_{secrets.token_hex(2)}"

    clean_sources: list[dict[str, Any]] = []
    for idx, src in enumerate(raw_nb.get("sources") or [], 1):
        if not isinstance(src, dict):
            continue
        text = str(src.get("text") or "").strip()
        if not text:
            continue
        if len(text) > MAX_SOURCE_TEXT_CHARS:
            text = text[:MAX_SOURCE_TEXT_CHARS]
        skind = str(src.get("kind") or "text").strip().lower()
        if skind not in VALID_SOURCE_KINDS:
            skind = "text"
        s_obj: dict[str, Any] = {
            "id": f"src_{secrets.token_hex(4)}",
            "name": (str(src.get("name") or f"Kaynak #{idx}").strip() or f"Kaynak #{idx}")[:160],
            "kind": skind,
            "text": text,
            "chars": len(text),
            "preview": _make_preview(text),
            "added_at": str(src.get("added_at") or now),
        }
        s_url = str(src.get("url") or "").strip()
        if s_url:
            s_obj["url"] = s_url[:1000]
        clean_sources.append(s_obj)

    clean_cards: list[dict[str, Any]] = []
    for fc in raw_nb.get("flashcards") or []:
        if not isinstance(fc, dict):
            continue
        front = str(fc.get("front") or "").strip()
        back = str(fc.get("back") or "").strip()
        if not front or not back:
            continue
        cleaned = _clean_flashcard(fc)
        cleaned["id"] = f"fc_{secrets.token_hex(4)}"
        cleaned["front"] = front
        cleaned["back"] = back
        cleaned["topic"] = (cleaned["topic"] or "Genel")[:80]
        clean_cards.append(cleaned)

    clean_chat: list[dict[str, Any]] = []
    for msg in (raw_nb.get("chat") or [])[-MAX_CHAT_MESSAGES:]:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "").strip().lower()
        text = str(msg.get("text") or "").strip()
        if role not in ("user", "assistant") or not text:
            continue
        entry: dict[str, Any] = {
            "role": role,
            "text": text,
            "ts": str(msg.get("ts") or now),
        }
        if msg.get("provider_used"):
            entry["provider_used"] = str(msg["provider_used"])
        clean_chat.append(entry)

    raw_sg = raw_nb.get("study_guide")
    study_guide: dict[str, Any] | None = None
    if isinstance(raw_sg, dict) and str(raw_sg.get("markdown") or "").strip():
        study_guide = {
            "markdown": str(raw_sg.get("markdown") or "").strip(),
            "provider_used": str(raw_sg.get("provider_used") or ""),
            "generated_at": str(raw_sg.get("generated_at") or now),
        }

    saved = {
        "id": nb_id,
        "title": clean_title,
        "description": clean_desc,
        "created_at": now,
        "updated_at": now,
        "sources": clean_sources,
        "study_guide": study_guide,
        "flashcards": clean_cards,
        "chat": clean_chat,
    }
    with _nb_lock:
        _save_raw_unlocked(notebooks_dir, saved)
    return saved


# --------------------------------------------------------------------------- Google NotebookLM Cloud bridge

def _cloud_http_error(status: int, raw: bytes) -> str:
    detail = ""
    api_status = ""
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict):
                detail = str(err.get("message") or "")
                api_status = str(err.get("status") or "")
            elif isinstance(err, str):
                detail = err
    except (json.JSONDecodeError, ValueError):
        detail = raw.decode("utf-8", errors="replace").strip()[:220]
    if api_status and api_status.lower() not in detail.lower():
        detail = f"{api_status}: {detail}".strip(": ")
    if status == 401:
        return "Google Cloud OAuth belirteci geçersiz veya süresi dolmuş. Yeniden giriş yap."
    if status == 403:
        return (f"Bu projede NotebookLM Enterprise (Discovery Engine) erişim izni yok (HTTP 403)."
                f"{(' (' + detail[:160] + ')') if detail else ''}")
    if status == 404:
        return (f"Proje veya Discovery Engine uç noktası bulunamadı. Proje kimliğini kontrol et."
                f"{(' (' + detail[:160] + ')') if detail else ''}")
    return f"Discovery Engine API hatası (HTTP {status}). {detail[:200]}".strip()


def _is_enterprise_blocked_error(err_text: str) -> bool:
    low = (err_text or "").lower()
    if not low:
        return False
    return any(
        needle in low
        for needle in (
            "403",
            "permission_denied",
            "service_disabled",
            "api has not been used",
            "enterprise",
            "erişim izni yok",
        )
    )


def _cloud_get_json(url: str, token: str, project: str | None) -> tuple[dict[str, Any] | None, str | None]:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "User-Agent": HTTP_USER_AGENT,
    }
    if project:
        headers["x-goog-user-project"] = project
    req = urllib.request.Request(url, method="GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=CLOUD_TIMEOUT) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        try:
            err_raw = exc.read()
        except OSError:
            err_raw = b""
        return None, _cloud_http_error(exc.code, err_raw)
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, TimeoutError) or "timed out" in str(reason).lower():
            return None, "Google Discovery Engine zaman aşımına uğradı."
        return None, f"Google Discovery Engine sunucusuna bağlanılamadı: {reason}"
    except TimeoutError:
        return None, "Google Discovery Engine zaman aşımına uğradı."
    except OSError as exc:
        return None, f"Ağ hatası: {exc}"
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, ValueError):
        return None, "Discovery Engine geçersiz JSON yanıtı döndü."
    if not isinstance(data, dict):
        return None, "Discovery Engine beklenmeyen yanıt biçimi döndü."
    return data, None


def list_cloud_notebooks() -> dict[str, Any]:
    """Query Google NotebookLM Enterprise Discovery Engine if credentials are configured."""
    token, project, _source = credentials.get_gcloud_token_and_project()
    account = credentials.get_gcloud_account() or ""
    gcloud_ok = credentials.gcloud_available()

    def _base(
        *,
        connected: bool,
        proj: str,
        items: list[dict[str, Any]],
        reason: str,
        enterprise_blocked: bool = False,
    ) -> dict[str, Any]:
        return {
            "ok": True,
            "connected": connected,
            "project": proj,
            "account": account,
            "gcloud_available": gcloud_ok,
            "enterprise_blocked": enterprise_blocked,
            "notebooks": items,
            "reason": reason,
            "setup_steps": list(NOTEBOOKLM_SETUP_STEPS),
        }

    if not project and not token:
        return _base(
            connected=False,
            proj="",
            items=[],
            reason="Google Cloud proje kimliği ve OAuth erişim belirteci yapılandırılmamış.",
        )
    if not project:
        return _base(
            connected=False,
            proj="",
            items=[],
            reason="Google Cloud proje kimliği (google_cloud_project) tanımlı değil.",
        )
    if not token:
        return _base(
            connected=False,
            proj=project,
            items=[],
            reason="OAuth erişim belirteci bulunamadı (gcloud oturumu kapalı ve belirteç kayıtlı değil).",
        )

    url = f"{DISCOVERY_ENGINE_BASE}/projects/{urllib.parse.quote(project, safe='')}/locations/global/notebooks:listRecentlyViewed"
    data, err = _cloud_get_json(url, token, project)
    if err or data is None:
        if _is_enterprise_blocked_error(err or ""):
            reason = (
                f"Google hesabın ({account or 'bağlı hesap'} · {project}) bağlı ancak bu projede "
                f"ücretli NotebookLM Enterprise API etkin değil. Kişisel notebooklm.google.com "
                f"defterlerin için yukarıdaki Google Takeout (.zip) içe aktarıcısını kullan."
            )
            return _base(
                connected=False,
                proj=project,
                items=[],
                reason=reason,
                enterprise_blocked=True,
            )
        return _base(
            connected=False,
            proj=project,
            items=[],
            reason=err or "NotebookLM Enterprise listesi alınamadı.",
        )

    raw_nbs = data.get("recentlyViewedNotebooks") or data.get("notebooks") or []
    items: list[dict[str, Any]] = []
    for item in raw_nbs:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        nb_id = str(item.get("notebookId") or (name.rsplit("/", 1)[-1] if name else ""))
        meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        sources = item.get("sources") if isinstance(item.get("sources"), list) else []
        items.append({
            "name": name,
            "id": nb_id,
            "title": str(item.get("title") or nb_id or "Adsız Defter"),
            "emoji": str(item.get("emoji") or ""),
            "source_count": len(sources),
            "updated_at": str(meta.get("updateTime") or item.get("updateTime") or ""),
        })
    return _base(
        connected=True,
        proj=project,
        items=items,
        reason="",
    )


def _format_cloud_sources(cloud_data: dict[str, Any], cloud_name: str) -> list[tuple[str, str]]:
    """Extract (source_name, source_text) pairs from a Discovery Engine notebook payload."""
    pairs: list[tuple[str, str]] = []
    sources = cloud_data.get("sources")
    if isinstance(sources, list):
        for idx, src in enumerate(sources, 1):
            if not isinstance(src, dict):
                continue
            s_title = str(src.get("title") or src.get("displayName") or f"Bulut Kaynağı #{idx}").strip()
            lines = [f"Kaynak: {s_title}"]
            for key in ("sourceId", "name"):
                if src.get(key):
                    lines.append(f"Kimlik: {src[key]}")
            meta = src.get("metadata") if isinstance(src.get("metadata"), dict) else {}
            settings = src.get("settings") if isinstance(src.get("settings"), dict) else {}
            for label, val in (
                ("Durum", settings.get("status") or src.get("status")),
                ("URL", meta.get("webContent", {}).get("url") if isinstance(meta.get("webContent"), dict) else None),
                ("Kelime Sayısı", meta.get("wordCount")),
                ("Güncelleme", meta.get("updateTime")),
            ):
                if val:
                    lines.append(f"{label}: {val}")
            # Include inline text/content if the API payload provides any.
            for text_key in ("text", "content", "summary", "snippet"):
                val = src.get(text_key) or meta.get(text_key)
                if isinstance(val, str) and val.strip():
                    lines.append("")
                    lines.append(val.strip())
                    break
            pairs.append((s_title, "\n".join(lines)))

    if not pairs:
        title = str(cloud_data.get("title") or cloud_name)
        summary_lines = [
            f"# {title}",
            f"Kaynak: Google NotebookLM Enterprise ({cloud_name})",
            "",
            "Bu bulut defterinde metin içeriği doğrudan API üzerinden dönmedi; "
            "ek ders notlarını 'Kaynak Ekle' ile bu deftere ekleyebilirsin.",
        ]
        pairs.append((f"{title} (Bulut Özeti)", "\n".join(summary_lines)))
    return pairs


def import_notebooklm(notebooks_dir: Path, body: dict[str, Any]) -> dict[str, Any]:
    """Create a Study Notebook from pasted NotebookLM exported text or a Cloud notebook resource."""
    if not isinstance(body, dict):
        raise NotebookError(400, "Geçersiz istek gövdesi.")

    exported_text = str(body.get("exported_text") or "").strip()
    cloud_name = str(body.get("cloud_notebook_name") or "").strip()
    explicit_title = str(body.get("title") or "").strip()

    if exported_text:
        nb_title = explicit_title or "NotebookLM İçe Aktarımı"
        nb = create_notebook(notebooks_dir, nb_title, "NotebookLM metin dışa aktarımından oluşturuldu.")
        now = _now_iso()
        src_text = exported_text[:MAX_SOURCE_TEXT_CHARS]
        src_obj = {
            "id": f"src_{secrets.token_hex(4)}",
            "name": (explicit_title or "NotebookLM Dışa Aktarımı")[:160],
            "kind": "notebooklm",
            "text": src_text,
            "chars": len(src_text),
            "preview": _make_preview(src_text),
            "added_at": now,
        }
        with _nb_lock:
            raw_nb = _load_raw_unlocked(notebooks_dir, nb["id"])
            raw_nb["sources"].append(src_obj)
            raw_nb["updated_at"] = now
            _save_raw_unlocked(notebooks_dir, raw_nb)
            return notebook_public_view(raw_nb)

    if cloud_name:
        token, project, _source = credentials.get_gcloud_token_and_project()
        if not token:
            raise NotebookError(400, "Google Cloud OAuth erişim belirteci bulunamadı. Önce Ayarlar'dan bağlan.")
        resource = cloud_name.lstrip("/")
        if SIMPLE_ID_RE.match(resource) and project:
            resource = f"projects/{project}/locations/global/notebooks/{resource}"
        if not CLOUD_NAME_RE.match(resource):
            raise NotebookError(400, "Geçersiz 'cloud_notebook_name' biçimi.")
        # Extract project from resource if local project isn't set.
        res_project = project or resource.split("/")[1]
        url = f"{DISCOVERY_ENGINE_BASE}/{resource}"
        data, err = _cloud_get_json(url, token, res_project)
        if err or data is None:
            raise NotebookError(502, err or "Bulut defteri okunamadı.")

        nb_title = explicit_title or str(data.get("title") or resource.rsplit("/", 1)[-1])
        nb = create_notebook(notebooks_dir, nb_title, f"Google NotebookLM Enterprise içe aktarımı ({resource}).")
        source_pairs = _format_cloud_sources(data, resource)
        now = _now_iso()
        with _nb_lock:
            raw_nb = _load_raw_unlocked(notebooks_dir, nb["id"])
            for s_name, s_text in source_pairs:
                clipped = s_text[:MAX_SOURCE_TEXT_CHARS]
                raw_nb["sources"].append({
                    "id": f"src_{secrets.token_hex(4)}",
                    "name": s_name[:160],
                    "kind": "notebooklm",
                    "text": clipped,
                    "chars": len(clipped),
                    "preview": _make_preview(clipped),
                    "added_at": now,
                })
            raw_nb["updated_at"] = now
            _save_raw_unlocked(notebooks_dir, raw_nb)
            return notebook_public_view(raw_nb)

    raise NotebookError(400, "İçe aktarmak için 'exported_text' veya 'cloud_notebook_name' gerekli.")


# --------------------------------------------------------------------------- Google Takeout ZIP importer

def _read_zip_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, max_bytes: int) -> bytes:
    """Safely read a single ZIP entry with encryption and decompressed size guards."""
    if info.flag_bits & 0x1:
        raise NotebookError(400, "ZIP arşivi şifreli olduğu için okunamıyor.", code="file_encrypted")
    if max_bytes <= 0:
        raise NotebookError(400, "Arşiv açılmış boyut sınırını (200 MB) aşıyor.", code="archive_too_large")
    out = bytearray()
    try:
        with zf.open(info, "r") as fp:
            while True:
                chunk = fp.read(65536)
                if not chunk:
                    break
                out.extend(chunk)
                if len(out) > max_bytes:
                    raise NotebookError(
                        400,
                        "Arşiv açılmış boyut sınırını (200 MB) aşıyor.",
                        code="archive_too_large",
                    )
    except NotebookError:
        raise
    except _TAKEOUT_ZIP_EXC as exc:
        msg_low = str(exc).lower()
        if "encrypted" in msg_low or "password" in msg_low:
            raise NotebookError(400, "ZIP arşivi şifreli olduğu için okunamıyor.", code="file_encrypted") from exc
        raise NotebookError(400, "ZIP arşivi bozuk veya okunamıyor.", code="file_corrupt") from exc
    return bytes(out)


def _extract_takeout_json_blocks(obj: Any, depth: int = 0) -> list[str]:
    if depth > 6:
        return []
    if isinstance(obj, list):
        blocks: list[str] = []
        for item in obj:
            if isinstance(item, str):
                cleaned = item.strip()
                if cleaned:
                    blocks.append(cleaned)
            elif isinstance(item, (dict, list)):
                blocks.extend(_extract_takeout_json_blocks(item, depth + 1))
        return blocks

    if not isinstance(obj, dict):
        return []

    title = ""
    for key in _TAKEOUT_TITLE_KEYS:
        val = obj.get(key)
        if isinstance(val, str) and val.strip():
            title = val.strip()
            break

    body_parts: list[str] = []
    for key in _TAKEOUT_TEXT_KEYS:
        val = obj.get(key)
        if isinstance(val, str):
            cleaned = val.strip()
            if cleaned:
                body_parts.append(cleaned)
        elif isinstance(val, (dict, list)):
            body_parts.extend(_extract_takeout_json_blocks(val, depth + 1))

    child_parts: list[str] = []
    for key in _TAKEOUT_LIST_KEYS:
        val = obj.get(key)
        if isinstance(val, str):
            cleaned = val.strip()
            if cleaned:
                body_parts.append(cleaned)
        elif isinstance(val, (dict, list)):
            child_parts.extend(_extract_takeout_json_blocks(val, depth + 1))

    if not body_parts and not child_parts:
        return []

    pieces: list[str] = []
    if title:
        prefix = "#" if depth == 0 else "##"
        pieces.append(f"{prefix} {title}")
    pieces.extend(body_parts)
    pieces.extend(child_parts)
    return ["\n\n".join(pieces)]


def _takeout_json_to_markdown(raw_bytes: bytes) -> str | None:
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            decoded = raw_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return None
    try:
        data = json.loads(decoded)
    except (json.JSONDecodeError, ValueError):
        return None
    blocks = _extract_takeout_json_blocks(data, depth=0)
    if not blocks:
        return None
    rendered = "\n\n".join(b for b in blocks if b.strip()).strip()
    return rendered or None


def _takeout_group_name(dir_parts: list[str], default_title: str) -> str:
    for idx, part in enumerate(dir_parts):
        if part.lower() == "notebooklm":
            if idx + 1 < len(dir_parts):
                return dir_parts[idx + 1]
            return default_title
    if dir_parts:
        return dir_parts[0]
    return default_title


def import_notebooklm_takeout_zip(
    notebooks_dir: Path,
    raw_bytes: bytes,
    extract_fn: Callable[[bytes, str], Any],
    filename: str = "takeout.zip",
) -> dict[str, Any]:
    """Bulk-import Google Takeout NotebookLM .zip archives into Study Notebooks."""
    if not raw_bytes:
        raise NotebookError(400, "Yüklenen ZIP arşivi boş.", code="file_corrupt")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except _TAKEOUT_ZIP_EXC as exc:
        msg_low = str(exc).lower()
        if "encrypted" in msg_low or "password" in msg_low:
            raise NotebookError(400, "ZIP arşivi şifreli olduğu için okunamıyor.", code="file_encrypted") from exc
        raise NotebookError(400, "Geçerli bir ZIP arşivi değil veya dosya bozuk.", code="file_corrupt") from exc

    stem = Path((filename or "").replace("\\", "/")).stem.strip()
    default_title = stem if (stem and not stem.startswith(".")) else "NotebookLM Takeout"

    groups: dict[str, list[tuple[str, str]]] = {}
    skipped = 0
    readable_count = 0
    total_uncompressed = 0
    saw_encrypted = False

    with zf:
        infos = zf.infolist()
        if len(infos) > TAKEOUT_MAX_ZIP_ENTRIES:
            raise NotebookError(400, "Arşiv izin verilen dosya sayısı sınırını aşıyor.", code="archive_too_large")

        for info in infos:
            norm_name = (info.filename or "").replace("\\", "/")
            if info.is_dir() or not norm_name or norm_name.endswith("/"):
                continue
            if norm_name.startswith("/") or re.match(r"^[A-Za-z]:", norm_name):
                continue
            posix_path = PurePosixPath(norm_name)
            parts = [p for p in posix_path.parts if p not in ("", ".")]
            if not parts or ".." in parts:
                continue
            if any(p == "__MACOSX" or p.startswith(".") for p in parts):
                continue
            basename = parts[-1]
            lower_base = basename.lower()
            if lower_base in (".ds_store", "archive_browser.html") or basename.startswith("._"):
                if lower_base == "archive_browser.html":
                    skipped += 1
                continue

            ext = posix_path.suffix.lower()
            if ext != ".json" and ext not in _TAKEOUT_EXTRACT_EXTS:
                if info.flag_bits & 0x1:
                    saw_encrypted = True
                skipped += 1
                continue

            if readable_count >= TAKEOUT_MAX_FILES:
                raise NotebookError(
                    400,
                    f"Arşiv en fazla {TAKEOUT_MAX_FILES} okunabilir dosya içerebilir.",
                    code="archive_too_large",
                )

            remaining = TAKEOUT_MAX_TOTAL_BYTES - total_uncompressed
            member_bytes = _read_zip_member(zf, info, remaining)
            total_uncompressed += len(member_bytes)
            readable_count += 1

            text: str | None = None
            if ext == ".json":
                text = _takeout_json_to_markdown(member_bytes)
            else:
                extracted = extract_fn(member_bytes, basename)
                if isinstance(extracted, tuple):
                    extracted = extracted[0] if extracted else None
                if isinstance(extracted, str):
                    text = extracted.strip() or None

            if not text:
                skipped += 1
                continue

            text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
            if not text:
                skipped += 1
                continue
            if len(text) > MAX_SOURCE_TEXT_CHARS:
                text = text[:MAX_SOURCE_TEXT_CHARS]

            group_key = _takeout_group_name(parts[:-1], default_title)
            clean_group = re.sub(r"\s+", " ", group_key).strip()[:160] or default_title
            groups.setdefault(clean_group, []).append((basename[:160], text))

    if not groups:
        if saw_encrypted:
            raise NotebookError(400, "ZIP arşivi şifreli olduğu için okunamıyor.", code="file_encrypted")
        raise NotebookError(
            400,
            "Arşiv içinde içe aktarılacak NotebookLM notu veya belgesi bulunamadı.",
            code="file_corrupt",
        )

    created_summaries: list[dict[str, Any]] = []
    for nb_title, source_items in groups.items():
        created = create_notebook(
            notebooks_dir,
            nb_title,
            description="Google NotebookLM Takeout'tan içe aktarıldı",
        )
        now = _now_iso()
        with _nb_lock:
            raw_nb = _load_raw_unlocked(notebooks_dir, created["id"])
            for src_name, src_text in source_items:
                raw_nb["sources"].append({
                    "id": f"src_{secrets.token_hex(4)}",
                    "name": src_name,
                    "kind": "notebooklm",
                    "text": src_text,
                    "chars": len(src_text),
                    "preview": _make_preview(src_text),
                    "added_at": now,
                })
            raw_nb["updated_at"] = now
            _save_raw_unlocked(notebooks_dir, raw_nb)
            created_summaries.append(notebook_summary(raw_nb))

    return {
        "ok": True,
        "imported_count": len(created_summaries),
        "skipped_count": skipped,
        "notebooks": created_summaries,
    }

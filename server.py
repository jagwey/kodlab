#!/usr/bin/env python3
"""KodLab local HTTP server (stdlib only). Binds to 127.0.0.1 by default or 0.0.0.0 with --lan."""

from __future__ import annotations

import argparse
import base64
import binascii
import errno
import ipaddress
import json
import mimetypes
import os
import re
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import credentials  # noqa: E402
import notebooks  # noqa: E402
import providers  # noqa: E402
import runner  # noqa: E402

APP_NAME = "Lunax Note"
APP_VERSION = "3.0.0"
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY = 15 * 1024 * 1024


def _is_writable_dir(path: Path) -> bool:
    try:
        return path.is_dir() and os.access(path, os.W_OK | os.X_OK)
    except OSError:
        return False


def _resolve_user_dir() -> Path:
    env_dir = (os.environ.get("KODLAB_USER_DIR") or "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    if _is_writable_dir(BASE_DIR):
        return BASE_DIR
    return Path.home() / ".local" / "share" / "kodlab"


STATIC_DIR = BASE_DIR / "static"
BUILTIN_PACKS_DIR = BASE_DIR / "packs"
USER_DIR = _resolve_user_dir()
USER_PACKS_DIR = USER_DIR / "packs"
PACKS_DIR = USER_PACKS_DIR
DATA_DIR = USER_DIR / "data"
PROGRESS_FILE = DATA_DIR / "progress.json"
NOTEBOOKS_DIR = DATA_DIR / "notebooks"

CAMP_DIR = Path.home() / "Masaüstü" / "Python_Sinav_Kampi"
PRESETS = [
    {"id": "ders_notu", "name": "Python Sınav Kampı — Ders Notu", "filename": "00_DERS_NOTU_ACIK_CALISIR.py"},
    {"id": "sinav_kilavuzu", "name": "Python Sınav Kampı — Sınav Kılavuzu", "filename": "SINAV_KILAVUZU.md"},
]
CHEATSHEET_FILE = CAMP_DIR / "SINAV_KILAVUZU.md"

PACK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,120}$")
_progress_lock = threading.Lock()
_packs_lock = threading.Lock()

BUILTIN_CHEATSHEET = """# Python Hızlı Başvuru

## Operatörler
- `//` tam bölme, `%` mod, `**` üs. Öncelik: `**` > `* / // %` > `+ -`
- Bileşik atama: `x += 1`, `x *= 2`, `x //= 3`
- `round(x, 2)` iki basamağa yuvarlar (banker's rounding: `round(2.5) == 2`).

## String
- `s.upper()`, `s.lower()`, `s.strip()`, `s.split(",")`, `",".join(liste)`
- `s.replace("a", "b")`, `s.find("x")` (yoksa -1), `s.count("a")`
- Dilimleme: `s[1:4]`, `s[::-1]` (ters), `s[-1]` (son karakter)
- f-string: `f"{ad} {yas:.2f}"`

## Liste / Demet / Küme / Sözlük
- `l.append(x)`, `l.extend([..])`, `l.insert(i, x)`, `l.pop()`, `l.remove(x)`, `l.sort()`, `sorted(l)`
- Liste üreteci: `[x * 2 for x in l if x > 0]`
- Demet değişmez: `t = (1, 2)`; tek elemanlı `(1,)`
- Küme: `a | b` birleşim, `a & b` kesişim, `a - b` fark
- Sözlük: `d.get(k, varsayilan)`, `d.items()`, `d.keys()`, `d.values()`, `d.setdefault(k, [])`

## Kontrol Akışı
- `for i in range(bas, bitis, adim)` — bitiş dahil değil
- `for i, x in enumerate(l)`, `for a, b in zip(l1, l2)`
- `while` + `break` / `continue`; `for ... else` döngü kırılmadıysa çalışır

## Fonksiyonlar
- Varsayılan parametre: `def f(x, y=0)`; değişebilir varsayılan (`[]`) kullanma
- `*args`, `**kwargs`; `lambda x: x * 2`
- Özyinelemede taban durumu unutma
- Fonksiyon içinde global değişkeni değiştireceksen `global ad`

## Sınıflar
```python
class Hesap:
    def __init__(self, sahip, bakiye=0):
        self.sahip = sahip
        self.bakiye = bakiye

    def yatir(self, miktar):
        if miktar <= 0:
            raise ValueError("Miktar pozitif olmalı")
        self.bakiye += miktar
        return self.bakiye

    def __str__(self):
        return f"{self.sahip}: {self.bakiye}"
```
- Kalıtım: `class Alt(Ust):` ve `super().__init__(...)`

## Hatalar
- `try / except ValueError as e / else / finally`
- `raise TypeError("mesaj")`

## Sık Tuzaklar
- `print` ile `return` aynı şey değil: testler dönüş değerine bakar.
- `=` atama, `==` karşılaştırma.
- Listeyi döngüde gezerken aynı listeden eleman silme.
- `input()` sınav fonksiyonlarında kullanılmaz; parametre al.
"""


# --------------------------------------------------------------------------- storage helpers

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}_{threading.get_ident()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _load_progress_unlocked() -> dict[str, Any]:
    try:
        data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"questions": {}}
    except (OSError, json.JSONDecodeError):
        # Keep a copy of a corrupt file instead of silently losing it.
        try:
            PROGRESS_FILE.replace(PROGRESS_FILE.with_suffix(f".corrupt_{int(time.time())}.json"))
        except OSError:
            pass
        return {"questions": {}}
    if not isinstance(data, dict) or not isinstance(data.get("questions"), dict):
        return {"questions": {}}
    return data


def load_progress() -> dict[str, Any]:
    with _progress_lock:
        return _load_progress_unlocked()


def _empty_entry() -> dict[str, Any]:
    return {"code": "", "selected_index": None, "passed": False, "passed_count": 0, "total_count": 0,
            "attempts": 0, "solved_at": None}


def _question_type(q: Any) -> str:
    return "mcq" if isinstance(q, dict) and q.get("type") == "mcq" else "code"


def _mode_from_counts(mcq_count: int, code_count: int) -> str:
    if mcq_count and not code_count:
        return "mcq"
    if mcq_count and code_count:
        return "mixed"
    return "code"


def _valid_option_index(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 3


def _pack_search_dirs() -> list[Path]:
    dirs: list[Path] = []
    seen: set[Path] = set()
    for d in (USER_PACKS_DIR, BUILTIN_PACKS_DIR):
        try:
            key = d.resolve()
        except OSError:
            key = d
        if key not in seen:
            seen.add(key)
            dirs.append(d)
    return dirs


def _pack_path(pack_id: str, directory: Path | None = None) -> Path | None:
    if not PACK_ID_RE.match(pack_id or ""):
        return None
    return (directory or USER_PACKS_DIR) / f"{pack_id}.json"


def load_pack(pack_id: str) -> dict[str, Any] | None:
    if not PACK_ID_RE.match(pack_id or ""):
        return None
    for directory in _pack_search_dirs():
        path = directory / f"{pack_id}.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict):
            return data
    return None


def list_packs() -> list[dict[str, Any]]:
    progress = load_progress()["questions"]
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for directory in _pack_search_dirs():
        if not directory.is_dir():
            continue
        for path in directory.glob("*.json"):
            try:
                pack = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(pack, dict):
                continue
            pid = str(pack.get("id") or path.stem)
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
            questions = [q for q in (pack.get("questions") or []) if isinstance(q, dict)]
            qids = [q.get("id") for q in questions]
            mcq_count = sum(1 for q in questions if _question_type(q) == "mcq")
            code_count = len(questions) - mcq_count
            total_points = 0
            for q in questions:
                try:
                    total_points += int(q.get("points", 0))
                except (TypeError, ValueError, AttributeError):
                    pass
            out.append({
                "id": pid,
                "title": pack.get("title") or path.stem,
                "description": pack.get("description") or "",
                "builtin": bool(pack.get("builtin")),
                "order": pack.get("order", 100),
                "exam_minutes": pack.get("exam_minutes", 40),
                "provider": pack.get("provider") or ("builtin" if pack.get("builtin") else ""),
                "question_mode": _mode_from_counts(mcq_count, code_count),
                "mcq_count": mcq_count,
                "code_count": code_count,
                "question_count": len(qids),
                "total_points": total_points,
                "created_at": pack.get("created_at") or "",
                "solved_count": sum(1 for qid in qids if progress.get(qid, {}).get("passed")),
            })

    def sort_key(p: dict[str, Any]) -> tuple[int, float, str]:
        try:
            order = int(p["order"])
        except (TypeError, ValueError):
            order = 100
        # Custom packs: newest first.
        created = p.get("created_at") or ""
        newest = -datetime.fromisoformat(created).timestamp() if created and not p["builtin"] else 0.0
        return (order, newest, str(p["id"]))

    try:
        out.sort(key=sort_key)
    except ValueError:
        out.sort(key=lambda p: (int(p["order"]) if str(p["order"]).isdigit() else 100, str(p["id"])))
    return out


def find_question(pack_id: str | None, question_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if pack_id:
        pack = load_pack(pack_id)
        if pack:
            for q in pack.get("questions") or []:
                if isinstance(q, dict) and q.get("id") == question_id:
                    return pack, q
        return pack, None
    seen_stems: set[str] = set()
    for directory in _pack_search_dirs():
        if not directory.is_dir():
            continue
        for path in directory.glob("*.json"):
            if path.stem in seen_stems:
                continue
            seen_stems.add(path.stem)
            pack = load_pack(path.stem)
            if not pack:
                continue
            for q in pack.get("questions") or []:
                if isinstance(q, dict) and q.get("id") == question_id:
                    return pack, q
    return None, None


def get_lan_ipv4_addresses() -> list[str]:
    """Detect local non-loopback IPv4 addresses using only stdlib socket."""
    candidates: list[str] = []

    def _add(ip: str) -> None:
        try:
            addr = ipaddress.IPv4Address(ip)
        except ValueError:
            return
        if addr.is_loopback or addr.is_unspecified or addr.is_link_local or addr.is_multicast:
            return
        s = str(addr)
        if s not in candidates:
            candidates.append(s)

    # Primary outbound interface IP (UDP connect sends no packets).
    for probe in ("10.255.255.255", "192.0.2.1", "8.8.8.8"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.2)
                sock.connect((probe, 80))
                _add(sock.getsockname()[0])
                if candidates:
                    break
        except OSError:
            continue

    # Secondary hostname resolution for any additional interfaces.
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if info and info[4]:
                _add(str(info[4][0]))
    except OSError:
        pass

    return candidates


# --------------------------------------------------------------------------- file extraction

def extract_text(filename: str, raw: bytes) -> tuple[str | None, str | None]:
    """Returns (text, error)."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf":
        pdftotext = "/usr/bin/pdftotext"
        if not os.path.exists(pdftotext):
            return None, "PDF okumak için pdftotext gerekli (poppler-utils paketi)."
        try:
            proc = subprocess.run([pdftotext, "-layout", "-enc", "UTF-8", "-", "-"], input=raw,
                                  capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return None, "PDF çözümleme zaman aşımına uğradı."
        if proc.returncode != 0:
            return None, f"PDF okunamadı: {proc.stderr.decode('utf-8', 'replace')[:300]}"
        text = proc.stdout.decode("utf-8", errors="replace")
        if not text.strip():
            return None, "PDF'ten metin çıkmadı (taranmış görüntü olabilir)."
        return text, None
    if ext == ".ipynb":
        try:
            nb = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return None, f"Notebook JSON okunamadı: {exc}"
        parts: list[str] = []
        for cell in nb.get("cells", []) if isinstance(nb, dict) else []:
            if not isinstance(cell, dict):
                continue
            src = cell.get("source", "")
            src = "".join(src) if isinstance(src, list) else str(src)
            if not src.strip():
                continue
            if cell.get("cell_type") == "code":
                parts.append(f"```python\n{src.rstrip()}\n```")
            else:
                parts.append(src.rstrip())
        return "\n\n".join(parts), None
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc), None
        except UnicodeDecodeError:
            continue
    if b"\x00" in raw[:4096]:
        return None, "Dosya ikili (binary) görünüyor; metin, kod, .pdf veya .ipynb yükle."
    try:
        return raw.decode("cp1254"), None
    except UnicodeDecodeError:
        return raw.decode("latin-1"), None


def preset_list() -> list[dict[str, Any]]:
    out = []
    for p in PRESETS:
        path = CAMP_DIR / p["filename"]
        if path.is_file():
            out.append({**p, "size": path.stat().st_size})
    return out


# --------------------------------------------------------------------------- HTTP handler

class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class KodLabHandler(BaseHTTPRequestHandler):
    server_version = f"LunaxNote/{APP_VERSION}"
    protocol_version = "HTTP/1.1"

    # ---- plumbing
    def log_message(self, fmt: str, *args: Any) -> None:  # quieter log
        if os.environ.get("KODLAB_QUIET"):
            return
        sys.stderr.write(f"[{self.log_date_time_string()}] {fmt % args}\n")

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_error_json(self, status: int, message: str, extra: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"ok": False, "error": message}
        if extra:
            payload.update(extra)
        self._send_json(payload, status)

    def _read_json(self) -> dict[str, Any]:
        length_hdr = self.headers.get("Content-Length")
        if length_hdr is None:
            raise ApiError(411, "Content-Length başlığı gerekli.")
        try:
            length = int(length_hdr)
        except ValueError:
            raise ApiError(400, "Geçersiz Content-Length.")
        if length < 0:
            raise ApiError(400, "Geçersiz Content-Length.")
        if length > MAX_BODY:
            self.close_connection = True
            raise ApiError(413, "İstek gövdesi 15 MB sınırını aşıyor.")
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, f"Geçersiz JSON: {exc}")
        if not isinstance(data, dict):
            raise ApiError(400, "JSON gövdesi bir nesne olmalı.")
        return data

    def _serve_file(self, path: Path) -> None:
        try:
            data = path.read_bytes()
        except OSError:
            self._send_error_json(404, "Dosya bulunamadı.")
            return
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self._send_cors_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _dispatch(self, method: str) -> None:
        path = urlsplit(self.path).path
        try:
            if method in ("GET", "HEAD"):
                self._route_get(path)
            elif method == "POST":
                self._route_post(path)
            elif method == "DELETE":
                self._route_delete(path)
            else:
                self._send_error_json(405, "Desteklenmeyen yöntem.")
        except ApiError as exc:
            self._send_error_json(exc.status, exc.message)
        except notebooks.NotebookError as exc:
            self._send_error_json(exc.status, exc.message, exc.extra)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            try:
                self._send_error_json(500, f"Sunucu hatası: {type(exc).__name__}: {exc}")
            except OSError:
                pass

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Access-Control-Max-Age", "86400")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("HEAD")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")

    # ---- GET
    def _route_get(self, path: str) -> None:
        if path in ("/", "/index.html"):
            index = STATIC_DIR / "index.html"
            if not index.is_file():
                self._send_error_json(404, "static/index.html bulunamadı.")
                return
            self._serve_file(index)
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/"):])
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/health":
            self._send_json({"ok": True, "app": APP_NAME, "version": APP_VERSION})
            return
        if path == "/api/network-info":
            bound_host = str(self.server.server_address[0])
            bound_port = int(self.server.server_address[1])
            lan_urls = [f"http://{ip}:{bound_port}" for ip in get_lan_ipv4_addresses()]
            self._send_json({"ok": True, "host": bound_host, "port": bound_port, "lan_urls": lan_urls})
            return
        if path == "/api/credentials":
            self._send_json({"ok": True, "credentials": credentials.masked_credentials()})
            return
        if path == "/api/providers":
            self._send_json({"ok": True, "providers": providers.get_providers()})
            return
        if path == "/api/packs":
            with _packs_lock:
                self._send_json({"ok": True, "packs": list_packs()})
            return
        m = re.fullmatch(r"/api/packs/([^/]+)", path)
        if m:
            pack_id = unquote(m.group(1))
            pack = load_pack(pack_id)
            if pack is None:
                raise ApiError(404, f"Paket bulunamadı: {pack_id}")
            qprog = load_progress()["questions"]
            progress = {}
            for q in pack.get("questions") or []:
                qid = q.get("id") if isinstance(q, dict) else None
                if qid and qid in qprog:
                    progress[qid] = {**_empty_entry(), **qprog[qid]}
            self._send_json({"ok": True, "pack": pack, "progress": progress})
            return
        if path == "/api/notebooks":
            self._send_json({"ok": True, "notebooks": notebooks.list_notebooks(NOTEBOOKS_DIR)})
            return
        m = re.fullmatch(r"/api/notebooks/([^/]+)", path)
        if m:
            nb_id = unquote(m.group(1))
            nb = notebooks.get_notebook(NOTEBOOKS_DIR, nb_id)
            self._send_json({"ok": True, "notebook": nb})
            return
        if path == "/api/notebooklm/cloud":
            self._send_json(notebooks.list_cloud_notebooks())
            return
        if path == "/api/preset-notes":
            self._send_json({"ok": True, "presets": preset_list()})
            return
        m = re.fullmatch(r"/api/preset-notes/([^/]+)", path)
        if m:
            pid = unquote(m.group(1))
            preset = next((p for p in PRESETS if p["id"] == pid), None)
            if not preset:
                raise ApiError(404, f"Hazır not bulunamadı: {pid}")
            fpath = CAMP_DIR / preset["filename"]
            if not fpath.is_file():
                raise ApiError(404, f"Dosya bulunamadı: {fpath}")
            text, err = extract_text(fpath.name, fpath.read_bytes())
            if err or text is None:
                raise ApiError(400, err or "Dosya okunamadı.")
            self._send_json({"ok": True, "filename": fpath.name, "text": text})
            return
        if path == "/api/cheatsheet":
            if CHEATSHEET_FILE.is_file():
                try:
                    md = CHEATSHEET_FILE.read_text(encoding="utf-8")
                    self._send_json({"ok": True, "title": "Sınav Kılavuzu", "markdown": md})
                    return
                except (OSError, UnicodeDecodeError):
                    pass
            self._send_json({"ok": True, "title": "Python Hızlı Başvuru", "markdown": BUILTIN_CHEATSHEET})
            return
        raise ApiError(404, f"Bulunamadı: {path}")

    def _serve_static(self, rel: str) -> None:
        rel = unquote(rel)
        if not rel or "\x00" in rel:
            raise ApiError(404, "Dosya bulunamadı.")
        root = STATIC_DIR.resolve()
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            raise ApiError(403, "Erişim reddedildi.")
        if not target.is_file():
            raise ApiError(404, "Dosya bulunamadı.")
        self._serve_file(target)

    # ---- DELETE
    def _route_delete(self, path: str) -> None:
        m = re.fullmatch(r"/api/packs/([^/]+)", path)
        if m:
            pack_id = unquote(m.group(1))
            ppath = _pack_path(pack_id, USER_PACKS_DIR)
            if ppath is None:
                raise ApiError(400, "Geçersiz paket kimliği.")
            with _packs_lock:
                pack = load_pack(pack_id)
                if pack is None:
                    raise ApiError(404, f"Paket bulunamadı: {pack_id}")
                if pack.get("builtin"):
                    raise ApiError(400, "Yerleşik paketler silinemez.")
                if not ppath.is_file():
                    raise ApiError(403, "Bu paket salt okunur dizinde olduğu için silinemez.")
                ppath.unlink(missing_ok=True)
            self._send_json({"ok": True, "deleted": pack_id})
            return

        m = re.fullmatch(r"/api/notebooks/([^/]+)/sources/([^/]+)", path)
        if m:
            nb_id = unquote(m.group(1))
            src_id = unquote(m.group(2))
            deleted = notebooks.delete_source(NOTEBOOKS_DIR, nb_id, src_id)
            self._send_json({"ok": True, "deleted": deleted})
            return

        m = re.fullmatch(r"/api/notebooks/([^/]+)", path)
        if m:
            nb_id = unquote(m.group(1))
            deleted = notebooks.delete_notebook(NOTEBOOKS_DIR, nb_id)
            self._send_json({"ok": True, "deleted": deleted})
            return

        raise ApiError(404, f"Bulunamadı: {path}")

    # ---- POST
    def _route_post(self, path: str) -> None:
        handlers = {
            "/api/credentials": self._post_credentials,
            "/api/providers/login": self._post_login,
            "/api/providers/test": self._post_provider_test,
            "/api/run-tests": self._post_run_tests,
            "/api/run-scratch": self._post_run_scratch,
            "/api/progress/save": self._post_progress_save,
            "/api/check-mcq": self._post_check_mcq,
            "/api/progress/reset": self._post_progress_reset,
            "/api/extract-file": self._post_extract_file,
            "/api/generate-pack": self._post_generate_pack,
            "/api/ai-coach": self._post_ai_coach,
            "/api/notebooks": self._post_notebook_create,
            "/api/notebooklm/import": self._post_notebooklm_import,
        }
        handler = handlers.get(path)
        if handler is not None:
            handler(self._read_json())
            return

        m = re.fullmatch(r"/api/notebooks/([^/]+)/sources", path)
        if m:
            self._post_notebook_add_source(unquote(m.group(1)), self._read_json())
            return
        m = re.fullmatch(r"/api/notebooks/([^/]+)/study-guide", path)
        if m:
            self._post_notebook_study_guide(unquote(m.group(1)), self._read_json())
            return
        m = re.fullmatch(r"/api/notebooks/([^/]+)/flashcards", path)
        if m:
            self._post_notebook_flashcards(unquote(m.group(1)), self._read_json())
            return
        m = re.fullmatch(r"/api/notebooks/([^/]+)/flashcards/([^/]+)", path)
        if m:
            self._post_notebook_flashcard_update(unquote(m.group(1)), unquote(m.group(2)), self._read_json())
            return
        m = re.fullmatch(r"/api/notebooks/([^/]+)/chat", path)
        if m:
            self._post_notebook_chat(unquote(m.group(1)), self._read_json())
            return
        m = re.fullmatch(r"/api/notebooks/([^/]+)/generate-pack", path)
        if m:
            self._post_notebook_generate_pack(unquote(m.group(1)), self._read_json())
            return

        # Drain body so keep-alive stays sane.
        try:
            self._read_json()
        except ApiError:
            pass
        raise ApiError(404, f"Bulunamadı: {path}")

    def _post_credentials(self, body: dict[str, Any]) -> None:
        try:
            masked = credentials.update_credentials(body)
        except ValueError as exc:
            raise ApiError(400, str(exc))
        self._send_json({"ok": True, "credentials": masked})

    def _post_notebook_create(self, body: dict[str, Any]) -> None:
        nb = notebooks.create_notebook(
            NOTEBOOKS_DIR,
            title=str(body.get("title") or ""),
            description=str(body.get("description") or ""),
        )
        self._send_json({"ok": True, "notebook": nb})

    def _post_notebook_add_source(self, nb_id: str, body: dict[str, Any]) -> None:
        source, nb = notebooks.add_source(NOTEBOOKS_DIR, nb_id, body, extract_text)
        self._send_json({"ok": True, "source": source, "notebook": nb})

    def _post_notebook_study_guide(self, nb_id: str, body: dict[str, Any]) -> None:
        res = notebooks.generate_study_guide(
            NOTEBOOKS_DIR,
            nb_id,
            provider_id=str(body.get("provider_id") or "auto"),
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
        )
        self._send_json(res)

    def _post_notebook_flashcards(self, nb_id: str, body: dict[str, Any]) -> None:
        res = notebooks.generate_flashcards(
            NOTEBOOKS_DIR,
            nb_id,
            provider_id=str(body.get("provider_id") or "auto"),
            count=body.get("count") or 10,
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
            append=bool(body.get("append")),
        )
        self._send_json(res)

    def _post_notebook_flashcard_update(self, nb_id: str, fc_id: str, body: dict[str, Any]) -> None:
        if "mastered" not in body:
            raise ApiError(400, "'mastered' alanı gerekli.")
        fc = notebooks.update_flashcard(NOTEBOOKS_DIR, nb_id, fc_id, body.get("mastered"))
        self._send_json({"ok": True, "flashcard": fc})

    def _post_notebook_chat(self, nb_id: str, body: dict[str, Any]) -> None:
        res = notebooks.chat_with_notebook(
            NOTEBOOKS_DIR,
            nb_id,
            message=str(body.get("message") or ""),
            provider_id=str(body.get("provider_id") or "auto"),
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
        )
        self._send_json(res)

    def _post_notebook_generate_pack(self, nb_id: str, body: dict[str, Any]) -> None:
        res = notebooks.generate_pack_from_notebook(
            NOTEBOOKS_DIR,
            nb_id,
            packs_dir=USER_PACKS_DIR,
            provider_id=str(body.get("provider_id") or "auto"),
            question_mode=str(body.get("question_mode") or "mixed"),
            num_questions=body.get("num_questions") or 5,
            difficulty=str(body.get("difficulty") or "karışık"),
            title=(str(body["title"]).strip() or None) if body.get("title") else None,
            focus_topics=(str(body["focus_topics"]).strip() or None) if body.get("focus_topics") else None,
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
        )
        self._send_json(res, 200 if res.get("ok") else 502)

    def _post_notebooklm_import(self, body: dict[str, Any]) -> None:
        nb = notebooks.import_notebooklm(NOTEBOOKS_DIR, body)
        self._send_json({"ok": True, "notebook": nb})

    def _post_login(self, body: dict[str, Any]) -> None:
        pid = str(body.get("provider_id") or "")
        res = providers.open_login_terminal(pid)
        self._send_json(res, 200 if res.get("ok") else 400)

    def _post_provider_test(self, body: dict[str, Any]) -> None:
        pid = str(body.get("provider_id") or "auto")
        res = providers.test_provider(
            provider_id=pid,
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
        )
        self._send_json(res, 200)

    def _post_run_tests(self, body: dict[str, Any]) -> None:
        code = body.get("code")
        if not isinstance(code, str):
            raise ApiError(400, "'code' alanı metin olmalı.")
        question_id = body.get("question_id")
        tests = body.get("tests")
        if question_id:
            _, q = find_question(body.get("pack_id"), str(question_id))
            if q is None:
                raise ApiError(404, f"Soru bulunamadı: {question_id}")
            tests = q.get("tests") or []
        if not isinstance(tests, list) or not tests:
            raise ApiError(400, "Test listesi yok (pack_id+question_id veya tests gönder).")
        clean_tests = [{"name": str(t.get("name") or f"test {i}"), "code": str(t.get("code") or "")}
                       for i, t in enumerate(tests, 1) if isinstance(t, dict)]
        res = runner.run_question_tests(code, clean_tests, timeout=4.0)
        newly_solved = False
        if question_id:
            qid = str(question_id)
            all_passed = bool(res.get("ok")) and res.get("passed") == res.get("total")
            with _progress_lock:
                data = _load_progress_unlocked()
                entry = {**_empty_entry(), **data["questions"].get(qid, {})}
                entry["code"] = code
                entry["attempts"] = int(entry.get("attempts") or 0) + 1
                entry["passed_count"] = int(res.get("passed") or 0)
                entry["total_count"] = int(res.get("total") or len(clean_tests))
                if all_passed and not entry.get("passed"):
                    newly_solved = True
                    entry["solved_at"] = _now_iso()
                if all_passed:
                    entry["passed"] = True
                data["questions"][qid] = entry
                _atomic_write_json(PROGRESS_FILE, data)
        res["newly_solved"] = newly_solved
        self._send_json(res)

    def _post_run_scratch(self, body: dict[str, Any]) -> None:
        code = body.get("code")
        if not isinstance(code, str):
            raise ApiError(400, "'code' alanı metin olmalı.")
        extra = body.get("extra_code") or ""
        if not isinstance(extra, str):
            raise ApiError(400, "'extra_code' metin olmalı.")
        self._send_json(runner.run_scratch(code, extra, timeout=4.0))

    def _post_progress_save(self, body: dict[str, Any]) -> None:
        qid = body.get("question_id")
        if not qid:
            raise ApiError(400, "'question_id' gerekli.")
        has_code = "code" in body
        has_sel = "selected_index" in body
        if not has_code and not has_sel:
            raise ApiError(400, "'code' veya 'selected_index' gerekli.")
        code = body.get("code")
        if has_code and not isinstance(code, str):
            raise ApiError(400, "'code' alanı metin olmalı.")
        sel = body.get("selected_index")
        if has_sel and sel is not None and not _valid_option_index(sel):
            raise ApiError(400, "'selected_index' 0-3 arası tam sayı veya null olmalı.")
        with _progress_lock:
            data = _load_progress_unlocked()
            entry = {**_empty_entry(), **data["questions"].get(str(qid), {})}
            if has_code:
                entry["code"] = code
            if has_sel:
                entry["selected_index"] = sel
            data["questions"][str(qid)] = entry
            _atomic_write_json(PROGRESS_FILE, data)
        self._send_json({"ok": True})

    def _post_check_mcq(self, body: dict[str, Any]) -> None:
        pack_id = body.get("pack_id")
        qid = body.get("question_id")
        if not pack_id or not qid:
            raise ApiError(400, "'pack_id' ve 'question_id' gerekli.")
        sel = body.get("selected_index")
        if not _valid_option_index(sel):
            raise ApiError(400, "'selected_index' 0-3 arası tam sayı olmalı.")
        pack, q = find_question(str(pack_id), str(qid))
        if pack is None:
            raise ApiError(404, f"Paket bulunamadı: {pack_id}")
        if q is None:
            raise ApiError(404, f"Soru bulunamadı: {qid}")
        if _question_type(q) != "mcq":
            raise ApiError(400, "Bu soru çoktan seçmeli değil.")
        correct_raw = q.get("correct_index")
        if not _valid_option_index(correct_raw):
            raise ApiError(500, "Sorunun doğru cevabı tanımlı değil.")
        correct_index = int(correct_raw)
        correct = sel == correct_index
        qkey = str(qid)
        with _progress_lock:
            data = _load_progress_unlocked()
            entry = {**_empty_entry(), **data["questions"].get(qkey, {})}
            was_passed = bool(entry.get("passed"))
            entry["selected_index"] = sel
            entry["attempts"] = int(entry.get("attempts") or 0) + 1
            entry["passed"] = correct
            entry["passed_count"] = 1 if correct else 0
            entry["total_count"] = 1
            newly_solved = bool(correct and not was_passed)
            if newly_solved:
                entry["solved_at"] = _now_iso()
            elif not correct:
                entry["solved_at"] = None
            data["questions"][qkey] = entry
            _atomic_write_json(PROGRESS_FILE, data)
            attempts = entry["attempts"]
        self._send_json({
            "ok": True,
            "correct": correct,
            "selected_index": sel,
            "correct_index": correct_index,
            "explanation": str(q.get("explanation") or ""),
            "newly_solved": newly_solved,
            "attempts": attempts,
        })

    def _post_progress_reset(self, body: dict[str, Any]) -> None:
        qid = body.get("question_id")
        pack_id = body.get("pack_id")
        if not qid and not pack_id and not body.get("all"):
            raise ApiError(400, "'question_id', 'pack_id' veya 'all: true' gerekli.")
        targets: set[str] | None = None
        if qid:
            targets = {str(qid)}
        elif pack_id:
            pack = load_pack(str(pack_id))
            if pack is None:
                raise ApiError(404, f"Paket bulunamadı: {pack_id}")
            targets = {q.get("id") for q in pack.get("questions") or [] if isinstance(q, dict) and q.get("id")}
        with _progress_lock:
            data = _load_progress_unlocked()
            if targets is None:
                data["questions"] = {}
            else:
                for t in targets:
                    data["questions"].pop(t, None)
            _atomic_write_json(PROGRESS_FILE, data)
        self._send_json({"ok": True})

    def _post_extract_file(self, body: dict[str, Any]) -> None:
        filename = str(body.get("filename") or "dosya.txt")
        b64 = body.get("content_base64")
        if not isinstance(b64, str) or not b64:
            raise ApiError(400, "'content_base64' gerekli.")
        if "," in b64[:100] and b64.startswith("data:"):
            b64 = b64.split(",", 1)[1]
        try:
            raw = base64.b64decode(b64, validate=False)
        except (binascii.Error, ValueError) as exc:
            raise ApiError(400, f"Base64 çözülemedi: {exc}")
        text, err = extract_text(filename, raw)
        if err or text is None:
            raise ApiError(400, err or "Dosya okunamadı.")
        self._send_json({"ok": True, "filename": Path(filename).name, "text": text, "chars": len(text)})

    def _post_generate_pack(self, body: dict[str, Any]) -> None:
        source = body.get("source_text")
        if not isinstance(source, str) or not source.strip():
            raise ApiError(400, "'source_text' gerekli.")
        res = providers.generate_exam_pack(
            provider_id=str(body.get("provider_id") or "auto"),
            source_text=source,
            source_filename=body.get("source_filename") or None,
            num_questions=body.get("num_questions") or 5,
            difficulty=str(body.get("difficulty") or "karışık"),
            title=(str(body["title"]).strip() or None) if body.get("title") else None,
            focus_topics=(str(body["focus_topics"]).strip() or None) if body.get("focus_topics") else None,
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
            packs_dir=USER_PACKS_DIR,
            question_mode=str(body.get("question_mode") or "mixed"),
        )
        self._send_json(res, 200 if res.get("ok") else 502)

    def _post_ai_coach(self, body: dict[str, Any]) -> None:
        qid = body.get("question_id")
        if not qid:
            raise ApiError(400, "'question_id' gerekli.")
        _, q = find_question(body.get("pack_id"), str(qid))
        if q is None:
            raise ApiError(404, f"Soru bulunamadı: {qid}")
        mode = str(body.get("mode") or "hint")
        # Never leak the reference solution to the coach prompt.
        q_safe = {k: v for k, v in q.items() if k != "solution_code"}
        selected_index = None
        if _question_type(q) == "mcq":
            sel = body.get("selected_index")
            selected_index = sel if _valid_option_index(sel) else None
            if mode != "explain_mcq":
                # Hints (and any non-explain mode) must never see the answer.
                q_safe.pop("correct_index", None)
                q_safe.pop("explanation", None)
        res = providers.ask_ai_coach(
            provider_id=str(body.get("provider_id") or "auto"),
            question=q_safe,
            code=str(body.get("code") or ""),
            mode=mode,
            last_result=body.get("last_result"),
            model=body.get("model") or None,
            custom_command=body.get("custom_command") or None,
            selected_index=selected_index,
        )
        self._send_json(res, 200 if res.get("ok") else 502)


# --------------------------------------------------------------------------- startup

def ensure_dirs_and_seed() -> None:
    USER_PACKS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    # Write any builtin pack that is missing on disk; never touch existing or custom packs.
    try:
        import seed_exam_packs
        packs = seed_exam_packs.build_packs()
    except Exception as exc:  # noqa: BLE001 - a broken seed file must not stop the server
        print(f"[Lunax Note] Yerleşik paketler okunamadı: {exc}", flush=True)
        return
    # Prefer BUILTIN_PACKS_DIR when BASE_DIR is writable (dev checkout), else USER_PACKS_DIR (RPM install).
    seed_dir = BUILTIN_PACKS_DIR if (
        _is_writable_dir(BUILTIN_PACKS_DIR) or (not BUILTIN_PACKS_DIR.exists() and _is_writable_dir(BASE_DIR))
    ) else USER_PACKS_DIR
    created = 0
    for pack in packs:
        pid = str(pack.get("id") or "") if isinstance(pack, dict) else ""
        if not pid.startswith("builtin_") or not PACK_ID_RE.match(pid):
            continue
        if (BUILTIN_PACKS_DIR / f"{pid}.json").exists() or (USER_PACKS_DIR / f"{pid}.json").exists():
            continue
        target = seed_dir / f"{pid}.json"
        _atomic_write_json(target, pack)
        created += 1
    if created:
        print(f"[Lunax Note] {created} yerleşik paket oluşturuldu.", flush=True)


class KodLabServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def bind_server(port: int, strict: bool, host: str = HOST) -> KodLabServer:
    attempts = 1 if strict else 11
    last_exc: OSError | None = None
    for offset in range(attempts):
        try:
            return KodLabServer((host, port + offset), KodLabHandler)
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            last_exc = exc
            print(f"[Lunax Note] Port {port + offset} meşgul.", flush=True)
    raise SystemExit(f"[Lunax Note] Boş port bulunamadı ({port}-{port + attempts - 1}): {last_exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Lunax Note yerel sunucusu")
    env_port = os.environ.get("KODLAB_PORT")
    env_host = (os.environ.get("KODLAB_HOST") or "").strip() or HOST
    parser.add_argument("--host", default=env_host, help=f"Dinlenecek adres (varsayılan: {HOST})")
    parser.add_argument("--lan", action="store_true", help="Yerel ağdan erişim için 0.0.0.0 adresinde dinle")
    parser.add_argument("--port", type=int, default=int(env_port) if env_port and env_port.isdigit() else DEFAULT_PORT)
    parser.add_argument("--strict-port", action="store_true", help="Port meşgulse başka port deneme")
    args = parser.parse_args()

    host = "0.0.0.0" if args.lan else (args.host or HOST)
    ensure_dirs_and_seed()
    httpd = bind_server(args.port, args.strict_port, host=host)
    port = httpd.server_address[1]
    if host == "0.0.0.0":
        print(f"[Lunax Note] Yerel: http://127.0.0.1:{port}", flush=True)
        for ip in get_lan_ipv4_addresses():
            print(f"[Lunax Note] LAN:   http://{ip}:{port}", flush=True)
        print("[Lunax Note] Tüm ağ arayüzlerinde dinleniyor (Ctrl+C ile durdur).", flush=True)
    else:
        print(f"[Lunax Note] http://{host}:{port} adresinde çalışıyor (Ctrl+C ile durdur).", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Lunax Note] Kapatılıyor.", flush=True)
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

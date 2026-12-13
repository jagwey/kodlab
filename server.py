#!/usr/bin/env python3
"""KodLab local HTTP server (stdlib only). Binds to 127.0.0.1 by default or 0.0.0.0 with --lan."""

from __future__ import annotations

import argparse
import ast
import base64
import binascii
import errno
import gzip
import hmac
import io
import ipaddress
import json
import mimetypes
import os
import posixpath
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import date, datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import credentials  # noqa: E402
import notebooks  # noqa: E402
import providers  # noqa: E402
import runner  # noqa: E402

APP_NAME = "Lunax Note"
APP_VERSION = "3.4.0"
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY = 32 * 1024 * 1024
MAX_RAW_UPLOAD = 150 * 1024 * 1024
MAX_DECOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_ZIP_FILES = 50
MAX_ZIP_TOTAL_BYTES = 120 * 1024 * 1024
MAX_PPTX_TOTAL_BYTES = 50 * 1024 * 1024
MAX_BUNDLE_JSON_BYTES = 50 * 1024 * 1024
_ZIP_EXC = (
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    RuntimeError,
    zlib.error,
    EOFError,
    NotImplementedError,
    OSError,
)
_LOG_TOKEN_RE = re.compile(r"(\btoken=)[^&\s\"']+", re.IGNORECASE)
FOCUS_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_ZIP_ALLOWED_EXTS = frozenset({
    ".pdf", ".pptx", ".docx", ".odt", ".odp", ".ipynb", ".py", ".md", ".txt",
    ".json", ".csv", ".html", ".htm", ".js", ".ts", ".java", ".c", ".cpp",
    ".rs", ".go", ".sql", ".xml",
})
_WEEKDAY_TR = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")
_BUNDLE_RISKY_NAMES = frozenset({
    "os", "subprocess", "socket", "urllib", "http", "shutil", "pathlib",
    "eval", "exec", "__import__", "open",
})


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


def _today_key() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}_{threading.get_ident()}")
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


def _load_progress_unlocked() -> dict[str, Any]:
    try:
        data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"questions": {}, "daily": {}, "focus_sessions": []}
    except (OSError, json.JSONDecodeError):
        # Keep a copy of a corrupt file instead of silently losing it.
        try:
            PROGRESS_FILE.replace(PROGRESS_FILE.with_suffix(f".corrupt_{int(time.time())}.json"))
        except OSError:
            pass
        return {"questions": {}, "daily": {}, "focus_sessions": []}
    if not isinstance(data, dict) or not isinstance(data.get("questions"), dict):
        return {"questions": {}, "daily": {}, "focus_sessions": []}
    if not isinstance(data.get("daily"), dict):
        data["daily"] = {}
    if not isinstance(data.get("focus_sessions"), list):
        data["focus_sessions"] = []
    return data


def _record_daily_activity_unlocked(
    data: dict[str, Any],
    attempts_delta: int = 0,
    solved_delta: int = 0,
    focus_minutes_delta: int = 0,
) -> None:
    daily = data.get("daily")
    if not isinstance(daily, dict):
        daily = {}
        data["daily"] = daily
    key = _today_key()
    rec = daily.get(key) if isinstance(daily.get(key), dict) else {}
    daily[key] = {
        "solved": max(0, int(rec.get("solved") or 0) + int(solved_delta)),
        "attempts": max(0, int(rec.get("attempts") or 0) + int(attempts_delta)),
        "focus_minutes": max(0, int(rec.get("focus_minutes") or 0) + int(focus_minutes_delta)),
    }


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


def _pack_summary(pack: dict[str, Any], progress: dict[str, Any], fallback_id: str = "") -> dict[str, Any]:
    pid = str(pack.get("id") or fallback_id)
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
    return {
        "id": pid,
        "title": pack.get("title") or fallback_id or pid,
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
    }


def _iter_all_packs_raw() -> list[dict[str, Any]]:
    packs: list[dict[str, Any]] = []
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
            pack.setdefault("id", pid)
            packs.append(pack)
    return packs


def list_packs() -> list[dict[str, Any]]:
    progress = load_progress()["questions"]
    out: list[dict[str, Any]] = [_pack_summary(pack, progress, str(pack.get("id") or "")) for pack in _iter_all_packs_raw()]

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


def compute_analytics() -> dict[str, Any]:
    prog = load_progress()
    qprog = prog.get("questions") if isinstance(prog.get("questions"), dict) else {}
    daily = prog.get("daily") if isinstance(prog.get("daily"), dict) else {}

    with _packs_lock:
        raw_packs = _iter_all_packs_raw()
    nbs = notebooks.list_notebooks(NOTEBOOKS_DIR)

    def _day_stats(dk: str) -> dict[str, int]:
        rec = daily.get(dk)
        if not isinstance(rec, dict):
            return {"solved": 0, "attempts": 0, "focus_minutes": 0}
        return {
            "solved": max(0, int(rec.get("solved") or 0)),
            "attempts": max(0, int(rec.get("attempts") or 0)),
            "focus_minutes": max(0, int(rec.get("focus_minutes") or 0)),
        }

    def _active(st: dict[str, int]) -> bool:
        return st["solved"] > 0 or st["attempts"] > 0 or st["focus_minutes"] > 0

    today_dt = date.today()
    today_key = today_dt.strftime("%Y-%m-%d")
    cursor = today_dt
    if not _active(_day_stats(today_key)):
        cursor = today_dt - timedelta(days=1)
    streak_days = 0
    while _active(_day_stats(cursor.strftime("%Y-%m-%d"))):
        streak_days += 1
        cursor -= timedelta(days=1)

    last_7_days: list[dict[str, Any]] = []
    for offset in range(6, -1, -1):
        d = today_dt - timedelta(days=offset)
        dk = d.strftime("%Y-%m-%d")
        st = _day_stats(dk)
        last_7_days.append({
            "date": dk,
            "label": _WEEKDAY_TR[d.weekday()],
            "solved": st["solved"],
            "attempts": st["attempts"],
            "focus_minutes": st["focus_minutes"],
        })
    today_entry = dict(last_7_days[-1])

    seen_qids: set[str] = set()
    total_q = 0
    total_solved = 0
    total_attempted = 0
    total_points = 0
    max_points = 0
    topic_map: dict[str, dict[str, int]] = {}
    pack_by_id: dict[str, dict[str, Any]] = {}
    topic_pack_stats: dict[str, dict[str, dict[str, int]]] = {}

    for pack in raw_packs:
        pack_id = str(pack.get("id") or "").strip()
        if pack_id:
            pack_by_id.setdefault(pack_id, pack)
        for q in pack.get("questions") or []:
            if not isinstance(q, dict):
                continue
            qid = str(q.get("id") or "").strip()
            if not qid:
                continue
            p = qprog.get(qid) if isinstance(qprog.get(qid), dict) else {}
            is_solved = bool(p.get("passed"))
            is_attempted = bool(int(p.get("attempts") or 0) > 0 or is_solved)
            topic = str(q.get("topic") or "Genel").strip() or "Genel"
            if pack_id:
                pstats = topic_pack_stats.setdefault(topic, {})
                prec = pstats.get(pack_id)
                if prec is None:
                    prec = {"order": len(pstats), "failed": 0, "unsolved": 0}
                    pstats[pack_id] = prec
                if not is_solved:
                    prec["unsolved"] += 1
                    if is_attempted:
                        prec["failed"] += 1
            if qid in seen_qids:
                continue
            seen_qids.add(qid)
            total_q += 1
            try:
                pts = max(0, int(q.get("points", 0)))
            except (TypeError, ValueError):
                pts = 0
            max_points += pts
            if is_solved:
                total_solved += 1
                total_points += pts
            if is_attempted:
                total_attempted += 1
            trec = topic_map.setdefault(topic, {"total": 0, "attempted": 0, "solved": 0})
            trec["total"] += 1
            if is_attempted:
                trec["attempted"] += 1
            if is_solved:
                trec["solved"] += 1

    def _ranked_topic_packs(tname: str) -> list[str]:
        pstats = topic_pack_stats.get(tname) or {}
        ranked = sorted(
            pstats.items(),
            key=lambda kv: (
                0 if kv[1]["failed"] > 0 else (1 if kv[1]["unsolved"] > 0 else 2),
                kv[1]["order"],
            ),
        )
        return [pid for pid, _ in ranked]

    topics: list[dict[str, Any]] = []
    for tname, trec in topic_map.items():
        att = trec["attempted"]
        sol = trec["solved"]
        topics.append({
            "topic": tname,
            "total": trec["total"],
            "attempted": att,
            "solved": sol,
            "accuracy_pct": round(sol / att * 100) if att else None,
            "pack_ids": _ranked_topic_packs(tname)[:5],
        })
    topics.sort(key=lambda item: (
        0 if item["attempted"] > 0 else 1,
        item["accuracy_pct"] if item["accuracy_pct"] is not None else 999,
        -item["attempted"],
        item["topic"].lower(),
    ))

    weak_topics = [
        t for t in topics
        if t["attempted"] > 0 and t["accuracy_pct"] is not None and t["accuracy_pct"] < 75
    ][:5]
    if not weak_topics:
        weak_topics = [
            t for t in topics
            if t["attempted"] > 0 and t["accuracy_pct"] is not None and t["accuracy_pct"] < 100
        ][:5]

    primary_weak_pack_id: str | None = None
    primary_weak_question_ids: list[str] = []
    if weak_topics:
        weakest_topic = weak_topics[0]["topic"]
        weak_topic_names = {t["topic"] for t in weak_topics}
        cand_packs = _ranked_topic_packs(weakest_topic)
        if cand_packs:
            primary_weak_pack_id = cand_packs[0]
        if primary_weak_pack_id and primary_weak_pack_id in pack_by_id:
            seen_pq: set[str] = set()
            for q in pack_by_id[primary_weak_pack_id].get("questions") or []:
                if not isinstance(q, dict):
                    continue
                qid = str(q.get("id") or "").strip()
                if not qid or qid in seen_pq:
                    continue
                q_topic = str(q.get("topic") or "Genel").strip() or "Genel"
                if q_topic not in weak_topic_names:
                    continue
                p = qprog.get(qid) if isinstance(qprog.get(qid), dict) else {}
                if bool(p.get("passed")):
                    continue
                seen_pq.add(qid)
                primary_weak_question_ids.append(qid)
                if len(primary_weak_question_ids) >= 30:
                    break

    fc_total = sum(int(nb.get("flashcard_count") or 0) for nb in nbs)
    fc_mastered = sum(int(nb.get("mastered_count") or 0) for nb in nbs)
    focus_total = sum(
        max(0, int(v.get("focus_minutes") or 0))
        for v in daily.values()
        if isinstance(v, dict)
    )

    return {
        "ok": True,
        "streak_days": streak_days,
        "today": today_entry,
        "totals": {
            "packs": len(raw_packs),
            "questions": total_q,
            "solved": total_solved,
            "attempted": total_attempted,
            "accuracy_pct": round(total_solved / total_attempted * 100) if total_attempted else 0,
            "points": total_points,
            "max_points": max_points,
            "notebooks": len(nbs),
            "flashcards_total": fc_total,
            "flashcards_mastered": fc_mastered,
            "focus_minutes_total": focus_total,
        },
        "last_7_days": last_7_days,
        "topics": topics,
        "weak_topics": weak_topics,
        "primary_weak_pack_id": primary_weak_pack_id,
        "primary_weak_question_ids": primary_weak_question_ids,
    }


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

def _local_tag(tag: Any) -> str:
    s = str(tag or "")
    return s.rsplit("}", 1)[-1] if "}" in s else s


class _ZipMemberError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _is_zip_encrypted(info: zipfile.ZipInfo | None, exc: BaseException | None = None) -> bool:
    if info is not None and (info.flag_bits & 0x1):
        return True
    if exc is not None and "encrypted" in str(exc).lower():
        return True
    return False


def _is_ole2_encrypted_office(raw: bytes) -> bool:
    return raw.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") and (
        b"E\x00n\x00c\x00r\x00y\x00p\x00t\x00e\x00d" in raw or b"EncryptedPackage" in raw
    )


def _read_zip_member_capped(zf: zipfile.ZipFile, info: zipfile.ZipInfo, max_bytes: int) -> bytes | None:
    if _is_zip_encrypted(info):
        raise _ZipMemberError("file_encrypted", "Dosya şifreli olduğu için okunamıyor.")
    if max_bytes < 0:
        return None
    out = bytearray()
    try:
        with zf.open(info, "r") as fp:
            while True:
                chunk = fp.read(65536)
                if not chunk:
                    break
                out.extend(chunk)
                if len(out) > max_bytes:
                    return None
    except _ZIP_EXC as exc:
        if _is_zip_encrypted(info, exc):
            raise _ZipMemberError("file_encrypted", "Dosya şifreli olduğu için okunamıyor.") from exc
        raise _ZipMemberError("file_corrupt", "Dosya arşivi bozuk veya okunamıyor.") from exc
    return bytes(out)


def _extract_xml_p_texts(xml_bytes: bytes) -> list[str]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []
    paras: list[str] = []
    for elem in root.iter():
        if _local_tag(elem.tag) != "p":
            continue
        chunks: list[str] = []
        for sub in elem.iter():
            ltag = _local_tag(sub.tag)
            if ltag == "t" and sub.text:
                chunks.append(sub.text)
            elif ltag == "tab":
                chunks.append("\t")
            elif ltag == "br":
                chunks.append("\n")
        line = "".join(chunks).strip()
        if line:
            paras.append(line)
    return paras


def _resolve_pptx_notes_target(rels_bytes: bytes) -> str | None:
    try:
        root = ET.fromstring(rels_bytes)
    except ET.ParseError:
        return None
    for elem in root.iter():
        if _local_tag(elem.tag) != "Relationship":
            continue
        if (elem.attrib.get("TargetMode") or "").strip().lower() == "external":
            continue
        rel_type = (elem.attrib.get("Type") or "").strip().lower()
        if not (rel_type.endswith("/notesslide") or "notesslide" in rel_type):
            continue
        target = (elem.attrib.get("Target") or "").strip().replace("\\", "/")
        if not target:
            continue
        if target.startswith("/"):
            resolved = posixpath.normpath(target.lstrip("/"))
        else:
            resolved = posixpath.normpath(posixpath.join("ppt/slides", target))
        if not resolved or resolved.startswith("..") or resolved.startswith("/"):
            continue
        return resolved
    return None


def _extract_pptx(
    raw: bytes,
    _budget: list[int] | None = None,
) -> tuple[str | None, dict[str, Any], str | None]:
    if _is_ole2_encrypted_office(raw):
        return None, {"error_code": "file_encrypted"}, "PPTX dosyası şifreli olduğu için okunamıyor."
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except _ZIP_EXC as exc:
        code = "file_encrypted" if _is_zip_encrypted(None, exc) else "file_corrupt"
        msg = "PPTX dosyası şifreli olduğu için okunamıyor." if code == "file_encrypted" else "PPTX dosyası geçerli bir ZIP/PPTX arşivi değil."
        return None, {"error_code": code}, msg
    with zf:
        slide_entries: list[tuple[int, zipfile.ZipInfo]] = []
        info_by_name = {info.filename: info for info in zf.infolist()}
        for info in zf.infolist():
            m = re.match(r"^ppt/slides/slide(\d+)\.xml$", info.filename)
            if m:
                slide_entries.append((int(m.group(1)), info))
        slide_entries.sort(key=lambda item: item[0])
        if not slide_entries:
            return None, {"error_code": "file_corrupt"}, "PPTX dosyasından metin çıkmadı."
        slide_blocks: list[str] = []
        pptx_used = 0
        for slide_num, info in slide_entries:
            pptx_rem = MAX_PPTX_TOTAL_BYTES - pptx_used
            if _budget is not None:
                pptx_rem = min(pptx_rem, _budget[0])
            if pptx_rem <= 0:
                return None, {"error_code": "archive_too_large"}, "PPTX açılmış içeriği boyut sınırını aşıyor."
            try:
                xml_bytes = _read_zip_member_capped(zf, info, min(20 * 1024 * 1024, pptx_rem))
            except _ZipMemberError as exc:
                return None, {"error_code": exc.code}, exc.message
            if xml_bytes is None:
                return None, {"error_code": "archive_too_large"}, "PPTX açılmış içeriği boyut sınırını aşıyor."
            pptx_used += len(xml_bytes)
            if _budget is not None:
                _budget[0] = max(0, _budget[0] - len(xml_bytes))
            paras = _extract_xml_p_texts(xml_bytes)
            notes_info: zipfile.ZipInfo | None = None
            rels_info = info_by_name.get(f"ppt/slides/_rels/slide{slide_num}.xml.rels")
            if rels_info is not None:
                rels_rem = MAX_PPTX_TOTAL_BYTES - pptx_used
                if _budget is not None:
                    rels_rem = min(rels_rem, _budget[0])
                if rels_rem > 0:
                    try:
                        rels_bytes = _read_zip_member_capped(zf, rels_info, min(2 * 1024 * 1024, rels_rem))
                    except _ZipMemberError as exc:
                        if exc.code == "file_encrypted":
                            return None, {"error_code": exc.code}, exc.message
                        rels_bytes = None
                    if rels_bytes is not None:
                        pptx_used += len(rels_bytes)
                        if _budget is not None:
                            _budget[0] = max(0, _budget[0] - len(rels_bytes))
                        target_path = _resolve_pptx_notes_target(rels_bytes)
                        if target_path:
                            notes_info = info_by_name.get(target_path)
            if notes_info is None:
                notes_info = info_by_name.get(f"ppt/notesSlides/notesSlide{slide_num}.xml")
            if notes_info is not None:
                notes_rem = MAX_PPTX_TOTAL_BYTES - pptx_used
                if _budget is not None:
                    notes_rem = min(notes_rem, _budget[0])
                if notes_rem <= 0:
                    return None, {"error_code": "archive_too_large"}, "PPTX açılmış içeriği boyut sınırını aşıyor."
                try:
                    notes_bytes = _read_zip_member_capped(zf, notes_info, min(10 * 1024 * 1024, notes_rem))
                except _ZipMemberError as exc:
                    return None, {"error_code": exc.code}, exc.message
                if notes_bytes is None:
                    return None, {"error_code": "archive_too_large"}, "PPTX açılmış içeriği boyut sınırını aşıyor."
                pptx_used += len(notes_bytes)
                if _budget is not None:
                    _budget[0] = max(0, _budget[0] - len(notes_bytes))
                note_paras = _extract_xml_p_texts(notes_bytes)
                if note_paras:
                    paras.append("[Konuşmacı Notu] " + " ".join(note_paras))
            if paras:
                slide_blocks.append(f"--- Slayt {slide_num} ---\n" + "\n".join(paras))
        if not slide_blocks:
            return None, {"error_code": "file_corrupt"}, "PPTX dosyasından metin çıkmadı."
        return "\n\n".join(slide_blocks), {"format": "pptx", "slides": len(slide_entries)}, None


def _extract_docx_paragraph(p_elem: ET.Element) -> str:
    chunks: list[str] = []
    for sub in p_elem.iter():
        ltag = _local_tag(sub.tag)
        if ltag == "t" and sub.text:
            chunks.append(sub.text)
        elif ltag == "tab":
            chunks.append("\t")
        elif ltag == "br":
            chunks.append("\n")
    return "".join(chunks).strip()


def _extract_docx(
    raw: bytes,
    _budget: list[int] | None = None,
) -> tuple[str | None, dict[str, Any], str | None]:
    if _is_ole2_encrypted_office(raw):
        return None, {"error_code": "file_encrypted"}, "DOCX dosyası şifreli olduğu için okunamıyor."
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except _ZIP_EXC as exc:
        code = "file_encrypted" if _is_zip_encrypted(None, exc) else "file_corrupt"
        msg = "DOCX dosyası şifreli olduğu için okunamıyor." if code == "file_encrypted" else "DOCX dosyası geçerli bir ZIP/DOCX arşivi değil."
        return None, {"error_code": code}, msg
    with zf:
        try:
            doc_info = zf.getinfo("word/document.xml")
        except KeyError:
            return None, {"error_code": "file_corrupt"}, "DOCX içinde word/document.xml bulunamadı."
        cap = 40 * 1024 * 1024
        if _budget is not None:
            cap = min(cap, _budget[0])
        if cap <= 0:
            return None, {"error_code": "archive_too_large"}, "DOCX içeriği boyut sınırını aşıyor."
        try:
            xml_bytes = _read_zip_member_capped(zf, doc_info, cap)
        except _ZipMemberError as exc:
            return None, {"error_code": exc.code}, exc.message
        if xml_bytes is None:
            return None, {"error_code": "archive_too_large"}, "DOCX içeriği çok büyük."
        if _budget is not None:
            _budget[0] = max(0, _budget[0] - len(xml_bytes))
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        return None, {"error_code": "file_corrupt"}, f"DOCX XML çözülemedi: {exc}"

    body = next((child for child in root if _local_tag(child.tag) == "body"), root)
    blocks: list[str] = []
    para_count = 0

    def _walk(container: ET.Element) -> None:
        nonlocal para_count
        for child in container:
            ltag = _local_tag(child.tag)
            if ltag == "p":
                txt = _extract_docx_paragraph(child)
                if txt:
                    blocks.append(txt)
                    para_count += 1
            elif ltag == "tbl":
                for tr in child:
                    if _local_tag(tr.tag) != "tr":
                        continue
                    cells: list[str] = []
                    for tc in tr:
                        if _local_tag(tc.tag) != "tc":
                            continue
                        cell_parts = [
                            _extract_docx_paragraph(p)
                            for p in tc.iter()
                            if _local_tag(p.tag) == "p"
                        ]
                        cells.append(" ".join(p for p in cell_parts if p).strip())
                    if any(cells):
                        blocks.append(" | ".join(cells))
                        para_count += 1
            else:
                _walk(child)

    _walk(body)
    if not blocks:
        return None, {"error_code": "file_corrupt"}, "DOCX dosyasından metin çıkmadı."
    return "\n\n".join(blocks), {"format": "docx", "paragraphs": para_count}, None


def _extract_odf(
    raw: bytes,
    fmt: str,
    _budget: list[int] | None = None,
) -> tuple[str | None, dict[str, Any], str | None]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except _ZIP_EXC as exc:
        code = "file_encrypted" if _is_zip_encrypted(None, exc) else "file_corrupt"
        msg = f"{fmt.upper()} dosyası şifreli olduğu için okunamıyor." if code == "file_encrypted" else f"{fmt.upper()} dosyası geçerli bir arşiv değil."
        return None, {"error_code": code}, msg
    with zf:
        try:
            manifest_info = zf.getinfo("META-INF/manifest.xml")
            manifest_bytes = _read_zip_member_capped(zf, manifest_info, 1024 * 1024)
            if manifest_bytes and b"encryption-data" in manifest_bytes:
                return None, {"error_code": "file_encrypted"}, f"{fmt.upper()} dosyası şifreli olduğu için okunamıyor."
        except (KeyError, _ZipMemberError):
            pass
        try:
            info = zf.getinfo("content.xml")
        except KeyError:
            return None, {"error_code": "file_corrupt"}, f"{fmt.upper()} içinde content.xml bulunamadı."
        cap = 40 * 1024 * 1024
        if _budget is not None:
            cap = min(cap, _budget[0])
        if cap <= 0:
            return None, {"error_code": "archive_too_large"}, f"{fmt.upper()} içeriği boyut sınırını aşıyor."
        try:
            xml_bytes = _read_zip_member_capped(zf, info, cap)
        except _ZipMemberError as exc:
            return None, {"error_code": exc.code}, exc.message
        if xml_bytes is None:
            return None, {"error_code": "archive_too_large"}, f"{fmt.upper()} içeriği çok büyük."
        if _budget is not None:
            _budget[0] = max(0, _budget[0] - len(xml_bytes))
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        return None, {"error_code": "file_corrupt"}, f"{fmt.upper()} XML çözülemedi: {exc}"

    blocks: list[str] = []

    def _walk(node: ET.Element) -> None:
        if _local_tag(node.tag) in ("p", "h"):
            txt = "".join(node.itertext()).strip()
            if txt:
                blocks.append(txt)
            return
        for child in node:
            _walk(child)

    _walk(root)
    if not blocks:
        return None, {"error_code": "file_corrupt"}, f"{fmt.upper()} dosyasından metin çıkmadı."
    return "\n\n".join(blocks), {"format": fmt}, None


def _extract_zip_archive(raw: bytes) -> tuple[str | None, dict[str, Any], str | None]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except _ZIP_EXC as exc:
        code = "file_encrypted" if _is_zip_encrypted(None, exc) else "file_corrupt"
        msg = "ZIP arşivi şifreli olduğu için okunamıyor." if code == "file_encrypted" else "ZIP arşivi bozuk veya okunamıyor."
        return None, {"error_code": code}, msg

    sections: list[str] = []
    extracted_names: list[str] = []
    processed = 0
    budget = [MAX_ZIP_TOTAL_BYTES]
    saw_encrypted = False
    saw_corrupt = False
    saw_too_large = False

    with zf:
        for info in zf.infolist():
            norm_name = (info.filename or "").replace("\\", "/")
            if info.is_dir() or not norm_name or norm_name.endswith("/"):
                continue
            if norm_name.startswith("/") or re.match(r"^[A-Za-z]:", norm_name):
                continue
            posix_path = PurePosixPath(norm_name)
            parts = posix_path.parts
            if ".." in parts or "__MACOSX" in parts:
                continue
            base = posix_path.name
            if not base or base == ".DS_Store" or base.startswith("._"):
                continue
            inner_ext = posix_path.suffix.lower()
            if inner_ext == ".zip" or inner_ext not in _ZIP_ALLOWED_EXTS:
                continue
            if processed >= MAX_ZIP_FILES:
                break
            if budget[0] <= 0:
                saw_too_large = True
                break
            try:
                inner_bytes = _read_zip_member_capped(zf, info, budget[0])
            except _ZipMemberError as exc:
                if exc.code == "file_encrypted":
                    saw_encrypted = True
                else:
                    saw_corrupt = True
                continue
            if inner_bytes is None:
                saw_too_large = True
                continue
            budget[0] = max(0, budget[0] - len(inner_bytes))
            processed += 1
            inner_text, inner_meta, _ = extract_text_with_meta(norm_name, inner_bytes, _budget=budget)
            if inner_text and inner_text.strip():
                extracted_names.append(norm_name)
                sections.append(f"=== Dosya: {norm_name} ===\n{inner_text.strip()}")
            elif isinstance(inner_meta, dict):
                icode = inner_meta.get("error_code")
                if icode == "file_encrypted":
                    saw_encrypted = True
                elif icode == "archive_too_large":
                    saw_too_large = True
                elif icode == "file_corrupt":
                    saw_corrupt = True

    if not sections:
        if saw_encrypted:
            return None, {"error_code": "file_encrypted"}, "ZIP arşivi şifreli dosyalar içeriyor."
        if saw_too_large:
            return None, {"error_code": "archive_too_large"}, "ZIP arşivi açılmış boyut sınırını (120 MB) aşıyor."
        if saw_corrupt:
            return None, {"error_code": "file_corrupt"}, "ZIP arşivi içindeki dosyalar bozuk veya okunamıyor."
        return None, {"error_code": "file_corrupt"}, "ZIP arşivi içinde okunabilir desteklenen metin/belge bulunamadı."
    count = len(extracted_names)
    return (
        "\n\n".join(sections),
        {"format": "zip", "files_count": count, "file_count": count, "files": extracted_names[:20]},
        None,
    )


def _decode_text_bytes(raw: bytes) -> tuple[str | None, str | None]:
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc), None
        except UnicodeDecodeError:
            continue
    if b"\x00" in raw[:4096]:
        return None, "Dosya ikili (binary) görünüyor; metin, kod, .pdf, .pptx, .docx, .zip veya .ipynb yükle."
    try:
        return raw.decode("cp1254"), None
    except UnicodeDecodeError:
        return raw.decode("latin-1"), None


def extract_text_with_meta(
    filename: str,
    raw: bytes,
    _budget: list[int] | None = None,
) -> tuple[str | None, dict[str, Any], str | None]:
    """Returns ``(text, meta, error)`` across PDF, PPTX, DOCX, ODT/ODP, ZIP, IPYNB, HTML and text."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf":
        pdftotext = shutil.which("pdftotext")
        if not pdftotext:
            return (
                None,
                {"error_code": "tool_missing", "error_status": 503},
                "PDF okumak için pdftotext gerekli (poppler-utils paketi).",
            )
        try:
            proc = subprocess.run(
                [pdftotext, "-layout", "-enc", "UTF-8", "-", "-"],
                input=raw,
                capture_output=True,
                timeout=90,
            )
        except subprocess.TimeoutExpired:
            return None, {"error_code": "file_corrupt"}, "PDF çözümleme zaman aşımına uğradı."
        if proc.returncode != 0:
            err_msg = proc.stderr.decode("utf-8", "replace")[:300]
            err_code = "file_encrypted" if "password" in err_msg.lower() or "encrypt" in err_msg.lower() else "file_corrupt"
            return None, {"error_code": err_code}, f"PDF okunamadı: {err_msg}"
        text = proc.stdout.decode("utf-8", errors="replace")
        if not text.strip():
            return None, {"error_code": "file_corrupt"}, "PDF'ten metin çıkmadı (taranmış görüntü olabilir)."
        return text, {"format": "pdf", "pages": text.count("\f") + 1}, None

    if ext == ".pptx":
        return _extract_pptx(raw, _budget=_budget)

    if ext == ".docx":
        return _extract_docx(raw, _budget=_budget)

    if ext in (".odt", ".odp"):
        return _extract_odf(raw, ext.lstrip("."), _budget=_budget)

    if ext == ".zip":
        return _extract_zip_archive(raw)

    if ext == ".ipynb":
        try:
            nb = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return None, {}, f"Notebook JSON okunamadı: {exc}"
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
        return "\n\n".join(parts), {"format": "ipynb", "cells": len(parts)}, None

    if ext in (".html", ".htm"):
        decoded, err = _decode_text_bytes(raw)
        if err or decoded is None:
            return None, {}, err or "HTML dosyası okunamadı."
        clean_text, _ = notebooks.html_to_text(decoded)
        if not clean_text.strip():
            return None, {}, "HTML dosyasından metin çıkmadı."
        return clean_text, {"format": "html"}, None

    decoded, err = _decode_text_bytes(raw)
    if err or decoded is None:
        return None, {}, err
    return decoded, {"format": ext.lstrip(".") or "txt"}, None


def extract_text(filename: str, raw: bytes) -> tuple[str | None, str | None]:
    """Returns (text, error)."""
    text, _meta, err = extract_text_with_meta(filename, raw)
    return text, err


def _question_has_executable_tests(q: dict[str, Any]) -> bool:
    tests = q.get("tests")
    if not isinstance(tests, list):
        return False
    return any(
        isinstance(t, dict) and isinstance(t.get("code"), str) and bool(t["code"].strip())
        for t in tests
    )


def _scan_pack_risky_calls(questions: list[dict[str, Any]]) -> list[str]:
    found: set[str] = set()
    snippets: list[str] = []
    for q in questions:
        if not isinstance(q, dict):
            continue
        for key in ("starter_code", "solution_code"):
            val = q.get(key)
            if isinstance(val, str) and val.strip():
                snippets.append(val)
        tests = q.get("tests")
        if isinstance(tests, list):
            for t in tests:
                if isinstance(t, dict) and isinstance(t.get("code"), str) and t["code"].strip():
                    snippets.append(t["code"])
    for src in snippets:
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = (alias.name or "").split(".", 1)[0]
                    if root_mod in _BUNDLE_RISKY_NAMES:
                        found.add(root_mod)
            elif isinstance(node, ast.ImportFrom):
                root_mod = (node.module or "").split(".", 1)[0]
                if root_mod in _BUNDLE_RISKY_NAMES:
                    found.add(root_mod)
                for alias in node.names:
                    if alias.name in _BUNDLE_RISKY_NAMES:
                        found.add(alias.name)
            elif isinstance(node, ast.Name):
                if node.id in _BUNDLE_RISKY_NAMES:
                    found.add(node.id)
            elif isinstance(node, ast.Attribute):
                if node.attr in ("eval", "exec", "__import__"):
                    found.add(node.attr)
    return sorted(found)


def preset_list() -> list[dict[str, Any]]:
    out = []
    for p in PRESETS:
        path = CAMP_DIR / p["filename"]
        if path.is_file():
            out.append({**p, "size": path.stat().st_size})
    return out


# --------------------------------------------------------------------------- HTTP handler

class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str = ""):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


class KodLabHandler(BaseHTTPRequestHandler):
    server_version = f"LunaxNote/{APP_VERSION}"
    protocol_version = "HTTP/1.1"

    # ---- plumbing
    def log_message(self, fmt: str, *args: Any) -> None:  # quieter log
        if os.environ.get("KODLAB_QUIET"):
            return
        rendered = _LOG_TOKEN_RE.sub(r"\1***", fmt % args)
        sys.stderr.write(f"[{self.log_date_time_string()}] {rendered}\n")

    # ---- security (v3.2.0): Host + port-strict Origin allowlist + LAN pairing token
    _ALLOWED_WEBVIEW_ORIGINS = frozenset(
        {"capacitor://localhost", "ionic://localhost", "https://localhost", "http://localhost"}
    )

    def _is_loopback_client(self) -> bool:
        return str(self.client_address[0]) in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _server_lan_ips(self, force_refresh: bool = False) -> set[str]:
        getter = getattr(self.server, "get_lan_ips", None)
        if callable(getter):
            return set(getter(force_refresh=force_refresh))
        return set(getattr(self.server, "lan_ips", set()) or set())

    def _is_host_allowed(self, host_hdr: str) -> bool:
        host_hdr = (host_hdr or "").strip()
        if not host_hdr or any(ch in host_hdr for ch in (" ", "\t", "\r", "\n", "/", "\\", "@", "?", "#")):
            return False
        try:
            parsed = urlsplit(f"//{host_hdr}")
            hostname = (parsed.hostname or "").lower()
            port = parsed.port
        except ValueError:
            return False
        if not hostname or parsed.path or parsed.query or parsed.fragment or parsed.username is not None or parsed.password is not None:
            return False

        extra_raw = os.environ.get("KODLAB_ALLOWED_HOSTS") or ""
        if extra_raw.strip():
            extra_hosts = {h.strip().lower() for h in extra_raw.split(",") if h.strip()}
            if host_hdr.lower() in extra_hosts or hostname in extra_hosts:
                return True

        bound_port = int(self.server.server_address[1])
        effective_port = port if port is not None else 80
        if effective_port != bound_port:
            return False

        if hostname in ("127.0.0.1", "localhost", "::1"):
            return True

        if getattr(self.server, "lan_mode", False):
            if hostname in self._server_lan_ips(force_refresh=False):
                return True
            if hostname in self._server_lan_ips(force_refresh=True):
                return True
        return False

    def _is_origin_allowed(self, origin: str) -> bool:
        origin = (origin or "").strip()
        if not origin:
            return False
        if origin in self._ALLOWED_WEBVIEW_ORIGINS:
            return True
        try:
            parsed = urlsplit(origin)
            scheme = (parsed.scheme or "").lower()
            hostname = (parsed.hostname or "").lower()
            port = parsed.port
        except ValueError:
            return False
        if scheme not in ("http", "https") or not hostname:
            return False
        if parsed.path or parsed.query or parsed.fragment or parsed.username is not None or parsed.password is not None:
            return False
        bound_port = int(self.server.server_address[1])
        effective_port = port if port is not None else (443 if scheme == "https" else 80)
        if effective_port != bound_port:
            return False
        if hostname in ("127.0.0.1", "localhost", "::1"):
            return True
        if getattr(self.server, "lan_mode", False):
            if hostname in self._server_lan_ips(force_refresh=False):
                return True
            if hostname in self._server_lan_ips(force_refresh=True):
                return True
        return False

    def _check_host_header(self) -> None:
        host_hdr = (self.headers.get("Host") or "").strip()
        if not self._is_host_allowed(host_hdr):
            raise ApiError(403, "İzin verilmeyen Host başlığı.", code="host_not_allowed")

    def _check_api_security(self, path: str, method: str) -> None:
        origin = (self.headers.get("Origin") or "").strip()
        if origin and not self._is_origin_allowed(origin):
            raise ApiError(403, "İzin verilmeyen Origin.", code="origin_not_allowed")
        if not origin and (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            raise ApiError(403, "Çapraz site isteği reddedildi.", code="cross_site")
        if (
            method != "OPTIONS"
            and getattr(self.server, "lan_mode", False)
            and not self._is_loopback_client()
            and path != "/api/health"
        ):
            provided = (self.headers.get("X-Lunax-Token") or "").strip() or (
                parse_qs(urlsplit(self.path).query).get("token") or [""]
            )[0].strip()
            expected = str(getattr(self.server, "lan_token", "") or "")
            if not provided:
                raise ApiError(
                    401,
                    "LAN erişimi için X-Lunax-Token gerekli.",
                    code="lan_token_required",
                )
            if not expected or not hmac.compare_digest(provided.encode(), expected.encode()):
                raise ApiError(
                    401,
                    "Geçersiz LAN eşleştirme token'ı.",
                    code="lan_token_invalid",
                )

    def _send_cors_headers(self) -> None:
        # Never "*": echo the Origin only when it is on the allowlist.
        origin = (self.headers.get("Origin") or "").strip() if self.headers else ""
        if not origin or not self._is_origin_allowed(origin):
            return
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type, X-Filename, Content-Encoding, X-Source-Name, X-Lunax-Token",
        )
        self.send_header(
            "Access-Control-Expose-Headers",
            "Content-Disposition, X-Original-Bytes, X-Output-Bytes, X-Compression-Method, X-Under-Limit",
        )

    def _send_bytes(
        self,
        data: bytes,
        content_type: str,
        filename: str | None = None,
        extra_headers: dict[str, str] | None = None,
        status: int = 200,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self._send_cors_headers()
        if filename:
            clean_name = re.sub(r"[\r\n\"\\]+", "_", str(filename)).strip() or "dosya.bin"
            table = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
            ascii_name = re.sub(r"[^A-Za-z0-9._\-]+", "_", clean_name.translate(table)).strip("_") or "dosya.bin"
            utf8_name = quote(clean_name, safe="")
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}',
            )
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, str(v))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _header_filename(self, default: str = "dosya.bin") -> str:
        raw_name = unquote(self.headers.get("X-Filename") or "").strip()
        if not raw_name:
            return default
        return Path(raw_name.replace("\\", "/")).name or default

    def _read_upload_bytes(self, max_bytes: int = MAX_RAW_UPLOAD) -> tuple[bytes, int, bool]:
        length_hdr = self.headers.get("Content-Length")
        if length_hdr is None:
            raise ApiError(411, "Content-Length başlığı gerekli.")
        try:
            length = int(length_hdr)
        except ValueError:
            raise ApiError(400, "Geçersiz Content-Length.")
        if length < 0:
            raise ApiError(400, "Geçersiz Content-Length.")
        if length > max_bytes:
            self.close_connection = True
            raise ApiError(413, f"Yükleme gövdesi {max_bytes // (1024 * 1024)} MB sınırını aşıyor.")
        raw = self.rfile.read(length) if length else b""
        if len(raw) != length:
            self.close_connection = True
            raise ApiError(400, "Yükleme verisi eksik alındı (bağlantı kesildi).", code="file_corrupt")
        encoding = (self.headers.get("Content-Encoding") or "").lower()
        if "gzip" in encoding:
            out = bytearray()
            try:
                with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as gz:
                    while True:
                        chunk = gz.read(65536)
                        if not chunk:
                            break
                        out.extend(chunk)
                        if len(out) > MAX_DECOMPRESSED_BYTES:
                            self.close_connection = True
                            raise ApiError(413, "Sıkıştırılmış veri açıldığında 200 MB sınırını aşıyor.")
            except ApiError:
                raise
            except (OSError, EOFError, zlib.error):
                raise ApiError(400, "Gzip verisi bozuk.", code="file_corrupt")
            return bytes(out), length, True
        return raw, length, False

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self._send_cors_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_error_json(
        self,
        status: int,
        message: str,
        extra: dict[str, Any] | None = None,
        code: str = "",
    ) -> None:
        resolved_code = code or (str(extra.get("code") or "") if isinstance(extra, dict) else "")
        payload: dict[str, Any] = {"ok": False, "error": message, "code": resolved_code}
        if extra:
            for k, v in extra.items():
                if k == "code" and resolved_code:
                    continue
                payload[k] = v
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
            raise ApiError(413, "İstek gövdesi 32 MB sınırını aşıyor.")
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
        self.send_header("Referrer-Policy", "no-referrer")
        self._send_cors_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _dispatch(self, method: str) -> None:
        path = urlsplit(self.path).path
        try:
            self._check_host_header()
            if path.startswith("/api/"):
                self._check_api_security(path, method)
            if method in ("GET", "HEAD"):
                self._route_get(path)
            elif method == "POST":
                self._route_post(path)
            elif method == "DELETE":
                self._route_delete(path)
            else:
                self._send_error_json(405, "Desteklenmeyen yöntem.")
        except ApiError as exc:
            self._send_error_json(exc.status, exc.message, code=exc.code)
        except notebooks.NotebookError as exc:
            self._send_error_json(exc.status, exc.message, extra=exc.extra, code=exc.code)
        except providers.ProviderError as exc:
            self._send_error_json(exc.status, exc.message, code=exc.code)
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
        host_hdr = (self.headers.get("Host") or "").strip()
        if not self._is_host_allowed(host_hdr):
            self._send_error_json(403, "İzin verilmeyen Host başlığı.", code="host_not_allowed")
            return
        origin = (self.headers.get("Origin") or "").strip()
        if origin and not self._is_origin_allowed(origin):
            self._send_error_json(403, "İzin verilmeyen Origin.", code="origin_not_allowed")
            return
        self.send_response(204)
        self.send_header("Referrer-Policy", "no-referrer")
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
            self.send_header("Referrer-Policy", "no-referrer")
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/health":
            self._send_json(
                {
                    "ok": True,
                    "app": APP_NAME,
                    "version": APP_VERSION,
                    "auth_required": bool(getattr(self.server, "lan_mode", False)),
                }
            )
            return
        if path == "/api/network-info":
            bound_host = str(self.server.server_address[0])
            bound_port = int(self.server.server_address[1])
            lan_urls = [f"http://{ip}:{bound_port}" for ip in get_lan_ipv4_addresses()]
            info: dict[str, Any] = {
                "ok": True,
                "host": bound_host,
                "port": bound_port,
                "lan_urls": lan_urls,
                "lan_mode": bool(getattr(self.server, "lan_mode", False)),
            }
            if self._is_loopback_client():
                info["lan_token"] = str(getattr(self.server, "lan_token", "") or "")
            self._send_json(info)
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
        if path == "/api/analytics":
            self._send_json(compute_analytics())
            return
        m = re.fullmatch(r"/api/export/pack/([^/]+)", path)
        if m:
            self._get_export_pack(unquote(m.group(1)))
            return
        m = re.fullmatch(r"/api/export/notebook/([^/]+)", path)
        if m:
            self._get_export_notebook(unquote(m.group(1)))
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
        # Routes that accept raw binary / auto-gzip uploads as well as JSON
        if path == "/api/extract-file":
            self._post_extract_file()
            return
        if path == "/api/compress-file":
            self._post_compress_file()
            return
        if path == "/api/import/bundle":
            self._post_import_bundle()
            return
        if path == "/api/notebooklm/import-takeout":
            self._post_notebooklm_import_takeout()
            return
        m_src = re.fullmatch(r"/api/notebooks/([^/]+)/sources", path)
        if m_src:
            self._post_notebook_add_source_req(unquote(m_src.group(1)))
            return

        handlers = {
            "/api/credentials": self._post_credentials,
            "/api/providers/login": self._post_login,
            "/api/providers/test": self._post_provider_test,
            "/api/run-tests": self._post_run_tests,
            "/api/run-scratch": self._post_run_scratch,
            "/api/progress/save": self._post_progress_save,
            "/api/check-mcq": self._post_check_mcq,
            "/api/progress/reset": self._post_progress_reset,
            "/api/analytics/focus": self._post_analytics_focus,
            "/api/generate-pack": self._post_generate_pack,
            "/api/ai-coach": self._post_ai_coach,
            "/api/notebooks": self._post_notebook_create,
            "/api/notebooklm/import": self._post_notebooklm_import,
        }
        handler = handlers.get(path)
        if handler is not None:
            handler(self._read_json())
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

    def _post_notebook_add_source_req(self, nb_id: str) -> None:
        ctype = (self.headers.get("Content-Type") or "").lower()
        if "application/json" in ctype:
            body = self._read_json()
        else:
            raw, _, _ = self._read_upload_bytes()
            filename = unquote(self.headers.get("X-Filename") or "dosya.txt")
            name = unquote(self.headers.get("X-Source-Name") or "").strip() or Path(filename).name
            body = {"kind": "file", "name": name, "filename": filename, "raw_bytes": raw}
        self._post_notebook_add_source(nb_id, body)

    def _post_notebook_add_source(self, nb_id: str, body: dict[str, Any]) -> None:
        def _extract_for_notebook(filename: str, raw: bytes) -> tuple[str | None, str | None]:
            text, meta, err = extract_text_with_meta(filename, raw)
            if err or text is None:
                status = int(meta.get("error_status") or 400) if isinstance(meta, dict) else 400
                code = str(meta.get("error_code") or "") if isinstance(meta, dict) else ""
                if code or status != 400:
                    raise ApiError(status, err or "Dosya okunamadı.", code=code)
                return None, err
            return text, None

        source, nb = notebooks.add_source(
            NOTEBOOKS_DIR,
            nb_id,
            body,
            _extract_for_notebook,
            allow_private=self._is_loopback_client(),
        )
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
        reset_srs = bool(body.get("reset_srs"))
        if "confidence" not in body and "mastered" not in body and not reset_srs:
            raise ApiError(400, "'confidence', 'mastered' veya 'reset_srs' alanı gerekli.")
        fc = notebooks.update_flashcard(
            NOTEBOOKS_DIR,
            nb_id,
            fc_id,
            mastered=body.get("mastered"),
            confidence=body.get("confidence"),
            reset_srs=reset_srs,
        )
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
            subject=(str(body["subject"]).strip() or None) if body.get("subject") else None,
        )
        self._send_json(res, 200 if res.get("ok") else 502)

    def _post_notebooklm_import(self, body: dict[str, Any]) -> None:
        nb = notebooks.import_notebooklm(NOTEBOOKS_DIR, body)
        self._send_json({"ok": True, "notebook": nb})

    def _post_notebooklm_import_takeout(self) -> None:
        raw, _orig_len, _was_gz = self._read_upload_bytes(max_bytes=MAX_RAW_UPLOAD)
        filename = self._header_filename("takeout.zip")
        res = notebooks.import_notebooklm_takeout_zip(
            NOTEBOOKS_DIR,
            raw,
            lambda b, n: extract_text_with_meta(n, b)[0],
            filename=filename,
        )
        self._send_json(res)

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
                _record_daily_activity_unlocked(data, attempts_delta=1, solved_delta=1 if newly_solved else 0)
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
            _record_daily_activity_unlocked(data, attempts_delta=1, solved_delta=1 if newly_solved else 0)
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

    def _post_analytics_focus(self, body: dict[str, Any]) -> None:
        minutes = body.get("minutes")
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not (1 <= minutes <= 180):
            raise ApiError(400, "'minutes' 1 ile 180 arasında tam sayı olmalı.")
        raw_sid = body.get("session_id")
        session_id: str | None = None
        if raw_sid is not None and raw_sid != "":
            if not isinstance(raw_sid, str) or not FOCUS_SESSION_ID_RE.match(raw_sid):
                raise ApiError(400, "'session_id' 8-64 karakter (A-Z, a-z, 0-9, _, -) olmalı.")
            session_id = raw_sid
        deduplicated = False
        with _progress_lock:
            data = _load_progress_unlocked()
            sessions = [s for s in (data.get("focus_sessions") or []) if isinstance(s, str)]
            if session_id and session_id in sessions:
                deduplicated = True
            else:
                _record_daily_activity_unlocked(data, focus_minutes_delta=minutes)
                if session_id:
                    sessions.append(session_id)
                    if len(sessions) > 200:
                        sessions = sessions[-200:]
                data["focus_sessions"] = sessions
                _atomic_write_json(PROGRESS_FILE, data)
        self._send_json({"ok": True, "deduplicated": deduplicated, "analytics": compute_analytics()})

    def _get_export_pack(self, pack_id: str) -> None:
        pack = load_pack(pack_id)
        if pack is None:
            raise ApiError(404, f"Paket bulunamadı: {pack_id}")
        bundle = {
            "lunax_bundle": "1.0",
            "kind": "pack",
            "exported_at": _now_iso(),
            "pack": pack,
        }
        slug = providers._slugify(str(pack.get("title") or pack_id), 40)
        qs = parse_qs(urlsplit(self.path).query)
        fmt = ((qs.get("format") or ["zip"])[0] or "zip").strip().lower()
        bundle_json = json.dumps(bundle, ensure_ascii=False, indent=2).encode("utf-8")
        if fmt == "json":
            self._send_bytes(bundle_json, "application/json; charset=utf-8", filename=f"{slug}.lunax.json")
            return

        questions = [q for q in (pack.get("questions") or []) if isinstance(q, dict)]
        md_lines = [
            f"# {pack.get('title') or pack_id}",
            "",
            f"- **Mod:** {pack.get('question_mode') or 'mixed'}",
            f"- **Soru Sayısı:** {len(questions)}",
            "",
        ]
        if pack.get("description"):
            md_lines.extend([str(pack["description"]), ""])
        for idx, q in enumerate(questions, 1):
            q_title = str(q.get("title") or f"Soru {idx}")
            q_topic = str(q.get("topic") or "Genel")
            q_prompt = str(q.get("prompt") or "").strip()
            md_lines.extend([
                f"## {idx}. {q_title}",
                f"**Konu:** {q_topic}",
                "",
                q_prompt,
                "",
            ])
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.writestr("bundle.json", bundle_json)
            zf.writestr("ozet.md", "\n".join(md_lines).encode("utf-8"))
        self._send_bytes(zbuf.getvalue(), "application/zip", filename=f"{slug}.lunax.zip")

    def _get_export_notebook(self, nb_id: str) -> None:
        nb_raw = notebooks.export_notebook_raw(NOTEBOOKS_DIR, nb_id)
        bundle = {
            "lunax_bundle": "1.0",
            "kind": "notebook",
            "exported_at": _now_iso(),
            "notebook": nb_raw,
        }
        slug = notebooks._slugify(str(nb_raw.get("title") or nb_id), 40)
        qs = parse_qs(urlsplit(self.path).query)
        fmt = ((qs.get("format") or ["zip"])[0] or "zip").strip().lower()
        bundle_json = json.dumps(bundle, ensure_ascii=False, indent=2).encode("utf-8")
        if fmt == "json":
            self._send_bytes(bundle_json, "application/json; charset=utf-8", filename=f"{slug}.lunax.json")
            return

        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.writestr("bundle.json", bundle_json)
            sg = nb_raw.get("study_guide")
            if isinstance(sg, dict) and str(sg.get("markdown") or "").strip():
                zf.writestr("calisma_kilavuzu.md", str(sg["markdown"]).encode("utf-8"))
            cards = [c for c in (nb_raw.get("flashcards") or []) if isinstance(c, dict)]
            fc_lines = [f"# {nb_raw.get('title') or nb_id} — Bilgi Kartları", ""]
            if not cards:
                fc_lines.append("_Henüz bilgi kartı yok._")
            else:
                for idx, fc in enumerate(cards, 1):
                    fc_lines.extend([
                        f"## {idx}. {fc.get('topic') or 'Genel'}",
                        f"**Soru:** {fc.get('front') or ''}",
                        f"**Cevap:** {fc.get('back') or ''}",
                        "",
                    ])
            zf.writestr("bilgi_kartlari.md", "\n".join(fc_lines).encode("utf-8"))
        self._send_bytes(zbuf.getvalue(), "application/zip", filename=f"{slug}.lunax.zip")

    def _post_import_bundle(self) -> None:
        ctype = (self.headers.get("Content-Type") or "").lower()
        cenc = (self.headers.get("Content-Encoding") or "").lower()
        if "application/json" in ctype and "gzip" not in cenc:
            bundle: Any = self._read_json()
        else:
            raw, _, _ = self._read_upload_bytes()
            if not raw:
                raise ApiError(400, "İçe aktarılacak dosya boş.")
            if raw.startswith(b"PK"):
                try:
                    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                        try:
                            info = zf.getinfo("bundle.json")
                        except KeyError:
                            raise ApiError(400, "ZIP paketi içinde 'bundle.json' bulunamadı.", code="file_corrupt")
                        b_bytes = _read_zip_member_capped(zf, info, MAX_BUNDLE_JSON_BYTES)
                        if b_bytes is None:
                            raise ApiError(400, "bundle.json 50 MB sınırını aşıyor.", code="archive_too_large")
                except ApiError:
                    raise
                except _ZipMemberError as exc:
                    raise ApiError(400, exc.message, code=exc.code)
                except _ZIP_EXC as exc:
                    code = "file_encrypted" if _is_zip_encrypted(None, exc) else "file_corrupt"
                    msg = "ZIP paketi şifreli olduğu için okunamıyor." if code == "file_encrypted" else "Geçersiz ZIP paketi."
                    raise ApiError(400, msg, code=code)
                try:
                    bundle = json.loads(b_bytes.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ApiError(400, f"bundle.json okunamadı: {exc}", code="file_corrupt")
            else:
                try:
                    bundle = json.loads(raw.decode("utf-8-sig"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ApiError(400, f"Geçersiz JSON paketi: {exc}")

        if not isinstance(bundle, dict):
            raise ApiError(400, "Paket verisi geçerli bir JSON nesnesi olmalı.")
        kind = str(bundle.get("kind") or "").strip().lower()
        if kind == "pack":
            raw_pack = bundle.get("pack")
            if not isinstance(raw_pack, dict):
                raise ApiError(400, "Paket verisinde geçerli 'pack' nesnesi yok.")
            title = str(raw_pack.get("title") or "").strip()
            questions = [q for q in (raw_pack.get("questions") or []) if isinstance(q, dict)]
            if not title or not questions:
                raise ApiError(400, "Pakette başlık ('title') ve en az bir soru ('questions') olmalı.")
            mcq_count = sum(1 for q in questions if _question_type(q) == "mcq")
            code_count = len(questions) - mcq_count
            code_q_count = sum(1 for q in questions if _question_has_executable_tests(q))
            qs = parse_qs(urlsplit(self.path).query)
            confirm_raw = ((qs.get("confirm") or [""])[0] or "").strip().lower()
            confirmed = confirm_raw in ("1", "true", "yes")
            if code_q_count > 0 and not confirmed:
                risky_calls = _scan_pack_risky_calls(questions)
                self._send_json({
                    "ok": True,
                    "needs_confirmation": True,
                    "kind": "pack",
                    "preview": {
                        "title": title,
                        "question_count": len(questions),
                        "code_question_count": code_q_count,
                        "mcq_question_count": mcq_count,
                        "risky_calls": risky_calls,
                    },
                    "warnings": [{"code": "runs_code", "count": code_q_count}],
                })
                return
            ts = int(time.time())
            base_id = f"custom_imp_{ts}_{providers._slugify(title)}"
            with _packs_lock:
                pack_id = base_id
                suffix = 2
                while (USER_PACKS_DIR / f"{pack_id}.json").exists():
                    pack_id = f"{base_id}_{suffix}"
                    suffix += 1
                new_pack = dict(raw_pack)
                new_pack["id"] = pack_id
                new_pack["title"] = title
                new_pack["builtin"] = False
                new_pack["created_at"] = _now_iso()
                new_pack["question_mode"] = _mode_from_counts(mcq_count, code_count)
                new_pack["questions"] = questions
                _atomic_write_json(USER_PACKS_DIR / f"{pack_id}.json", new_pack)
            summary = _pack_summary(new_pack, load_progress()["questions"], pack_id)
            self._send_json({"ok": True, "kind": "pack", "item": summary})
            return

        if kind == "notebook":
            saved_nb = notebooks.import_bundle_notebook(NOTEBOOKS_DIR, bundle.get("notebook"))
            self._send_json({"ok": True, "kind": "notebook", "item": notebooks.notebook_public_view(saved_nb)})
            return

        raise ApiError(400, "Desteklenmeyen paket türü. 'pack' veya 'notebook' olmalı.")

    def _post_compress_file(self) -> None:
        qs = parse_qs(urlsplit(self.path).query)
        target_raw = (qs.get("target_mb") or ["18"])[0]
        try:
            target_mb = float(target_raw)
        except (TypeError, ValueError):
            target_mb = 18.0
        target_mb = max(1.0, min(50.0, target_mb))
        target_bytes = int(target_mb * 1024 * 1024)

        raw, _, _ = self._read_upload_bytes()
        if not raw:
            raise ApiError(400, "Sıkıştırılacak dosya verisi boş.")
        filename = unquote(self.headers.get("X-Filename") or "dosya.bin")
        safe_name = Path(filename).name or "dosya.bin"
        stem = Path(safe_name).stem or "dosya"
        ext = Path(safe_name).suffix.lower()

        candidate_bytes = raw
        candidate_name = safe_name
        method = "zip"

        gs_bin = shutil.which("gs") or shutil.which("gswin64c") or shutil.which("gswin32c")
        if ext == ".pdf" and gs_bin and len(raw) > target_bytes:
            with tempfile.TemporaryDirectory(prefix="lunax_gs_") as td:
                in_pdf = Path(td) / "in.pdf"
                out_pdf = Path(td) / "out.pdf"
                in_pdf.write_bytes(raw)
                try:
                    proc = subprocess.run(
                        [
                            gs_bin,
                            "-dSAFER",
                            "-sDEVICE=pdfwrite",
                            "-dCompatibilityLevel=1.4",
                            "-dPDFSETTINGS=/ebook",
                            "-dNOPAUSE",
                            "-dQUIET",
                            "-dBATCH",
                            f"-sOutputFile={out_pdf}",
                            str(in_pdf),
                        ],
                        capture_output=True,
                        timeout=90,
                    )
                    if proc.returncode == 0 and out_pdf.is_file():
                        gs_bytes = out_pdf.read_bytes()
                        if gs_bytes and len(gs_bytes) < len(raw):
                            candidate_bytes = gs_bytes
                            method = "ghostscript+zip"
                except (subprocess.TimeoutExpired, OSError):
                    pass

        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.writestr(candidate_name, candidate_bytes)
        zip_bytes = zbuf.getvalue()

        out_bytes = zip_bytes
        out_name = f"{stem}.zip"
        out_ctype = "application/zip"

        if ext == ".pdf" and len(candidate_bytes) < len(raw) and len(candidate_bytes) < len(zip_bytes):
            out_bytes = candidate_bytes
            out_name = safe_name
            out_ctype = "application/pdf"
            method = "ghostscript"

        if len(out_bytes) > target_bytes:
            text, _err = extract_text(safe_name, raw)
            if text and text.strip():
                tbuf = io.BytesIO()
                with zipfile.ZipFile(tbuf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as tzf:
                    tzf.writestr(f"{stem}_metin_ozeti.txt", text.encode("utf-8"))
                text_zip_bytes = tbuf.getvalue()
                if len(text_zip_bytes) <= target_bytes:
                    out_bytes = text_zip_bytes
                    out_name = f"{stem}_metin.zip"
                    out_ctype = "application/zip"
                    method = "text-extract+zip"

        self._send_bytes(
            out_bytes,
            content_type=out_ctype,
            filename=out_name,
            extra_headers={
                "X-Original-Bytes": str(len(raw)),
                "X-Output-Bytes": str(len(out_bytes)),
                "X-Compression-Method": method,
                "X-Under-Limit": "true" if len(out_bytes) <= target_bytes else "false",
            },
        )

    def _post_extract_file(self) -> None:
        ctype = (self.headers.get("Content-Type") or "").lower()
        if "application/json" in ctype:
            body = self._read_json()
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
            transfer_bytes = len(raw)
            was_gzip = False
        else:
            raw, transfer_bytes, was_gzip = self._read_upload_bytes()
            filename = unquote(self.headers.get("X-Filename") or "dosya.txt")
        text, meta, err = extract_text_with_meta(filename, raw)
        if err or text is None:
            status = int(meta.get("error_status") or 400) if isinstance(meta, dict) else 400
            code = str(meta.get("error_code") or "") if isinstance(meta, dict) else ""
            raise ApiError(status, err or "Dosya okunamadı.", code=code)
        self._send_json({
            "ok": True,
            "filename": Path(filename).name,
            "text": text,
            "chars": len(text),
            "original_bytes": len(raw),
            "transfer_bytes": transfer_bytes,
            "compressed_upload": was_gzip,
            "meta": meta,
        })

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
            subject=(str(body["subject"]).strip() or None) if body.get("subject") else None,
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
    lan_mode: bool = False
    lan_token: str = ""
    lan_ips: set[str] = set()
    _LAN_IPS_TTL: float = 10.0

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._lan_ips_lock = threading.Lock()
        self._lan_ips_ts: float = 0.0
        self.lan_ips = set()
        super().__init__(*args, **kwargs)

    def get_lan_ips(self, force_refresh: bool = False) -> set[str]:
        if not self.lan_mode:
            return set()
        now = time.monotonic()
        with self._lan_ips_lock:
            if force_refresh or not self._lan_ips_ts or (now - self._lan_ips_ts) >= self._LAN_IPS_TTL:
                ips = set(get_lan_ipv4_addresses())
                bound_host = str(self.server_address[0])
                if bound_host and bound_host not in ("0.0.0.0", "::"):
                    ips.add(bound_host)
                self.lan_ips = ips
                self._lan_ips_ts = now
            return set(self.lan_ips)


def bind_server(port: int, strict: bool, host: str = HOST) -> KodLabServer:
    attempts = 1 if strict else 11
    last_exc: OSError | None = None
    for offset in range(attempts):
        try:
            httpd = KodLabServer((host, port + offset), KodLabHandler)
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            last_exc = exc
            print(f"[Lunax Note] Port {port + offset} meşgul.", flush=True)
            continue
        lan_mode = host not in ("127.0.0.1", "localhost", "::1")
        httpd.lan_mode = lan_mode
        httpd.lan_token = (
            ((os.environ.get("KODLAB_LAN_TOKEN") or "").strip() or secrets.token_urlsafe(18)) if lan_mode else ""
        )
        if lan_mode:
            httpd.get_lan_ips(force_refresh=True)
        return httpd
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
    if httpd.lan_mode:
        print(f"[Lunax Note] LAN Token: {httpd.lan_token}", flush=True)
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

#!/usr/bin/env python3
"""Multi-provider AI engine for KodLab.

CLI providers (claude / gemini / codex / agy / custom) plus direct HTTPS API providers
(gemini_api = Google AI Studio, claude_api = Anthropic Messages API) using only the stdlib.
"""

from __future__ import annotations

import ast
import io
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import tokenize
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import credentials
import runner

_pack_write_lock = threading.RLock()


class ProviderError(Exception):
    """Structured provider input/configuration error mapped by server.py."""

    def __init__(self, message: str, status: int = 400, code: str = "bad_command"):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_PACKS_DIR = BASE_DIR / "packs"

HOME = Path.home()
PROVIDER_ORDER = ["claude", "gemini_api", "claude_api", "agy", "gemini", "codex"]
API_PROVIDERS = ("gemini_api", "claude_api")
CLI_PROVIDERS = ("claude", "agy", "gemini", "codex")
PROVIDER_NAMES = {
    "auto": "Otomatik (ilk hazır sağlayıcı)",
    "claude": "Claude Code CLI",
    "gemini_api": "Gemini API (AI Studio)",
    "claude_api": "Claude API (Anthropic)",
    "gemini": "Gemini CLI",
    "codex": "OpenAI Codex CLI",
    "agy": "Google Antigravity (agy)",
    "custom": "Özel CLI komutu",
}
LOGIN_COMMANDS = {
    "claude": "claude",
    "gemini": "gemini",
    "codex": "codex login",
    "agy": "agy",
    "gemini_api": "",
    "claude_api": "",
}
API_KEY_FIELDS = {"gemini_api": "gemini_api_key", "claude_api": "anthropic_api_key"}
DEFAULT_API_MODELS = {"gemini_api": "gemini-2.5-flash", "claude_api": "claude-sonnet-4-6"}
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
CLAUDE_API_MAX_TOKENS = 8192
HTTP_USER_AGENT = "LunaxNote/3.1"
MAX_SOURCE_CHARS = 28000
GEN_TIMEOUT = 120.0
COACH_TIMEOUT = 60.0
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)|\x1b[@-_]")


# --------------------------------------------------------------------------- discovery

def _version_key(path: Path) -> tuple[int, ...]:
    nums = re.findall(r"\d+", path.name)
    return tuple(int(n) for n in nums) if nums else (0,)


def _candidate_dirs() -> list[Path]:
    dirs: list[Path] = []
    for root in (HOME / ".local/share/fnm/node-versions", HOME / ".fnm/node-versions"):
        if root.is_dir():
            versions = sorted((p for p in root.iterdir() if p.is_dir()), key=_version_key, reverse=True)
            dirs.extend(v / "installation" / "bin" for v in versions)
    nvm_root = HOME / ".nvm/versions/node"
    if nvm_root.is_dir():
        versions = sorted((p for p in nvm_root.iterdir() if p.is_dir()), key=_version_key, reverse=True)
        dirs.extend(v / "bin" for v in versions)
    dirs.extend([
        HOME / ".local/share/pnpm",
        HOME / ".local/bin",
        Path("/usr/local/bin"),
        Path("/usr/bin"),
    ])
    return dirs


def find_binary(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    for d in _candidate_dirs():
        cand = d / name
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def _build_env(binary: str | None, strip_claude: bool = False) -> dict[str, str]:
    env = dict(os.environ)
    extra: list[str] = []
    if binary:
        bin_dir = str(Path(binary).parent)
        extra.append(bin_dir)
        if not (Path(bin_dir) / "node").exists():
            node = find_binary("node")
            if node:
                extra.append(str(Path(node).parent))
    current = env.get("PATH", "")
    parts = [p for p in extra if p] + ([current] if current else [])
    env["PATH"] = os.pathsep.join(dict.fromkeys(os.pathsep.join(parts).split(os.pathsep)))
    if strip_claude:
        env.pop("CLAUDECODE", None)
        env.pop("CLAUDE_CODE_ENTRYPOINT", None)
    env.setdefault("NO_COLOR", "1")
    return env


def _inject_credentials(pid: str, env: dict[str, str]) -> dict[str, str]:
    """Put keys saved in KodLab's credential store into a CLI child's environment."""
    try:
        if pid == "gemini":
            key = credentials.get_saved("gemini_api_key")
            if key:
                env["GEMINI_API_KEY"] = key
            project = credentials.get_saved("google_cloud_project")
            if project:
                env["GOOGLE_CLOUD_PROJECT"] = project
        elif pid == "claude":
            key = credentials.get_saved("anthropic_api_key")
            if key and not env.get("ANTHROPIC_API_KEY") and not _claude_oauth_present():
                env["ANTHROPIC_API_KEY"] = key
        elif pid == "codex":
            key = credentials.get_saved("openai_api_key")
            if key:
                env["OPENAI_API_KEY"] = key
    except OSError:
        pass
    return env


# --------------------------------------------------------------------------- auth checks

def _nonempty_file(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def _nonempty_dir(path: Path) -> bool:
    try:
        return path.is_dir() and any(path.iterdir())
    except OSError:
        return False


def _claude_oauth_present() -> bool:
    return _nonempty_file(HOME / ".claude/.credentials.json")


def _auth_status(pid: str) -> tuple[bool, str]:
    if pid == "claude":
        if _claude_oauth_present():
            return True, "OAuth oturumu bulundu (~/.claude/.credentials.json)."
        if os.environ.get("ANTHROPIC_API_KEY"):
            return True, "ANTHROPIC_API_KEY ortam değişkeni tanımlı."
        if credentials.get_saved("anthropic_api_key"):
            return True, "Lunax Note'a kayıtlı Anthropic API anahtarı kullanılacak."
        return False, "Oturum yok. Terminalde `claude` çalıştırıp giriş yap."
    if pid == "gemini":
        if os.environ.get("GEMINI_API_KEY"):
            return True, "GEMINI_API_KEY ortam değişkeni tanımlı."
        if credentials.get_saved("gemini_api_key"):
            return True, "Lunax Note'a kayıtlı Gemini API anahtarı kullanılacak."
        oauth_file = next((f for f in ("oauth_creds.json", "google_accounts.json")
                           if _nonempty_file(HOME / ".gemini" / f)), None)
        project = (os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT_ID")
                   or credentials.get_saved("google_cloud_project"))
        if oauth_file and project:
            return True, f"Oturum bulundu (~/.gemini/{oauth_file}, GOOGLE_CLOUD_PROJECT={project})."
        if oauth_file:
            return False, ("Bireysel Gemini CLI OAuth Google tarafından kapatıldı (Antigravity'ye taşındı). "
                           "Google Antigravity (agy) veya Claude Code CLI kullan; ya da Gemini API anahtarı / "
                           "GOOGLE_CLOUD_PROJECT ekle.")
        return False, "Oturum yok. Terminalde `gemini` çalıştırıp Google hesabınla giriş yap."
    if pid == "codex":
        if _nonempty_file(HOME / ".codex/auth.json"):
            return True, "Oturum bulundu (~/.codex/auth.json)."
        if os.environ.get("OPENAI_API_KEY"):
            return True, "OPENAI_API_KEY ortam değişkeni tanımlı."
        if credentials.get_saved("openai_api_key"):
            return True, "Lunax Note'a kayıtlı OpenAI API anahtarı kullanılacak."
        return False, "Oturum yok. Terminalde `codex login` çalıştır."
    if pid in API_PROVIDERS:
        field = API_KEY_FIELDS[pid]
        key = credentials.get_raw_secret(field)
        if key:
            src = "Lunax Note'a kayıtlı" if credentials.get_saved(field) else "ortam değişkenindeki"
            return True, f"{src} API anahtarı kullanılacak ({credentials.mask_secret(key)}, model: {DEFAULT_API_MODELS[pid]})."
        if pid == "gemini_api":
            return False, "API anahtarı yok. aistudio.google.com/apikey adresinden ücretsiz anahtar alıp Ayarlar > Anahtarlar'a ekle."
        return False, "API anahtarı yok. console.anthropic.com adresinden anahtar alıp Ayarlar > Anahtarlar'a ekle."
    if pid == "agy":
        if _nonempty_dir(HOME / ".gemini/antigravity"):
            return True, "Antigravity verisi bulundu (~/.gemini/antigravity)."
        return False, "Oturum yok. Terminalde `agy` çalıştırıp giriş yap."
    return False, ""


def _is_ready(pid: str) -> bool:
    if pid in API_PROVIDERS:
        return _auth_status(pid)[0]
    return find_binary(pid) is not None and _auth_status(pid)[0]


def _ready_candidates() -> list[str]:
    return [c for c in PROVIDER_ORDER if _is_ready(c)]


def get_providers() -> list[dict[str, Any]]:
    providers: list[dict[str, Any]] = []
    ready: dict[str, bool] = {}
    gemini_hint_needed = not (os.environ.get("GEMINI_API_KEY") or credentials.get_raw_secret("gemini_api_key")
                              or credentials.get_raw_secret("google_cloud_project"))
    for pid in PROVIDER_ORDER:
        authed, note = _auth_status(pid)
        if pid in API_PROVIDERS:
            path = None
            installed = True
            kind = "api"
        else:
            path = find_binary(pid)
            installed = path is not None
            kind = "cli"
            if not installed:
                note = f"`{pid}` komutu bulunamadı. Önce CLI'yi kur."
        if pid == "gemini" and gemini_hint_needed and "GOOGLE_CLOUD_PROJECT" not in note:
            note = (f"{note} Google bireysel hesap girişini engellerse 'Gemini API (AI Studio)' anahtarı "
                    "veya GOOGLE_CLOUD_PROJECT tanımlamanı öneririz.").strip()
        ready[pid] = installed and authed
        providers.append({
            "id": pid,
            "name": PROVIDER_NAMES[pid],
            "kind": kind,
            "installed": installed,
            "authenticated": authed,
            "path": path or "",
            "login_cmd": LOGIN_COMMANDS.get(pid, ""),
            "note": note,
            "recommended": False,
        })
    rec = next((p for p in PROVIDER_ORDER if ready.get(p)), None)
    for p in providers:
        if p["id"] == rec:
            p["recommended"] = True
    any_ready = rec is not None
    others = [p for p in PROVIDER_ORDER if ready.get(p) and p != rec]
    auto_note = f"Şu an seçilecek: {PROVIDER_NAMES[rec]}" if rec else "Hazır sağlayıcı yok."
    if rec and others:
        auto_note += f" (hata olursa sırayla: {', '.join(others)})"
    providers.insert(0, {
        "id": "auto",
        "name": PROVIDER_NAMES["auto"],
        "kind": "auto",
        "installed": any_ready,
        "authenticated": any_ready,
        "path": "",
        "login_cmd": "",
        "note": auto_note,
        "recommended": False,
    })
    providers.append({
        "id": "custom",
        "name": PROVIDER_NAMES["custom"],
        "kind": "custom",
        "installed": True,
        "authenticated": True,
        "path": "",
        "login_cmd": "",
        "note": "İstemi stdin'den okuyup yanıtı stdout'a yazan herhangi bir komut (ör. `ollama run qwen2.5-coder`).",
        "recommended": False,
    })
    return providers


def resolve_provider(provider_id: str) -> tuple[str | None, str | None]:
    """Returns (provider_id, error)."""
    pid = (provider_id or "auto").strip().lower()
    if pid == "custom":
        return "custom", None
    if pid == "auto":
        for cand in PROVIDER_ORDER:
            if _is_ready(cand):
                return cand, None
        return None, ("Hazır yapay zekâ sağlayıcısı bulunamadı. Ayarlar'dan bir Gemini/Anthropic API anahtarı ekle "
                      "ya da claude, gemini, codex veya agy CLI'lerinden birini kurup giriş yap.")
    if pid not in PROVIDER_ORDER:
        return None, f"Bilinmeyen sağlayıcı: {provider_id}"
    if pid in API_PROVIDERS:
        authed, note = _auth_status(pid)
        if not authed:
            return None, f"{PROVIDER_NAMES[pid]}: {note}"
        return pid, None
    if not find_binary(pid):
        return None, f"`{pid}` komutu bu bilgisayarda bulunamadı. Önce kurulum gerekli."
    return pid, None


# --------------------------------------------------------------------------- login terminal

def open_login_terminal(provider_id: str) -> dict[str, Any]:
    pid = (provider_id or "").strip().lower()
    if pid in API_PROVIDERS:
        msg = f"{PROVIDER_NAMES[pid]} terminal girişi gerektirmez; API anahtarını Ayarlar > Anahtarlar bölümüne ekle."
        return {"ok": True, "launched": False, "command": "", "message": msg}
    cmd_str = LOGIN_COMMANDS.get(pid)
    if not cmd_str:
        msg = f"Bilinmeyen sağlayıcı: {provider_id}"
        return {"ok": False, "launched": False, "command": "", "message": msg, "error": msg}
    binary = find_binary(pid)
    argv = shlex.split(cmd_str)
    if binary:
        argv[0] = binary
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return {"ok": True, "launched": False, "command": cmd_str,
                "message": f"Grafik ekran bulunamadı. Bir terminal açıp şunu çalıştır: {cmd_str}"}
    env = _inject_credentials(pid, _build_env(binary, strip_claude=(pid == "claude")))
    terminals: list[tuple[str, list[str]]] = [
        ("ptyxis", ["--"]),
        ("gnome-terminal", ["--"]),
        ("konsole", ["-e"]),
        ("xterm", ["-e"]),
    ]
    for term, sep in terminals:
        term_bin = shutil.which(term)
        if not term_bin:
            continue
        try:
            subprocess.Popen(
                [term_bin, *sep, *argv],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True, env=env, cwd=str(HOME),
            )
            return {"ok": True, "launched": True, "command": cmd_str,
                    "message": f"{term} içinde `{cmd_str}` açıldı. Girişi bitirince sağlayıcıları yenile."}
        except OSError:
            continue
    return {"ok": True, "launched": False, "command": cmd_str,
            "message": f"Terminal programı bulunamadı. Bir terminal açıp şunu çalıştır: {cmd_str}"}


# --------------------------------------------------------------------------- invocation

def _strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text or "").replace("\r", "")


def _run(argv: list[str], prompt: str | None, env: dict[str, str], cwd: str, timeout: float) -> tuple[int, str, str]:
    popen_kwargs: dict[str, Any] = {
        "stdin": subprocess.PIPE if prompt is not None else subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "env": env,
        "cwd": cwd,
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True
    proc = subprocess.Popen(argv, **popen_kwargs)
    input_bytes = prompt.encode("utf-8") if prompt is not None else None
    try:
        stdout_b, stderr_b = proc.communicate(input=input_bytes, timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "posix" and hasattr(os, "killpg"):
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                try:
                    proc.kill()
                except OSError:
                    pass
        else:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.communicate(timeout=1.0)
        except Exception:  # noqa: BLE001
            pass
        raise
    return (
        proc.returncode,
        (stdout_b or b"").decode("utf-8", errors="replace"),
        (stderr_b or b"").decode("utf-8", errors="replace"),
    )


def _unknown_flag(text: str) -> bool:
    low = text.lower()
    return any(s in low for s in ("unknown option", "unknown argument", "unrecognized", "unexpected argument", "error: option"))


def _friendly_cli_error(pid: str, code: int, detail: str) -> str:
    low = (detail or "").lower()
    if pid == "gemini" and "no longer supported for gemini code assist for individuals" in low:
        return ("Gemini CLI (bireysel OAuth) Google tarafından bu sürümde kapatılmış. Ayarlar'a Gemini API "
                "anahtarı ekleyip 'Gemini API (AI Studio)' sağlayıcısını seçebilir, GOOGLE_CLOUD_PROJECT "
                "tanımlayabilir ya da `npm i -g @google/gemini-cli@latest` ile güncelleyebilirsin.")
    if any(k in low for k in ("quota", "rate limit", "429", "resource_exhausted", "capacity")):
        return f"{pid} geçici kota veya hız sınırına takıldı. Başka bir sağlayıcı veya Özel CLI seçebilirsin. ({detail[:240]})"
    if any(k in low for k in ("not logged in", "unauthorized", "authentication", "login required", "401")):
        cmd = LOGIN_COMMANDS.get(pid, pid)
        return f"{pid} oturumu kapalı görünüyor. Terminalde `{cmd}` çalıştırıp yeniden dene."
    return f"{pid} hata koduyla çıktı ({code}). {detail}".strip()


# --------------------------------------------------------------------------- direct HTTPS APIs

def _api_error_message(pid: str, status: int, raw: bytes) -> str:
    """Turn an HTTP error payload from Google / Anthropic into a short Turkish message."""
    name = PROVIDER_NAMES.get(pid, pid)
    detail = ""
    code_name = ""
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, ValueError):
        data = None
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            detail = str(err.get("message") or "")
            code_name = str(err.get("status") or err.get("type") or "")
            for d in err.get("details") or []:
                if isinstance(d, dict) and d.get("reason"):
                    code_name = f"{code_name} {d['reason']}".strip()
        elif isinstance(err, str):
            detail = err
    if not detail:
        detail = raw.decode("utf-8", errors="replace").strip()[:300]
    low = f"{code_name} {detail}".lower()
    if "api_key_invalid" in low or "api key not valid" in low or "invalid x-api-key" in low or status == 401:
        return f"{name}: API anahtarı geçersiz. Ayarlar > Anahtarlar bölümünden doğru anahtarı gir."
    if status == 403 or "permission" in low:
        return f"{name}: bu anahtarın bu modele/hizmete erişim izni yok. ({detail[:200]})"
    if status == 404 or "not_found" in low:
        return f"{name}: model bulunamadı. Model adını kontrol et. ({detail[:200]})"
    if status == 429 or "resource_exhausted" in low or "rate_limit" in low:
        return f"{name}: kota veya hız sınırı doldu. Biraz bekleyip yeniden dene ya da başka sağlayıcı seç. ({detail[:200]})"
    if status == 400 and ("credit" in low or "billing" in low):
        return f"{name}: hesapta kredi/faturalandırma sorunu var. ({detail[:200]})"
    if status == 529 or "overloaded" in low:
        return f"{name}: sunucu şu an aşırı yoğun. Biraz sonra yeniden dene."
    if status >= 500:
        return f"{name}: sunucu hatası ({status}). Biraz sonra yeniden dene."
    return f"{name}: istek reddedildi ({status}). {detail[:300]}".strip()


def _post_json(pid: str, url: str, payload: dict[str, Any], headers: dict[str, str],
               timeout: float) -> tuple[dict[str, Any] | None, str | None]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "User-Agent": HTTP_USER_AGENT,
        **headers,
    })
    name = PROVIDER_NAMES.get(pid, pid)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        try:
            raw_err = exc.read()
        except OSError:
            raw_err = b""
        return None, _api_error_message(pid, exc.code, raw_err)
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, TimeoutError) or "timed out" in str(reason).lower():
            return None, f"{name} {int(timeout)} sn içinde yanıt vermedi (zaman aşımı)."
        return None, f"{name} sunucusuna bağlanılamadı. İnternet bağlantını kontrol et. ({reason})"
    except TimeoutError:
        return None, f"{name} {int(timeout)} sn içinde yanıt vermedi (zaman aşımı)."
    except OSError as exc:
        return None, f"{name} bağlantı hatası: {exc}"
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, ValueError):
        return None, f"{name} geçersiz JSON yanıtı döndü."
    if not isinstance(data, dict):
        return None, f"{name} beklenmeyen yanıt biçimi döndü."
    return data, None


def _call_gemini_api(prompt: str, api_key: str, model: str, timeout: float) -> tuple[str, str | None]:
    model = model.strip()
    if model.startswith("models/"):
        model = model[len("models/"):]
    url = GEMINI_API_URL.format(model=urllib.parse.quote(model, safe="-._"))
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    # Key goes in a header rather than ?key= so it never shows up in URLs, proxies or error text.
    data, err = _post_json("gemini_api", url, payload, {"x-goog-api-key": api_key}, timeout)
    if err or data is None:
        return "", err or "Gemini API yanıt vermedi."
    candidates = data.get("candidates") or []
    texts: list[str] = []
    finish = ""
    if candidates and isinstance(candidates[0], dict):
        cand = candidates[0]
        finish = str(cand.get("finishReason") or "")
        content = cand.get("content") or {}
        for part in content.get("parts") or [] if isinstance(content, dict) else []:
            if isinstance(part, dict) and isinstance(part.get("text"), str) and not part.get("thought"):
                texts.append(part["text"])
    text = "".join(texts).strip()
    if not text:
        block = (data.get("promptFeedback") or {}).get("blockReason") if isinstance(data.get("promptFeedback"), dict) else None
        if block:
            return "", f"Gemini API istemi güvenlik filtresi nedeniyle engelledi ({block})."
        if finish in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST"):
            return "", f"Gemini API yanıtı filtre nedeniyle kesildi ({finish})."
        return "", f"Gemini API boş yanıt döndü{f' ({finish})' if finish else ''}."
    return text, None


def _call_claude_api(prompt: str, api_key: str, model: str, timeout: float) -> tuple[str, str | None]:
    payload = {
        "model": model.strip(),
        "max_tokens": CLAUDE_API_MAX_TOKENS,
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {"x-api-key": api_key, "anthropic-version": ANTHROPIC_VERSION}
    data, err = _post_json("claude_api", ANTHROPIC_API_URL, payload, headers, timeout)
    if err or data is None:
        return "", err or "Claude API yanıt vermedi."
    if data.get("type") == "error":
        return "", _api_error_message("claude_api", 400, json.dumps(data).encode("utf-8"))
    texts = [b.get("text", "") for b in data.get("content") or []
             if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]
    text = "".join(texts).strip()
    if not text:
        stop = data.get("stop_reason") or ""
        if stop == "refusal":
            return "", "Claude API bu isteği yanıtlamayı reddetti."
        return "", f"Claude API boş yanıt döndü{f' ({stop})' if stop else ''}."
    return text, None


def _call_api_provider(pid: str, prompt: str, model: str | None = None,
                       timeout: float = GEN_TIMEOUT) -> dict[str, Any]:
    api_key = credentials.get_raw_secret(API_KEY_FIELDS[pid])
    if not api_key:
        return {"ok": False, "provider_used": pid, "text": "", "error": f"{PROVIDER_NAMES[pid]}: {_auth_status(pid)[1]}"}
    use_model = (model or "").strip() or DEFAULT_API_MODELS[pid]
    if pid == "gemini_api":
        text, err = _call_gemini_api(prompt, api_key, use_model, timeout)
    else:
        text, err = _call_claude_api(prompt, api_key, use_model, timeout)
    if err:
        return {"ok": False, "provider_used": pid, "text": "", "error": err}
    return {"ok": True, "provider_used": pid, "text": text, "error": None}


def _call_single_provider(pid: str, prompt: str, model: str | None = None,
                          custom_command: str | None = None, timeout: float = GEN_TIMEOUT) -> dict[str, Any]:
    if pid in API_PROVIDERS:
        return _call_api_provider(pid, prompt, model=model, timeout=timeout)
    with tempfile.TemporaryDirectory(prefix="kodlab_ai_") as tmpdir:
        try:
            if pid == "custom":
                cmd = (custom_command or "").strip()
                if not cmd:
                    raise ProviderError("Özel komut boş.", status=400, code="bad_command")
                try:
                    argv = shlex.split(cmd)
                except ValueError as exc:
                    raise ProviderError(
                        f"Özel komut çözümlenemedi: {exc}",
                        status=400,
                        code="bad_command",
                    ) from exc
                if not argv:
                    raise ProviderError("Özel komut boş.", status=400, code="bad_command")
                binary = find_binary(argv[0]) or argv[0]
                argv[0] = binary
                code, out, errout = _run(argv, prompt, _build_env(binary), tmpdir, timeout)
            else:
                binary = find_binary(pid)
                if not binary:
                    return {"ok": False, "provider_used": pid, "text": "",
                            "error": f"`{pid}` komutu bulunamadı."}
                if pid == "claude":
                    env = _inject_credentials("claude", _build_env(binary, strip_claude=True))
                    argv = [binary, "-p", "--output-format", "text", "--no-session-persistence",
                            "--tools", "", "--strict-mcp-config", "--disable-slash-commands"]
                    if model:
                        argv += ["--model", model]
                    code, out, errout = _run(argv, prompt, env, tmpdir, timeout)
                    if code != 0 and _unknown_flag(errout + out):
                        argv = [binary, "-p", "--output-format", "text"]
                        if model:
                            argv += ["--model", model]
                        code, out, errout = _run(argv, prompt, env, tmpdir, timeout)
                elif pid == "gemini":
                    argv = [binary, "-p", "Yukarıdaki talimata ve verilere göre yanıt üret.", "-o", "text"]
                    if model:
                        argv += ["-m", model]
                    env = _inject_credentials("gemini", _build_env(binary))
                    env["GEMINI_CLI_TRUST_WORKSPACE"] = "true"  # tmpdir is never a trusted folder
                    code, out, errout = _run(argv, prompt, env, tmpdir, timeout)
                elif pid == "codex":
                    argv = [binary, "exec", "-"]
                    if model:
                        argv[2:2] = ["-m", model]
                    code, out, errout = _run(argv, prompt, _inject_credentials("codex", _build_env(binary)),
                                             tmpdir, timeout)
                else:  # agy
                    env = _build_env(binary)
                    argv = [binary, "-p", prompt, "--output-format", "text", "--disable-slash-commands"]
                    if model:
                        argv += ["--model", model]
                    code, out, errout = _run(argv, None, env, tmpdir, timeout)
                    if code != 0 and _unknown_flag(errout + out):
                        argv = [binary, "-p", prompt]
                        if model:
                            argv += ["--model", model]
                        code, out, errout = _run(argv, None, env, tmpdir, timeout)
        except subprocess.TimeoutExpired:
            return {"ok": False, "provider_used": pid, "text": "",
                    "error": f"{pid} {int(timeout)} sn içinde yanıt vermedi (zaman aşımı)."}
        except FileNotFoundError as exc:
            return {"ok": False, "provider_used": pid, "text": "", "error": f"Komut çalıştırılamadı: {exc}"}
        except OSError as exc:
            return {"ok": False, "provider_used": pid, "text": "", "error": f"Süreç hatası: {exc}"}

    out = _strip_ansi(out).strip()
    errout = _strip_ansi(errout).strip()
    if code != 0:
        detail = (errout or out)[-1200:]
        return {"ok": False, "provider_used": pid, "text": out,
                "error": _friendly_cli_error(pid, code, detail)}
    if not out:
        return {"ok": False, "provider_used": pid, "text": "",
                "error": f"{pid} boş yanıt döndü. {errout[-600:]}".strip()}
    return {"ok": True, "provider_used": pid, "text": out, "error": None}


def call_provider(provider_id: str, prompt: str, model: str | None = None,
                  custom_command: str | None = None, timeout: float = GEN_TIMEOUT,
                  allow_fallback: bool = True) -> dict[str, Any]:
    """Returns {ok, provider_used, text, error[, fallback_from, fallback_reason]}.

    'auto' tries ready providers in order. A specific engine is tried first; when it is not
    ready or fails and allow_fallback is set, the remaining ready providers are tried and the
    result records which engine it replaced.
    """
    raw_pid = (provider_id or "auto").strip().lower()
    model = (model or "").strip() or None
    if raw_pid == "auto":
        candidates = _ready_candidates()
        if not candidates:
            _, err = resolve_provider("auto")
            return {"ok": False, "provider_used": "auto", "text": "",
                    "error": err or "Hazır yapay zekâ sağlayıcısı bulunamadı."}
        errors: list[str] = []
        for cand in candidates:
            # A model name is provider-specific; in auto mode let each provider use its own default.
            res = _call_single_provider(cand, prompt, model=model if len(candidates) == 1 else None,
                                        timeout=timeout)
            if res["ok"]:
                return res
            errors.append(f"{cand}: {res['error']}")
        return {"ok": False, "provider_used": candidates[0], "text": "",
                "error": " | ".join(errors)}

    if raw_pid == "custom" or not allow_fallback:
        pid, err = resolve_provider(raw_pid)
        if err or not pid:
            return {"ok": False, "provider_used": raw_pid, "text": "", "error": err or "Sağlayıcı seçilemedi."}
        if not allow_fallback and pid != "custom" and pid in PROVIDER_ORDER and not _is_ready(pid):
            _, note = _auth_status(pid)
            return {"ok": False, "provider_used": pid, "text": "",
                    "error": f"{PROVIDER_NAMES.get(pid, pid)}: {note or 'hazır değil.'}"}
        return _call_single_provider(pid, prompt, model=model, custom_command=custom_command, timeout=timeout)

    if raw_pid not in PROVIDER_ORDER:
        return {"ok": False, "provider_used": raw_pid, "text": "", "error": f"Bilinmeyen sağlayıcı: {provider_id}"}

    errors = []
    if _is_ready(raw_pid):
        res = _call_single_provider(raw_pid, prompt, model=model, timeout=timeout)
        if res["ok"]:
            return res
        first_error = res.get("error") or "Sağlayıcı yanıt vermedi."
    else:
        _, note = _auth_status(raw_pid)
        if find_binary(raw_pid) is None and raw_pid not in API_PROVIDERS:
            note = f"`{raw_pid}` komutu bulunamadı."
        first_error = note or "hazır değil."
    errors.append(f"{PROVIDER_NAMES.get(raw_pid, raw_pid)}: {first_error}")

    for cand in [c for c in _ready_candidates() if c != raw_pid]:
        res = _call_single_provider(cand, prompt, model=None, timeout=timeout)
        if res["ok"]:
            res["fallback_from"] = raw_pid
            res["fallback_reason"] = first_error
            return res
        errors.append(f"{PROVIDER_NAMES.get(cand, cand)}: {res['error']}")
    return {"ok": False, "provider_used": raw_pid, "text": "",
            "error": "Hiçbir yapay zekâ sağlayıcısı yanıt veremedi. " + " | ".join(errors)}


def test_provider(provider_id: str, model: str | None = None,
                  custom_command: str | None = None) -> dict[str, Any]:
    """Quick live connectivity ping for any provider (CLI or direct API)."""
    started = time.monotonic()
    res = call_provider(provider_id, "Yalnızca OK yaz, başka hiçbir şey yazma.",
                        model=model, custom_command=custom_command, timeout=25.0,
                        allow_fallback=False)
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if res["ok"]:
        return {
            "ok": True,
            "provider_used": res["provider_used"],
            "elapsed_ms": elapsed_ms,
            "message": f"Bağlantı doğrulandı ({elapsed_ms / 1000:.1f} sn).",
            "error": None,
        }
    return {
        "ok": False,
        "provider_used": res.get("provider_used") or provider_id,
        "elapsed_ms": elapsed_ms,
        "message": "",
        "error": res.get("error") or "Sağlayıcı yanıt vermedi.",
    }


# --------------------------------------------------------------------------- JSON extraction

def extract_json(text: str) -> Any:
    text = _strip_ansi(text).strip()
    candidates: list[str] = []
    for m in re.finditer(r"```(?:json|JSON)?\s*\n?(.*?)```", text, re.S):
        candidates.append(m.group(1).strip())
    spans: list[tuple[int, str]] = []
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        first, last = text.find(open_ch), text.rfind(close_ch)
        if first != -1 and last > first:
            spans.append((first, text[first:last + 1]))
    spans.sort(key=lambda item: item[0])
    candidates.extend(chunk for _, chunk in spans)
    candidates.append(text)
    for cand in candidates:
        try:
            return json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            pass
        # Try the outermost {...} or [...] of the candidate itself (fence with prose around).
        inner: list[tuple[int, str]] = []
        for open_ch, close_ch in (("{", "}"), ("[", "]")):
            f, l = cand.find(open_ch), cand.rfind(close_ch)
            if f != -1 and l > f:
                inner.append((f, cand[f:l + 1]))
        inner.sort(key=lambda item: item[0])
        for _, sub in inner:
            try:
                return json.loads(sub)
            except (json.JSONDecodeError, ValueError):
                pass
    raise ValueError("Yanıtta geçerli JSON bulunamadı.")


# --------------------------------------------------------------------------- pack generation

def _slugify(text: str, limit: int = 32) -> str:
    table = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").translate(table).lower()).strip("_")
    return (s[:limit].strip("_")) or "paket"


QUESTION_MODES = ("mcq", "code", "mixed")

SUBJECT_GUIDANCE = {
    "auto": "Konuyu kaynak metne göre kendin belirle (yazılım notuysa Python/kodlama, matematik/fen/sözel notsa o dersin kavram ve problem mantığıyla soru üret).",
    "code": "Ders / Alan: Python ve yazılım geliştirme. Çalıştırılabilir kodlama soruları, algoritma, veri yapıları ve kod çıktısı analizi odaklı sınav soruları üret.",
    "math": "Ders / Alan: Matematik ve sayısal analiz. Denklem, adım adım çözüm, formül uygulaması ve kesin sonuç hesaplama odaklı sorular üret.",
    "science": "Ders / Alan: Fen Bilimleri (Fizik / Kimya / Biyoloji). Temel kavram, yasa, deney düzeneği, neden-sonuç ve yorum soruları üret.",
    "verbal": "Ders / Alan: Sözel dersler (Tarih / Edebiyat / Felsefe / Hukuk). Kavram, dönem, metin yorumu ve çıkarım soruları üret.",
}


def smart_sample_text(text: str, max_chars: int = MAX_SOURCE_CHARS) -> tuple[str, bool]:
    """Return ``(sampled_text, was_sampled)`` covering start, middle, and end for long sources."""
    src = str(text or "")
    if max_chars <= 0 or len(src) <= max_chars:
        return src, False

    sep = "\n\n[... Bölüm geçişi / Akıllı örnekleme ...]\n\n"
    n = len(src)

    if max_chars < 600:
        half = max(60, (max_chars - len(sep)) // 2)
        head = src[:half].rstrip()
        tail = src[max(half, n - half):].lstrip()
        return f"{head}{sep}{tail}", True

    num_windows = 5
    budget = max(num_windows * 80, max_chars - 300)
    win = max(80, budget // num_windows)

    def _snap_start(pos: int, limit_end: int) -> int:
        if pos <= 0:
            return 0
        # Prefer starting right after a newline near pos.
        search_end = min(limit_end, pos + max(40, win // 4))
        nl = src.find("\n", pos, search_end)
        if nl != -1 and nl + 1 < limit_end:
            return nl + 1
        return pos

    def _snap_end(start: int, raw_end: int) -> int:
        end = min(n, raw_end)
        if end >= n:
            return n
        search_start = max(start + max(40, win // 2), end - max(40, win // 4))
        nl = src.rfind("\n", search_start, end)
        if nl != -1 and nl > start:
            return nl
        return end

    anchors = [
        (0, False),
        (int(n * 0.25), False),
        (int(n * 0.50), False),
        (int(n * 0.75), False),
        (max(0, n - win), True),
    ]

    chunks: list[str] = []
    prev_end = 0
    for raw_start, is_tail in anchors:
        s = max(raw_start, prev_end)
        if s >= n:
            continue
        if is_tail:
            e = n
            s = _snap_start(s, e)
        else:
            s = _snap_start(s, min(n, s + win))
            e = _snap_end(s, s + win)
        if e <= s:
            continue
        piece = src[s:e].strip()
        if piece:
            chunks.append(piece)
            prev_end = e

    if not chunks:
        return src[:max_chars], True
    return sep.join(chunks), True


def _normalize_mode(question_mode: Any) -> str:
    mode = str(question_mode or "mixed").strip().lower()
    return mode if mode in QUESTION_MODES else "mixed"


_CODE_SCHEMA_EXAMPLE = {
    "id": "q1_kisa_ad",
    "type": "code",
    "title": "Soru 1: Kısa başlık",
    "topic": "Konu adı",
    "difficulty": "kolay | orta | zor",
    "points": 10,
    "prompt": "Öğrenciye görev tanımı (hangi fonksiyonu yazacağı, parametreler, dönüş değeri).",
    "traps": ["Sık yapılan hata 1", "Sık yapılan hata 2"],
    "examples": "fonksiyon(2) -> 4\nfonksiyon(0) -> 0",
    "starter_code": "def fonksiyon(x):\n    # kodunu buraya yaz\n    pass\n",
    "solution_code": "def fonksiyon(x):\n    return x * 2\n",
    "hint": "Çözümü vermeden yön gösteren kısa ipucu.",
    "tests": [{"name": "temel durum", "code": "assert fonksiyon(2) == 4"}],
}

_MCQ_SCHEMA_EXAMPLE = {
    "id": "q2_kisa_ad",
    "type": "mcq",
    "title": "Soru 2: Kısa başlık",
    "topic": "Konu adı",
    "difficulty": "kolay | orta | zor",
    "points": 5,
    "prompt": "Soru kökü: net, tek doğru cevabı olan bir soru.",
    "code_snippet": "(İSTEĞE BAĞLI) Yalnız soru kod/programlama ile ilgiliyse kısa kod parçası; değilse bu alanı hiç yazma.",
    "options": ["A şıkkı", "B şıkkı", "C şıkkı", "D şıkkı"],
    "correct_index": 1,
    "explanation": "Doğru şık neden doğru, diğer şıklar neden yanlış (kısa).",
    "hint": "Cevabı söylemeden yön gösteren kısa ipucu.",
}

_CODE_RULES = """- Kodlama sorularında (type: "code") her soru bağımsız, deterministik bir Python fonksiyonu (veya küçük sınıf) yazdırsın.
- input(), print tabanlı kontrol, dosya/ağ erişimi, rastgelelik (seed sabitlenmediyse) ve standart kütüphane dışı paket YASAK.
- solution_code tam ve doğru çalışan çözüm olsun; starter_code aynı imzayı taşısın ama gövdesi `pass` olsun.
- Her kodlama sorusuna en az 4 test yaz; her test `code` alanı tek başına çalışan `assert` satır(lar)ı içersin, sınır durumlarını da kapsasın.
- Testler yalnızca solution_code'da tanımlı isimleri kullansın. Kayan nokta karşılaştırmasında round() veya abs(a-b)<1e-9 kullan."""

_MCQ_RULES = """- Çoktan seçmeli sorularda (type: "mcq") konu ders notları neyse o olsun (Tarih, Matematik, Biyoloji, Algoritma, Python vb.); notların dışına çıkma.
- Her çoktan seçmeli soruda tam 4 şık (`options`) olsun; şıklar birbirinden farklı, boş olmayan, benzer uzunlukta ve inandırıcı olsun. Yalnız biri doğru olsun.
- `correct_index` doğru şıkkın 0 tabanlı sırası olsun (0, 1, 2 veya 3). Doğru şıkların yeri sorular arasında dağılsın.
- "Hepsi", "Hiçbiri" gibi kaçamak şıklardan kaçın.
- `explanation` doğru şıkkın neden doğru, diğerlerinin neden yanlış olduğunu 1-3 cümleyle anlatsın.
- `hint` cevabı açık etmeden yön göstersin.
- `code_snippet` alanını YALNIZ soru kod/programlama ile ilgiliyse (ör. çıktı tahmini) ekle; diğer derslerde bu alanı hiç yazma."""


def _build_generation_prompt(source_text: str, source_filename: str | None, num_questions: int,
                             difficulty: str, title: str | None, focus_topics: str | None,
                             question_mode: str = "mixed", subject: str | None = None) -> str:
    mode = _normalize_mode(question_mode)
    note = ""
    source_text, was_sampled = smart_sample_text(source_text, MAX_SOURCE_CHARS)
    if was_sampled:
        note = (f"\n[NOT: Kaynak çok uzun olduğu için başından, ortasından ve sonundan akıllı örnekleme ile "
                f"{len(source_text)} karakterlik bölümler verildi.]\n")
    subj_key = str(subject or "auto").strip().lower()
    subject_line = SUBJECT_GUIDANCE.get(subj_key, SUBJECT_GUIDANCE["auto"])
    if mode == "mcq":
        examples = [_MCQ_SCHEMA_EXAMPLE]
        role = "Sen deneyimli bir sınav hazırlayıcısısın."
        kind_line = (f"- Tam olarak {num_questions} adet çoktan seçmeli soru üret; hepsinde \"type\": \"mcq\" olsun.")
        rules = _MCQ_RULES
    elif mode == "code":
        examples = [_CODE_SCHEMA_EXAMPLE]
        role = "Sen bir Python sınav hazırlayıcısısın."
        kind_line = (f"- Tam olarak {num_questions} adet Python kodlama sorusu üret; hepsinde \"type\": \"code\" olsun.")
        rules = _CODE_RULES
    else:
        examples = [_CODE_SCHEMA_EXAMPLE, _MCQ_SCHEMA_EXAMPLE]
        role = "Sen deneyimli bir sınav hazırlayıcısısın."
        if num_questions == 1:
            kind_line = ("- Tam olarak 1 soru üret: notlara en uygun olanı seç, ya çoktan seçmeli (\"type\": \"mcq\") "
                         "ya da çalıştırılabilir Python kodlama sorusu (\"type\": \"code\").")
        else:
            n_mcq = (num_questions + 1) // 2
            n_code = num_questions - n_mcq
            kind_line = (f"- Toplam tam olarak {num_questions} soru üret: yaklaşık {n_mcq} çoktan seçmeli "
                         f"(\"type\": \"mcq\"; kavram veya çıktı tahmini) ve yaklaşık {n_code} Python kodlama sorusu "
                         f"(\"type\": \"code\"; çalıştırılabilir görev). Notlar kodlamaya uygun değilse hepsini "
                         f"çoktan seçmeli yapabilirsin.")
        rules = _MCQ_RULES + "\n" + _CODE_RULES
    schema = {
        "title": "Paket başlığı",
        "description": "1-2 cümlelik açıklama",
        "exam_minutes": 40,
        "questions": examples,
    }
    focus = f"\nÖzellikle şu konulara odaklan: {focus_topics}" if focus_topics else ""
    title_line = f"\nPaket başlığı: {title}" if title else ""
    fname = f" ({source_filename})" if source_filename else ""
    return f"""{role} Aşağıdaki ders notlarına{fname} dayanarak bir pratik sınav paketi hazırla.

KURALLAR:
{kind_line}
- Alan / Ders yönlendirmesi: {subject_line}
- Zorluk: {difficulty}.{focus}{title_line}
- Her sorunun "type" alanını açıkça yaz.
- Tüm metinler doğal, sade Türkçe olsun; abartılı ifade kullanma.
{rules}
- id alanları küçük harf, rakam ve alt çizgi olsun, birbirinden farklı olsun.
- points 5 ile 25 arasında tam sayı olsun.

ÇIKTI: Yalnızca aşağıdaki şemaya uyan GEÇERLİ JSON döndür. Açıklama, markdown başlığı veya ek metin yazma.
ŞEMA ÖRNEĞİ:
{json.dumps(schema, ensure_ascii=False, indent=2)}

DERS NOTLARI:{note}
<<<
{source_text}
>>>
"""


def _has_real_assert(tests: list[dict[str, Any]]) -> bool:
    for t in tests:
        code = t.get("code") if isinstance(t, dict) else None
        if not isinstance(code, str) or not code.strip():
            continue
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError):
            continue
        if any(isinstance(node, ast.Assert) for node in ast.walk(tree)):
            return True
    return False


def _validate_question(q: Any) -> str | None:
    if not isinstance(q, dict):
        return "soru nesne değil"
    for key in ("title", "prompt", "solution_code"):
        if not isinstance(q.get(key), str) or not q.get(key, "").strip():
            return f"'{key}' alanı eksik"
    tests = q.get("tests")
    if not isinstance(tests, list) or not tests:
        return "'tests' listesi boş"
    for t in tests:
        if not isinstance(t, dict) or not isinstance(t.get("code"), str) or not t["code"].strip():
            return "testlerden birinin 'code' alanı eksik"
    return None


def _starter_from_solution_legacy(solution: str) -> str:
    lines: list[str] = []
    for line in solution.splitlines():
        m = re.match(r"^(\s*)(def |class )", line)
        if m:
            lines.append(line)
            if line.lstrip().startswith("def "):
                lines.append(f"{m.group(1)}    # kodunu buraya yaz")
                lines.append(f"{m.group(1)}    pass")
            else:
                lines.append(f"{m.group(1)}    pass")
            lines.append("")
    return "\n".join(lines).strip() + "\n" if lines else "# kodunu buraya yaz\n"


def _extract_header_source(src_lines: list[str], node: ast.AST) -> str | None:
    """Extract the exact def/async def/class header up to and including its closing ':'."""
    decorators = getattr(node, "decorator_list", None) or []
    start_line = decorators[0].lineno if decorators else node.lineno
    def_line = node.lineno
    end_line = getattr(node, "end_lineno", None) or len(src_lines)
    slice_text = "\n".join(src_lines[def_line - 1 : end_line])
    depth = 0
    colon_pos: tuple[int, int] | None = None
    try:
        for tok in tokenize.generate_tokens(io.StringIO(slice_text).readline):
            if tok.type == tokenize.OP:
                if tok.string in ("(", "[", "{"):
                    depth += 1
                elif tok.string in (")", "]", "}"):
                    depth = max(0, depth - 1)
                elif tok.string == ":" and depth == 0:
                    colon_pos = tok.end
                    break
    except tokenize.TokenError:
        return None
    if colon_pos is None:
        return None
    rel_end_line, end_col = colon_pos
    abs_end_line = def_line - 1 + rel_end_line
    header_lines: list[str] = []
    if start_line < def_line:
        header_lines.extend(src_lines[start_line - 1 : def_line - 1])
    if abs_end_line == def_line:
        header_lines.append(src_lines[def_line - 1][:end_col].rstrip())
    else:
        header_lines.extend(src_lines[def_line - 1 : abs_end_line - 1])
        header_lines.append(src_lines[abs_end_line - 1][:end_col].rstrip())
    return "\n".join(header_lines)


def _starter_from_solution(solution: str) -> str:
    try:
        tree = ast.parse(solution)
    except SyntaxError:
        return _starter_from_solution_legacy(solution)

    src_lines = solution.splitlines()
    blocks: list[str] = []

    def _emit_nodes(nodes: list[ast.stmt]) -> None:
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                header = _extract_header_source(src_lines, node)
                if not header:
                    continue
                indent = " " * node.col_offset
                blocks.append(f"{header}\n{indent}    # kodunu buraya yaz\n{indent}    pass")
            elif isinstance(node, ast.ClassDef):
                header = _extract_header_source(src_lines, node)
                if not header:
                    continue
                indent = " " * node.col_offset
                child_defs = [
                    child for child in node.body
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                ]
                if not child_defs:
                    blocks.append(f"{header}\n{indent}    pass")
                else:
                    before = len(blocks)
                    blocks.append(header)
                    _emit_nodes(child_defs)
                    if len(blocks) == before + 1:
                        blocks[-1] = f"{header}\n{indent}    pass"

    _emit_nodes(tree.body)
    if not blocks:
        return "# kodunu buraya yaz\n"
    result = "\n\n".join(blocks).strip() + "\n"
    try:
        ast.parse(result)
    except SyntaxError:
        return _starter_from_solution_legacy(solution)
    return result


def _unique_id(q: dict[str, Any], idx: int, used_ids: set[str]) -> str:
    raw_id = str(q.get("id") or f"q{idx}")
    qid = _slugify(raw_id, 40)
    base = qid
    n = 2
    while qid in used_ids:
        qid = f"{base}_{n}"
        n += 1
    used_ids.add(qid)
    return qid


def _clamp_points(value: Any, default: int = 10) -> int:
    try:
        points = int(value if value is not None else default)
    except (TypeError, ValueError):
        points = default
    return max(1, min(100, points))


def _normalize_question(q: dict[str, Any], idx: int, used_ids: set[str], default_diff: str) -> dict[str, Any]:
    qid = _unique_id(q, idx, used_ids)
    points = _clamp_points(q.get("points", 10))
    traps_raw = q.get("traps", [])
    if isinstance(traps_raw, str):
        traps = [traps_raw] if traps_raw.strip() else []
    elif isinstance(traps_raw, list):
        traps = [str(t) for t in traps_raw if str(t).strip()]
    else:
        traps = []
    examples = q.get("examples", "")
    if isinstance(examples, list):
        examples = "\n".join(str(e) for e in examples)
    starter = q.get("starter_code")
    if not isinstance(starter, str) or not starter.strip() or starter.strip() == q["solution_code"].strip():
        starter = _starter_from_solution(q["solution_code"])
    tests = []
    for i, t in enumerate(q["tests"], 1):
        tests.append({"name": str(t.get("name") or f"test {i}"), "code": t["code"]})
    diff = str(q.get("difficulty") or default_diff or "orta").strip().lower()
    return {
        "id": qid,
        "type": "code",
        "title": str(q["title"]).strip(),
        "topic": str(q.get("topic") or "Genel").strip(),
        "difficulty": diff,
        "points": points,
        "prompt": str(q["prompt"]).strip(),
        "traps": traps,
        "examples": str(examples or ""),
        "starter_code": starter,
        "solution_code": q["solution_code"],
        "hint": str(q.get("hint") or ""),
        "tests": tests,
    }


_OPTION_PREFIX_RE = re.compile(r"^\s*[A-Da-d][\)\.:]\s+")


def _clean_option(opt: Any) -> str:
    text = str(opt if opt is not None else "").strip()
    # Drop "A) " / "b. " style labels the model may add; the UI labels options itself.
    return _OPTION_PREFIX_RE.sub("", text, count=1).strip()


def _parse_correct_index(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        v = value.strip()
        if re.fullmatch(r"-?\d+", v):
            return int(v)
        if len(v) == 1 and v.upper() in "ABCD":
            return "ABCD".index(v.upper())
    return None


def _validate_mcq(q: Any) -> str | None:
    if not isinstance(q, dict):
        return "soru nesne değil"
    for key in ("title", "prompt", "explanation"):
        if not isinstance(q.get(key), str) or not q.get(key, "").strip():
            return f"'{key}' alanı eksik"
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) != 4:
        return "'options' tam 4 şık içermeli"
    if not all(isinstance(o, (str, int, float)) and not isinstance(o, bool) for o in opts):
        return "şıklar metin olmalı"
    cleaned = [_clean_option(o) for o in opts]
    if any(not o for o in cleaned):
        return "boş şık var"
    if len({o.casefold() for o in cleaned}) != 4:
        return "şıklar birbirinden farklı olmalı"
    idx = _parse_correct_index(q.get("correct_index"))
    if idx is None or not 0 <= idx <= 3:
        return "'correct_index' 0-3 arası tam sayı olmalı"
    snippet = q.get("code_snippet")
    if snippet is not None and not isinstance(snippet, str):
        return "'code_snippet' metin olmalı"
    return None


def _normalize_mcq(q: dict[str, Any], idx: int, used_ids: set[str], default_diff: str) -> dict[str, Any]:
    qid = _unique_id(q, idx, used_ids)
    diff = str(q.get("difficulty") or default_diff or "orta").strip().lower()
    out: dict[str, Any] = {
        "id": qid,
        "type": "mcq",
        "title": str(q["title"]).strip(),
        "topic": str(q.get("topic") or "Genel").strip(),
        "difficulty": diff,
        "points": _clamp_points(q.get("points", 5), default=5),
        "prompt": str(q["prompt"]).strip(),
    }
    snippet = q.get("code_snippet")
    if isinstance(snippet, str) and snippet.strip():
        out["code_snippet"] = snippet.rstrip()
    out["options"] = [_clean_option(o) for o in q["options"]]
    out["correct_index"] = _parse_correct_index(q.get("correct_index"))
    out["explanation"] = str(q["explanation"]).strip()
    out["hint"] = str(q.get("hint") or "").strip()
    return out


def _pack_mode(questions: list[dict[str, Any]]) -> str:
    kinds = {("mcq" if q.get("type") == "mcq" else "code") for q in questions if isinstance(q, dict)}
    if kinds == {"mcq"}:
        return "mcq"
    if kinds == {"code"}:
        return "code"
    return "mixed" if kinds else "code"


def generate_exam_pack(provider_id: str, source_text: str, source_filename: str | None = None,
                       num_questions: int = 5, difficulty: str = "karışık", title: str | None = None,
                       focus_topics: str | None = None, model: str | None = None,
                       custom_command: str | None = None, packs_dir: str | Path | None = None,
                       question_mode: str = "mixed", subject: str | None = None) -> dict[str, Any]:
    start = time.monotonic()
    question_mode = _normalize_mode(question_mode)
    source_text = (source_text or "").strip()
    if len(source_text) < 20:
        return {"ok": False, "error": "Kaynak metin çok kısa. Ders notu veya konu listesi ekle."}
    try:
        num_questions = max(1, min(15, int(num_questions or 5)))
    except (TypeError, ValueError):
        num_questions = 5
    difficulty = (difficulty or "karışık").strip() or "karışık"

    prompt = _build_generation_prompt(source_text, source_filename, num_questions, difficulty, title, focus_topics,
                                      question_mode=question_mode, subject=subject)
    res = call_provider(provider_id, prompt, model=model, custom_command=custom_command, timeout=GEN_TIMEOUT)
    provider_used = res.get("provider_used") or provider_id
    if not res["ok"]:
        return {"ok": False, "error": res["error"], "provider_used": provider_used}

    try:
        data = extract_json(res["text"])
    except ValueError as exc:
        return {"ok": False, "provider_used": provider_used,
                "error": f"{exc} Yanıtın başı: {res['text'][:400]}"}
    if isinstance(data, list):
        data = {"questions": data}
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        return {"ok": False, "provider_used": provider_used, "error": "JSON içinde 'questions' listesi yok."}

    raw_questions = data["questions"]
    generated_count = len(raw_questions)
    verified: list[dict[str, Any]] = []
    rejected: list[str] = []
    used_ids: set[str] = set()
    for idx, rq in enumerate(raw_questions, 1):
        if not isinstance(rq, dict):
            rejected.append(f"#{idx}: soru nesne değil")
            continue
        rtype = str(rq.get("type") or "").strip().lower()
        if not rtype:
            # Untyped: infer from fields before falling back to the pack mode.
            if "options" in rq and "solution_code" not in rq:
                rtype = "mcq"
            elif "solution_code" in rq and "options" not in rq:
                rtype = "code"
            elif question_mode == "mcq":
                rtype = "mcq"
        qtype = "mcq" if rtype == "mcq" else "code"
        label = str(rq.get("title") or "").strip()
        if question_mode == "mcq" and qtype != "mcq":
            rejected.append(f"#{idx}{(' ' + label) if label else ''}: mcq modunda yalnızca çoktan seçmeli soru kabul edilir")
            continue
        if question_mode == "code" and qtype == "mcq":
            rejected.append(f"#{idx}{(' ' + label) if label else ''}: code modunda yalnızca kodlama sorusu kabul edilir")
            continue
        if qtype == "mcq":
            problem = _validate_mcq(rq)
            if problem:
                rejected.append(f"#{idx}{(' ' + label) if label else ''}: {problem}")
                continue
            verified.append(_normalize_mcq(rq, idx, used_ids, difficulty))
            continue
        problem = _validate_question(rq)
        if problem:
            rejected.append(f"#{idx}: {problem}")
            continue
        q = _normalize_question(rq, idx, used_ids, difficulty)
        if not _has_real_assert(q["tests"]):
            rejected.append(f"#{idx} {q['title']}: testlerde geçerli assert ifadesi yok")
            continue
        try:
            check = runner.run_question_tests(q["solution_code"], q["tests"], timeout=4.0)
        except Exception as exc:  # noqa: BLE001 - runner failure should not kill generation
            rejected.append(f"#{idx} {q['title']}: doğrulama çalışmadı ({exc})")
            continue
        if check.get("ok") is True:
            try:
                starter_check = runner.run_question_tests(q["starter_code"], q["tests"], timeout=3.0)
            except Exception as exc:  # noqa: BLE001
                rejected.append(f"#{idx} {q['title']}: başlangıç kodu doğrulanamadı ({exc})")
                continue
            if starter_check.get("ok") is True:
                rejected.append(f"#{idx} {q['title']}: başlangıç kodu testleri zaten geçiyor")
                continue
            verified.append(q)
        else:
            why = check.get("compile_error") or check.get("error") or ""
            if not why:
                fails = [f"{r.get('name')}: {r.get('error')}" for r in check.get("results", []) if not r.get("passed")]
                why = "; ".join(fails[:2])
            if check.get("timed_out"):
                why = "zaman aşımı"
            rejected.append(f"#{idx} {q['title']}: {str(why)[:200]}")

    if not verified:
        detail = " | ".join(rejected[:6]) or "soru yok"
        return {"ok": False, "provider_used": provider_used, "generated_count": generated_count,
                "rejected": rejected,
                "error": f"Üretilen {generated_count} sorunun hiçbiri doğrulamayı geçemedi. {detail}"}

    pack_title = (title or str(data.get("title") or "").strip() or
                  (f"{Path(source_filename).stem} Pratik Sınavı" if source_filename else "Yapay Zekâ Pratik Sınavı"))
    try:
        exam_minutes = int(data.get("exam_minutes") or 0)
    except (TypeError, ValueError):
        exam_minutes = 0
    if exam_minutes <= 0:
        exam_minutes = max(10, sum(2 if q.get("type") == "mcq" else 8 for q in verified))
    pack_id = f"custom_{int(time.time())}_{_slugify(pack_title)}_{secrets.token_hex(3)}"
    description = str(data.get("description") or "").strip() or f"{provider_used} ile üretilen {len(verified)} soruluk pratik paket."
    if rejected:
        description += f" ({len(rejected)} soru doğrulamayı geçemediği için çıkarıldı.)"
    pack = {
        "id": pack_id,
        "title": pack_title,
        "description": description,
        "builtin": False,
        "order": 100,
        "exam_minutes": exam_minutes,
        "provider": provider_used,
        "question_mode": _pack_mode(verified),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_filename": source_filename or "",
        "questions": verified,
    }
    target_dir = Path(packs_dir) if packs_dir else DEFAULT_PACKS_DIR
    target_path = target_dir / f"{pack_id}.json"
    with _pack_write_lock:
        target_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_suffix(f".json.tmp{os.getpid()}_{threading.get_ident()}")
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(pack, fh, ensure_ascii=False, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, target_path)
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
    return {
        "ok": True,
        "pack": pack,
        "verified_count": len(verified),
        "generated_count": generated_count,
        "provider_used": provider_used,
        "elapsed_ms": int((time.monotonic() - start) * 1000),
        "rejected": rejected,
        "fallback_from": res.get("fallback_from"),
        "fallback_reason": res.get("fallback_reason"),
    }


# --------------------------------------------------------------------------- AI coach

COACH_MODES = {
    "hint": ("Öğrenci takıldı. Çözümü veya tam kodu VERME. Sokratik bir soru ve bir sonraki adımı gösteren "
             "1-2 kısa ipucu yaz. En fazla 6 satır."),
    "explain_error": ("Öğrencinin son test/çalıştırma hatasını sade Türkçeyle açıkla: hata ne demek, kodda büyük "
                      "ihtimalle nerede, nasıl kontrol eder. Düzeltilmiş tam kodu VERME; gerekirse tek satırlık "
                      "küçük bir örnek göster. En fazla 10 satır."),
    "review": ("Öğrencinin kodunu sınav gözüyle incele: doğruluk, sınır durumları, okunabilirlik, sınavda puan "
               "kaybettirecek tuzaklar. Maddeler hâlinde kısa yaz. Tam çözüm kodu VERME. En fazla 12 satır."),
    "explain_mcq": ("Öğrencinin seçtiği şıkkın neden doğru ya da yanlış olduğunu sade Türkçeyle açıkla. Yanlışsa "
                    "hangi düşünce hatasına düştüğünü göster ve doğru şıkkın neden doğru olduğunu anlat. "
                    "Kısa tut, en fazla 10 satır."),
}

MCQ_HINT_TASK = ("Öğrenci çoktan seçmeli bir soruda takıldı. Doğru şıkkı SÖYLEME, şık harfi veya şık metni "
                 "üzerinden ipucu VERME, şıkları eleme. Konuyu hatırlatan bir Sokratik soru ve 1-2 kısa ipucu yaz. "
                 "En fazla 5 satır.")

OPTION_LABELS = "ABCD"


def _summarize_result(last_result: Any) -> str:
    if not isinstance(last_result, dict):
        return "(henüz çalıştırma sonucu yok)"
    lines = [f"Geçen test: {last_result.get('passed')}/{last_result.get('total')}"]
    for key in ("compile_error", "error"):
        if last_result.get(key):
            lines.append(f"{key}: {str(last_result[key])[:800]}")
    if last_result.get("timed_out"):
        lines.append("Zaman aşımı oldu (sonsuz döngü olabilir).")
    for r in (last_result.get("results") or [])[:8]:
        if isinstance(r, dict) and not r.get("passed"):
            lines.append(f"- {r.get('name')}: {str(r.get('error') or '')[:300]}")
    if last_result.get("stdout"):
        lines.append(f"stdout: {str(last_result['stdout'])[:400]}")
    return "\n".join(lines)


def _coerce_index(value: Any) -> int | None:
    idx = _parse_correct_index(value)
    return idx if idx is not None and 0 <= idx <= 3 else None


def _label(idx: int | None, options: list[str]) -> str:
    if idx is None or not 0 <= idx < len(options):
        return "(seçim yok)"
    return f"{OPTION_LABELS[idx]}) {options[idx]}"


def _build_mcq_coach_prompt(q: dict[str, Any], mode: str, selected_index: Any) -> str:
    options = [str(o) for o in (q.get("options") or [])][:4]
    opts_text = "\n".join(f"{OPTION_LABELS[i]}) {o}" for i, o in enumerate(options)) or "(şık yok)"
    snippet = q.get("code_snippet")
    snippet_block = f"\nKod:\n```\n{snippet}\n```\n" if isinstance(snippet, str) and snippet.strip() else ""
    header = f"""Sen Lunax Note'ta sınava hazırlanan bir öğrenciye koçluk yapan sabırlı bir hocasın.
Yanıtı Türkçe, kısa ve net yaz. Markdown kullanabilirsin.
"""
    question_block = f"""SORU: {q.get('title', '')}
Konu: {q.get('topic', '')}
Metin:
{q.get('prompt', '')}
{snippet_block}
Şıklar:
{opts_text}
"""
    if mode == "explain_mcq":
        sel = _coerce_index(selected_index)
        correct = _coerce_index(q.get("correct_index"))
        if sel is None:
            verdict = "Öğrenci henüz bir şık seçmedi; doğru şıkkı ve nedenini açıkla."
        elif correct is not None and sel == correct:
            verdict = "Öğrencinin seçimi DOĞRU. Neden doğru olduğunu ve diğer şıkların neden elendiğini pekiştir."
        else:
            verdict = "Öğrencinin seçimi YANLIŞ. Seçtiği şıkkın neden yanlış olduğunu ve doğru şıkkı açıkla."
        expl = str(q.get("explanation") or "").strip()
        return f"""{header}
GÖREV: {COACH_MODES['explain_mcq']}

{question_block}
ÖĞRENCİNİN SEÇİMİ: {_label(sel, options)}
DOĞRU CEVAP: {_label(correct, options)}
{verdict}
{('Kaynak açıklama (kendi sözlerinle genişlet): ' + expl) if expl else ''}
"""
    task = MCQ_HINT_TASK if mode == "hint" else COACH_MODES.get(mode, MCQ_HINT_TASK)
    return f"""{header}
GÖREV: {task}

{question_block}"""


def ask_ai_coach(provider_id: str, question: dict[str, Any], code: str, mode: str,
                 last_result: Any = None, model: str | None = None,
                 custom_command: str | None = None, selected_index: Any = None) -> dict[str, Any]:
    start = time.monotonic()
    mode = (mode or "hint").strip()
    if mode not in COACH_MODES:
        return {"ok": False, "error": f"Geçersiz mod: {mode}. (hint, explain_error, review, explain_mcq)"}
    q = dict(question or {})
    q.pop("solution_code", None)  # defense in depth: never send the reference solution
    if q.get("type") == "mcq":
        if mode not in ("hint", "explain_mcq"):
            mode = "hint"
        if mode == "hint":
            # Never leak the answer into a hint prompt.
            q.pop("correct_index", None)
            q.pop("explanation", None)
        prompt = _build_mcq_coach_prompt(q, mode, selected_index)
    else:
        if mode == "explain_mcq":
            return {"ok": False, "error": "explain_mcq modu yalnız çoktan seçmeli sorular için.", "mode": mode}
        tests_preview = "\n".join(f"- {t.get('name')}: {t.get('code')}" for t in (q.get("tests") or [])[:8]
                                  if isinstance(t, dict))
        prompt = f"""Sen Lunax Note'ta Python sınavına hazırlanan bir öğrenciye koçluk yapan sabırlı bir hocasın.
Yanıtı Türkçe, kısa ve net yaz. Markdown kullanabilirsin.

GÖREV: {COACH_MODES[mode]}

SORU: {q.get('title', '')}
Konu: {q.get('topic', '')}
Metin:
{q.get('prompt', '')}

Örnekler:
{q.get('examples', '')}

Testler:
{tests_preview}

ÖĞRENCİNİN KODU:
```python
{code or '(boş)'}
```

SON SONUÇ:
{_summarize_result(last_result)}
"""
    res = call_provider(provider_id, prompt, model=model, custom_command=custom_command, timeout=COACH_TIMEOUT)
    if not res["ok"]:
        return {"ok": False, "error": res["error"], "provider_used": res.get("provider_used"), "mode": mode}
    return {
        "ok": True,
        "provider_used": res["provider_used"],
        "mode": mode,
        "response": res["text"],
        "elapsed_ms": int((time.monotonic() - start) * 1000),
        "fallback_from": res.get("fallback_from"),
        "fallback_reason": res.get("fallback_reason"),
    }


if __name__ == "__main__":
    print(json.dumps(get_providers(), ensure_ascii=False, indent=2))

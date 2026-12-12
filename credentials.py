#!/usr/bin/env python3
"""Persistent local credential store for KodLab (API keys, GCP project, NotebookLM token).

Stored as JSON at ``~/.config/kodlab/credentials.json`` (override with ``KODLAB_CREDENTIALS_FILE``)
with ``0o600`` permissions. GET responses only ever expose masked values.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

SECRET_FIELDS = ("gemini_api_key", "anthropic_api_key", "openai_api_key", "notebooklm_oauth_token")
PLAIN_FIELDS = ("google_cloud_project",)
ALL_FIELDS = SECRET_FIELDS + PLAIN_FIELDS
ENV_NAMES = {
    "gemini_api_key": "GEMINI_API_KEY",
    "anthropic_api_key": "ANTHROPIC_API_KEY",
    "openai_api_key": "OPENAI_API_KEY",
    "google_cloud_project": "GOOGLE_CLOUD_PROJECT",
    "notebooklm_oauth_token": "NOTEBOOKLM_OAUTH_TOKEN",
}
MAX_VALUE_LEN = 8192
GCLOUD_TIMEOUT = 5.0

_lock = threading.Lock()


def credentials_path() -> Path:
    """Resolved on every call so tests / env changes take effect without a reload."""
    return Path(os.environ.get("KODLAB_CREDENTIALS_FILE") or (Path.home() / ".config/kodlab/credentials.json"))


# --------------------------------------------------------------------------- storage

def _backup_corrupt_unlocked(path: Path) -> None:
    try:
        if path.is_file():
            backup = path.with_name(f"{path.name}.corrupt_{int(time.time())}")
            shutil.copy2(path, backup)
            try:
                os.chmod(backup, 0o600)
            except OSError:
                pass
    except OSError:
        pass


def _load_unlocked() -> dict[str, str]:
    path = credentials_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError):
        return {}
    except UnicodeDecodeError:
        _backup_corrupt_unlocked(path)
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        _backup_corrupt_unlocked(path)
        return {}
    if not isinstance(data, dict):
        _backup_corrupt_unlocked(path)
        return {}
    return {k: v.strip() for k, v in data.items() if k in ALL_FIELDS and isinstance(v, str) and v.strip()}


def _save_unlocked(data: dict[str, str]) -> None:
    path = credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp = path.with_name(f".{path.name}.tmp{os.getpid()}_{threading.get_ident()}")
    # Create the temp file already restricted so the secret is never world-readable, even briefly.
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def load_credentials() -> dict[str, str]:
    with _lock:
        return _load_unlocked()


def update_credentials(partial: dict[str, Any]) -> dict[str, Any]:
    """Apply a partial update. ``""``/``None`` clears a field; omitted keys stay untouched.

    Raises ValueError on bad input. Returns the masked view.
    """
    if not isinstance(partial, dict):
        raise ValueError("Gövde bir nesne olmalı.")
    updates: dict[str, str | None] = {}
    for key in ALL_FIELDS:
        if key not in partial:
            continue
        val = partial[key]
        if val is None:
            updates[key] = None
            continue
        if not isinstance(val, str):
            raise ValueError(f"'{key}' metin olmalı.")
        val = val.strip()
        if len(val) > MAX_VALUE_LEN:
            raise ValueError(f"'{key}' çok uzun.")
        if any(ch in val for ch in ("\n", "\r", "\x00")):
            raise ValueError(f"'{key}' satır sonu veya geçersiz karakter içeremez.")
        updates[key] = val or None
    with _lock:
        data = _load_unlocked()
        for key, val in updates.items():
            if val is None:
                data.pop(key, None)
            else:
                data[key] = val
        if updates:
            _save_unlocked(data)
    return masked_credentials()


# --------------------------------------------------------------------------- lookup

def get_saved(key: str) -> str | None:
    """Saved value only (no env fallback)."""
    return load_credentials().get(key) or None


def get_raw_secret(key: str) -> str | None:
    """Saved credential first, then the matching environment variable."""
    saved = get_saved(key)
    if saved:
        return saved
    env_name = ENV_NAMES.get(key)
    if env_name:
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return val
    return None


def mask_secret(val: str | None) -> str:
    val = (val or "").strip()
    if not val:
        return ""
    if len(val) >= 12:
        return f"{val[:4]}...{val[-4:]}"
    if len(val) >= 6:
        return f"...{val[-2:]}"
    return "****"


def gcloud_available() -> bool:
    return shutil.which("gcloud") is not None


def _resolve_from_saved(saved: dict[str, str], key: str) -> str | None:
    val = saved.get(key)
    if val:
        return val
    env_name = ENV_NAMES.get(key)
    if env_name:
        env_val = (os.environ.get(env_name) or "").strip()
        if env_val:
            return env_val
    return None


def masked_credentials() -> dict[str, Any]:
    saved = load_credentials()
    out: dict[str, Any] = {}
    for key in SECRET_FIELDS:
        val = _resolve_from_saved(saved, key)
        out[key] = {"set": bool(val), "masked": mask_secret(val)}
    out["google_cloud_project"] = _resolve_from_saved(saved, "google_cloud_project") or ""
    out["gcloud_available"] = gcloud_available()
    return out


# --------------------------------------------------------------------------- gcloud

def _run_gcloud(args: list[str]) -> str | None:
    gcloud = shutil.which("gcloud")
    if not gcloud:
        return None
    try:
        proc = subprocess.run([gcloud, *args], capture_output=True, timeout=GCLOUD_TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    out = proc.stdout.decode("utf-8", errors="replace").strip()
    if not out or out.startswith("(unset)"):
        return None
    return out.splitlines()[-1].strip() or None


def get_gcloud_access_token() -> str | None:
    """``gcloud auth print-access-token`` (5 s timeout); None if gcloud is missing or not logged in."""
    return _run_gcloud(["auth", "print-access-token"])


def get_gcloud_project() -> str | None:
    return _run_gcloud(["config", "get-value", "project"])


def get_gcloud_token_and_project() -> tuple[str | None, str | None, str]:
    """Returns (access_token, project, token_source).

    Token: saved/env ``notebooklm_oauth_token`` first, then ``gcloud auth print-access-token``.
    Project: saved/env ``google_cloud_project`` first, then ``gcloud config get-value project``.
    token_source is one of ``"saved"``, ``"gcloud"``, ``""``.
    """
    project = get_raw_secret("google_cloud_project")
    token = get_raw_secret("notebooklm_oauth_token")
    source = "saved" if token else ""
    if not token:
        token = get_gcloud_access_token()
        source = "gcloud" if token else ""
    if not project:
        project = get_gcloud_project()
    return token, project, source


if __name__ == "__main__":
    print(json.dumps(masked_credentials(), ensure_ascii=False, indent=2))

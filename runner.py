#!/usr/bin/env python3
"""Isolated Python code execution and test harness runner for KodLab."""

from __future__ import annotations

import contextlib
import errno
import io
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

MAX_STDERR_CHARS = 4096
_LIMIT_ERRNOS = frozenset(
    e for e in (getattr(errno, "EFBIG", None), getattr(errno, "EMFILE", None), getattr(errno, "ENOMEM", None))
    if e is not None
)

_TR_ERROR_PREFIXES = {
    "AssertionError": "Beklenen sonuç eşleşmedi",
    "NameError": "Tanımsız isim/değişken/fonksiyon",
    "TypeError": "Veri tipi veya parametre hatası",
    "ZeroDivisionError": "Sıfıra bölme hatası",
    "IndexError": "Liste/demet sınır dışı indeks",
    "KeyError": "Sözlükte bulunmayan anahtar",
    "ValueError": "Geçersiz değer hatası",
    "AttributeError": "Nesnede bulunmayan özellik/metot",
    "RecursionError": "Sonsuz özyineleme (RecursionError)",
    "UnboundLocalError": "Yerel değişken atanmadan önce kullanıldı (global gerekebilir)",
    "MemoryError": "Bellek sınırı aşıldı (MemoryError)",
}


def _cap_stderr(text: str, limit: int = MAX_STDERR_CHARS) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    suffix = "\n... (hata çıktısı kırpıldı)"
    return text[: max(0, limit - len(suffix))] + suffix


def _apply_posix_rlimits(timeout: float) -> None:
    if os.name != "posix":
        return
    try:
        import resource
    except ImportError:
        return
    cpu_limit = max(2, int(math.ceil(float(timeout or 4.0))) + 2)
    # NOTE: Never set RLIMIT_NPROC (shared across all user processes).
    targets = (
        (getattr(resource, "RLIMIT_CPU", None), cpu_limit),
        (getattr(resource, "RLIMIT_FSIZE", None), 16 * 1024 * 1024),
        (getattr(resource, "RLIMIT_NOFILE", None), 256),
        (getattr(resource, "RLIMIT_AS", None), 1024 * 1024 * 1024),
    )
    rlim_inf = getattr(resource, "RLIM_INFINITY", -1)
    for res_id, limit_val in targets:
        if res_id is None:
            continue
        try:
            soft, hard = resource.getrlimit(res_id)
            if soft != rlim_inf and soft < limit_val:
                new_soft = soft
            else:
                new_soft = limit_val
            if hard != rlim_inf and new_soft > hard:
                new_soft = hard
            resource.setrlimit(res_id, (new_soft, hard))
        except (ValueError, OSError):
            pass


def _format_exception_tr(exc: BaseException, default_code_label: str = "<kodun>") -> str:
    exc_name = type(exc).__name__
    prefix = _TR_ERROR_PREFIXES.get(exc_name, exc_name)
    detail = str(exc).strip()
    tb_frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    line_info = ""
    for frame in reversed(tb_frames):
        if frame.filename == default_code_label:
            line_info = f" (Satır {frame.lineno})"
            break
    if detail:
        return f"{prefix}{line_info}: {detail}"
    return f"{prefix}{line_info}"


def _format_syntax_error_tr(exc: SyntaxError) -> str:
    kind = "Girinti Hatası (IndentationError)" if isinstance(exc, IndentationError) else "Sözdizimi Hatası (SyntaxError)"
    line_no = exc.lineno or "?"
    col = exc.offset or 1
    src_line = (exc.text or "").rstrip("\r\n")
    caret = (" " * max(0, col - 1)) + "^" if src_line else ""
    parts = [f"{kind} — Satır {line_no}: {exc.msg}"]
    if src_line:
        parts.append(f"  {src_line}")
        parts.append(f"  {caret}")
    return "\n".join(parts)


def _execute_test_payload(payload_path: str, result_path: str) -> int:
    with open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    user_code = payload.get("user_code", "")
    tests = payload.get("tests", [])
    timeout = payload.get("timeout", 4.0)

    _apply_posix_rlimits(timeout)

    out: dict[str, Any] = {
        "ok": False,
        "passed": 0,
        "total": len(tests),
        "compile_error": None,
        "error": None,
        "stdout": "",
        "stderr": "",
        "exit_reason": "error",
        "results": [],
    }

    try:
        compiled_user = compile(user_code, "<kodun>", "exec")
    except SyntaxError as exc:
        out["compile_error"] = _format_syntax_error_tr(exc)
        out["error"] = out["compile_error"]
        out["exit_reason"] = "error"
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        return 0

    all_stdout_parts: list[str] = []
    all_stderr_parts: list[str] = []
    passed_count = 0
    saw_limit = False
    saw_system_exit = False

    for idx, tc in enumerate(tests):
        tc_name = tc.get("name") or f"Test {idx + 1}"
        tc_code = tc.get("code", "")
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        user_ns: dict[str, Any] = {"__name__": "__kodlab_user__"}
        tc_passed = False
        tc_err: str | None = None

        try:
            with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
                exec(compiled_user, user_ns)
                compiled_test = compile(tc_code, "<test>", "exec")
                exec(compiled_test, user_ns)
            tc_passed = True
            passed_count += 1
        except SyntaxError as exc:
            tc_err = f"Test sözdizimi hatası: {_format_syntax_error_tr(exc)}"
        except MemoryError as exc:
            saw_limit = True
            tc_err = _format_exception_tr(exc)
        except OSError as exc:
            if exc.errno in _LIMIT_ERRNOS:
                saw_limit = True
            tc_err = _format_exception_tr(exc)
        except SystemExit as exc:
            saw_system_exit = True
            tc_err = f"Kod sys.exit({exc.code!r}) ile sonlandı."
        except BaseException as exc:  # noqa: BLE001
            tc_err = _format_exception_tr(exc)

        tc_stdout = buf_out.getvalue()
        if len(tc_stdout) > 8000:
            tc_stdout = tc_stdout[:8000] + "\n... (çıktı kırpıldı)"
        if tc_stdout:
            all_stdout_parts.append(tc_stdout)

        tc_stderr = buf_err.getvalue()
        if tc_stderr:
            all_stderr_parts.append(tc_stderr)

        out["results"].append({
            "name": tc_name,
            "passed": tc_passed,
            "error": tc_err,
            "stdout": tc_stdout,
        })

    out["passed"] = passed_count
    out["ok"] = passed_count == len(tests) and len(tests) > 0
    joined_stdout = "\n".join(part.rstrip("\n") for part in all_stdout_parts if part.strip())
    if len(joined_stdout) > 12000:
        joined_stdout = joined_stdout[:12000] + "\n... (çıktı kırpıldı)"
    out["stdout"] = joined_stdout
    joined_stderr = "\n".join(part.rstrip("\n") for part in all_stderr_parts if part.strip())
    out["stderr"] = _cap_stderr(joined_stderr)

    if out["ok"]:
        out["exit_reason"] = "ok"
    elif saw_limit:
        out["exit_reason"] = "limit"
    elif saw_system_exit:
        out["exit_reason"] = "system_exit"
    else:
        out["exit_reason"] = "error"

    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return 0


def _execute_scratch_payload(payload_path: str, result_path: str) -> int:
    with open(payload_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    code = payload.get("code", "")
    timeout = payload.get("timeout", 4.0)

    _apply_posix_rlimits(timeout)

    out: dict[str, Any] = {
        "ok": False,
        "stdout": "",
        "stderr": "",
        "error": None,
        "exit_reason": "error",
    }

    buf_out = io.StringIO()
    buf_err = io.StringIO()
    ns: dict[str, Any] = {"__name__": "__main__"}

    try:
        compiled = compile(code, "<kodun>", "exec")
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            exec(compiled, ns)
        out["ok"] = True
        out["exit_reason"] = "ok"
    except SyntaxError as exc:
        out["error"] = _format_syntax_error_tr(exc)
        out["exit_reason"] = "error"
    except MemoryError as exc:
        out["error"] = _format_exception_tr(exc)
        out["exit_reason"] = "limit"
    except OSError as exc:
        out["error"] = _format_exception_tr(exc)
        out["exit_reason"] = "limit" if exc.errno in _LIMIT_ERRNOS else "error"
    except SystemExit as exc:
        out["error"] = f"Kod sys.exit({exc.code!r}) ile sonlandı."
        out["exit_reason"] = "system_exit"
    except BaseException as exc:  # noqa: BLE001
        tb_frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
        line_info = ""
        for frame in reversed(tb_frames):
            if frame.filename == "<kodun>":
                line_info = f" (Satır {frame.lineno})"
                break
        out["error"] = f"{type(exc).__name__}{line_info}: {exc}"
        out["exit_reason"] = "error"

    stdout_val = buf_out.getvalue()
    stderr_val = buf_err.getvalue()
    if len(stdout_val) > 16000:
        stdout_val = stdout_val[:16000] + "\n... (çıktı kırpıldı)"
    out["stdout"] = stdout_val
    out["stderr"] = _cap_stderr(stderr_val)

    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return 0


def run_harness_cli(args: list[str]) -> int:
    """Entry point used by frozen executables via `--kodlab-run-harness`."""
    if len(args) < 3:
        return 2
    mode, payload_path, result_path = args[0], args[1], args[2]
    if mode == "test":
        return _execute_test_payload(payload_path, result_path)
    if mode == "scratch":
        return _execute_scratch_payload(payload_path, result_path)
    return 2


_TEST_HARNESS_TEMPLATE = r'''
import contextlib
import errno
import io
import json
import math
import os
import random
import sys
import traceback

PAYLOAD_PATH = sys.argv[1]
RESULT_PATH = sys.argv[2]
MAX_STDERR_CHARS = 4096
LIMIT_ERRNOS = frozenset(
    e for e in (getattr(errno, "EFBIG", None), getattr(errno, "EMFILE", None), getattr(errno, "ENOMEM", None))
    if e is not None
)

def cap_stderr(text: str, limit: int = MAX_STDERR_CHARS) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    suffix = "\n... (hata çıktısı kırpıldı)"
    return text[: max(0, limit - len(suffix))] + suffix

def apply_posix_rlimits(timeout: float) -> None:
    if os.name != "posix":
        return
    try:
        import resource
    except ImportError:
        return
    cpu_limit = max(2, int(math.ceil(float(timeout or 4.0))) + 2)
    targets = (
        (getattr(resource, "RLIMIT_CPU", None), cpu_limit),
        (getattr(resource, "RLIMIT_FSIZE", None), 16 * 1024 * 1024),
        (getattr(resource, "RLIMIT_NOFILE", None), 256),
        (getattr(resource, "RLIMIT_AS", None), 1024 * 1024 * 1024),
    )
    rlim_inf = getattr(resource, "RLIM_INFINITY", -1)
    for res_id, limit_val in targets:
        if res_id is None:
            continue
        try:
            soft, hard = resource.getrlimit(res_id)
            if soft != rlim_inf and soft < limit_val:
                new_soft = soft
            else:
                new_soft = limit_val
            if hard != rlim_inf and new_soft > hard:
                new_soft = hard
            resource.setrlimit(res_id, (new_soft, hard))
        except (ValueError, OSError):
            pass

with open(PAYLOAD_PATH, "r", encoding="utf-8") as f:
    payload = json.load(f)

user_code = payload.get("user_code", "")
tests = payload.get("tests", [])
timeout = payload.get("timeout", 4.0)

apply_posix_rlimits(timeout)

TR_ERROR_PREFIXES = {
    "AssertionError": "Beklenen sonuç eşleşmedi",
    "NameError": "Tanımsız isim/değişken/fonksiyon",
    "TypeError": "Veri tipi veya parametre hatası",
    "ZeroDivisionError": "Sıfıra bölme hatası",
    "IndexError": "Liste/demet sınır dışı indeks",
    "KeyError": "Sözlükte bulunmayan anahtar",
    "ValueError": "Geçersiz değer hatası",
    "AttributeError": "Nesnede bulunmayan özellik/metot",
    "RecursionError": "Sonsuz özyineleme (RecursionError)",
    "UnboundLocalError": "Yerel değişken atanmadan önce kullanıldı (global gerekebilir)",
    "MemoryError": "Bellek sınırı aşıldı (MemoryError)",
}

def format_exception_tr(exc: BaseException, default_code_label: str = "<kodun>") -> str:
    exc_name = type(exc).__name__
    prefix = TR_ERROR_PREFIXES.get(exc_name, exc_name)
    detail = str(exc).strip()
    tb_frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    line_info = ""
    for frame in reversed(tb_frames):
        if frame.filename == default_code_label:
            line_info = f" (Satır {frame.lineno})"
            break
    if detail:
        return f"{prefix}{line_info}: {detail}"
    return f"{prefix}{line_info}"

def format_syntax_error_tr(exc: SyntaxError) -> str:
    kind = "Girinti Hatası (IndentationError)" if isinstance(exc, IndentationError) else "Sözdizimi Hatası (SyntaxError)"
    line_no = exc.lineno or "?"
    col = exc.offset or 1
    src_line = (exc.text or "").rstrip("\r\n")
    caret = (" " * max(0, col - 1)) + "^" if src_line else ""
    parts = [f"{kind} — Satır {line_no}: {exc.msg}"]
    if src_line:
        parts.append(f"  {src_line}")
        parts.append(f"  {caret}")
    return "\n".join(parts)

out = {
    "ok": False,
    "passed": 0,
    "total": len(tests),
    "compile_error": None,
    "error": None,
    "stdout": "",
    "stderr": "",
    "exit_reason": "error",
    "results": [],
}

try:
    compiled_user = compile(user_code, "<kodun>", "exec")
except SyntaxError as exc:
    out["compile_error"] = format_syntax_error_tr(exc)
    out["error"] = out["compile_error"]
    out["exit_reason"] = "error"
    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    sys.exit(0)

all_stdout_parts = []
all_stderr_parts = []
passed_count = 0
saw_limit = False
saw_system_exit = False

for idx, tc in enumerate(tests):
    tc_name = tc.get("name") or f"Test {idx + 1}"
    tc_code = tc.get("code", "")
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    user_ns = {"__name__": "__kodlab_user__"}
    tc_passed = False
    tc_err = None

    try:
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            exec(compiled_user, user_ns)
            compiled_test = compile(tc_code, "<test>", "exec")
            exec(compiled_test, user_ns)
        tc_passed = True
        passed_count += 1
    except SyntaxError as exc:
        tc_err = f"Test sözdizimi hatası: {format_syntax_error_tr(exc)}"
    except MemoryError as exc:
        saw_limit = True
        tc_err = format_exception_tr(exc)
    except OSError as exc:
        if exc.errno in LIMIT_ERRNOS:
            saw_limit = True
        tc_err = format_exception_tr(exc)
    except SystemExit as exc:
        saw_system_exit = True
        tc_err = f"Kod sys.exit({exc.code!r}) ile sonlandı."
    except BaseException as exc:
        tc_err = format_exception_tr(exc)

    tc_stdout = buf_out.getvalue()
    if len(tc_stdout) > 8000:
        tc_stdout = tc_stdout[:8000] + "\n... (çıktı kırpıldı)"
    if tc_stdout:
        all_stdout_parts.append(tc_stdout)

    tc_stderr = buf_err.getvalue()
    if tc_stderr:
        all_stderr_parts.append(tc_stderr)

    out["results"].append({
        "name": tc_name,
        "passed": tc_passed,
        "error": tc_err,
        "stdout": tc_stdout,
    })

out["passed"] = passed_count
out["ok"] = (passed_count == len(tests) and len(tests) > 0)
joined_stdout = "\n".join(part.rstrip("\n") for part in all_stdout_parts if part.strip())
if len(joined_stdout) > 12000:
    joined_stdout = joined_stdout[:12000] + "\n... (çıktı kırpıldı)"
out["stdout"] = joined_stdout
joined_stderr = "\n".join(part.rstrip("\n") for part in all_stderr_parts if part.strip())
out["stderr"] = cap_stderr(joined_stderr)

if out["ok"]:
    out["exit_reason"] = "ok"
elif saw_limit:
    out["exit_reason"] = "limit"
elif saw_system_exit:
    out["exit_reason"] = "system_exit"
else:
    out["exit_reason"] = "error"

with open(RESULT_PATH, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
'''

_SCRATCH_HARNESS_TEMPLATE = r'''
import contextlib
import errno
import io
import json
import math
import os
import sys
import traceback

PAYLOAD_PATH = sys.argv[1]
RESULT_PATH = sys.argv[2]
MAX_STDERR_CHARS = 4096
LIMIT_ERRNOS = frozenset(
    e for e in (getattr(errno, "EFBIG", None), getattr(errno, "EMFILE", None), getattr(errno, "ENOMEM", None))
    if e is not None
)

def cap_stderr(text: str, limit: int = MAX_STDERR_CHARS) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    suffix = "\n... (hata çıktısı kırpıldı)"
    return text[: max(0, limit - len(suffix))] + suffix

def apply_posix_rlimits(timeout: float) -> None:
    if os.name != "posix":
        return
    try:
        import resource
    except ImportError:
        return
    cpu_limit = max(2, int(math.ceil(float(timeout or 4.0))) + 2)
    targets = (
        (getattr(resource, "RLIMIT_CPU", None), cpu_limit),
        (getattr(resource, "RLIMIT_FSIZE", None), 16 * 1024 * 1024),
        (getattr(resource, "RLIMIT_NOFILE", None), 256),
        (getattr(resource, "RLIMIT_AS", None), 1024 * 1024 * 1024),
    )
    rlim_inf = getattr(resource, "RLIM_INFINITY", -1)
    for res_id, limit_val in targets:
        if res_id is None:
            continue
        try:
            soft, hard = resource.getrlimit(res_id)
            if soft != rlim_inf and soft < limit_val:
                new_soft = soft
            else:
                new_soft = limit_val
            if hard != rlim_inf and new_soft > hard:
                new_soft = hard
            resource.setrlimit(res_id, (new_soft, hard))
        except (ValueError, OSError):
            pass

with open(PAYLOAD_PATH, "r", encoding="utf-8") as f:
    payload = json.load(f)

code = payload.get("code", "")
timeout = payload.get("timeout", 4.0)

apply_posix_rlimits(timeout)

def format_syntax_error_tr(exc: SyntaxError) -> str:
    kind = "Girinti Hatası (IndentationError)" if isinstance(exc, IndentationError) else "Sözdizimi Hatası (SyntaxError)"
    line_no = exc.lineno or "?"
    col = exc.offset or 1
    src_line = (exc.text or "").rstrip("\r\n")
    caret = (" " * max(0, col - 1)) + "^" if src_line else ""
    parts = [f"{kind} — Satır {line_no}: {exc.msg}"]
    if src_line:
        parts.append(f"  {src_line}")
        parts.append(f"  {caret}")
    return "\n".join(parts)

out = {
    "ok": False,
    "stdout": "",
    "stderr": "",
    "error": None,
    "exit_reason": "error",
}

buf_out = io.StringIO()
buf_err = io.StringIO()
ns = {"__name__": "__main__"}

try:
    compiled = compile(code, "<kodun>", "exec")
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        exec(compiled, ns)
    out["ok"] = True
    out["exit_reason"] = "ok"
except SyntaxError as exc:
    out["error"] = format_syntax_error_tr(exc)
    out["exit_reason"] = "error"
except MemoryError as exc:
    out["error"] = f"Bellek sınırı aşıldı (MemoryError): {exc}".strip(": ")
    out["exit_reason"] = "limit"
except OSError as exc:
    out["error"] = f"{type(exc).__name__}: {exc}"
    out["exit_reason"] = "limit" if exc.errno in LIMIT_ERRNOS else "error"
except SystemExit as exc:
    out["error"] = f"Kod sys.exit({exc.code!r}) ile sonlandı."
    out["exit_reason"] = "system_exit"
except BaseException as exc:
    tb_frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    line_info = ""
    for frame in reversed(tb_frames):
        if frame.filename == "<kodun>":
            line_info = f" (Satır {frame.lineno})"
            break
    out["error"] = f"{type(exc).__name__}{line_info}: {exc}"
    out["exit_reason"] = "error"

stdout_val = buf_out.getvalue()
stderr_val = buf_err.getvalue()
if len(stdout_val) > 16000:
    stdout_val = stdout_val[:16000] + "\n... (çıktı kırpıldı)"
out["stdout"] = stdout_val
out["stderr"] = cap_stderr(stderr_val)

with open(RESULT_PATH, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
'''


def _kill_process_group(proc: subprocess.Popen[str]) -> None:
    if os.name == "posix" and hasattr(os, "killpg"):
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            return
        except ProcessLookupError:
            return
        except Exception:  # noqa: BLE001
            pass
    try:
        proc.kill()
    except Exception:  # noqa: BLE001
        pass


def _build_harness_cmd(mode: str, harness_path: Path, payload_path: Path, result_path: Path) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--kodlab-run-harness", mode, str(payload_path), str(result_path)]
    return [sys.executable, "-I", str(harness_path), str(payload_path), str(result_path)]


def _is_limit_exit(returncode: int | None, stderr_text: str) -> bool:
    if returncode is not None and returncode < 0:
        sig = -returncode
        for name in ("SIGXCPU", "SIGXFSZ"):
            sig_num = getattr(signal, name, None)
            if sig_num is not None and sig == sig_num:
                return True
    low = (stderr_text or "").lower()
    return "memoryerror" in low or "file size limit exceeded" in low or "cpu time limit exceeded" in low


def run_question_tests(
    user_code: str,
    tests: list[dict[str, Any]],
    timeout: float = 4.0,
) -> dict[str, Any]:
    """Run user_code against each test case in an isolated subprocess."""
    started = time.perf_counter()
    if not tests:
        return {
            "ok": False,
            "passed": 0,
            "total": 0,
            "elapsed_ms": 0,
            "compile_error": None,
            "timed_out": False,
            "error": "Bu soru için tanımlı test yok.",
            "stdout": "",
            "stderr": "",
            "exit_reason": "error",
            "results": [],
        }

    with tempfile.TemporaryDirectory(prefix="kodlab_test_") as tmpdir:
        tmp = Path(tmpdir)
        meta_dir = tmp / "meta"
        work_dir = tmp / "work"
        meta_dir.mkdir(parents=True, exist_ok=True)
        work_dir.mkdir(parents=True, exist_ok=True)

        harness_path = meta_dir / "harness.py"
        payload_path = meta_dir / "payload.json"
        result_path = meta_dir / "result.json"

        if not getattr(sys, "frozen", False):
            harness_path.write_text(_TEST_HARNESS_TEMPLATE, encoding="utf-8")
        payload_path.write_text(
            json.dumps({"user_code": user_code, "tests": tests, "timeout": timeout}, ensure_ascii=False),
            encoding="utf-8",
        )

        cmd = _build_harness_cmd("test", harness_path, payload_path, result_path)
        popen_kwargs: dict[str, Any] = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "cwd": str(work_dir),
        }
        if os.name == "posix":
            popen_kwargs["start_new_session"] = True
        proc = subprocess.Popen(cmd, **popen_kwargs)

        try:
            proc_stdout, proc_stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                proc_stdout, proc_stderr = proc.communicate(timeout=1.0)
            except Exception:  # noqa: BLE001
                proc_stdout, proc_stderr = "", ""
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            timeout_label = f"{int(timeout) if float(timeout).is_integer() else timeout}s"
            timeout_msg = f"⏱ Zaman aşımı ({timeout_label}): Sonsuz döngü olabilir!"
            return {
                "ok": False,
                "passed": 0,
                "total": len(tests),
                "elapsed_ms": elapsed_ms,
                "compile_error": None,
                "timed_out": True,
                "error": timeout_msg,
                "stdout": (proc_stdout or "")[:4000],
                "stderr": _cap_stderr(proc_stderr or ""),
                "exit_reason": "timeout",
                "results": [
                    {
                        "name": tc.get("name") or f"Test {i + 1}",
                        "passed": False,
                        "error": timeout_msg,
                        "stdout": "",
                    }
                    for i, tc in enumerate(tests)
                ],
            }

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if not result_path.exists():
            err_text = (proc_stderr or proc_stdout or f"Süreç hata koduyla çıktı ({proc.returncode}).").strip()
            reason = "limit" if _is_limit_exit(proc.returncode, proc_stderr or "") else "error"
            return {
                "ok": False,
                "passed": 0,
                "total": len(tests),
                "elapsed_ms": elapsed_ms,
                "compile_error": None,
                "timed_out": False,
                "error": f"Çalıştırma hatası: {err_text}",
                "stdout": (proc_stdout or "")[:4000],
                "stderr": _cap_stderr(proc_stderr or ""),
                "exit_reason": reason,
                "results": [],
            }

        data = json.loads(result_path.read_text(encoding="utf-8"))
        data["elapsed_ms"] = elapsed_ms
        data["timed_out"] = False
        combined_stderr = str(data.get("stderr") or "")
        if not combined_stderr and proc_stderr:
            combined_stderr = proc_stderr
        data["stderr"] = _cap_stderr(combined_stderr)
        data.setdefault("exit_reason", "ok" if data.get("ok") else "error")
        return data


def run_scratch(
    user_code: str,
    extra_code: str = "",
    timeout: float = 4.0,
) -> dict[str, Any]:
    """Run arbitrary Python code + optional extra snippet without grading."""
    started = time.perf_counter()
    combined = user_code if not extra_code.strip() else f"{user_code}\n\n{extra_code}"

    with tempfile.TemporaryDirectory(prefix="kodlab_run_") as tmpdir:
        tmp = Path(tmpdir)
        meta_dir = tmp / "meta"
        work_dir = tmp / "work"
        meta_dir.mkdir(parents=True, exist_ok=True)
        work_dir.mkdir(parents=True, exist_ok=True)

        harness_path = meta_dir / "scratch.py"
        payload_path = meta_dir / "payload.json"
        result_path = meta_dir / "result.json"

        if not getattr(sys, "frozen", False):
            harness_path.write_text(_SCRATCH_HARNESS_TEMPLATE, encoding="utf-8")
        payload_path.write_text(
            json.dumps({"code": combined, "timeout": timeout}, ensure_ascii=False),
            encoding="utf-8",
        )

        cmd = _build_harness_cmd("scratch", harness_path, payload_path, result_path)
        popen_kwargs: dict[str, Any] = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "cwd": str(work_dir),
        }
        if os.name == "posix":
            popen_kwargs["start_new_session"] = True
        proc = subprocess.Popen(cmd, **popen_kwargs)

        try:
            proc_stdout, proc_stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                proc_stdout, proc_stderr = proc.communicate(timeout=1.0)
            except Exception:  # noqa: BLE001
                proc_stdout, proc_stderr = "", ""
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            timeout_label = f"{int(timeout) if float(timeout).is_integer() else timeout}s"
            return {
                "ok": False,
                "stdout": (proc_stdout or "")[:4000],
                "stderr": _cap_stderr(proc_stderr or ""),
                "error": f"⏱ Zaman aşımı ({timeout_label}): Sonsuz döngü olabilir!",
                "elapsed_ms": elapsed_ms,
                "timed_out": True,
                "exit_reason": "timeout",
            }

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if not result_path.exists():
            err_text = (proc_stderr or proc_stdout or f"Süreç hata koduyla çıktı ({proc.returncode}).").strip()
            reason = "limit" if _is_limit_exit(proc.returncode, proc_stderr or "") else "error"
            return {
                "ok": False,
                "stdout": (proc_stdout or "")[:4000],
                "stderr": _cap_stderr(proc_stderr or ""),
                "error": f"Çalıştırma hatası: {err_text}",
                "elapsed_ms": elapsed_ms,
                "timed_out": False,
                "exit_reason": reason,
            }

        data = json.loads(result_path.read_text(encoding="utf-8"))
        data["elapsed_ms"] = elapsed_ms
        data["timed_out"] = False
        combined_stderr = str(data.get("stderr") or "")
        if not combined_stderr and proc_stderr:
            combined_stderr = proc_stderr
        data["stderr"] = _cap_stderr(combined_stderr)
        data.setdefault("exit_reason", "ok" if data.get("ok") else "error")
        return data

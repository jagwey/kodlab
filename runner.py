#!/usr/bin/env python3
"""Isolated Python code execution and test harness runner for KodLab."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

_TEST_HARNESS_TEMPLATE = r'''
import contextlib
import io
import json
import math
import os
import random
import sys
import traceback

PAYLOAD_PATH = sys.argv[1]
RESULT_PATH = sys.argv[2]

with open(PAYLOAD_PATH, "r", encoding="utf-8") as f:
    payload = json.load(f)

user_code = payload.get("user_code", "")
tests = payload.get("tests", [])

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
    "results": [],
}

try:
    compiled_user = compile(user_code, "<kodun>", "exec")
except SyntaxError as exc:
    out["compile_error"] = format_syntax_error_tr(exc)
    out["error"] = out["compile_error"]
    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    sys.exit(0)

all_stdout_parts = []
passed_count = 0

for idx, tc in enumerate(tests):
    tc_name = tc.get("name") or f"Test {idx + 1}"
    tc_code = tc.get("code", "")
    buf = io.StringIO()
    user_ns = {"__name__": "__kodlab_user__"}
    tc_passed = False
    tc_err = None

    try:
        with contextlib.redirect_stdout(buf):
            exec(compiled_user, user_ns)
            compiled_test = compile(tc_code, "<test>", "exec")
            exec(compiled_test, user_ns)
        tc_passed = True
        passed_count += 1
    except SyntaxError as exc:
        tc_err = f"Test sözdizimi hatası: {format_syntax_error_tr(exc)}"
    except Exception as exc:
        tc_err = format_exception_tr(exc)

    tc_stdout = buf.getvalue()
    if len(tc_stdout) > 8000:
        tc_stdout = tc_stdout[:8000] + "\n... (çıktı kırpıldı)"
    if tc_stdout:
        all_stdout_parts.append(tc_stdout)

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

with open(RESULT_PATH, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
'''

_SCRATCH_HARNESS_TEMPLATE = r'''
import contextlib
import io
import json
import sys
import traceback

PAYLOAD_PATH = sys.argv[1]
RESULT_PATH = sys.argv[2]

with open(PAYLOAD_PATH, "r", encoding="utf-8") as f:
    payload = json.load(f)

code = payload.get("code", "")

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
}

buf_out = io.StringIO()
buf_err = io.StringIO()
ns = {"__name__": "__main__"}

try:
    compiled = compile(code, "<kodun>", "exec")
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        exec(compiled, ns)
    out["ok"] = True
except SyntaxError as exc:
    out["error"] = format_syntax_error_tr(exc)
except Exception as exc:
    tb_frames = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
    line_info = ""
    for frame in reversed(tb_frames):
        if frame.filename == "<kodun>":
            line_info = f" (Satır {frame.lineno})"
            break
    out["error"] = f"{type(exc).__name__}{line_info}: {exc}"

stdout_val = buf_out.getvalue()
stderr_val = buf_err.getvalue()
if len(stdout_val) > 16000:
    stdout_val = stdout_val[:16000] + "\n... (çıktı kırpıldı)"
if len(stderr_val) > 8000:
    stderr_val = stderr_val[:8000] + "\n... (hata çıktısı kırpıldı)"
out["stdout"] = stdout_val
out["stderr"] = stderr_val

with open(RESULT_PATH, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
'''


def _kill_process_group(proc: subprocess.Popen[str]) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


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
            "results": [],
        }

    with tempfile.TemporaryDirectory(prefix="kodlab_test_") as tmpdir:
        tmp = Path(tmpdir)
        harness_path = tmp / "harness.py"
        payload_path = tmp / "payload.json"
        result_path = tmp / "result.json"

        harness_path.write_text(_TEST_HARNESS_TEMPLATE, encoding="utf-8")
        payload_path.write_text(
            json.dumps({"user_code": user_code, "tests": tests}, ensure_ascii=False),
            encoding="utf-8",
        )

        proc = subprocess.Popen(
            [sys.executable, "-I", str(harness_path), str(payload_path), str(result_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=tmpdir,
            start_new_session=True,
        )

        try:
            proc_stdout, proc_stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                proc_stdout, proc_stderr = proc.communicate(timeout=1.0)
            except Exception:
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
            return {
                "ok": False,
                "passed": 0,
                "total": len(tests),
                "elapsed_ms": elapsed_ms,
                "compile_error": None,
                "timed_out": False,
                "error": f"Çalıştırma hatası: {err_text}",
                "stdout": (proc_stdout or "")[:4000],
                "results": [],
            }

        data = json.loads(result_path.read_text(encoding="utf-8"))
        data["elapsed_ms"] = elapsed_ms
        data["timed_out"] = False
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
        harness_path = tmp / "scratch.py"
        payload_path = tmp / "payload.json"
        result_path = tmp / "result.json"

        harness_path.write_text(_SCRATCH_HARNESS_TEMPLATE, encoding="utf-8")
        payload_path.write_text(
            json.dumps({"code": combined}, ensure_ascii=False),
            encoding="utf-8",
        )

        proc = subprocess.Popen(
            [sys.executable, "-I", str(harness_path), str(payload_path), str(result_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=tmpdir,
            start_new_session=True,
        )

        try:
            proc_stdout, proc_stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_process_group(proc)
            try:
                proc_stdout, proc_stderr = proc.communicate(timeout=1.0)
            except Exception:
                proc_stdout, proc_stderr = "", ""
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            timeout_label = f"{int(timeout) if float(timeout).is_integer() else timeout}s"
            return {
                "ok": False,
                "stdout": (proc_stdout or "")[:4000],
                "stderr": (proc_stderr or "")[:4000],
                "error": f"⏱ Zaman aşımı ({timeout_label}): Sonsuz döngü olabilir!",
                "elapsed_ms": elapsed_ms,
                "timed_out": True,
            }

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if not result_path.exists():
            err_text = (proc_stderr or proc_stdout or f"Süreç hata koduyla çıktı ({proc.returncode}).").strip()
            return {
                "ok": False,
                "stdout": (proc_stdout or "")[:4000],
                "stderr": (proc_stderr or "")[:4000],
                "error": f"Çalıştırma hatası: {err_text}",
                "elapsed_ms": elapsed_ms,
                "timed_out": False,
            }

        data = json.loads(result_path.read_text(encoding="utf-8"))
        data["elapsed_ms"] = elapsed_ms
        data["timed_out"] = False
        return data

#!/usr/bin/env python3
"""Multi-CLI AI provider engine for KodLab (claude / gemini / codex / agy / custom)."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import runner

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_PACKS_DIR = BASE_DIR / "packs"

HOME = Path.home()
PROVIDER_ORDER = ["claude", "gemini", "codex", "agy"]
PROVIDER_NAMES = {
    "auto": "Otomatik (ilk hazır sağlayıcı)",
    "claude": "Claude Code CLI",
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
}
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


def _auth_status(pid: str) -> tuple[bool, str]:
    if pid == "claude":
        if _nonempty_file(HOME / ".claude/.credentials.json"):
            return True, "OAuth oturumu bulundu (~/.claude/.credentials.json)."
        if os.environ.get("ANTHROPIC_API_KEY"):
            return True, "ANTHROPIC_API_KEY ortam değişkeni tanımlı."
        return False, "Oturum yok. Terminalde `claude` çalıştırıp giriş yap."
    if pid == "gemini":
        for f in ("oauth_creds.json", "google_accounts.json"):
            if _nonempty_file(HOME / ".gemini" / f):
                return True, f"Oturum bulundu (~/.gemini/{f})."
        if os.environ.get("GEMINI_API_KEY"):
            return True, "GEMINI_API_KEY ortam değişkeni tanımlı."
        return False, "Oturum yok. Terminalde `gemini` çalıştırıp Google hesabınla giriş yap."
    if pid == "codex":
        if _nonempty_file(HOME / ".codex/auth.json"):
            return True, "Oturum bulundu (~/.codex/auth.json)."
        if os.environ.get("OPENAI_API_KEY"):
            return True, "OPENAI_API_KEY ortam değişkeni tanımlı."
        return False, "Oturum yok. Terminalde `codex login` çalıştır."
    if pid == "agy":
        if _nonempty_dir(HOME / ".gemini/antigravity"):
            return True, "Antigravity verisi bulundu (~/.gemini/antigravity)."
        return False, "Oturum yok. Terminalde `agy` çalıştırıp giriş yap."
    return False, ""


def get_providers() -> list[dict[str, Any]]:
    providers: list[dict[str, Any]] = []
    ready: dict[str, bool] = {}
    for pid in PROVIDER_ORDER:
        path = find_binary(pid)
        installed = path is not None
        authed, note = _auth_status(pid)
        if not installed:
            note = f"`{pid}` komutu bulunamadı. Önce CLI'yi kur."
        ready[pid] = installed and authed
        providers.append({
            "id": pid,
            "name": PROVIDER_NAMES[pid],
            "installed": installed,
            "authenticated": authed,
            "path": path or "",
            "login_cmd": LOGIN_COMMANDS[pid],
            "note": note,
            "recommended": False,
        })
    rec = next((p for p in PROVIDER_ORDER if ready.get(p)), None)
    for p in providers:
        if p["id"] == rec:
            p["recommended"] = True
    any_ready = rec is not None
    providers.insert(0, {
        "id": "auto",
        "name": PROVIDER_NAMES["auto"],
        "installed": any_ready,
        "authenticated": any_ready,
        "path": "",
        "login_cmd": "",
        "note": f"Şu an seçilecek: {rec}" if rec else "Hazır sağlayıcı yok.",
        "recommended": False,
    })
    providers.append({
        "id": "custom",
        "name": PROVIDER_NAMES["custom"],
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
            if find_binary(cand) and _auth_status(cand)[0]:
                return cand, None
        return None, ("Hazır yapay zekâ sağlayıcısı bulunamadı. claude, gemini, codex veya agy CLI'lerinden "
                      "birini kurup giriş yap (Sağlayıcılar panelindeki 'Giriş yap' düğmesi).")
    if pid not in PROVIDER_ORDER:
        return None, f"Bilinmeyen sağlayıcı: {provider_id}"
    if not find_binary(pid):
        return None, f"`{pid}` komutu bu bilgisayarda bulunamadı. Önce kurulum gerekli."
    return pid, None


# --------------------------------------------------------------------------- login terminal

def open_login_terminal(provider_id: str) -> dict[str, Any]:
    pid = (provider_id or "").strip().lower()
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
    env = _build_env(binary, strip_claude=(pid == "claude"))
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
    proc = subprocess.run(
        argv,
        input=prompt.encode("utf-8") if prompt is not None else None,
        stdin=None if prompt is not None else subprocess.DEVNULL,
        capture_output=True,
        env=env,
        cwd=cwd,
        timeout=timeout,
    )
    return (proc.returncode,
            proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"))


def _unknown_flag(text: str) -> bool:
    low = text.lower()
    return any(s in low for s in ("unknown option", "unknown argument", "unrecognized", "unexpected argument", "error: option"))


def call_provider(provider_id: str, prompt: str, model: str | None = None,
                  custom_command: str | None = None, timeout: float = GEN_TIMEOUT) -> dict[str, Any]:
    """Returns {ok, provider_used, text, error}."""
    pid, err = resolve_provider(provider_id)
    if err or not pid:
        return {"ok": False, "provider_used": provider_id, "text": "", "error": err or "Sağlayıcı seçilemedi."}
    model = (model or "").strip() or None

    with tempfile.TemporaryDirectory(prefix="kodlab_ai_") as tmpdir:
        try:
            if pid == "custom":
                cmd = (custom_command or "").strip()
                if not cmd:
                    return {"ok": False, "provider_used": "custom", "text": "", "error": "Özel komut boş."}
                argv = shlex.split(cmd)
                binary = find_binary(argv[0]) or argv[0]
                argv[0] = binary
                code, out, errout = _run(argv, prompt, _build_env(binary), tmpdir, timeout)
            else:
                binary = find_binary(pid)
                assert binary is not None
                if pid == "claude":
                    env = _build_env(binary, strip_claude=True)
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
                    env = _build_env(binary)
                    env["GEMINI_CLI_TRUST_WORKSPACE"] = "true"  # tmpdir is never a trusted folder
                    code, out, errout = _run(argv, prompt, env, tmpdir, timeout)
                elif pid == "codex":
                    argv = [binary, "exec", "-"]
                    if model:
                        argv[2:2] = ["-m", model]
                    code, out, errout = _run(argv, prompt, _build_env(binary), tmpdir, timeout)
                else:  # agy
                    argv = [binary, "-p", prompt]
                    code, out, errout = _run(argv, None, _build_env(binary), tmpdir, timeout)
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
                "error": f"{pid} hata koduyla çıktı ({code}). {detail}".strip()}
    if not out:
        return {"ok": False, "provider_used": pid, "text": "",
                "error": f"{pid} boş yanıt döndü. {errout[-600:]}".strip()}
    return {"ok": True, "provider_used": pid, "text": out, "error": None}


# --------------------------------------------------------------------------- JSON extraction

def extract_json(text: str) -> Any:
    text = _strip_ansi(text).strip()
    candidates: list[str] = []
    for m in re.finditer(r"```(?:json|JSON)?\s*\n?(.*?)```", text, re.S):
        candidates.append(m.group(1).strip())
    first, last = text.find("{"), text.rfind("}")
    if first != -1 and last > first:
        candidates.append(text[first:last + 1])
    candidates.append(text)
    for cand in candidates:
        try:
            return json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            pass
        # Try the outermost {...} of the candidate itself (fence with prose around).
        f, l = cand.find("{"), cand.rfind("}")
        if f != -1 and l > f:
            try:
                return json.loads(cand[f:l + 1])
            except (json.JSONDecodeError, ValueError):
                pass
    raise ValueError("Yanıtta geçerli JSON bulunamadı.")


# --------------------------------------------------------------------------- pack generation

def _slugify(text: str, limit: int = 32) -> str:
    table = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").translate(table).lower()).strip("_")
    return (s[:limit].strip("_")) or "paket"


def _build_generation_prompt(source_text: str, source_filename: str | None, num_questions: int,
                             difficulty: str, title: str | None, focus_topics: str | None) -> str:
    note = ""
    if len(source_text) > MAX_SOURCE_CHARS:
        source_text = source_text[:MAX_SOURCE_CHARS]
        note = f"\n[NOT: Kaynak çok uzun olduğu için ilk {MAX_SOURCE_CHARS} karakter verildi.]\n"
    schema = {
        "title": "Paket başlığı",
        "description": "1-2 cümlelik açıklama",
        "exam_minutes": 40,
        "questions": [{
            "id": "q1_kisa_ad",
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
        }],
    }
    focus = f"\nÖzellikle şu konulara odaklan: {focus_topics}" if focus_topics else ""
    title_line = f"\nPaket başlığı: {title}" if title else ""
    fname = f" ({source_filename})" if source_filename else ""
    return f"""Sen bir Python sınav hazırlayıcısısın. Aşağıdaki ders notlarına{fname} dayanarak bir pratik sınav paketi hazırla.

KURALLAR:
- Tam olarak {num_questions} soru üret. Zorluk: {difficulty}.{focus}{title_line}
- Tüm metinler doğal, sade Türkçe olsun; abartılı ifade kullanma.
- Her soru bağımsız, deterministik bir Python fonksiyonu (veya küçük sınıf) yazdırsın.
- input(), print tabanlı kontrol, dosya/ağ erişimi, rastgelelik (seed sabitlenmediyse) ve standart kütüphane dışı paket YASAK.
- solution_code tam ve doğru çalışan çözüm olsun; starter_code aynı imzayı taşısın ama gövdesi `pass` olsun.
- Her soruya en az 4 test yaz; her test `code` alanı tek başına çalışan `assert` satır(lar)ı içersin, sınır durumlarını da kapsasın.
- Testler yalnızca solution_code'da tanımlı isimleri kullansın. Kayan nokta karşılaştırmasında round() veya abs(a-b)<1e-9 kullan.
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


def _starter_from_solution(solution: str) -> str:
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


def _normalize_question(q: dict[str, Any], idx: int, used_ids: set[str], default_diff: str) -> dict[str, Any]:
    raw_id = str(q.get("id") or f"q{idx}")
    qid = _slugify(raw_id, 40)
    base = qid
    n = 2
    while qid in used_ids:
        qid = f"{base}_{n}"
        n += 1
    used_ids.add(qid)
    try:
        points = int(q.get("points", 10))
    except (TypeError, ValueError):
        points = 10
    points = max(1, min(100, points))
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


def generate_exam_pack(provider_id: str, source_text: str, source_filename: str | None = None,
                       num_questions: int = 5, difficulty: str = "karışık", title: str | None = None,
                       focus_topics: str | None = None, model: str | None = None,
                       custom_command: str | None = None, packs_dir: str | Path | None = None) -> dict[str, Any]:
    start = time.monotonic()
    source_text = (source_text or "").strip()
    if len(source_text) < 20:
        return {"ok": False, "error": "Kaynak metin çok kısa. Ders notu veya konu listesi ekle."}
    try:
        num_questions = max(1, min(15, int(num_questions or 5)))
    except (TypeError, ValueError):
        num_questions = 5
    difficulty = (difficulty or "karışık").strip() or "karışık"

    prompt = _build_generation_prompt(source_text, source_filename, num_questions, difficulty, title, focus_topics)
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
        problem = _validate_question(rq)
        if problem:
            rejected.append(f"#{idx}: {problem}")
            continue
        q = _normalize_question(rq, idx, used_ids, difficulty)
        try:
            check = runner.run_question_tests(q["solution_code"], q["tests"], timeout=4.0)
        except Exception as exc:  # noqa: BLE001 - runner failure should not kill generation
            rejected.append(f"#{idx} {q['title']}: doğrulama çalışmadı ({exc})")
            continue
        if check.get("ok") is True:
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
                "error": f"Üretilen {generated_count} sorunun hiçbiri kendi çözümüyle testleri geçemedi. {detail}"}

    pack_title = (title or str(data.get("title") or "").strip() or
                  (f"{Path(source_filename).stem} Pratik Sınavı" if source_filename else "Yapay Zekâ Pratik Sınavı"))
    try:
        exam_minutes = int(data.get("exam_minutes") or 0)
    except (TypeError, ValueError):
        exam_minutes = 0
    if exam_minutes <= 0:
        exam_minutes = max(10, len(verified) * 8)
    pack_id = f"custom_{int(time.time())}_{_slugify(pack_title)}"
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
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_filename": source_filename or "",
        "questions": verified,
    }
    target_dir = Path(packs_dir) if packs_dir else DEFAULT_PACKS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / f"{pack_id}.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "pack": pack,
        "verified_count": len(verified),
        "generated_count": generated_count,
        "provider_used": provider_used,
        "elapsed_ms": int((time.monotonic() - start) * 1000),
        "rejected": rejected,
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
}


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


def ask_ai_coach(provider_id: str, question: dict[str, Any], code: str, mode: str,
                 last_result: Any = None, model: str | None = None,
                 custom_command: str | None = None) -> dict[str, Any]:
    start = time.monotonic()
    mode = (mode or "hint").strip()
    if mode not in COACH_MODES:
        return {"ok": False, "error": f"Geçersiz mod: {mode}. (hint, explain_error, review)"}
    q = question or {}
    tests_preview = "\n".join(f"- {t.get('name')}: {t.get('code')}" for t in (q.get("tests") or [])[:8]
                              if isinstance(t, dict))
    prompt = f"""Sen KodLab'da Python sınavına hazırlanan bir öğrenciye koçluk yapan sabırlı bir hocasın.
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
    }


if __name__ == "__main__":
    print(json.dumps(get_providers(), ensure_ascii=False, indent=2))

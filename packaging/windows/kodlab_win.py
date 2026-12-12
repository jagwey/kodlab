"""KodLab Windows giriş noktası (PyInstaller --onefile, pencereli).

Yerel KodLab sunucusunu 127.0.0.1 üzerinde arka planda başlatır ve
WebView2 (pywebview) penceresinde açar. pywebview/WebView2 yoksa varsayılan
tarayıcıya düşer ve kullanıcı kapatana kadar sunucuyu ayakta tutar.
"""
from __future__ import annotations

import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

# PyInstaller one-file paketinde dosyalar _MEIPASS'e açılır; geliştirmede depo kökü.
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))

# Kullanıcı verisi (paketler, ilerleme, anahtarlar) %APPDATA%\KodLab altında kalır.
# server içe aktarılmadan ÖNCE ayarlanmalı: yollar modül yüklenirken hesaplanır.
USER_DIR = Path(
    os.environ.setdefault(
        "KODLAB_USER_DIR",
        str(Path(os.environ.get("APPDATA") or Path.home()) / "LunaxNote"),
    )
)
os.environ.setdefault("KODLAB_CREDENTIALS_FILE", str(USER_DIR / "credentials.json"))

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

# Frozen ortamda runner.py alt süreç olarak kendini --kodlab-run-harness ile çağırır;
# pencere veya HTTP sunucusu açmadan doğrudan harness mantığını çalıştırıp çık.
if len(sys.argv) >= 5 and sys.argv[1] == "--kodlab-run-harness":
    import runner  # noqa: E402

    raise SystemExit(runner.run_harness_cli(sys.argv[2:]))

import server  # noqa: E402

WINDOW_TITLE = "Lunax Note · Red Moon"
DEFAULT_PORT = 8765
HOST = "127.0.0.1"


def _log(msg: str) -> None:
    # --windowed derlemede stdout yok; print sessizce başarısız olmasın.
    try:
        print(f"[Lunax Note] {msg}", flush=True)
    except Exception:  # noqa: BLE001
        pass


def _requested_port() -> int:
    raw = os.environ.get("KODLAB_PORT", "")
    return int(raw) if raw.isdigit() else DEFAULT_PORT


def _open_webview(url: str) -> bool:
    """Yerel pencereyi açar; pencere kapanınca True döner. Başarısızsa False."""
    try:
        import webview  # pywebview
    except Exception as exc:  # noqa: BLE001
        _log(f"pywebview yüklenemedi: {exc}")
        return False
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.create_window(
            WINDOW_TITLE,
            url,
            width=1360,
            height=860,
            min_size=(960, 600),
            background_color="#09060a",
        )
        webview.start()  # pencere kapanana kadar bloklar
        return True
    except Exception as exc:  # noqa: BLE001 - WebView2 runtime eksik vb.
        _log(f"WebView2 penceresi açılamadı: {exc}")
        return False


def _browser_fallback(url: str) -> None:
    _log(f"Tarayıcıda açılıyor: {url}")
    try:
        webbrowser.open(url)
    except Exception as exc:  # noqa: BLE001
        _log(f"Tarayıcı açılamadı: {exc}")
    _log("Sunucu çalışıyor. Kapatmak için bu işlemi sonlandırın (Ctrl+C).")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def main() -> int:
    # PyInstaller --onefile içinde geçici _MEIPASS dizinine yazılmasını önle.
    if getattr(sys, "frozen", False):
        app_resolved = APP_DIR.resolve()
        if getattr(server, "DATA_DIR", None) and server.DATA_DIR.resolve().is_relative_to(app_resolved):
            server.DATA_DIR = USER_DIR / "data"
            server.PROGRESS_FILE = server.DATA_DIR / "progress.json"
            server.NOTEBOOKS_DIR = server.DATA_DIR / "notebooks"
        if getattr(server, "NOTEBOOKS_DIR", None) and server.NOTEBOOKS_DIR.resolve().is_relative_to(app_resolved):
            server.NOTEBOOKS_DIR = USER_DIR / "data" / "notebooks"
        if getattr(server, "USER_PACKS_DIR", None) and server.USER_PACKS_DIR.resolve().is_relative_to(app_resolved):
            server.USER_PACKS_DIR = USER_DIR / "packs"
        if getattr(server, "PACKS_DIR", None) and server.PACKS_DIR.resolve().is_relative_to(app_resolved):
            server.PACKS_DIR = USER_DIR / "packs"
            server.USER_PACKS_DIR = server.PACKS_DIR
    server.ensure_dirs_and_seed()
    httpd = server.bind_server(_requested_port(), False)
    port = int(httpd.server_address[1])
    url = f"http://{HOST}:{port}"

    worker = threading.Thread(target=httpd.serve_forever, name="kodlab-http", daemon=True)
    worker.start()
    _log(f"{url} adresinde çalışıyor.")

    try:
        if not _open_webview(url):
            _browser_fallback(url)
    finally:
        try:
            httpd.shutdown()
        finally:
            httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

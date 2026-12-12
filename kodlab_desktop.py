#!/usr/bin/env python3
"""KodLab native Fedora GTK4 + Libadwaita + WebKit6 desktop application."""

from __future__ import annotations

import argparse
import atexit
import glob
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

APP_DIR = Path(__file__).resolve().parent
APP_ID = "io.github.jagwey.LunaxNote"
APP_TITLE = "Lunax Note · Red Moon"
ICON_NAME = "lunax-note"
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
HEALTH_TIMEOUT_SECONDS = 8.0
RED_MOON_BG = "#09060a"

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
_INTERNAL_SCHEMES = {"about", "blob", "data"}


def build_child_env() -> dict[str, str]:
    """Build environment for child server.py with user CLI paths included."""
    home = Path.home()
    candidates: list[str] = [
        str(home / ".local" / "bin"),
        str(home / ".local" / "share" / "pnpm"),
    ]

    fnm_patterns = [
        str(home / ".local" / "share" / "fnm" / "node-versions" / "*" / "installation" / "bin"),
        str(home / ".fnm" / "node-versions" / "*" / "installation" / "bin"),
    ]
    for pattern in fnm_patterns:
        for match in sorted(glob.glob(pattern), reverse=True):
            if os.path.isdir(match):
                candidates.append(match)

    existing_path = os.environ.get("PATH", "")
    if existing_path:
        candidates.extend(existing_path.split(os.pathsep))

    candidates.extend(["/usr/local/bin", "/usr/bin", "/bin"])

    deduped: list[str] = []
    seen: set[str] = set()
    for entry in candidates:
        if not entry or entry in seen:
            continue
        seen.add(entry)
        deduped.append(entry)

    env = os.environ.copy()
    env["PATH"] = os.pathsep.join(deduped)
    env["PYTHONUNBUFFERED"] = "1"
    return env


def is_server_healthy(port: int, timeout: float = 0.6) -> bool:
    """Return True if Lunax Note /api/health responds HTTP 200 with app == 'Lunax Note'."""
    url = f"http://{HOST}:{port}/api/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=timeout) as resp:
            if resp.status != 200:
                return False
            body = resp.read(65536)
        data = json.loads(body.decode("utf-8"))
        return isinstance(data, dict) and data.get("app") == "Lunax Note"
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return False


def _is_port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((HOST, port))
            return True
        except OSError:
            return False


def pick_free_port(preferred: int = DEFAULT_PORT) -> int:
    """Pick a free localhost TCP port, preferring `preferred`."""
    for candidate in range(preferred, preferred + 25):
        if _is_port_free(candidate):
            return candidate
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


def is_internal_uri(uri: str) -> bool:
    """Return True for localhost / internal WebView URIs that stay inside KodLab."""
    if not uri:
        return True
    parsed = urlsplit(uri)
    scheme = (parsed.scheme or "").lower()
    if scheme in _INTERNAL_SCHEMES:
        return True
    if scheme in ("http", "https") and (parsed.hostname or "").lower() in _LOCAL_HOSTS:
        return True
    return False


class ServerProcessManager:
    """Connects to an existing KodLab server or manages a private child server."""

    def __init__(self, preferred_port: int = DEFAULT_PORT) -> None:
        self.preferred_port = preferred_port
        self.port: int = preferred_port
        self.url: str = f"http://{HOST}:{preferred_port}"
        self.process: subprocess.Popen[bytes] | None = None

    def ensure_running(self) -> str:
        if is_server_healthy(self.preferred_port):
            self.port = self.preferred_port
            self.url = f"http://{HOST}:{self.port}"
            return self.url

        server_script = APP_DIR / "server.py"
        if not server_script.is_file():
            raise FileNotFoundError(f"Lunax Note sunucusu bulunamadı: {server_script}")

        self.port = pick_free_port(self.preferred_port)
        self.url = f"http://{HOST}:{self.port}"
        cmd = [
            sys.executable,
            str(server_script),
            "--port",
            str(self.port),
            "--strict-port",
        ]
        self.process = subprocess.Popen(
            cmd,
            cwd=str(APP_DIR),
            env=build_child_env(),
        )

        deadline = time.monotonic() + HEALTH_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                code = self.process.returncode
                self.process = None
                raise RuntimeError(f"Lunax Note sunucusu beklenmedik şekilde sonlandı (kod: {code}).")
            if is_server_healthy(self.port, timeout=0.4):
                return self.url
            time.sleep(0.15)

        self.stop()
        raise RuntimeError(
            f"Lunax Note sunucusu {HEALTH_TIMEOUT_SECONDS:.0f} saniye içinde yanıt vermedi ({self.url})."
        )

    def stop(self) -> None:
        proc = self.process
        self.process = None
        if proc is None or proc.poll() is not None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.wait(timeout=2.0)
            except OSError:
                pass
        except OSError:
            pass


def _open_url_externally(url: str) -> bool:
    try:
        if webbrowser.open(url):
            return True
    except Exception:  # noqa: BLE001
        pass
    xdg_open = shutil.which("xdg-open")
    if xdg_open:
        try:
            subprocess.Popen(
                [xdg_open, url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            pass
    return False


def _run_browser_fallback(url: str, server_mgr: ServerProcessManager, reason: str) -> int:
    print(f"[Lunax Note] Yerel GTK4/WebKit6 penceresi açılamadı ({reason}); tarayıcıya yönlendiriliyor.", file=sys.stderr)
    if not _open_url_externally(url):
        print(f"[Lunax Note] Tarayıcınızda açın: {url}", flush=True)

    if server_mgr.process is None:
        return 0

    print(f"[Lunax Note] Yerel sunucu çalışıyor ({url}). Çıkmak için Ctrl+C.", flush=True)
    try:
        return server_mgr.process.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        server_mgr.stop()


def _run_gtk_app(url: str, server_mgr: ServerProcessManager) -> int:
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        gi.require_version("WebKit", "6.0")
        from gi.repository import Adw, Gdk, Gio, GLib, Gtk, WebKit
    except (ImportError, ValueError) as exc:
        return _run_browser_fallback(url, server_mgr, str(exc))

    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return _run_browser_fallback(url, server_mgr, "grafik oturumu (DISPLAY/WAYLAND_DISPLAY) bulunamadı")

    class KodLabDesktopApp(Adw.Application):
        def __init__(self, target_url: str, mgr: ServerProcessManager) -> None:
            super().__init__(
                application_id=APP_ID,
                flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
            )
            self._url = target_url
            self._server_mgr = mgr
            self._window: Adw.ApplicationWindow | None = None
            self._webview: WebKit.WebView | None = None
            self._toolbar_view: Adw.ToolbarView | None = None
            self._toast_overlay: Adw.ToastOverlay | None = None
            self._fs_button: Gtk.Button | None = None

        def do_startup(self) -> None:
            Adw.Application.do_startup(self)
            style_manager = Adw.StyleManager.get_default()
            style_manager.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            Gtk.Window.set_default_icon_name(ICON_NAME)
            self._install_css()

        def _install_css(self) -> None:
            display = Gdk.Display.get_default()
            if display is None:
                return
            provider = Gtk.CssProvider()
            provider.load_from_string(
                f"""
                window.kodlab-window {{
                    background-color: {RED_MOON_BG};
                }}
                headerbar.kodlab-header {{
                    background-color: #110a12;
                    color: #f3e9ef;
                    min-height: 36px;
                    box-shadow: inset 0 -1px rgba(255, 42, 84, 0.22);
                }}
                """
            )
            Gtk.StyleContext.add_provider_for_display(
                display,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

        def do_activate(self) -> None:
            if self._window is not None:
                self._window.present()
                return

            window = Adw.ApplicationWindow(application=self)
            window.set_title(APP_TITLE)
            window.set_icon_name(ICON_NAME)
            window.set_default_size(1420, 880)
            window.set_size_request(900, 600)
            window.add_css_class("kodlab-window")

            header_bar = Adw.HeaderBar()
            header_bar.add_css_class("flat")
            header_bar.add_css_class("kodlab-header")
            header_bar.set_title_widget(Adw.WindowTitle.new(APP_TITLE, ""))

            reload_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
            reload_btn.set_tooltip_text("Yenile (Ctrl+R / F5)")
            reload_btn.connect("clicked", lambda _btn: self._reload_webview(bypass_cache=False))
            header_bar.pack_start(reload_btn)

            fs_btn = Gtk.Button.new_from_icon_name("view-fullscreen-symbolic")
            fs_btn.set_tooltip_text("Tam Ekran (F11)")
            fs_btn.connect("clicked", lambda _btn: self._toggle_fullscreen())
            header_bar.pack_end(fs_btn)
            self._fs_button = fs_btn

            webview = WebKit.WebView()
            webview.set_vexpand(True)
            webview.set_hexpand(True)

            bg_rgba = Gdk.RGBA()
            if bg_rgba.parse(RED_MOON_BG):
                webview.set_background_color(bg_rgba)

            settings = webview.get_settings()
            settings.set_enable_javascript(True)
            settings.set_enable_html5_local_storage(True)
            settings.set_javascript_can_access_clipboard(True)
            settings.set_enable_developer_extras(True)

            webview.connect("decide-policy", self._on_decide_policy)
            network_session = webview.get_network_session()
            if network_session is not None:
                network_session.connect("download-started", self._on_download_started)

            toolbar_view = Adw.ToolbarView()
            toolbar_view.add_top_bar(header_bar)
            toolbar_view.set_content(webview)

            toast_overlay = Adw.ToastOverlay()
            toast_overlay.set_child(toolbar_view)
            window.set_content(toast_overlay)

            key_controller = Gtk.EventControllerKey()
            key_controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            key_controller.connect("key-pressed", self._on_key_pressed)
            window.add_controller(key_controller)

            window.connect("notify::fullscreened", self._on_fullscreen_changed)
            window.connect("close-request", self._on_close_request)

            self._window = window
            self._webview = webview
            self._toolbar_view = toolbar_view
            self._toast_overlay = toast_overlay

            webview.load_uri(self._url)
            window.present()
            webview.grab_focus()

        def do_shutdown(self) -> None:
            self._server_mgr.stop()
            Adw.Application.do_shutdown(self)

        def _reload_webview(self, bypass_cache: bool = False) -> None:
            if self._webview is None:
                return
            if bypass_cache:
                self._webview.reload_bypass_cache()
            else:
                self._webview.reload()

        def _toggle_fullscreen(self) -> None:
            if self._window is None:
                return
            if self._window.is_fullscreen():
                self._window.unfullscreen()
            else:
                self._window.fullscreen()

        def _on_fullscreen_changed(self, window: Adw.ApplicationWindow, _param: object) -> None:
            is_fs = window.is_fullscreen()
            if self._toolbar_view is not None:
                self._toolbar_view.set_reveal_top_bars(not is_fs)
            if self._fs_button is not None:
                self._fs_button.set_icon_name(
                    "view-restore-symbolic" if is_fs else "view-fullscreen-symbolic"
                )

        def _on_key_pressed(
            self,
            _controller: Gtk.EventControllerKey,
            keyval: int,
            _keycode: int,
            state: Gdk.ModifierType,
        ) -> bool:
            ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
            shift = bool(state & Gdk.ModifierType.SHIFT_MASK)

            if keyval == Gdk.KEY_F5:
                self._reload_webview(bypass_cache=shift)
                return True
            if ctrl and keyval in (Gdk.KEY_r, Gdk.KEY_R):
                self._reload_webview(bypass_cache=shift)
                return True
            if keyval == Gdk.KEY_F11:
                self._toggle_fullscreen()
                return True
            return False

        def _show_toast(self, message: str) -> None:
            if self._toast_overlay is not None:
                self._toast_overlay.add_toast(Adw.Toast.new(message))

        def _on_download_started(
            self,
            _session: WebKit.NetworkSession,
            download: WebKit.Download,
        ) -> None:
            cancelled = [False]

            def on_decide_destination(dl: WebKit.Download, suggested_filename: str) -> bool:
                dl_dir = (
                    GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
                    or str(Path.home() / "Downloads")
                )
                dialog = Gtk.FileDialog()
                safe_name = Path(suggested_filename or "dosya.bin").name or "dosya.bin"
                dialog.set_initial_name(safe_name)
                if dl_dir and Path(dl_dir).is_dir():
                    dialog.set_initial_folder(Gio.File.new_for_path(dl_dir))

                def on_save_done(dlg: Gtk.FileDialog, result: Gio.AsyncResult) -> None:
                    try:
                        gfile = dlg.save_finish(result)
                    except GLib.Error:
                        cancelled[0] = True
                        dl.cancel()
                        return
                    if gfile is None:
                        cancelled[0] = True
                        dl.cancel()
                        return
                    dest_path = gfile.get_path()
                    if not dest_path:
                        cancelled[0] = True
                        dl.cancel()
                        return
                    dl.set_destination(dest_path)

                dialog.save(self._window, None, on_save_done)
                return True

            def on_finished(dl: WebKit.Download) -> None:
                dest = dl.get_destination() or ""
                fname = Path(dest).name if dest else "dosya"
                self._show_toast(f"Kaydedildi: {fname}")

            def on_failed(_dl: WebKit.Download, error: GLib.Error) -> None:
                if cancelled[0]:
                    return
                try:
                    if error.code == int(WebKit.DownloadError.CANCELLED_BY_USER):
                        return
                except Exception:  # noqa: BLE001
                    pass
                msg = getattr(error, "message", str(error))
                self._show_toast(f"İndirme hatası: {msg}")

            download.connect("decide-destination", on_decide_destination)
            download.connect("finished", on_finished)
            download.connect("failed", on_failed)

        def _on_decide_policy(
            self,
            webview: WebKit.WebView,
            decision: WebKit.PolicyDecision,
            decision_type: WebKit.PolicyDecisionType,
        ) -> bool:
            if decision_type == WebKit.PolicyDecisionType.RESPONSE:
                response = decision.get_response()
                headers = response.get_http_headers() if response is not None else None
                cd = (headers.get_one("Content-Disposition") or "").lower() if headers is not None else ""
                if not decision.is_mime_type_supported() or "attachment" in cd:
                    decision.download()
                    return True
                return False

            if decision_type not in (
                WebKit.PolicyDecisionType.NAVIGATION_ACTION,
                WebKit.PolicyDecisionType.NEW_WINDOW_ACTION,
            ):
                return False

            nav_action = decision.get_navigation_action()
            request = nav_action.get_request() if nav_action is not None else None
            uri = request.get_uri() if request is not None else ""
            if not uri:
                return False

            if not is_internal_uri(uri):
                try:
                    Gio.AppInfo.launch_default_for_uri(uri, None)
                except GLib.Error:
                    webbrowser.open(uri)
                decision.ignore()
                return True

            if decision_type == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION:
                webview.load_uri(uri)
                decision.ignore()
                return True

            return False

        def _on_close_request(self, _window: Adw.ApplicationWindow) -> bool:
            self._server_mgr.stop()
            return False

    app = KodLabDesktopApp(url, server_mgr)
    return int(app.run([sys.argv[0]]))


def main() -> int:
    parser = argparse.ArgumentParser(description="Lunax Note yerel masaüstü uygulaması")
    env_port = os.environ.get("KODLAB_PORT")
    default_port = int(env_port) if env_port and env_port.isdigit() else DEFAULT_PORT
    parser.add_argument(
        "--port",
        type=int,
        default=default_port,
        help=f"Tercih edilen yerel sunucu portu (varsayılan: {DEFAULT_PORT})",
    )
    args = parser.parse_args()

    server_mgr = ServerProcessManager(preferred_port=args.port)
    atexit.register(server_mgr.stop)

    def _handle_signal(_signum: int, _frame: object) -> None:
        server_mgr.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _handle_signal)

    try:
        url = server_mgr.ensure_running()
    except Exception as exc:  # noqa: BLE001
        print(f"[Lunax Note] Başlatma hatası: {exc}", file=sys.stderr)
        return 1

    try:
        return _run_gtk_app(url, server_mgr)
    finally:
        server_mgr.stop()


if __name__ == "__main__":
    raise SystemExit(main())

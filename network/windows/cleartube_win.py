"""ClearTube for Windows: filters YouTube ads in every browser on this PC.

    ClearTube.exe              run the filter (Ctrl+C or close the window to stop)
    ClearTube.exe install      also start it automatically at sign-in
    ClearTube.exe uninstall    remove autostart, proxy setting, and certificate
    ClearTube.exe status
    ClearTube.exe serve ...    run the filter only, changing no settings
                               (takes the Raspberry Pi server's options)

While running it points Windows' "proxy setup script" at a local PAC file that
routes only YouTube (and known ad networks) through the filter, and trusts
ClearTube's YouTube-only certificate for the current user. On exit the
previous proxy setting is restored.
"""
from __future__ import annotations

import argparse
import asyncio
import atexit
import ctypes
import json
import os
import subprocess
import sys
import winreg
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # running from source

from cleartube_net import ca, server  # noqa: E402

CONFDIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClearTube"
STATE = CONFDIR / "state.json"
PROXY_PORT, WEB_PORT = 8970, 8971
PAC_URL = f"http://127.0.0.1:{WEB_PORT}/proxy.pac"

INET_KEY = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "ClearTube"


# --- system proxy (per user) --------------------------------------------------

def _get_pac() -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INET_KEY) as k:
            return winreg.QueryValueEx(k, "AutoConfigURL")[0]
    except FileNotFoundError:
        return None


def _set_pac(url: str | None):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INET_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if url:
            winreg.SetValueEx(k, "AutoConfigURL", 0, winreg.REG_SZ, url)
        else:
            try:
                winreg.DeleteValue(k, "AutoConfigURL")
            except FileNotFoundError:
                pass
    # Tell WinINet-based apps (Chrome, Edge, ...) to re-read the setting.
    wininet = ctypes.windll.wininet
    wininet.InternetSetOptionW(None, 39, None, 0)  # INTERNET_OPTION_SETTINGS_CHANGED
    wininet.InternetSetOptionW(None, 37, None, 0)  # INTERNET_OPTION_REFRESH


def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def enable_proxy():
    current = _get_pac()
    state = _load_state()
    # After a crash our own URL is still set; keep the original we saved then.
    if current != PAC_URL:
        state["previous_pac"] = current
        STATE.write_text(json.dumps(state))
    _set_pac(PAC_URL)


def restore_proxy():
    if _get_pac() != PAC_URL:
        return  # someone changed it since; leave their setting alone
    _set_pac(_load_state().get("previous_pac"))


# --- certificate (CurrentUser\Root) -------------------------------------------

def _ps(cmd: str) -> str:
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout.strip()


def cert_trusted() -> bool:
    fp = ca.fingerprint(CONFDIR)
    return _ps(f"Test-Path Cert:\\CurrentUser\\Root\\{fp}") == "True"


def trust_cert() -> bool:
    if cert_trusted():
        return True
    print("Windows will ask you to confirm installing the ClearTube certificate.")
    print("It is limited to YouTube domains and can't be used for any other site.")
    subprocess.run(["certutil", "-user", "-addstore", "Root", str(CONFDIR / ca.CA_DER)],
                   capture_output=True)
    return cert_trusted()


def untrust_cert():
    if (CONFDIR / ca.CA_PEM).exists() and cert_trusted():
        subprocess.run(["certutil", "-user", "-delstore", "Root", ca.fingerprint(CONFDIR)],
                       capture_output=True)


# --- autostart ------------------------------------------------------------------

def _launch_command() -> str:
    if getattr(sys, "frozen", False):
        target = f'"{sys.executable}" run'
    else:
        target = f'"{sys.executable}" "{Path(__file__).resolve()}" run'
    # conhost --headless runs the console app without showing a window.
    return rf'"{os.environ["SystemRoot"]}\System32\conhost.exe" --headless {target}'


def set_autostart(on: bool):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, _launch_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except FileNotFoundError:
        return False


# --- commands -------------------------------------------------------------------

def cmd_run(_):
    CONFDIR.mkdir(parents=True, exist_ok=True)
    ca.ensure_ca(CONFDIR)
    if not trust_cert():
        print("The certificate wasn't installed, so YouTube pages can't be filtered.")
        print("Ad networks are still blocked. Run ClearTube again to retry.")

    # Restore the proxy setting however we exit, including closing the window.
    atexit.register(restore_proxy)
    handler = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_uint)(lambda _evt: (restore_proxy(), False)[1])
    ctypes.windll.kernel32.SetConsoleCtrlHandler(handler, True)

    args = server.parser().parse_args([
        "--listen", "127.0.0.1", "--no-dns",
        "--proxy-port", str(PROXY_PORT), "--web-port", str(WEB_PORT),
        "--confdir", str(CONFDIR),
    ])

    def ready(_ip):
        enable_proxy()
        print(f"ClearTube is filtering YouTube. Stats: http://127.0.0.1:{WEB_PORT}/")
        print("Reload any open YouTube tabs. Press Ctrl+C to stop.")

    try:
        asyncio.run(server.run(args, on_ready=ready))
    except KeyboardInterrupt:
        pass
    finally:
        restore_proxy()
        print("ClearTube stopped; proxy setting restored.")


def cmd_install(_):
    set_autostart(True)
    print("ClearTube will start automatically when you sign in.")
    print("Starting it now...")
    subprocess.Popen(_launch_command(), creationflags=subprocess.CREATE_NO_WINDOW)


def cmd_uninstall(_):
    set_autostart(False)
    # Stop a running copy, but not this process (or its one-file launcher parent).
    subprocess.run(["taskkill", "/F", "/FI", "IMAGENAME eq ClearTube.exe",
                    "/FI", f"PID ne {os.getpid()}", "/FI", f"PID ne {os.getppid()}"],
                   capture_output=True)
    restore_proxy()
    untrust_cert()
    print("Removed autostart, proxy setting, and certificate.")
    print(f"Settings folder left in place: {CONFDIR}")


def cmd_status(_):
    print(f"autostart:   {'on' if autostart_enabled() else 'off'}")
    print(f"proxy:       {'ClearTube' if _get_pac() == PAC_URL else _get_pac() or 'not set'}")
    has_ca = (CONFDIR / ca.CA_PEM).exists()
    print(f"certificate: {'trusted' if has_ca and cert_trusted() else 'not installed'}")


def main():
    if sys.argv[1:2] == ["serve"]:
        return server.main(sys.argv[2:])
    p = argparse.ArgumentParser(prog="ClearTube", description="YouTube ad filter for Windows")
    sub = p.add_subparsers(dest="cmd")
    for name in ("run", "install", "uninstall", "status"):
        sub.add_parser(name)
    args = p.parse_args()
    {"run": cmd_run, "install": cmd_install, "uninstall": cmd_uninstall,
     "status": cmd_status}.get(args.cmd or "run")(args)


if __name__ == "__main__":
    main()

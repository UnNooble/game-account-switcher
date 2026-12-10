"""Windows extras: desktop shortcuts and uninstall cleanup."""
import os
from pathlib import Path
import re
import shutil
import subprocess

from . import APP_NAME, launch_command, resource
from .errors import UserError

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def create_desktop_shortcut(profile):
    """Desktop icon that switches straight to this account and starts the game."""
    target, args = launch_command("--play", profile["id"])
    icon = target if target.lower().endswith("valorantswitcher.exe") else str(resource("assets", "icon.ico"))
    name = re.sub(r'[\\/:*?"<>|]', "", f"Play - {profile['label']}").strip() or "Play account"
    env = dict(os.environ, VS_NAME=name, VS_TARGET=target, VS_ARGS=args,
               VS_DIR=str(Path(target).parent), VS_ICON=icon)
    # Values travel in environment variables, never pasted into the script text.
    script = ("$d=[Environment]::GetFolderPath('Desktop');"
              "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d ($env:VS_NAME+'.lnk')));"
              "$s.TargetPath=$env:VS_TARGET;$s.Arguments=$env:VS_ARGS;$s.WorkingDirectory=$env:VS_DIR;"
              "$s.IconLocation=$env:VS_ICON;$s.Description='Switch account and start the game';$s.Save()")
    ps = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command", script], env=env,
                            capture_output=True, timeout=30, creationflags=NO_WINDOW)
    if result.returncode != 0:
        raise UserError("Windows couldn't create the desktop shortcut.")
    return name


def forget_everything(data_root):
    """Used by the uninstaller (only if the user agrees): remove saved logins, passwords and settings."""
    from .store import Store
    from .credentials import Credentials
    root = Path(data_root)
    try:
        ids = [p["id"] for p in Store(root).read()["profiles"]]
    except UserError:
        ids = []
    try:
        creds = Credentials()
        for pid in ids:
            creds.delete(pid)
    except OSError:
        pass
    shutil.rmtree(root, ignore_errors=True)


# ---------------------------------------------------------------- one window: a second launch wakes the first
# The open app waits on a named Windows event. Opening the app again (Start menu, desktop or taskbar shortcut)
# sets it, and the open app shows its window. An account shortcut (--play <id>) leaves the id in a small file.
WAKE_EVENT = "Local\\ValorantProfiles-wake"
WAKE_FILE = "wake.txt"


def wake_event():
    """Called by the open app: the handle it checks for wake-ups (None if Windows refused)."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.CreateEventW.restype = wintypes.HANDLE
        return kernel.CreateEventW(None, False, False, WAKE_EVENT) or None   # auto-reset, starts unset
    except Exception:
        return None


def woken(handle) -> bool:
    """True once for each time the app was opened again."""
    try:
        import ctypes
        return ctypes.windll.kernel32.WaitForSingleObject(handle, 0) == 0
    except Exception:
        return False


def wake_running_app(data_root, play_id=None) -> bool:
    """Called by a second launch: ask the open app to show its window. False if it couldn't be reached."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        kernel.OpenEventW.restype = wintypes.HANDLE
        handle = kernel.OpenEventW(0x0002, False, WAKE_EVENT)   # EVENT_MODIFY_STATE
        if not handle:
            return False   # an older version is open: it shows its own message
        if play_id:
            Path(data_root, WAKE_FILE).write_text(play_id, encoding="utf-8")
        ctypes.windll.user32.AllowSetForegroundWindow(-1)   # let the open app come to the front
        ok = bool(kernel.SetEvent(handle))
        kernel.CloseHandle(handle)
        return ok
    except Exception:
        return False


def take_wake_request(data_root):
    """The account id a shortcut asked to play, if any (read once)."""
    path = Path(data_root, WAKE_FILE)
    try:
        value = path.read_text(encoding="utf-8").strip()
        path.unlink()
        return value or None
    except OSError:
        return None


# ---------------------------------------------------------------- tidy up after the game starts
# Windows that are closed once VALORANT runs, the same as pressing their X: the Riot Client and Overwolf keep
# running next to the clock (the game needs the Riot Client, the stats overlay needs Overwolf). The game's own
# window is never in this list.
TIDY_PROCESSES = {"riot client.exe", "riotclientux.exe", "riotclientuxrender.exe",
                  "overwolf.exe", "overwolfbrowser.exe"}
GAME_PROCESSES = {"valorant-win64-shipping.exe", "valorant.exe"}


def game_running() -> bool:
    try:
        import psutil
        return any((p.info.get("name") or "").lower() in GAME_PROCESSES for p in psutil.process_iter(["name"]))
    except Exception:
        return False


def close_windows(names=TIDY_PROCESSES, skip=None) -> int:
    """Press X on the visible, normal app windows of these processes (each window once: handles in `skip` are
    left alone, and the ones closed now are added to it). Returns how many."""
    return _press(names, 0x0010, 0, skip)          # WM_CLOSE: what the X button sends; the app decides what it means


def minimize_windows(names) -> int:
    """Press the minimize button on the visible, normal app windows of these processes. Returns how many."""
    return _press(names, 0x0112, 0xF020, None)     # WM_SYSCOMMAND + SC_MINIMIZE, like clicking the button


def _press(names, message, wparam, skip) -> int:
    try:
        import ctypes
        from ctypes import wintypes
        import psutil
    except Exception:
        return 0
    user32 = ctypes.windll.user32
    GWL_STYLE, GWL_EXSTYLE = -16, -20
    WS_MINIMIZEBOX, WS_EX_TOOLWINDOW = 0x00020000, 0x00000080
    user32.GetWindowLongW.restype = ctypes.c_long
    names = {n.lower() for n in names}
    found, cache = [], {}

    def process_name(pid):
        if pid not in cache:
            try:
                cache[pid] = psutil.Process(pid).name().lower()
            except Exception:
                cache[pid] = ""
        return cache[pid]

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # 4 = owner
            return True
        if skip is not None and hwnd in skip:
            return True
        style, ex = user32.GetWindowLongW(hwnd, GWL_STYLE), user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if not style & WS_MINIMIZEBOX or ex & WS_EX_TOOLWINDOW:   # overlays and helper windows are left alone
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if process_name(pid.value) in names:
            found.append(hwnd)
        return True

    try:
        user32.EnumWindows(visit, 0)
        for hwnd in found:
            user32.PostMessageW(hwnd, message, wparam, 0)
            if skip is not None:
                skip.add(hwnd)
    except Exception:
        return 0
    return len(found)

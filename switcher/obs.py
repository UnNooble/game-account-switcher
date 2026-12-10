"""OBS when the game starts: open it, or make it record.

Open: OBS is started (if it isn't running) and left open on screen.
Record, OBS not open: it's started in the tray with its own `--startrecording` option.
Record, OBS already open: it's asked to start recording through OBS's own remote control (its "WebSocket
server", reachable from this PC only), using the port and password OBS saved in its settings, and then its
minimize button is pressed (OBS puts it in the tray if "Always minimize to system tray" is on in OBS).
Nothing in OBS's settings is changed: your scenes and recording settings are used as they are, and you stop
recording in OBS yourself. The password is only sent to OBS on this PC, and never written to the log.
"""
import base64
import hashlib
import json
import os
import socket
import struct
import subprocess
from pathlib import Path

from .errors import UserError
from .log import log

OBS_PROCESS = "obs64.exe"
START_ARGS = ["--startrecording", "--minimize-to-tray", "--disable-shutdown-check"]
OPEN_ARGS = ["--disable-shutdown-check"]
MODES = ("off", "open", "record")
TRAY_ON_MINIMIZE = ("In OBS click File \u2192 Settings \u2192 General, and under System Tray tick \"Always minimize "
                    "to system tray instead of task bar\".")
ENABLE_REMOTE = ("In OBS click Tools → WebSocket Server Settings, tick \"Enable WebSocket server\", then OK. "
                 "You only do this once.")
OUTPUT_RUNNING = 500     # OBS's answer when it's already recording


def find_obs():
    """obs64.exe from the OBS installer's registry entry, or the usual folder. None if OBS isn't installed."""
    roots = []
    try:
        import winreg
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OBS Studio", 0,
                                    winreg.KEY_READ | view) as key:
                    roots.append(Path(winreg.QueryValueEx(key, "")[0]))
            except OSError:
                pass
    except ImportError:
        pass
    for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        if os.environ.get(env):
            roots.append(Path(os.environ[env]) / "obs-studio")
    for root in roots:
        exe = root / "bin" / "64bit" / OBS_PROCESS
        if exe.is_file():
            return exe
    return None


def obs_running() -> bool:
    try:
        import psutil
        return any((p.info.get("name") or "").lower() == OBS_PROCESS for p in psutil.process_iter(["name"]))
    except Exception:
        return False


def remote_settings(appdata=None) -> dict:
    """OBS's own remote-control settings (enabled, port, password). Empty if OBS never saved any."""
    base = Path(appdata or os.environ.get("APPDATA", ""))
    try:
        data = json.loads((base / "obs-studio" / "plugin_config" / "obs-websocket" / "config.json")
                          .read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def minimizes_to_tray(appdata=None) -> bool:
    """OBS's own "Always minimize to system tray instead of task bar" setting (user.ini in OBS 31+, global.ini
    before)."""
    import configparser
    base = Path(appdata or os.environ.get("APPDATA", "")) / "obs-studio"
    for name in ("user.ini", "global.ini"):
        ini = configparser.ConfigParser(strict=False, interpolation=None)
        try:
            ini.read(base / name, encoding="utf-8-sig")
        except (configparser.Error, OSError):
            continue
        if ini.has_option("BasicWindow", "SysTrayMinimizeToTray"):
            return ini.get("BasicWindow", "SysTrayMinimizeToTray").strip().lower() == "true"
    return False


def missing_obs():
    return UserError("OBS is set to start with the game, but it wasn't found. Install OBS Studio from "
                     "obsproject.com, or switch it off in \u00b7\u00b7\u00b7 \u2192 OBS when the game starts.")


def open_obs(exe=None, running=None, popen=subprocess.Popen) -> str:
    """Start OBS on screen, not recording. Returns "opened", or "already" if it was running."""
    if obs_running() if running is None else running:
        return "already"
    exe = exe or find_obs()
    if not exe:
        raise missing_obs()
    log("opening OBS")
    popen([str(exe), *OPEN_ARGS], cwd=str(Path(exe).parent))
    return "opened"


def record(minimize=None, **kw) -> str:
    """Record mode: start recording, then put an OBS that was already open out of the way (minimize)."""
    result = start_recording(**kw)
    if result in ("started", "already"):
        if minimize is None:
            from .system import minimize_windows as minimize
        minimize({OBS_PROCESS})
    return result


def start_recording(exe=None, running=None, settings=None, popen=subprocess.Popen) -> str:
    """Make OBS record. Returns "opened" (started OBS, recording), "started" or "already" (it was recording).
    Raises UserError with what to do when it can't."""
    if not (obs_running() if running is None else running):
        exe = exe or find_obs()
        if not exe:
            raise missing_obs()
        log("opening OBS, recording, in the tray")
        popen([str(exe), *START_ARGS], cwd=str(Path(exe).parent))
        return "opened"
    cfg = remote_settings() if settings is None else settings
    if not cfg.get("server_enabled"):
        raise UserError("OBS is open, but its remote control is off, so the app can't start recording. "
                        + ENABLE_REMOTE)
    port = cfg.get("server_port") or 4455
    password = cfg.get("server_password") if cfg.get("auth_required") else None
    try:
        with Remote(int(port), password) as obs:
            code = obs.request("StartRecord")
    except ConnectionRefusedError:
        # Nothing listening: usually Windows reserved the port (Hyper-V/WSL/Docker take ranges like 4449-4548,
        # which holds OBS's default 4455), so OBS's server couldn't start.
        log(f"OBS remote control: nothing listening on port {port}")
        raise UserError(f"OBS is open, but its remote control isn't running on port {port}, so recording wasn't "
                        "started. Windows sometimes reserves that port. In OBS click Tools → WebSocket Server "
                        "Settings, change Server Port to 4444, then OK.") from None
    except (OSError, ValueError) as exc:
        log(f"OBS remote control: {exc}")
        raise UserError("OBS is open, but it didn't answer, so recording wasn't started. If you changed the "
                        "WebSocket password in OBS just now, restart OBS once.") from None
    if code == OUTPUT_RUNNING:
        log("OBS was already recording")
        return "already"
    if code != 100:
        log(f"OBS refused StartRecord: code {code}")
        raise UserError("OBS didn't start recording. Check that a recording folder is set in OBS "
                        "(Settings → Output).")
    log("OBS started recording")
    return "started"


class Remote:
    """A minimal client for OBS's remote control (obs-websocket protocol 5) on 127.0.0.1."""

    def __init__(self, port, password=None, timeout=5.0):
        self.port, self.password, self.timeout = port, password, timeout
        self.sock = None

    def __enter__(self):
        self.sock = socket.create_connection(("127.0.0.1", self.port), timeout=self.timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
                           "Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise ValueError("OBS closed the connection")
            head += chunk
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise ValueError("OBS didn't accept the connection")
        self.pending = head.split(b"\r\n\r\n", 1)[1]
        hello = self.receive(op=0)
        identify = {"rpcVersion": 1, "eventSubscriptions": 0}
        auth = hello.get("authentication")
        if auth:
            if not self.password:
                raise ValueError("OBS wants a password but none is saved")
            secret = base64.b64encode(hashlib.sha256((self.password + auth["salt"]).encode()).digest()).decode()
            identify["authentication"] = base64.b64encode(
                hashlib.sha256((secret + auth["challenge"]).encode()).digest()).decode()
        self.send({"op": 1, "d": identify})
        self.receive(op=2)
        return self

    def __exit__(self, *exc):
        try:
            self.sock.close()
        except OSError:
            pass

    def request(self, kind, data=None) -> int:
        """Send one request; returns OBS's status code (100 means it worked)."""
        rid = base64.b16encode(os.urandom(6)).decode()
        d = {"requestType": kind, "requestId": rid}
        if data:
            d["requestData"] = data
        self.send({"op": 6, "d": d})
        while True:
            reply = self.receive(op=7)
            if reply.get("requestId") == rid:
                return int(reply.get("requestStatus", {}).get("code", 0))

    # ---------- websocket frames ----------
    def send(self, message):
        self._frame(0x1, json.dumps(message).encode())

    def _frame(self, opcode, payload):
        mask = os.urandom(4)
        n = len(payload)
        head = bytes([0x80 | opcode])
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def _read(self, n):
        while len(self.pending) < n:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ValueError("OBS closed the connection")
            self.pending += chunk
        out, self.pending = self.pending[:n], self.pending[n:]
        return out

    def receive(self, op):
        """The next message with this op code (others, like events, are skipped)."""
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b2 & 0x80 else None
            payload = self._read(n)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            opcode = b1 & 0x0F
            if opcode == 0x8:
                code = struct.unpack(">H", payload[:2])[0] if len(payload) >= 2 else 0
                raise ValueError(f"OBS closed the connection (code {code})")
            if opcode == 0x9:
                self._frame(0xA, payload)
                continue
            if opcode != 0x1:
                continue
            message = json.loads(payload.decode("utf-8"))
            if message.get("op") == op:
                return message.get("d") or {}

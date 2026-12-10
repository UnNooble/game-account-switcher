"""Record with OBS: open OBS recording when it's closed, or ask the open OBS to record (fake OBS server here)."""
import base64
import hashlib
import json
import os
import socket
import struct
import threading

import pytest

from switcher import obs
from switcher.errors import UserError


class FakeOBS:
    """Speaks just enough of obs-websocket 5 (with a password) to answer StartRecord."""

    def __init__(self, password="secret", recording=False):
        self.password, self.recording = password, recording
        self.requests = []
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(1)
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        conn, _ = self.server.accept()
        with conn:
            head = b""
            while b"\r\n\r\n" not in head:
                head += conn.recv(1024)
            key = [l.split(b": ")[1] for l in head.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")][0]
            accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
            conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                         b"Sec-WebSocket-Accept: " + accept + b"\r\n\r\n")
            salt, challenge = "salty", "chal"
            self.send(conn, {"op": 0, "d": {"rpcVersion": 1, "authentication": {"salt": salt, "challenge": challenge}}})
            ident = self.recv(conn)
            secret = base64.b64encode(hashlib.sha256((self.password + salt).encode()).digest()).decode()
            good = base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()
            if ident["d"].get("authentication") != good:
                conn.sendall(bytes([0x88, 2]) + struct.pack(">H", 4009))
                return
            self.send(conn, {"op": 2, "d": {"negotiatedRpcVersion": 1}})
            req = self.recv(conn)["d"]
            self.requests.append(req["requestType"])
            self.send(conn, {"op": 5, "d": {"eventType": "Noise"}})        # an event first: must be skipped
            code = 500 if self.recording else 100
            self.recording = True
            self.send(conn, {"op": 7, "d": {"requestType": req["requestType"], "requestId": req["requestId"],
                                            "requestStatus": {"result": code == 100, "code": code}}})

    @staticmethod
    def send(conn, msg):
        data = json.dumps(msg).encode()
        conn.sendall(bytes([0x81, len(data)]) + data if len(data) < 126
                     else bytes([0x81, 126]) + struct.pack(">H", len(data)) + data)

    @staticmethod
    def recv(conn):
        def read(n):
            out = b""
            while len(out) < n:
                out += conn.recv(n - len(out))
            return out
        b1, b2 = read(2)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", read(2))[0]
        assert b2 & 0x80, "client frames must be masked"
        mask = read(4)
        return json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(read(n))))


def settings(port, password="secret"):
    return {"server_enabled": True, "auth_required": True, "server_password": password, "server_port": port}


def test_open_obs_is_asked_to_record():
    fake = FakeOBS()
    assert obs.start_recording(running=True, settings=settings(fake.port)) == "started"
    assert fake.requests == ["StartRecord"]


def test_already_recording_is_fine():
    fake = FakeOBS(recording=True)
    assert obs.start_recording(running=True, settings=settings(fake.port)) == "already"


def test_wrong_password_is_explained():
    fake = FakeOBS()
    with pytest.raises(UserError, match="didn't answer"):
        obs.start_recording(running=True, settings=settings(fake.port, "nope"))


def test_blocked_port_suggests_another():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()                                              # nothing listens there now
    with pytest.raises(UserError, match="change Server Port to 4444"):
        obs.start_recording(running=True, settings=settings(port))


def test_remote_control_off_says_how_to_turn_it_on():
    with pytest.raises(UserError, match="WebSocket Server Settings"):
        obs.start_recording(running=True, settings={"server_enabled": False})


def test_closed_obs_is_opened_recording(tmp_path):
    exe = tmp_path / "bin" / "64bit" / "obs64.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    calls = []
    assert obs.start_recording(exe=exe, running=False, popen=lambda a, cwd: calls.append((a, cwd))) == "opened"
    assert calls == [([str(exe), "--startrecording", "--minimize-to-tray", "--disable-shutdown-check"],
                      str(exe.parent))]


def test_missing_obs_is_explained(monkeypatch):
    monkeypatch.setattr(obs, "find_obs", lambda: None)
    with pytest.raises(UserError, match="obsproject.com"):
        obs.start_recording(running=False, popen=lambda *a, **k: None)


def test_remote_settings_read_from_obs_folder(tmp_path):
    folder = tmp_path / "obs-studio" / "plugin_config" / "obs-websocket"
    folder.mkdir(parents=True)
    (folder / "config.json").write_text(json.dumps({"server_enabled": True, "server_port": 4455}))
    assert obs.remote_settings(tmp_path)["server_port"] == 4455
    assert obs.remote_settings(tmp_path / "nowhere") == {}


def test_setting_defaults_off(tmp_path):
    from switcher.store import Store
    store = Store(tmp_path)
    assert store.read()["settings"]["obs_mode"] == "off"
    store.set_obs_mode("open")
    assert store.read()["settings"]["obs_mode"] == "open"
    store.set_obs_mode("bogus")
    assert store.read()["settings"]["obs_mode"] == "off"


def test_open_mode_starts_obs_on_screen_without_recording(tmp_path):
    exe = tmp_path / "obs64.exe"
    exe.write_bytes(b"")
    calls = []
    assert obs.open_obs(exe=exe, running=False, popen=lambda a, cwd: calls.append(a)) == "opened"
    assert calls == [[str(exe), "--disable-shutdown-check"]]          # no --startrecording, no tray
    assert obs.open_obs(exe=exe, running=True, popen=lambda a, cwd: calls.append(a)) == "already"
    assert len(calls) == 1                                             # an open OBS is left as it is


def test_record_mode_minimizes_an_open_obs():
    fake = FakeOBS()
    pressed = []
    assert obs.record(minimize=pressed.append, running=True, settings=settings(fake.port)) == "started"
    assert pressed == [{"obs64.exe"}]


def test_record_mode_opening_obs_does_not_minimize(tmp_path):
    exe = tmp_path / "obs64.exe"
    exe.write_bytes(b"")
    pressed = []
    assert obs.record(minimize=pressed.append, exe=exe, running=False, popen=lambda a, cwd: None) == "opened"
    assert pressed == []                                               # it already starts in the tray


def test_tray_setting_read_from_obs_ini(tmp_path):
    folder = tmp_path / "obs-studio"
    folder.mkdir()
    assert obs.minimizes_to_tray(tmp_path) is False
    (folder / "global.ini").write_text("[BasicWindow]\nSysTrayMinimizeToTray=true\n", encoding="utf-8")
    assert obs.minimizes_to_tray(tmp_path) is True
    (folder / "user.ini").write_text(chr(0xFEFF) + "[BasicWindow]\nSysTrayMinimizeToTray=false\n", encoding="utf-8")
    assert obs.minimizes_to_tray(tmp_path) is False                    # OBS 31+: user.ini wins

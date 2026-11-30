import os

import pytest

from switcher import system

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows events")


def test_second_launch_wakes_the_open_app(tmp_path, monkeypatch):
    monkeypatch.setattr(system, "WAKE_EVENT", r"Local\ValorantProfiles-wake-test-%d" % os.getpid())
    assert system.wake_running_app(tmp_path) is False     # nothing open: the caller shows its message
    handle = system.wake_event()
    assert handle and not system.woken(handle)
    assert system.wake_running_app(tmp_path, "abc") is True
    assert system.woken(handle) and not system.woken(handle)   # once per launch
    assert system.take_wake_request(tmp_path) == "abc" and system.take_wake_request(tmp_path) is None
    import ctypes
    ctypes.windll.kernel32.CloseHandle(handle)


def test_close_windows_skips_windows_it_already_closed():
    seen = set()
    assert system.close_windows(names={"no-such-process.exe"}, skip=seen) == 0 and seen == set()

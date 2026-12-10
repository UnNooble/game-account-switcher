"""Builds the real window with real Tk (runs on the Windows CI; skipped where Tk or a display is missing)."""
import pytest
from switcher.store import Store as Store_

tk = pytest.importorskip("tkinter")


@pytest.fixture
def app(tmp_path):
    from switcher.store import Store
    from switcher.ui import App

    class Creds:
        def has(self, i): return False
        def load(self, i): return None
        def save(self, *a): pass
        def delete(self, i): pass

    store = Store(tmp_path)
    try:
        window = App(store, Creds())
    except tk.TclError:
        pytest.skip("no display available")
    window.withdraw()
    yield window, store
    window.destroy()


def test_empty_then_cards_then_dock(app):
    window, store = app
    window.update()
    assert len(window.cards.winfo_children()) == 1          # "Add your first account"
    store.add("Main", "Main#EUW")
    store.add("Alt")
    window.refresh()
    window.update()
    assert len(window.cards.winfo_children()) == 2
    window.show_dock("Main", "Starting…")
    window.update()
    assert window.dock_visible
    window.set_message("Signing in…", "#8b97a3")
    window.bar.set(0.6, instant=True)
    window.update()
    window.hide_dock()
    window.update()
    assert not window.dock_visible


def test_menus_and_sheet_open_and_close(app):
    from switcher.widgets import PopupMenu, Sheet
    window, store = app
    PopupMenu(window, window.more_btn, [("One", lambda: None), None, ("Two", lambda: None, "danger")]).destroy()
    sheet = Sheet(window, "Test")
    sheet.heading("Hello")
    sheet.text("Body")
    box = sheet.field("Name", "x")
    sheet.buttons("OK", lambda: box.get())
    window.after(100, sheet._go)
    assert sheet.show() == "x"


def test_animations_setting_defaults_on_and_persists(app):
    from switcher import widgets
    window, store = app
    assert store.read()["settings"]["animations"] is True
    assert widgets.MOTION is True
    window.toggle_animations()
    assert widgets.MOTION is False and store.read()["settings"]["animations"] is False
    window.toggle_animations()
    assert widgets.MOTION is True and store.read()["settings"]["animations"] is True


def test_animate_runs_over_time_and_is_instant_when_off(app):
    import time
    from switcher import widgets
    window, _ = app
    seen = []
    widgets.animate(window, "t", 120, seen.append)
    end = time.time() + 2
    while seen[-1] < 1.0 and time.time() < end:
        window.update()
    assert seen[0] < 1.0 and seen[-1] == 1.0 and len(seen) > 2
    widgets.MOTION = False
    try:
        seen.clear()
        widgets.animate(window, "t", 120, seen.append)
        assert seen == [1.0]
    finally:
        widgets.MOTION = True


def test_buttons_press_and_cards_sweep_in(app):
    import time
    from switcher import theme as T
    from switcher.widgets import Card, Pill
    window, store = app
    store.add("Main")
    window.refresh()
    window.update()
    button = Pill(window.cards, "Play", kind="outline")
    button.pack()
    window.update()
    button.event_generate("<Enter>")
    button.event_generate("<ButtonPress-1>", x=5, y=5)
    window.update()
    assert button._inset > 0 and button._mode == "press"
    button.event_generate("<ButtonRelease-1>", x=5, y=5)
    assert button._inset == 0
    card = Card(window.cards)
    card.pack(fill="x")
    window.update()
    card.intro(0)
    assert card.fill != T.CARD          # starts faded into the background
    end = time.time() + 2
    while card._intro and time.time() < end:
        window.update()
    assert card.fill == T.CARD


class _Logins:
    def __init__(self, items): self.items = items
    def has(self, i): return i in self.items
    def load(self, i): return (self.items[i], "pw") if i in self.items else None
    def save(self, *a): pass
    def delete(self, i): self.items.pop(i, None)


def test_search_matches_nickname_riot_id_and_username(tmp_path):
    from switcher.ui import App
    store = Store_(tmp_path)
    a = store.add("Main", "Nightfall#EUW"); store.add("Smurf", "quiet#NA1"); store.add("Alt")
    try:
        window = App(store, _Logins({a: "loginname42"}))
    except tk.TclError:
        pytest.skip("no display available")
    window.withdraw()
    try:
        window.update()
        assert window.search_row.winfo_ismapped() or window.search_row.winfo_manager() == "pack"
        for query, expect in (("smu", ["Smurf"]), ("nightfall", ["Main"]), ("LOGINNAME", ["Main"]), ("zzz", [])):
            window.query = query
            window.refresh()
            assert [p["label"] for _, p in window._card_list] == expect
    finally:
        window.destroy()


def test_click_plays_and_drag_reorders(app, monkeypatch):
    window, store = app
    store.add("A"); store.add("B"); store.add("C")
    window.deiconify()
    window.refresh()
    window.update()
    played = []
    monkeypatch.setattr(window, "launch", lambda p: played.append(p["label"]))
    first = window._card_list[0][0]
    x, y = first.winfo_rootx() + 300, first.winfo_rooty() + 10   # on the text, not the icon

    class E:   # a minimal pointer event
        def __init__(self, y): self.x_root, self.y_root = x, y
    window._drag_start(first, window._card_list[0][1], E(y))
    window._drag_end(E(y))
    assert played == ["A"]
    last = window._card_list[-1][0]
    window._drag_start(first, window._card_list[0][1], E(y))
    window._drag_move(E(y + 40))
    window._drag_move(E(last.winfo_rooty() + last.winfo_height() - 2))
    window._drag_end(E(last.winfo_rooty() + last.winfo_height() - 2))
    assert [p["label"] for p in store.read()["profiles"]] == ["B", "C", "A"]
    assert played == ["A"]


def test_icons_show_on_cards(app, tmp_path):
    from PIL import Image
    from switcher import icons
    window, store = app
    a = store.add("A"); b = store.add("B")
    store.update(a, icon="glyph:crown", color="#f5c84b")
    src = tmp_path / "p.png"
    Image.new("RGB", (64, 64), "#ff00ff").save(src)
    icons.import_picture(src, store.root, b)
    store.update(b, icon="custom")
    window.refresh()
    window.update()
    assert len(window._card_list) == 2


def test_tray_events_open_and_play(app, monkeypatch):
    window, store = app
    pid = store.add("Main")
    played = []
    monkeypatch.setattr(window, "launch", lambda p: played.append(p["id"]))
    window.handle_tray(("play", pid))
    window.handle_tray(("open",))
    window.update()
    assert played == [pid] and window.winfo_viewable()


def test_tidy_after_launch_hides_once_and_closes_launchers(app, monkeypatch):
    from switcher import system
    window, store = app
    window.deiconify()
    window.update()
    calls = []
    monkeypatch.setattr(system, "game_running", lambda: True)
    monkeypatch.setattr(system, "close_windows", lambda *a, **k: calls.append(1) or 1)
    window.tidy_after_launch()
    window.update()
    assert calls and window.state() == "iconic"          # no tray in tests: goes to the taskbar instead
    window.deiconify()
    window.update()
    window.tidy_after_launch(attempt=1, hidden=True)      # a later check must not hide it again
    window.update()
    assert window.state() == "normal"


def test_tidy_waits_for_the_game_and_can_be_turned_off(app, monkeypatch):
    from switcher import system
    window, store = app
    calls = []
    monkeypatch.setattr(system, "game_running", lambda: False)
    monkeypatch.setattr(system, "close_windows", lambda *a, **k: calls.append(1))
    window.tidy_after_launch()
    assert calls == []                                    # game not running yet: nothing minimized
    assert store.read()["settings"]["tidy_after_launch"] is True
    window.toggle_tidy()
    monkeypatch.setattr(system, "game_running", lambda: True)
    window.tidy_after_launch()
    assert calls == [] and store.read()["settings"]["tidy_after_launch"] is False


def test_obs_waits_for_the_game_then_runs_the_chosen_mode(app, monkeypatch):
    import time
    from switcher import system, obs
    window, store = app
    calls = []
    monkeypatch.setattr(obs, "record", lambda: calls.append("record") or "started")
    monkeypatch.setattr(obs, "open_obs", lambda: calls.append("open") or "opened")
    monkeypatch.setattr(system, "game_running", lambda: True)

    def settle():
        for _ in range(20):
            if calls:
                return
            time.sleep(0.05)

    window.obs_after_launch()                             # "Nothing" (the default)
    time.sleep(0.2)
    assert calls == []
    store.set_obs_mode("record")
    monkeypatch.setattr(system, "game_running", lambda: False)
    window.obs_after_launch()                             # game not running yet: waits
    time.sleep(0.2)
    assert calls == []
    monkeypatch.setattr(system, "game_running", lambda: True)
    window.obs_after_launch(attempt=5)
    settle()
    assert calls == ["record"]
    calls.clear()
    store.set_obs_mode("open")
    window.obs_after_launch()
    settle()
    assert calls == ["open"]


def test_obs_setting_saves_the_choice_or_off_without_obs(app, monkeypatch):
    from switcher import obs
    window, store = app
    monkeypatch.setattr(obs, "find_obs", lambda: "obs64.exe")
    monkeypatch.setattr(obs, "remote_settings", lambda: {"server_enabled": True})
    monkeypatch.setattr(obs, "minimizes_to_tray", lambda: True)    # nothing to set up: no message box
    for mode in ("open", "record", "off"):
        assert window.set_obs(mode) == mode
        assert store.read()["settings"]["obs_mode"] == mode
    monkeypatch.setattr(obs, "find_obs", lambda: None)
    monkeypatch.setattr(window, "notice", lambda *a, **k: None)
    assert window.set_obs("record") == "off"


def test_settings_page_rows_are_drop_downs_that_save(app, monkeypatch):
    from switcher.widgets import Sheet
    window, store = app
    names = [c[1] for c in window.setting_choices()]
    assert names == ["Hide windows", "OBS", "Close button", "Animations", "Update check"]
    sheet = Sheet(window, "Settings")
    choice = {c[1]: c for c in window.setting_choices()}["Close button"]
    pick = window._choice_row(sheet, "Close button", "", choice[2], choice[3], choice[4])
    menus = []
    monkeypatch.setattr(window, "show_menu", lambda anchor, items, width=240, parent=None: menus.append(items))
    pick.command()                                        # one click opens the list of choices
    labels = [label.strip() for label, _cb in menus[0]]
    assert labels == ["✓  Ask".strip(), "Tray", "Quit"]
    menus[0][1][1]()                                      # pick "Tray"
    assert store.read()["settings"]["close_action"] == "tray"
    assert pick._label.startswith("Tray")
    sheet.destroy()


def _pointer(card, y):
    class E:
        x_root, y_root = card.winfo_rootx() + 50, y
    return E()


def test_drag_near_the_top_does_not_jump_the_list(app):
    window, store = app
    for n in ("A", "B", "C"):
        store.add(n)
    window.deiconify()
    window.refresh()
    window.update()
    card, p = window._card_list[0]
    top = card.winfo_rooty() + 4
    window._drag_start(card, p, _pointer(card, top))
    for dy in (10, 14, 18, 22, 26):
        window._drag_move(_pointer(card, top + dy))
        window.update()
        assert window.canvas.canvasy(0) == 0
    window._drag_end(_pointer(card, top + 26))
    assert [x["label"] for x in store.read()["profiles"]] == ["A", "B", "C"]


def test_held_card_moves_live_and_hover_pauses(app):
    from switcher.widgets import Card
    window, store = app
    for n in ("A", "B", "C"):
        store.add(n)
    window.deiconify()
    window.refresh()
    window.update()
    card, p = window._card_list[0]
    y = card.winfo_rooty() + 10
    window._drag_start(card, p, _pointer(card, y))
    window._drag_move(_pointer(card, y + 20))
    window._drag_move(_pointer(card, window._card_list[1][0].winfo_rooty() + window._card_list[1][0].winfo_height()))
    window.update()
    ghost = window._drag["ghost"]
    assert Card.frozen and ghost.winfo_exists() and window._drag["slot"].winfo_ismapped()
    on_screen = [q["label"] for c, q in sorted(window._card_list, key=lambda cp: cp[0].winfo_y())]
    assert on_screen == ["B", "A", "C"]                       # moved before letting go
    window._drag_end(_pointer(card, y + 200))
    assert [x["label"] for x in store.read()["profiles"]] == ["B", "A", "C"]
    import time
    end = time.time() + 2
    while Card.frozen and time.time() < end:          # the floating copy glides into its slot, then goes away
        window.update()
    assert not Card.frozen and not ghost.winfo_exists()


def test_floating_card_follows_the_pointer_sideways(app):
    window, store = app
    for n in ("A", "B"):
        store.add(n)
    window.deiconify()
    window.refresh()
    window.update()
    card, p = window._card_list[0]
    x, y = card.winfo_rootx() + 300, card.winfo_rooty() + 20

    class E:
        def __init__(self, dx, dy): self.x_root, self.y_root = x + dx, y + dy
    window._drag_start(card, p, E(0, 0))
    window._drag_move(E(120, 15))
    window.update()
    assert window._drag["ghost"].winfo_rootx() - card.winfo_rootx() == 120
    window._drag_end(E(120, 15))


def test_clicking_the_icon_opens_the_picker_and_picks_apply_at_once(app, monkeypatch):
    from switcher.widgets import Avatar, Sheet
    window, store = app
    pid = store.add("Main")
    window.refresh()
    window.update()
    played, opened = [], []
    monkeypatch.setattr(window, "launch", lambda q: played.append(q))
    monkeypatch.setattr(Sheet, "show", lambda self: opened.append(self) or self.close())
    card = window._card_list[0][0]
    avatar = next(w for w in card.inner.winfo_children() if isinstance(w, Avatar))
    avatar.event_generate("<Button-1>", x=3, y=3)
    window.update()
    assert opened and not played
    store.update(pid, icon="glyph:star", color="#3ddc97")       # what a click on a tile does
    assert store.get(pid)["icon"] == "glyph:star"


def test_opening_the_app_again_shows_the_window_and_plays(app, monkeypatch):
    from switcher import system
    window, store = app
    store.add("Main")
    pid = store.read()["profiles"][0]["id"]
    played = []
    monkeypatch.setattr(window, "launch", lambda p: played.append(p["id"]))
    window.withdraw()
    window.update()
    (store.root / system.WAKE_FILE).write_text(pid, encoding="utf-8")   # what an account shortcut leaves
    window.woken()
    window.update()
    assert window.winfo_viewable() and played == [pid]
    assert not (store.root / system.WAKE_FILE).exists()
    window.woken()                                       # plain second launch: only shows the window
    assert played == [pid]


def test_quit_from_tray_and_pending_timers_close_cleanly(tmp_path):
    """Quit from the tray must not crash the status loop, and timers left waiting must not fire after closing
    (Tk would show an "invalid command name" error box)."""
    import queue
    import tkinter as tk
    from switcher.store import Store
    from switcher.ui import App

    class Creds:
        def has(self, i): return False
        def load(self, i): return None
        def save(self, *a): pass
        def delete(self, i): pass

    class FakeTray:
        def __init__(self):
            self.events = queue.Queue()
            self.stopped = False
        def stop(self): self.stopped = True
        def notify(self, *a): pass

    store = Store(tmp_path)
    store.add("Main")
    try:
        window = App(store, Creds())
    except tk.TclError:
        pytest.skip("no display")
    errors = []
    window.report_callback_exception = lambda *a: errors.append(a)
    window.tk.createcommand("bgerror", lambda *a: errors.append(a))
    tray = window.tray = FakeTray()
    window.after(60000, lambda: errors.append("late timer"))
    tray.events.put(("quit",))
    window.poll()
    assert tray.stopped and window.dead and errors == []

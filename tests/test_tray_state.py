"""Start / Stop / Force: the tooltip and the icon have to say what the app is really doing."""
import datetime
import types

import pytest

import keep_awake

MONDAY_10 = datetime.datetime(2026, 12, 14, 10, 0)
MONDAY_20 = datetime.datetime(2026, 12, 14, 20, 0)


class FakeIcon:
    def __init__(self):
        self.icon = None
        self.title = ""
        self.visible = True

    def update_menu(self):
        """show_status refreshes the menu with the icon off Windows."""


class FakeDesktop:
    def __init__(self):
        self.awake = False

    def prevent_sleep(self):
        self.awake = True
        return True

    def allow_sleep(self):
        self.awake = False
        return True


@pytest.fixture
def tray(monkeypatch):
    """The app at a given time, with a fake desktop and icon; returns a function that sets the clock."""
    fake_desktop = FakeDesktop()
    monkeypatch.setattr(keep_awake, "desktop", fake_desktop)
    monkeypatch.setattr(keep_awake, "working", True)
    monkeypatch.setattr(keep_awake, "forced", False, raising=False)
    monkeypatch.setattr(keep_awake, "last_state", None)
    monkeypatch.setattr(keep_awake, "state_icon", keep_awake.ICON_ACTIVE)
    monkeypatch.setattr(keep_awake, "sleep_timer_end", None)
    # on macOS update_status queues show_status for the AppKit main loop, which never runs here
    monkeypatch.setattr(keep_awake, "update_status", keep_awake.show_status)

    def at(now):
        fake_clock = types.SimpleNamespace(datetime=types.SimpleNamespace(now=lambda: now,
                                                                         fromtimestamp=datetime.datetime.fromtimestamp))
        monkeypatch.setattr(keep_awake, "datetime", fake_clock)
        return FakeIcon(), fake_desktop
    return at


# ===== Acceptance criteria =====
def test_force_says_forced_not_stopped(tray):
    icon, desktop = tray(MONDAY_20)
    keep_awake.on_force(icon, None)

    assert icon.title == "KeepAwake - Forced awake"
    assert icon.icon is keep_awake.ICON_FORCE
    assert desktop.awake


def test_stop_after_awake_says_stopped_and_allows_sleep(tray):
    icon, desktop = tray(MONDAY_10)
    keep_awake.on_start(icon, None)
    keep_awake.on_stop(icon, None)

    assert icon.title == "KeepAwake - Stopped"
    assert icon.icon is keep_awake.ICON_INACTIVE
    assert not desktop.awake


def test_start_twice_in_working_hours_stays_awake(tray):
    icon, desktop = tray(MONDAY_10)
    keep_awake.on_start(icon, None)
    keep_awake.on_start(icon, None)

    assert icon.title == "KeepAwake - Running - Awake"
    assert icon.icon is keep_awake.ICON_WORKTIME
    assert desktop.awake


# ===== Core behavior =====
def test_start_outside_working_hours_runs_normal(tray):
    icon, desktop = tray(MONDAY_20)
    keep_awake.on_start(icon, None)

    assert icon.title == "KeepAwake - Running - Normal"
    assert icon.icon is keep_awake.ICON_ACTIVE
    assert not desktop.awake


def test_start_after_force_leaves_forced(tray):
    icon, desktop = tray(MONDAY_20)
    keep_awake.on_force(icon, None)
    keep_awake.on_start(icon, None)

    assert icon.title == "KeepAwake - Running - Normal"
    assert not desktop.awake

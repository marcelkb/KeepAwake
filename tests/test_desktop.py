"""The Linux/macOS sleep blocker, driven with a Python child process instead of systemd-inhibit or
caffeinate, so it runs on every platform."""
import sys

import desktop
from desktop import InhibitingDesktop, LinuxDesktop, MacDesktop, WindowsDesktop

HOLDS_LOCK = [sys.executable, "-c", "import time; time.sleep(60)"]
EXITS_AT_ONCE = [sys.executable, "-c", "import sys; sys.exit('no logind session')"]


class FakeDesktop(InhibitingDesktop):
    sleep_command = [sys.executable, "-c", "pass"]

    def __init__(self, inhibit_command):
        super().__init__()
        self.inhibit_command = inhibit_command

    def _inhibit_command(self, pid):
        return self.inhibit_command


# ===== Acceptance criteria =====
def test_prevent_sleep_holds_the_inhibitor_until_allow_sleep():
    fake = FakeDesktop(HOLDS_LOCK)
    assert fake.prevent_sleep()
    held = fake.inhibitor
    assert held.poll() is None

    assert fake.allow_sleep()
    assert held.poll() is not None
    assert fake.inhibitor is None


def test_current_picks_the_backend_of_this_platform():
    expected = {"win32": WindowsDesktop, "darwin": MacDesktop}.get(sys.platform, LinuxDesktop)
    assert type(desktop.current(30)) is expected


def test_inhibitors_end_with_the_app_because_they_watch_its_pid():
    assert "--pid=4242" in LinuxDesktop()._inhibit_command(4242)
    assert MacDesktop()._inhibit_command(4242)[-2:] == ["-w", "4242"]


# ===== Core behavior =====
def test_sleep_now_releases_the_own_inhibitor_first():
    fake = FakeDesktop(HOLDS_LOCK)
    fake.prevent_sleep()
    held = fake.inhibitor

    assert fake.sleep_now()
    assert held.poll() is not None


def test_inhibitor_that_exits_at_once_reports_failure():
    fake = FakeDesktop(EXITS_AT_ONCE)
    assert not fake.prevent_sleep()
    assert fake.inhibitor is None


def test_missing_inhibitor_tool_reports_failure():
    assert not FakeDesktop(["keepawake-no-such-tool"]).prevent_sleep()


def test_prevent_sleep_twice_keeps_the_running_inhibitor():
    fake = FakeDesktop(HOLDS_LOCK)
    fake.prevent_sleep()
    first = fake.inhibitor

    assert fake.prevent_sleep()
    assert fake.inhibitor is first
    fake.allow_sleep()


# ===== Coverage and null checks =====
def test_system_env_restores_the_library_path_from_before_the_bootloader(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/_MEI123")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/usr/local/lib")
    assert desktop.system_env()["LD_LIBRARY_PATH"] == "/usr/local/lib"

    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG")
    assert "LD_LIBRARY_PATH" not in desktop.system_env()

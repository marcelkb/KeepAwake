"""What KeepAwake needs from the operating system: keep it awake, let it sleep again,
send it to sleep now, tell whether the screen is locked, ask for a number of minutes."""
import ctypes
import os
import subprocess
import sys
import tkinter
from tkinter import simpledialog

from loguru import logger

POWER_PLATFORM_INFORMATION = 66  # POWER_INFORMATION_LEVEL values from winnt.h
POWER_SCREEN_OFF = 73
DESKTOP_SWITCHDESKTOP = 0x0100  # winuser.h


def ask_minutes_with_tk():
    """Asks for a sleep countdown in minutes, None if cancelled."""
    root = tkinter.Tk()
    root.withdraw()
    minutes = simpledialog.askinteger("KeepAwake", "Put the PC to sleep in how many minutes?",
                                      parent=root, minvalue=1, maxvalue=24 * 60)
    root.destroy()
    return minutes


class WindowsDesktop:
    """Changes the standby timeout of the power plan; the change outlives the app."""

    def __init__(self, sleep_after_min):
        self.sleep_after_min = sleep_after_min

    def prevent_sleep(self):
        if not self._set_standby_timeout(0):
            return False
        logger.info("✅ Sleep successfully disabled on AC power.")
        return True

    def allow_sleep(self):
        if not self._set_standby_timeout(self.sleep_after_min):
            return False
        logger.info(f"✅ Sleep successfully enabled with timeout {self.sleep_after_min} min.")
        return True

    def sleep_now(self):
        """Send the PC to sleep the way the start menu does."""
        if self._is_modern_standby():
            # what the power button does on S0 systems, same fix as Open-Shell issue #719
            return ctypes.windll.ntdll.NtPowerInformation(POWER_SCREEN_OFF, None, 0, None, 0) == 0
        return bool(ctypes.windll.powrprof.SetSuspendState(False, False, False))

    def is_workstation_locked(self):
        user32 = ctypes.windll.User32
        desktop = user32.OpenInputDesktop(0, False, DESKTOP_SWITCHDESKTOP)
        if desktop == 0:
            # Desktop is locked or unavailable
            return True
        user32.CloseDesktop(desktop)
        return False

    def ask_minutes(self):
        return ask_minutes_with_tk()

    def _set_standby_timeout(self, minutes):
        result = subprocess.run(
            ["powercfg", "-change", "-standby-timeout-ac", str(minutes)],
            capture_output=True,
            text=True,
            shell=True
        )
        if result.returncode != 0:
            logger.error("❌ Failed to run powercfg:\n{}", (result.stderr or result.stdout).strip())
            return False
        return True

    def _is_modern_standby(self):
        """True on Modern Standby (S0 low power idle) PCs, where SetSuspendState does nothing."""
        aoac = ctypes.c_ubyte(0)
        ctypes.windll.ntdll.NtPowerInformation(POWER_PLATFORM_INFORMATION, None, 0, ctypes.byref(aoac), 1)
        return bool(aoac.value)


def system_env():
    """Environment for system tools. A PyInstaller build on Linux points LD_LIBRARY_PATH at its
    bundled libraries, which can break tools like systemctl; the bootloader keeps the original."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False) and "LD_LIBRARY_PATH" in env:
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            del env["LD_LIBRARY_PATH"]
        else:
            env["LD_LIBRARY_PATH"] = original
    return env


class InhibitingDesktop:
    """Keeps the PC awake by holding a child process that blocks sleep. Unlike powercfg on
    Windows nothing is changed for good: the child watches our pid and ends with the app."""

    sleep_command = []

    def __init__(self):
        self.inhibitor = None

    def prevent_sleep(self):
        if self.inhibitor and self.inhibitor.poll() is None:
            return True
        command = self._inhibit_command(os.getpid())
        try:
            self.inhibitor = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                              env=system_env())
            _, error = self.inhibitor.communicate(timeout=1)
        except FileNotFoundError:
            logger.error("❌ Cannot block sleep, {} is not installed", command[0])
            return False
        except subprocess.TimeoutExpired:  # still running: it holds the lock
            logger.info("✅ Sleep successfully blocked by {}", command[0])
            return True
        logger.error("❌ Cannot block sleep, {} exited:\n{}", command[0], error.decode(errors="replace").strip())
        self.inhibitor = None
        return False

    def allow_sleep(self):
        self._release_inhibitor()
        logger.info("✅ Sleep allowed again")
        return True

    def sleep_now(self):
        self._release_inhibitor()  # our own lock would block the suspend
        result = subprocess.run(self.sleep_command, capture_output=True, text=True, env=system_env())
        if result.returncode != 0:
            logger.error("❌ {} failed:\n{}", " ".join(self.sleep_command), (result.stderr or result.stdout).strip())
        return result.returncode == 0

    def is_workstation_locked(self):
        return False  # not detected outside Windows

    def _inhibit_command(self, pid):
        raise NotImplementedError

    def _release_inhibitor(self):
        if self.inhibitor and self.inhibitor.poll() is None:
            self.inhibitor.terminate()
            self.inhibitor.wait(5)
        self.inhibitor = None


class LinuxDesktop(InhibitingDesktop):
    """A systemd-logind block inhibitor, which GNOME, KDE and the like respect."""

    sleep_command = ["systemctl", "suspend"]

    def ask_minutes(self):
        return ask_minutes_with_tk()

    def _inhibit_command(self, pid):
        return ["systemd-inhibit", "--what=idle:sleep", "--who=KeepAwake", "--why=Keeping the PC awake",
                "--mode=block", "tail", f"--pid={pid}", "-f", "/dev/null"]


class MacDesktop(InhibitingDesktop):
    """caffeinate -i holds a power assertion against idle sleep."""

    sleep_command = ["pmset", "sleepnow"]

    def ask_minutes(self):
        # Tk must run on the main thread on macOS, and pystray owns it there, so ask via AppleScript
        script = ('text returned of (display dialog "Put the Mac to sleep in how many minutes?" '
                  'default answer "60" with title "KeepAwake")')
        result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        if result.returncode != 0:  # Cancel
            return None
        try:
            minutes = int(result.stdout.strip())
        except ValueError:
            return None
        return minutes if 1 <= minutes <= 24 * 60 else None

    def _inhibit_command(self, pid):
        return ["caffeinate", "-i", "-w", str(pid)]


def current(sleep_after_min):
    if sys.platform == "win32":
        return WindowsDesktop(sleep_after_min)
    if sys.platform == "darwin":
        return MacDesktop()
    return LinuxDesktop()

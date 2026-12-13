"""What KeepAwake needs from the operating system: keep it awake, let it sleep again,
send it to sleep now, tell whether the screen is locked, ask for a number of minutes."""
import ctypes
import subprocess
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


def current(sleep_after_min):
    return WindowsDesktop(sleep_after_min)

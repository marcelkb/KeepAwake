import ctypes
import datetime
import functools
import math
import subprocess
import sys
import threading
import time
import tkinter
from tkinter import simpledialog

from loguru import logger
import pystray
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json
import win32api
import win32con

# Config and log live next to the exe (or the script), whatever the working directory is
APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent

# --- Logging setup ---
logger.remove()
logger.add(APP_DIR / "keep_awake.log", rotation="1 day", retention="1 day", level="INFO")


# --- Load configuration ---
CONFIG_FILE = APP_DIR / "config.json"
if CONFIG_FILE.exists():
    with open(CONFIG_FILE, "r") as f:
        config = json.load(f)
else:
    config = {"start_hour": 8, "end_hour": 18,   "sleep_after_min": 30, "check_interval_sec": 300, "disable_if_workstation_locked": False, "sleep_timer_presets_min": [15, 30, 60, 90, 120, 240]}
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

# --- Config ---
START_HOUR = config.get("start_hour", 8)
END_HOUR = config.get("end_hour", 18)
SLEEP_AFTER_MIN = config.get("sleep_after_min", 30)
CHECK_INTERVAL = config.get("check_interval_sec", 300)
DISABLE_IF_WORKSTATION_LOCKED = config.get("disable_if_workstation_locked", False)
SLEEP_TIMER_PRESETS_MIN = config.get("sleep_timer_presets_min", [15, 30, 60, 90, 120, 240])

# --- Sleep control ---
working = True  # whether we keep the PC awake
last_state = None  # Track last applied state
stop_event = threading.Event()
worker_thread = None  # global

def disable_sleep():
    # Run the command
    result = subprocess.run(
        ["powercfg", "-change", "-standby-timeout-ac", "0"],
        capture_output=True,
        text=True,
        shell=True
    )

    if result.returncode != 0:
        logger.error("❌ Failed to run powercfg:\n{}", (result.stderr or result.stdout).strip())
        return False

    logger.info("✅ Sleep successfully disabled on AC power.")
    return True


def enable_sleep():
    """Enable standby on AC power with given timeout (default 30 min) and verify."""
    result = subprocess.run(
        ["powercfg", "-change", "-standby-timeout-ac", str(SLEEP_AFTER_MIN)],
        capture_output=True,
        text=True,
        shell=True
    )
    if result.returncode != 0:
        logger.error("❌ Failed to run powercfg:\n{}", (result.stderr or result.stdout).strip())
        return False
    logger.info(f"✅ Sleep successfully enabled with timeout {SLEEP_AFTER_MIN} min.")
    return True


# --- Background worker ---
def keep_awake(icon):
    global last_state, state_icon
    logger.info("KeepAwake service started")
    while not stop_event.is_set():
        if working:
            now = datetime.datetime.now()
            weekday = now.weekday()  # 0=Monday, 6=Sunday

            if DISABLE_IF_WORKSTATION_LOCKED and is_workstation_locked():
                desired_state = "normal"  # monitor locked → do nothing
                logger.info("Workstation locked → allowing normal standby")
            else:
                if working and weekday < 5 and START_HOUR <= now.hour < END_HOUR:
                    desired_state = "awake"
                else:
                    desired_state = "normal"

            # Apply change only if state has changed
            if desired_state != last_state:
                if desired_state == "awake":
                    success = disable_sleep()
                else:
                    success = enable_sleep()
                if success:
                    last_state = desired_state

                    # optical if its in working time and enabled
                    if desired_state == "awake" and weekday < 5 and START_HOUR <= now.hour < END_HOUR and state_icon != ICON_WORKTIME:
                        state_icon = ICON_WORKTIME
                    elif desired_state == "normal" or not (weekday < 5 and START_HOUR <= now.hour < END_HOUR):
                        state_icon = ICON_ACTIVE
                    update_status(icon)
                else:
                    logger.error("no state change, sleep change call was unsuccessful")
            else:
                logger.debug(f"No state change, still '{last_state}' with working: {working} and stop event not set.")
        else:
            logger.debug(f"working: {working} and stop event not set.")

        logger.debug(f"Sleep {CHECK_INTERVAL}s")
        # Wait, but allow early exit
        stop_event.wait(CHECK_INTERVAL)

# --- Icon creation ---
# A coloured disc with a white glyph. Drawn at 256 px and scaled down so the edges stay smooth,
# on a transparent background so no white square shows on a dark taskbar or menu bar.
# No system fonts: seguiemj.ttf/arialbd.ttf exist only on Windows.
ICON_DRAW_SIZE = 256
ICON_SIZE = 64
GLYPH_COLOR = (255, 255, 255, 255)
CENTER = ICON_DRAW_SIZE / 2

def draw_sun(draw):
    draw.ellipse((CENTER - 40, CENTER - 40, CENTER + 40, CENTER + 40), fill=GLYPH_COLOR)
    for angle in range(0, 360, 45):
        dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        draw.line((CENTER + 60 * dx, CENTER + 60 * dy, CENTER + 92 * dx, CENTER + 92 * dy), fill=GLYPH_COLOR, width=18)

def draw_clock(draw):
    draw.ellipse((CENTER - 80, CENTER - 80, CENTER + 80, CENTER + 80), outline=GLYPH_COLOR, width=20)
    draw.line((CENTER, CENTER, CENTER, CENTER - 55), fill=GLYPH_COLOR, width=18)
    draw.line((CENTER, CENTER, CENTER + 42, CENTER + 20), fill=GLYPH_COLOR, width=18)

def draw_pause(draw):
    draw.rounded_rectangle((CENTER - 60, CENTER - 70, CENTER - 18, CENTER + 70), radius=8, fill=GLYPH_COLOR)
    draw.rounded_rectangle((CENTER + 18, CENTER - 70, CENTER + 60, CENTER + 70), radius=8, fill=GLYPH_COLOR)

def draw_bolt(draw):
    draw.polygon([(CENTER + 15, CENTER - 95), (CENTER - 55, CENTER + 15), (CENTER - 5, CENTER + 15),
                  (CENTER - 20, CENTER + 95), (CENTER + 55, CENTER - 20), (CENTER + 5, CENTER - 20)], fill=GLYPH_COLOR)

def make_icon(color, draw_glyph):
    img = Image.new("RGBA", (ICON_DRAW_SIZE, ICON_DRAW_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, ICON_DRAW_SIZE - 4, ICON_DRAW_SIZE - 4), fill=color)
    draw_glyph(draw)
    return img.resize((ICON_SIZE, ICON_SIZE), Image.LANCZOS)

ICON_FORCE = make_icon((40, 90, 220), draw_bolt)  # blue
ICON_WORKTIME = make_icon((30, 170, 70), draw_sun)  # green
ICON_INACTIVE = make_icon((210, 40, 40), draw_pause)  # red
ICON_ACTIVE = make_icon((245, 150, 20), draw_clock)  # orange
SLEEP_ICON_COLOR = (110, 50, 170)  # purple, distinct from the blue force icon

state_icon = None  # icon of the current state, shown whenever no sleep timer runs

@functools.lru_cache(maxsize=4)
def make_sleep_icon(label, color):
    """Purple disc with the remaining time."""
    def draw_label(draw):
        # Pillow's bundled scalable font, the same on every platform
        font = ImageFont.load_default(size=150 if len(label) <= 2 else 115)
        # it has no bold cut, so an outline in the digit colour makes the strokes heavier
        draw.text((CENTER, CENTER + 4), label, font=font, fill=color, anchor="mm",
                  stroke_width=7, stroke_fill=color)
    return make_icon(SLEEP_ICON_COLOR, draw_label)

def is_workstation_locked():
    """
    Returns True if the workstation is locked, False otherwise.
    """
    user32 = ctypes.windll.User32
    hDesktop = user32.OpenInputDesktop(0, False, win32con.DESKTOP_SWITCHDESKTOP)
    if hDesktop == 0:
        # Desktop is locked or unavailable
        return True
    else:
        user32.CloseDesktop(hDesktop)
        return False

# def turn_off_screen():
#     """
#     Function to turn off the screen.
#     """
#     return win32api.PostMessage(win32con.HWND_BROADCAST,
#                             win32con.WM_SYSCOMMAND, win32con.SC_MONITORPOWER, 2)

# --- Sleep timer ---
POWER_PLATFORM_INFORMATION = 66  # POWER_INFORMATION_LEVEL values from winnt.h
POWER_SCREEN_OFF = 73

sleep_timer_end = None  # time.time() at which the PC goes to sleep, None if no timer runs
sleep_timer_cancel = None  # cancel event of the running timer thread

def is_modern_standby():
    """True on Modern Standby (S0 low power idle) PCs, where SetSuspendState does nothing."""
    aoac = ctypes.c_ubyte(0)
    ctypes.windll.ntdll.NtPowerInformation(POWER_PLATFORM_INFORMATION, None, 0, ctypes.byref(aoac), 1)
    return bool(aoac.value)

def put_pc_to_sleep():
    """Send the PC to sleep the way the start menu does."""
    if is_modern_standby():
        # what the power button does on S0 systems, same fix as Open-Shell issue #719
        ok = ctypes.windll.ntdll.NtPowerInformation(POWER_SCREEN_OFF, None, 0, None, 0) == 0
    else:
        ok = bool(ctypes.windll.powrprof.SetSuspendState(False, False, False))
    if ok:
        logger.info("💤 Sleep timer expired, PC sent to sleep")
    else:
        logger.error("❌ Sleep timer expired, but sending the PC to sleep failed")
    return ok

def sleep_timer_text():
    end = sleep_timer_end
    if end is None:
        return ""
    remaining = max(0, math.ceil(end - time.time()))
    hours, rest = divmod(remaining, 3600)
    minutes, seconds = divmod(rest, 60)
    clock = f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes:02}:{seconds:02}"
    return f"Sleep in {clock} (at {datetime.datetime.fromtimestamp(end):%H:%M})"

def sleep_timer_icon(end):
    """Minutes left (hours above 99 min); seconds in yellow during the last minute."""
    remaining = max(0, math.ceil(end - time.time()))
    if remaining < 60:
        return make_sleep_icon(str(remaining), (255, 210, 60))
    if remaining <= 99 * 60:
        return make_sleep_icon(str(math.ceil(remaining / 60)), (255, 255, 255))
    return make_sleep_icon(f"{math.ceil(remaining / 3600)}h", (255, 255, 255))

def run_sleep_timer(icon, cancel, end):
    global sleep_timer_end, sleep_timer_cancel
    while not cancel.wait(1):
        if time.time() >= end:
            if sleep_timer_cancel is cancel:
                sleep_timer_end = None
                sleep_timer_cancel = None
            update_status(icon)
            put_pc_to_sleep()
            return
        update_status(icon)

def start_sleep_timer(icon, minutes):
    global sleep_timer_end, sleep_timer_cancel
    if sleep_timer_cancel:
        sleep_timer_cancel.set()  # a new timer replaces the running one
    sleep_timer_cancel = threading.Event()
    sleep_timer_end = time.time() + minutes * 60
    threading.Thread(target=run_sleep_timer, args=(icon, sleep_timer_cancel, sleep_timer_end), daemon=True).start()
    update_status(icon)
    logger.info(f"⏳ Sleep timer started\n"
                f"minutes: {minutes}\n"
                f"sleep at: {datetime.datetime.fromtimestamp(sleep_timer_end):%H:%M:%S}")

def cancel_sleep_timer(icon):
    global sleep_timer_end, sleep_timer_cancel
    if sleep_timer_cancel:
        sleep_timer_cancel.set()
    sleep_timer_end = None
    sleep_timer_cancel = None
    update_status(icon)
    logger.info("🛑 Sleep timer cancelled")

def make_sleep_timer_action(minutes):
    return lambda icon, item: start_sleep_timer(icon, minutes)

def ask_sleep_timer_minutes():
    """Asks for a custom countdown in minutes, None if cancelled."""
    root = tkinter.Tk()
    root.withdraw()
    minutes = simpledialog.askinteger("KeepAwake", "Put the PC to sleep in how many minutes?",
                                      parent=root, minvalue=1, maxvalue=24 * 60)
    root.destroy()
    return minutes

def on_custom_sleep_timer(icon, item):
    # the dialog blocks, so it gets its own thread instead of freezing the tray
    def ask():
        minutes = ask_sleep_timer_minutes()
        if minutes:
            start_sleep_timer(icon, minutes)
    threading.Thread(target=ask, daemon=True).start()

# --- Tray menu actions ---
def on_start(icon, item):
    global working
    global last_state
    global state_icon
    logger.info("on_start")
    working = True
    now = datetime.datetime.now()
    weekday = now.weekday()  # 0=Monday, 6=Sunday
    if weekday < 5 and START_HOUR <= now.hour < END_HOUR and state_icon != ICON_WORKTIME:
        state_icon = ICON_WORKTIME
        disable_sleep()
        last_state = "awake"
    else:
        state_icon = ICON_ACTIVE
        enable_sleep()
        last_state = "normal"
    update_status(icon)
    logger.info("KeepAwake activated")

def on_force(icon, item):
    global working
    global last_state
    global state_icon
    logger.info("on_force")
    working = False
    disable_sleep()
    last_state = "awake"
    state_icon = ICON_FORCE
    update_status(icon)
    logger.info("KeepAwake force activated")

def on_stop(icon, item):
    global working
    global state_icon
    logger.info("on_stop")
    working = False
    state_icon = ICON_INACTIVE
    enable_sleep()
    update_status(icon)
    logger.info("KeepAwake deactivated")

def on_exit(icon, item):
    logger.info("on_exit")
    if last_state == "awake":
        enable_sleep()  # don't leave the power plan with standby disabled
    icon.stop()
    stop_event.set()  # signal thread to stop immediately
    update_status(icon)
    logger.info("Exiting KeepAwake")


def update_status(icon):
    status = f"KeepAwake - {'Running' if working else 'Stopped'}{'' if last_state is None else ' - ' + last_state.capitalize()}"
    timer = sleep_timer_text()
    icon.title = f"{status}\n{timer}" if timer else status
    end = sleep_timer_end
    shown = state_icon if end is None else sleep_timer_icon(end)
    if icon.icon is not shown:  # every set reloads the tray icon, so only on a change
        icon.icon = shown

class TrayIcon(pystray.Icon):
    """Rebuilds the menu right before it opens, so the sleep countdown in it is current."""

    def _on_notify(self, wparam, lparam):
        if lparam == win32con.WM_RBUTTONUP:
            self.update_menu()
        super()._on_notify(wparam, lparam)

# --- Tray runner ---
def run_tray():
    global icon, worker_thread, state_icon
    logger.info("run_tray()")
    state_icon = ICON_ACTIVE if working else ICON_INACTIVE
    icon = TrayIcon(
        "keep_awake",
        state_icon,
        "KeepAwake",
        menu=pystray.Menu(
            pystray.MenuItem(lambda item: sleep_timer_text(), None, enabled=False,
                             visible=lambda item: sleep_timer_end is not None),
            pystray.MenuItem("Start", on_start),
            pystray.MenuItem("Stop", on_stop),
            pystray.MenuItem("Force", on_force),
            pystray.MenuItem("Sleep timer", pystray.Menu(
                *(pystray.MenuItem(f"{minutes} min", make_sleep_timer_action(minutes)) for minutes in SLEEP_TIMER_PRESETS_MIN),
                pystray.MenuItem("Custom...", on_custom_sleep_timer),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Cancel", lambda icon, item: cancel_sleep_timer(icon),
                                 enabled=lambda item: sleep_timer_end is not None)
            )),
            pystray.MenuItem("Exit", on_exit)
        )
    )
    update_status(icon)  # set initial status

    # Start worker only once
    if worker_thread is None:
        logger.info("starting worker thread")
        worker_thread = threading.Thread(target=keep_awake, args=(icon,), daemon=True)
        worker_thread.start()
    icon.run()

if __name__ == "__main__":
    run_tray()

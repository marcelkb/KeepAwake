# KeepAwake 🖥️

![Python](https://img.shields.io/badge/Python-3.14%2B-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Status](https://img.shields.io/badge/Status-Active-success.svg)

A lightweight **tray app for Windows, macOS and Linux** that prevents your PC from going into standby during working hours (on Windows: if connected to AC).  
It runs silently in the system tray (macOS: the menu bar) with a coloured status icon and simple menu controls.

---

## ✨ Features
- 🟢 **Green icon with a sun** when supressing standby in working hours, 🟠 **orange icon with a clock** when active but not in working hours, 🔴 **red icon with pause bars** when stopped, 🔵 **blue icon with a lightning bolt** if awake is forced (even outside working hours). The icons have a transparent background, so they suit light and dark taskbars
- ⏰ Keeps your PC awake **Monday–Friday, 08:00–18:00** (configurable)
- 📜 Logging with [loguru](https://github.com/Delgan/loguru) (`keep_awake.log`, rotated daily)  
- 🖱️ Tray menu options: **Start / Stop / Force / Sleep timer / Exit**  
- 💤 **Sleep timer**: puts the PC to sleep after 15/30/60/90/120/240 min (presets configurable) or any number of minutes via **Custom...**. The countdown shows in the tray tooltip and at the top of the tray menu. While it runs, the tray icon turns into a purple disc with the minutes left (`4h` above 99 min) (seconds in yellow during the last minute). Works on Modern Standby (S0) PCs too
- 🚀 Build into a standalone app with [PyInstaller](https://pyinstaller.org/)

### How it keeps the PC awake
| | Awake | Sleep timer |
|---|---|---|
| Windows | sets the power plan's standby timeout to 0 (`powercfg`), restores `sleep_after_min` | Modern Standby (S0) aware, like the start menu |
| Linux | holds a systemd-logind inhibitor (`systemd-inhibit`) | `systemctl suspend` |
| macOS | holds a `caffeinate -i` power assertion | `pmset sleepnow` |

On Linux and macOS the lock ends with the app, even if it is killed. `sleep_after_min` and `disable_if_workstation_locked` only apply on Windows; there the system's own sleep settings stay as they are.
The macOS app keeps `config.json` and its log in `~/Library/Application Support/KeepAwake`.

---

## 📦 Requirements
- Python **3.14+**
- Dependencies:
  - [loguru](https://github.com/Delgan/loguru)  
  - [pystray](https://github.com/moses-palmer/pystray)  
  - [Pillow](https://python-pillow.org/)  

## ⚙️ Configuration (`config.json`)

The behavior of **KeepAwake** can be customized using a simple `config.json` file located in the same folder as the script or executable.
- start_hour: hour of the working week where the script should begin to avoid standby
- end_hour: hour of the working week where the script should end the avoid of standby
- sleep_after_min: configuration for the powerplan sleep after x minutes
- check_interval_sec: seconds to wait to check again if the powerplan must be changed based on time
- disable_if_workstation_locked: disables the function if workstation is locked, default is false
- sleep_timer_presets_min: the countdowns (in minutes) offered in the "Sleep timer" menu, default is [15, 30, 60, 90, 120, 240]

### Example `config.json`

```json
{
  "start_hour": 8,
  "end_hour": 18,
  "sleep_after_min": 30,
  "check_interval_sec": 300,
  "disable_if_workstation_locked": false,
  "sleep_timer_presets_min": [15, 30, 60, 90, 120, 240]
}
```

## 🚀 Run and build

Install with [uv](https://github.com/astral-sh/uv):

```bash
uv sync                                        # venv with all dependencies
uv run python keep_awake.py                    # run from source
uv run pytest tests                            # tests
uv run pyinstaller keep_awake.spec --noconfirm # build
```

The build lands in `dist/`: the folder `keep_awake/` with `keep_awake.exe` on Windows, `keep_awake` on Linux, `KeepAwake.app` on macOS.
Windows gets a folder, not a single exe: a onefile exe unpacks Python into `%TEMP%` and runs it from there, which antivirus heuristics flag (Norton: `IDP.HELU.PSD11`).
The version in the exe's properties and the .app comes from `pyproject.toml`, or from `KEEPAWAKE_VERSION` (CI sets it from the tag).

On Linux, building PyGObject needs `libgirepository-2.0-dev libcairo2-dev pkg-config`, and the tray
needs `gir1.2-ayatanaappindicator3-0.1` (GNOME also needs the AppIndicator extension).

### CI

`.github/workflows/build.yml` runs the tests on Windows, macOS and Linux for every push. Started by
hand (Actions → build → Run workflow), it also builds all four downloads (Windows, macOS Apple
silicon, Linux x86_64 and arm64), starts each once and keeps them as the run's artifacts. A `v*` tag
publishes them as a GitHub release with `SHA256SUMS`.

## Preview
  <img width="150" height="96" alt="image" src="https://github.com/user-attachments/assets/54e8d67b-0f16-42ce-92c1-f5883492a729" />


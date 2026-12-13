# KeepAwake

A tray app for Windows, macOS and Linux that keeps the PC out of standby during working hours,
Monday to Friday, 08:00 to 18:00 by default. On Windows it changes the plugged-in setting only, so
on battery the usual timeout still applies. It also has
a sleep timer that puts the PC to sleep after a set time.

It sits in the system tray (on macOS, the menu bar). Right-click the icon for the menu:

![The tray menu above the KeepAwake icon in the taskbar, with a sleep timer at 45 minutes](docs/menu.png)

- **Start** / **Stop** switch the app on and off.
- **Force** keeps the PC awake outside working hours too.
- **Sleep timer** offers 15, 30, 60, 90, 120 and 240 minutes, or any number of minutes through
  **Custom...**. While it runs, the time left shows at the top of the menu and in the tooltip.

## The tray icon

| Icon | State | Tooltip |
|---|---|---|
| <img src="docs/icon-working-hours.png" width="32" alt="Green disc with a sun"> | Working hours, standby is blocked | `KeepAwake - Running - Awake` |
| <img src="docs/icon-outside-hours.png" width="32" alt="Orange disc with a clock"> | Running, outside working hours, normal power settings | `KeepAwake - Running - Normal` |
| <img src="docs/icon-stopped.png" width="32" alt="Red disc with pause bars"> | Stopped | `KeepAwake - Stopped` |
| <img src="docs/icon-forced.png" width="32" alt="Blue disc with a lightning bolt"> | Forced awake | `KeepAwake - Forced awake` |
| <img src="docs/icon-timer-minutes.png" width="32" alt="Purple disc showing 45"> <img src="docs/icon-timer-hours.png" width="32" alt="Purple disc showing 4h"> | Sleep timer running: minutes left, or hours above 99 minutes. In the last minute the seconds count down in yellow. | adds a second line with the time left |

The icons have a transparent background, so they work on light and dark taskbars.

## How it keeps the PC awake

| | Awake | Sleep timer |
|---|---|---|
| Windows | sets the power plan's plugged-in standby timeout to 0 (`powercfg`), restores `sleep_after_min` | Modern Standby (S0) aware, like the start menu |
| Linux | holds a systemd-logind inhibitor (`systemd-inhibit`) | `systemctl suspend` |
| macOS | holds a `caffeinate -i` power assertion | `pmset sleepnow` |

On Linux and macOS the lock ends with the app, even if it is killed, and the system's own sleep
settings stay as they are. `sleep_after_min` and `disable_if_workstation_locked` only apply on
Windows.

## Configuration

`config.json` sits next to the script or the executable. The macOS app keeps it, and its log, in
`~/Library/Application Support/KeepAwake`.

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

| Key | Meaning |
|---|---|
| `start_hour`, `end_hour` | Working hours on weekdays. Standby is blocked from `start_hour` until `end_hour`. |
| `sleep_after_min` | Windows: the plugged-in standby timeout written back to the power plan outside working hours. |
| `check_interval_sec` | How often the app checks whether working hours started or ended. The icon can lag by up to this long at the boundary. |
| `disable_if_workstation_locked` | Windows: allow standby while the workstation is locked. Default `false`. |
| `sleep_timer_presets_min` | The minutes offered in the Sleep timer menu. |

The log goes to `keep_awake.log` and rotates daily.

## Run and build

Needs Python 3.14 and [uv](https://github.com/astral-sh/uv):

```bash
uv sync                                        # venv with all dependencies
uv run python keep_awake.py                    # run from source
uv run pytest tests                            # tests
uv run pyinstaller keep_awake.spec --noconfirm # build
```

The build goes to `dist/`: the folder `keep_awake/` with `keep_awake.exe` on Windows, `keep_awake`
on Linux, `KeepAwake.app` on macOS.

Windows gets a folder rather than a single exe. A onefile exe unpacks Python into `%TEMP%` and runs
it from there, which antivirus heuristics flag (Norton: `IDP.HELU.PSD11`). The version in the exe's
properties and in the .app comes from `pyproject.toml`, or from `KEEPAWAKE_VERSION`, which CI sets
from the tag.

On Linux, building PyGObject needs `libgirepository-2.0-dev libcairo2-dev pkg-config`, and the tray
needs `gir1.2-ayatanaappindicator3-0.1`. GNOME also needs the AppIndicator extension. Building the
executable also needs `gir1.2-girepository-3.0`: without it PyInstaller leaves out PyGObject's
overrides with only a warning, and the build fails at start. The Linux build needs GLib 2.80 or
newer (Ubuntu 24.04 and later).

### CI

`.github/workflows/build.yml` runs the tests on Windows, macOS and Linux for every push to `main`.
For a pull request, or when started by hand (Actions → build → Run workflow), it also builds the
four downloads (Windows, macOS on Apple silicon, Linux x86_64 and arm64), starts each once and
keeps them as the run's artifacts. A `v*` tag publishes them as a GitHub release with
`SHA256SUMS`.

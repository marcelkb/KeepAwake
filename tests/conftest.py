import os

# pystray picks its tray backend when it is imported. On Linux that is AppIndicator, which needs
# GTK, and the test runner has none. The tests never touch the real tray (they use a fake icon),
# so the dummy backend does; the build jobs start the real app on every OS.
os.environ.setdefault("PYSTRAY_BACKEND", "dummy")

"""Start with Windows: one entry under the person's own Run key. No administrator rights, nothing system-wide.

The entry is the only record of the choice, so the switch always shows what Windows will really do.
"""
import os
import sys

from . import config

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "PocketScribe"


class _Registry:
    def read(self) -> str | None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
                return winreg.QueryValueEx(k, NAME)[0]
        except FileNotFoundError:
            return None

    def write(self, value: str | None):
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            if value is not None:
                winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, value)
                return
            try:
                winreg.DeleteValue(k, NAME)
            except FileNotFoundError:
                pass


class _Memory:
    """Demo mode and tests: the switch works, and Windows is left alone."""
    value: str | None = None

    def read(self):
        return self.value

    def write(self, value):
        self.value = value


store = _Memory() if config.DEMO else _Registry()


def supported() -> bool:
    return config.DEMO or os.name == "nt"


def command() -> str:
    """conhost --headless gives the program a console nobody sees, so the tools it runs open no windows either."""
    python = config.ROOT / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        python = sys.executable
    return f'conhost.exe --headless "{python}" "{config.ROOT / "run.py"}" --no-browser --at-signin'


def is_on() -> bool:
    return supported() and store.read() is not None


def set_on(on: bool):
    store.write(command() if on else None)

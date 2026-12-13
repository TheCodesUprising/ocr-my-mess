"""Regression tests: the CLI must not depend on a working Tkinter.

Tkinter/ttkbootstrap are installed by default, but Tk is a fragile system
dependency. These tests run the CLI in a subprocess where ``tkinter`` is
missing or broken, and check that:

- the CLI still works;
- the GUI entry point fails with a clean, actionable message (no traceback).
"""
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

# Rich/Typer colorize their output. On CI (GitHub Actions) colors are forced
# even through a pipe, so escape sequences must be stripped before asserting.
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _plain(text: str) -> str:
    return _ANSI_RE.sub("", text)


def _run_with_blocked_tkinter(body: str, error: str = "ImportError") -> subprocess.CompletedProcess:
    """Run ``body`` in a subprocess where importing tkinter raises ``error``."""
    preamble = f"""
import importlib.abc
import sys


class _TkinterBlocker(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "tkinter" or fullname.startswith("tkinter."):
            raise {error}("tkinter intentionally broken by test")
        return None


sys.meta_path.insert(0, _TkinterBlocker())
"""
    return subprocess.run(
        [sys.executable, "-c", preamble + body],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_main_cli_help_works_without_tkinter():
    result = _run_with_blocked_tkinter(
        """
sys.argv = ["ocr-my-mess", "--help"]
from pdf_pipeline.main import main

try:
    main()
except SystemExit as exc:
    assert exc.code in (0, None), exc.code

assert "tkinter" not in sys.modules, "CLI imported tkinter"
assert "ttkbootstrap" not in sys.modules, "CLI imported ttkbootstrap"
print("CLI OK without tkinter")
"""
    )
    assert result.returncode == 0, result.stderr
    assert "CLI OK without tkinter" in result.stdout


def test_cli_module_imports_without_tkinter():
    result = _run_with_blocked_tkinter(
        """
from pdf_pipeline import cli

assert callable(cli.main)
assert "tkinter" not in sys.modules
assert "ttkbootstrap" not in sys.modules
print("pdf_pipeline.cli imported without tkinter")
"""
    )
    assert result.returncode == 0, result.stderr
    assert "pdf_pipeline.cli imported without tkinter" in result.stdout


def test_gui_entry_point_fails_gracefully_when_tkinter_missing():
    result = _run_with_blocked_tkinter(
        """
from pdf_pipeline.main import gui_main

try:
    gui_main()
except SystemExit as exc:
    assert exc.code == 1, exc.code
else:  # pragma: no cover - should not happen without tkinter
    raise AssertionError("gui_main() should exit when tkinter is missing")
"""
    )
    assert result.returncode == 0, result.stderr
    assert "could not be started" in result.stderr
    assert "Usage: ocr-my-mess" in _plain(result.stdout)


def test_gui_entry_point_fails_gracefully_when_tkinter_is_broken():
    """A broken Tk build (RuntimeError instead of ImportError) must not crash."""
    result = _run_with_blocked_tkinter(
        """
from pdf_pipeline.main import gui_main

try:
    gui_main()
except SystemExit as exc:
    assert exc.code == 1, exc.code
else:  # pragma: no cover
    raise AssertionError("gui_main() should exit when tkinter is broken")
""",
        error="RuntimeError",
    )
    assert result.returncode == 0, result.stderr
    assert "RuntimeError" in result.stderr
    assert "Usage: ocr-my-mess" in _plain(result.stdout)


def test_gui_runtime_failure_falls_back_to_cli_help():
    """Tk can import fine but fail at startup (e.g. no DISPLAY)."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
import types

fake_gui = types.ModuleType("pdf_pipeline.gui")


def _boom():
    raise RuntimeError("no display name and no $DISPLAY environment variable")


fake_gui.main = _boom
sys.modules["pdf_pipeline.gui"] = fake_gui

from pdf_pipeline.main import gui_main

try:
    gui_main()
except SystemExit as exc:
    assert exc.code == 1, exc.code
else:  # pragma: no cover
    raise AssertionError("gui_main() should exit when the GUI crashes")
""",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "could not be started" in result.stderr
    assert "no display name" in result.stderr
    assert "Usage: ocr-my-mess" in _plain(result.stdout)

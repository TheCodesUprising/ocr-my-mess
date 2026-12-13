"""
Main entry point for the ocr-my-mess application.

This script checks the command-line arguments to determine whether to launch
the Graphical User Interface (GUI) or the Command-Line Interface (CLI).

Tkinter and ttkbootstrap are installed by default, but Tk is a system
dependency that can be missing, outdated or broken (headless server, broken
``_tkinter`` build, no DISPLAY, invalid locale, ...). To keep the CLI usable
in those situations:

- ``pdf_pipeline.gui`` is imported lazily, so the CLI never touches Tkinter.
- Any failure while importing or starting the GUI is caught and reported with
  a short, actionable message instead of a raw traceback, then the CLI help
  is displayed.
"""

import os
import sys
import traceback

from pdf_pipeline import cli


def _format_gui_error(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _report_gui_failure(reason: str) -> None:
    """Explain why the GUI could not start and show the CLI help instead."""
    sys.stderr.write(
        "\nError: the graphical interface could not be started.\n"
        f"  Reason: {reason}\n"
        "\n"
        "The CLI does not need Tkinter and still works. Useful commands:\n"
        "  ocr-my-mess --help\n"
        "  ocr-my-mess run --input DIR --output FILE.pdf\n"
        "\n"
        "To repair the GUI:\n"
        "  - reinstall the Python dependencies: pip install --force-reinstall ocr-my-mess\n"
        "  - Debian/Ubuntu: sudo apt-get install python3-tk\n"
        "  - Fedora: sudo dnf install python3-tkinter\n"
        "  - macOS (Homebrew): brew install python-tk\n"
        "  - headless machines: run with --help or use a display/Xvfb\n"
        "\n"
        "Set OCR_MY_MESS_GUI_DEBUG=1 to print the full traceback.\n\n"
    )
    if _debug_enabled():
        traceback.print_exc()

    # Give the user something actionable to run right away.
    try:
        sys.argv = ["ocr-my-mess", "--help"]
        cli.main()
    except SystemExit:
        pass


def _debug_enabled() -> bool:
    return os.environ.get("OCR_MY_MESS_GUI_DEBUG", "").strip().lower() not in (
        "",
        "0",
        "false",
        "no",
    )


def gui_main() -> None:
    """Import and start the GUI, falling back gracefully if Tk is unusable."""
    try:
        from pdf_pipeline import gui
    except Exception as exc:  # ImportError, but also broken _tkinter builds
        _report_gui_failure(_format_gui_error(exc))
        raise SystemExit(1) from exc

    try:
        gui.main()
    except Exception as exc:  # TclError, display errors, broken Tk installs...
        _report_gui_failure(_format_gui_error(exc))
        raise SystemExit(1) from exc


def main():
    """
    Launch either the GUI or the CLI based on the presence of command-line arguments.
    """
    if len(sys.argv) > 1:
        # If there are arguments, run the CLI (no Tkinter import needed)
        cli.main()
    else:
        # If there are no arguments, run the GUI
        gui_main()


if __name__ == "__main__":
    main()

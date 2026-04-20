"""End-to-end build: icon → PyInstaller → Inno Setup installer.

Usage::

    python build.py            # full build
    python build.py --no-inno  # skip the installer step (exe only)

Requires:
- Python deps from requirements-dev.txt installed.
- Inno Setup 6 on PATH, or set ``ISCC`` env var to iscc.exe path.
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Force UTF-8 stdout so unicode arrows/checks render on cp1252 consoles.
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "LG Control"
EXE_NAME = "LG-Control"
VERSION = "2.0.0"


def _run(cmd: list[str], **kw) -> None:
    print("→", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True, **kw)


def step_icon() -> None:
    print("\n[1/3] Rendering bear icon\u2026")
    _run([sys.executable, str(ROOT / "tools" / "make_icon.py")])


def _rmtree_retry(p: Path, attempts: int = 5) -> None:
    """OneDrive / AV scanners sometimes keep handles briefly — retry."""
    import time
    for i in range(attempts):
        if not p.exists():
            return
        try:
            shutil.rmtree(p)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.7 * (i + 1))


def step_pyinstaller() -> None:
    print("\n[2/3] PyInstaller build\u2026")
    _rmtree_retry(BUILD)
    _rmtree_retry(DIST)

    ico = ASSETS / "bear.ico"
    if not ico.exists():
        raise SystemExit(f"Icon not found: {ico}")

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--name", EXE_NAME,
        "--icon", str(ico),
        "--add-data", f"{ASSETS};assets",
        # Trim obvious dead weight
        "--exclude-module", "tkinter.test",
        "--exclude-module", "test",
        "--exclude-module", "unittest",
        "--exclude-module", "pydoc_data",
        str(ROOT / "LG-Control.py"),
    ]
    _run(cmd)


def step_inno(skip: bool) -> None:
    if skip:
        print("\n[3/3] Skipping Inno Setup (--no-inno).")
        return
    print("\n[3/3] Inno Setup installer\u2026")
    iscc = os.environ.get("ISCC") or shutil.which("iscc") or _default_iscc()
    if not iscc or not Path(iscc).exists():
        print("! Inno Setup (iscc.exe) not found on PATH. Set ISCC=... or install from https://jrsoftware.org/isdl.php")
        print("  Skipping installer build. Exe is at:", DIST / EXE_NAME)
        return
    iss = ROOT / "installer" / "LG-Control.iss"
    _run([iscc, f"/DMyAppVersion={VERSION}", str(iss)])


def _default_iscc() -> str | None:
    for p in (
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ):
        if Path(p).exists():
            return p
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-inno", action="store_true",
                    help="Skip installer build (PyInstaller output only).")
    args = ap.parse_args()

    step_icon()
    step_pyinstaller()
    step_inno(args.no_inno)

    print("\n✓ Build complete.")
    print("  App folder :", DIST / EXE_NAME)
    print("  Installer  :", ROOT / "installer" / "Output")


if __name__ == "__main__":
    main()

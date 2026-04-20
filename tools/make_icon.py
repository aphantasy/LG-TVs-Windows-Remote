"""Render ``assets/bear.ico`` and ``assets/bear_256.png``.

Run once before building the installer::

    python tools/make_icon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lg_control.icons import write_icon  # noqa: E402


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    assets = root / "assets"
    ico = assets / "bear.ico"
    png = assets / "bear_256.png"
    write_icon(ico, png)
    print(f"wrote {ico}")
    print(f"wrote {png}")


if __name__ == "__main__":
    main()

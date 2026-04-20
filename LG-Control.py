"""Backwards-compatible launcher for the original single-file script.

The application has been refactored into the ``lg_control`` package. Running
this file is equivalent to ``python -m lg_control``.
"""

from lg_control.__main__ import main

if __name__ == "__main__":
    main()

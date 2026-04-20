"""Procedurally-drawn pixel-art bear holding a remote.

Renders a crisp 32x32 pixel grid, then scales up with NEAREST to preserve the
pixel aesthetic across all standard icon sizes.
"""

from __future__ import annotations

from pathlib import Path

try:  # Pillow is optional at runtime; required only for ``make_icon``.
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

_T = (0, 0, 0, 0)                  # transparent
_BODY_DARK = (82, 50, 27)          # darkest fur outline
_BODY = (107, 66, 38)              # main fur
_BODY_LIGHT = (138, 92, 58)        # highlight fur
_MUZZLE = (200, 152, 102)          # tan muzzle
_MUZZLE_SHADOW = (166, 115, 67)
_EYE = (20, 16, 14)                # dark eyes
_EYE_HILITE = (255, 255, 255)
_NOSE = (28, 22, 20)
_REMOTE_BODY = (44, 44, 46)        # dark gray (matches UI btn color)
_REMOTE_TOP = (58, 58, 60)         # slight highlight
_REMOTE_OUTLINE = (18, 18, 20)
_REMOTE_SCREEN = (180, 200, 215)   # small LCD window
_LG_RED = (204, 0, 51)             # LG red — power button on the remote
_LG_RED_HI = (255, 69, 98)

# 32x32 pixel grid. '.' = transparent; letters map to the palette below.
_KEY = {
    ".": _T,
    "D": _BODY_DARK,
    "B": _BODY,
    "L": _BODY_LIGHT,
    "M": _MUZZLE,
    "S": _MUZZLE_SHADOW,
    "E": _EYE,
    "W": _EYE_HILITE,
    "N": _NOSE,
    "R": _REMOTE_BODY,
    "T": _REMOTE_TOP,
    "O": _REMOTE_OUTLINE,
    "C": _REMOTE_SCREEN,
    "#": _LG_RED,
    "!": _LG_RED_HI,
}

# 32 rows x 32 cols. Drawn by hand.  A round-eared bear face with two paws
# cupping a small remote in the lower-center. LG red power dot on the remote.
_PIXELS: tuple[str, ...] = (
    "................................",
    "................................",
    "....DDD..............DDD........",
    "...DBBBD............DBBBD.......",
    "...DBLBD............DBLBD.......",
    "..DBBBBBDDDDDDDDDDDDBBBBBD......",
    "..DBLBBBBBBBBBBBBBBBBBBLBD......",
    ".DBBBBBBBBBBBBBBBBBBBBBBBBD.....",
    ".DBBBBBBLLLLBBBBLLLLBBBBBBD.....",
    ".DBBBBBBLLLLBBBBLLLLBBBBBBD.....",
    ".DBBBBEWEBBBBBBBBBBEWEBBBBD.....",
    ".DBBBBEEEBBBBBBBBBBEEEBBBBD.....",
    ".DBBBBBBBBMMMMMMMMBBBBBBBBD.....",
    ".DBBBBBBMMMMMMMMMMMMBBBBBBD.....",
    ".DBBBBBBMMMSSNNSSMMMBBBBBBD.....",
    "..DBBBBBMMMSNNNNSMMMBBBBBD......",
    "..DBBBBBBMMMSSSSMMMBBBBBBD......",
    "...DBBBBBBMMMMMMMMBBBBBBD.......",
    "....DBBBBBBBBBBBBBBBBBD.........",
    ".....DBBBBBBBBBBBBBBD...........",
    ".....DBBOOOOOOOOOOBBD...........",
    "....DBBBORRRRRRRROBBBD..........",
    "...DBBBBORTTTTTTROBBBBD.........",
    "...DBBBBORCCCCCCROBBBBD.........",
    "...DBBBBORRR##RRROBBBBD.........",
    "...DBBBBORRR!!RRROBBBBD.........",
    "...DBBBBORRRRRRRROBBBBD.........",
    "....DBBBORRRRRRRROBBBD..........",
    ".....DBBOOOOOOOOOOBBD...........",
    ".....DDBBBBBBBBBBBBDD...........",
    "......DDDDDDDDDDDDDD............",
    "................................",
)


def _base_image() -> "Image.Image":
    if Image is None:
        raise RuntimeError("Pillow is required to render the icon (pip install Pillow)")
    size = len(_PIXELS)
    assert all(len(row) == size for row in _PIXELS), "pixel grid must be square"
    img = Image.new("RGBA", (size, size), _T)
    px = img.load()
    for y, row in enumerate(_PIXELS):
        for x, ch in enumerate(row):
            px[x, y] = _KEY[ch]
    return img


def _scaled(img: "Image.Image", size: int) -> "Image.Image":
    return img.resize((size, size), Image.NEAREST)


def write_icon(ico_path: Path, png_path: Path | None = None) -> None:
    """Write a multi-size ``.ico`` and (optionally) a 256x256 PNG."""
    if Image is None:
        raise RuntimeError("Pillow is required (pip install Pillow)")
    base = _base_image()
    sizes = [16, 24, 32, 48, 64, 128, 256]
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    base_256 = _scaled(base, 256)
    base_256.save(
        ico_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
    )
    if png_path is not None:
        png_path.parent.mkdir(parents=True, exist_ok=True)
        base_256.save(png_path, format="PNG")

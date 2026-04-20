import pytest

from lg_control import icons

PIL = pytest.importorskip("PIL")


def test_pixel_grid_is_square():
    size = len(icons._PIXELS)
    assert size == 32
    assert all(len(row) == size for row in icons._PIXELS)


def test_every_glyph_has_a_color():
    used = {ch for row in icons._PIXELS for ch in row}
    missing = used - set(icons._KEY)
    assert not missing, f"pixel glyphs missing palette entry: {missing}"


def test_writes_ico_and_png(tmp_path):
    ico = tmp_path / "bear.ico"
    png = tmp_path / "bear.png"
    icons.write_icon(ico, png)
    assert ico.exists() and ico.stat().st_size > 0
    assert png.exists() and png.stat().st_size > 0

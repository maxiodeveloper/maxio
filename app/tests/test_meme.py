"""Meme captions (M10): layouts keep the picture and fit the text."""

from PIL import Image

from maxio.studio import meme


def _pic(w=1024, h=1024):
    return Image.new("RGB", (w, h), (30, 60, 90))


def _changed(a: Image.Image, b: Image.Image, box) -> bool:
    return a.crop(box).tobytes() != b.crop(box).tobytes()


def test_classic_writes_at_top_and_bottom_only():
    src = _pic()
    out = meme.caption(src, "When the candle closes green", "and you were short", "classic")
    assert out.size == src.size
    assert _changed(src, out, (0, 0, 1024, 320)) and _changed(src, out, (0, 704, 1024, 1024))
    assert not _changed(src, out, (0, 400, 1024, 620))  # the middle of the picture is untouched


def test_bar_adds_a_white_strip_above_the_picture():
    src = _pic()
    out = meme.caption(src, "Me explaining funding rates at dinner", layout="bar")
    assert out.width == 1024 and out.height > 1024
    bar = out.height - 1024
    assert out.getpixel((1020, 2)) == (255, 255, 255)
    assert out.crop((0, bar, 1024, out.height)).tobytes() == src.tobytes()


def test_subtitle_darkens_only_the_bottom():
    src = _pic()
    out = meme.caption(src, bottom="Still early.", layout="subtitle")
    assert not _changed(src, out, (0, 0, 1024, 700)) and _changed(src, out, (0, 900, 1024, 1024))


def test_no_text_returns_the_picture_and_long_text_still_fits():
    src = _pic(512, 512)
    assert meme.caption(src, "", "", "classic").tobytes() == src.tobytes()
    assert meme.caption(src, " ", layout="bar").size == (512, 512)
    long_text = "this caption keeps going and going because someone had a lot to say about gas fees " * 3
    out = meme.caption(src, long_text, long_text, "classic")
    assert out.size == (512, 512)
    assert set(meme.LAYOUTS) == {"classic", "bar", "subtitle"}

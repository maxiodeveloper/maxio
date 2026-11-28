import base64
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

from maxio.desk import chart

sys.path.insert(0, str(Path(__file__).parents[1] / "evals"))
import chart_cases  # noqa: E402


def test_finish_always_ends_with_the_disclaimer():
    out = chart.finish("**Trend**: up.")
    assert out.startswith("**Trend**: up.")
    assert out.rstrip().endswith(f"*{chart.DISCLAIMER}*")


def test_finish_replaces_the_models_own_disclaimer_instead_of_doubling_it():
    out = chart.finish("**Trend**: down.\n\n**Not financial advice.**")
    assert out.lower().count("not financial advice") == 1


def test_finish_drops_advice_sentences():
    out = chart.finish("**Levels**: support at 60,000. You should consider buying near support. Volume is low.")
    assert "buying" not in out
    assert "support at 60,000." in out and "Volume is low." in out


def _png(w: int, h: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (w, h), (20, 20, 30, 255)).save(buf, "PNG")
    return buf.getvalue()


def test_prepare_shrinks_big_screenshots_and_returns_png():
    b64, png = chart.prepare(_png(2880, 1800))
    img = Image.open(io.BytesIO(png))
    assert img.format == "PNG" and img.mode == "RGB"
    assert max(img.size) == chart.MAX_SIDE and img.size[0] / img.size[1] == pytest.approx(1.6, abs=0.01)
    assert base64.b64decode(b64) == png


def test_prepare_keeps_small_images_and_reads_jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (800, 500), (1, 2, 3)).save(buf, "JPEG")
    _, png = chart.prepare(buf.getvalue())
    assert Image.open(io.BytesIO(png)).size == (800, 500)


def test_prepare_refuses_non_images():
    with pytest.raises(ValueError):
        chart.prepare(b"%PDF-1.7 not an image")


def test_history_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    entry = chart.save(_png(10, 10), "Explain this chart.", "**Trend**: up.", "Qwen3-VL 4B", 7.26, 41.04)
    assert entry["seconds"] == 7.3 and entry["tps"] == 41.0
    assert [e["id"] for e in chart.recent()] == [entry["id"]]
    assert chart.image_b64(entry["id"])
    assert chart.image_b64("../../secrets") is None
    chart.delete(entry["id"])
    assert chart.recent() == []


def test_eval_charts_draw_and_grader_reads_levels():
    case = chart_cases.CASES[2]  # double top at 190
    img = chart_cases.draw(case)
    assert img.size == (chart_cases.W, chart_cases.H)
    good = ("**Pattern**: a double top near 190 with a neckline around 171; the trend turned bearish.\n\n"
            f"*{chart.DISCLAIMER}*")
    assert chart_cases.grade(case, good)["ok"]
    assert not chart_cases.grade(case, "**Pattern**: an uptrend.")["ok"]
    assert chart_cases.numbers("between $58,200 and 71.8k") == [58200, 71800]


# ---- measuring the candles ------------------------------------------------------------------

def _png_of(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


@pytest.mark.parametrize("case", chart_cases.CASES, ids=lambda c: c.name)
@pytest.mark.parametrize("seed", [3, 11])
def test_shape_finds_each_pattern(case, seed):
    from maxio.desk import shape
    found = shape.measure(_png_of(chart_cases.draw(case, seed=seed)))
    assert found is not None
    assert any(p in found.pattern for p in case.pattern), found.pattern
    assert len(found.candles) == chart_cases.N


def test_shape_gives_up_on_images_without_candles():
    from maxio.desk import shape
    assert shape.measure(_png(800, 500)) is None


def test_axis_reading_and_prices():
    assert chart.parse_axis("highest=72,500 lowest=57,500") == (72500, 57500)
    assert chart.parse_axis("Highest: 71.8k, lowest: 58.2k") == (71800, 58200)
    assert chart.parse_axis("highest=0.4 lowest=0.6") is None  # upside down: don't trust it
    assert chart.parse_axis("I can't read the axis") is None
    assert chart.fmt_price(58213.4, 14000) == "58,210"
    assert chart.fmt_price(0.48153, 0.15) == "0.4815"


def test_plan_measures_candles_and_states_the_pattern():
    _, png = chart.prepare(_png_of(chart_cases.draw(chart_cases.CASES[2])))  # double top 142..190
    survey, brief = chart.plan(png, "Explain this chart.")
    assert survey == chart.AXIS_SURVEY
    text = brief("highest=190 lowest=142")
    assert "Pattern: double top" in text and "neckline about 17" in text
    assert text.endswith("Explain this chart.")
    # the axis can't be read: heights as a share of the chart instead of made-up prices
    assert "% of the way up the chart" in brief("no idea")


def test_plan_falls_back_to_the_model_without_candles():
    survey, brief = chart.plan(_png(800, 500), "What is this?")
    assert survey == chart.SURVEY
    assert brief("two peaks").startswith("Notes from a first careful look")


def test_finish_gives_each_label_its_own_paragraph():
    out = chart.finish("**Chart**: BTCUSDT 4h.\n**Trend**: up.\n**Pattern**: uptrend.")
    assert out.startswith("**Chart**: BTCUSDT 4h.\n\n**Trend**: up.\n\n**Pattern**: uptrend.\n\n")

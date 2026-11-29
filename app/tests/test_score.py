from contextlib import contextmanager

from maxio.hardware import Gpu, Rig
from maxio.score import store
from maxio.score.bench import Measurements, run_all
from maxio.score.card import card_body, card_page
from maxio.score.scoring import REFERENCE, apps_for, score

# Owner's rig as measured on 2026-11-27 (RX 6650 XT, i5-12400, 32 GB).
OWNER = Measurements(cpu_single=75.8, cpu_multi=593.0, ram_gbps=23.0, ai_tg=50.0, ai_pp=305.0,
                     params_b=8.2, model="Qwen3 8B", device="AMD Radeon RX 6650 XT")


def reference_rig() -> Measurements:
    return Measurements(cpu_single=REFERENCE["cpu_single"], cpu_multi=REFERENCE["cpu_multi"],
                        ram_gbps=REFERENCE["ram"], ai_tg=REFERENCE["ai_tg"] / 8, ai_pp=REFERENCE["ai_pp"] / 8,
                        params_b=8, model="m")


def test_reference_rig_scores_1000():
    s = score(reference_rig())
    assert s.total == 1000
    assert s.parts == {"gpu_ai": 1000, "cpu": 1000, "memory": 1000}
    assert not s.partial


def test_owner_rig_lands_near_1800():
    assert 1700 <= score(OWNER).total <= 1900


def test_model_size_is_accounted_for():
    """A 4B model running twice as fast as an 8B one is the same GPU work."""
    big = score(Measurements(**{**OWNER.to_dict(), "ai_tg": 50, "ai_pp": 300, "params_b": 8}))
    small = score(Measurements(**{**OWNER.to_dict(), "ai_tg": 100, "ai_pp": 600, "params_b": 4}))
    assert big.total == small.total


def test_doubling_everything_doubles_the_score():
    m = reference_rig()
    fast = Measurements(cpu_single=m.cpu_single * 2, cpu_multi=m.cpu_multi * 2, ram_gbps=m.ram_gbps * 2,
                        ai_tg=m.ai_tg * 2, ai_pp=m.ai_pp * 2, params_b=8, model="m")
    assert score(fast).total == 2000


def test_partial_without_gpu():
    m = Measurements(**{**OWNER.to_dict(), "ai_tg": 0, "ai_pp": 0, "params_b": 0})
    s = score(m)
    assert s.partial and s.parts["gpu_ai"] is None and s.total > 0


def test_apps_list():
    names = {a.name: a.status for a in apps_for(7.98, OWNER)}
    assert names["PC Score"] == "ready" and names["Private AI"] == "ready"
    assert names["Trading desk"] == "ready" and names["Earn mode"] == "qualifies"
    no_gpu = {a.name: a.status for a in apps_for(4, Measurements())}
    assert no_gpu["Private AI"] == "setup" and no_gpu["Creative studio"] == "limited"
    # Only things that work today are "ready".
    assert [a.name for a in apps_for(7.98, OWNER) if a.status == "ready"] == [
        "PC Score", "Private AI", "Trading desk", "Creative studio", "On-chain guard"]


def test_run_all_without_gpu_engine_is_partial(monkeypatch):
    import maxio.score.bench as b
    monkeypatch.setattr(b, "cpu_single", lambda s: 10.0)
    monkeypatch.setattr(b, "cpu_multi", lambda s: 50.0)
    monkeypatch.setattr(b, "ram_bandwidth", lambda s: 5.0)

    @contextmanager
    def no_engine():
        yield None

    phases = []
    m = run_all(lambda p, f: phases.append(p), no_engine)
    assert m.cpu_single == 10.0 and not m.has_gpu and "Private AI" in m.gpu_note
    assert phases[-1] == "Done"


def test_store_and_card(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    rig = Rig(gpus=[Gpu("AMD Radeon RX 6650 XT", "AMD", 8573157376)], cpu_name="Intel Core i5-12400",
              cpu_cores=6, cpu_threads=12, ram_bytes=34 * 1024**3)
    entry = store.save(rig, OWNER, score(OWNER))
    assert store.get(entry["id"]) == entry == store.latest()
    assert entry["rig"]["vram_gb"] == 8
    html = card_body(entry)
    assert f"{entry['score']:,}" in html and "RX 6650 XT" in html and "50 tokens/s" in html
    assert card_page(entry, ":root{}").startswith("<!doctype html>")
    # A GPU name with markup must not break out of the card.
    entry["rig"]["gpu"] = "<script>x</script>"
    assert "<script>" not in card_body(entry)


def test_score_v2_shows_app_speeds_without_touching_the_total():
    from dataclasses import replace
    with_apps = replace(OWNER, video_fps=21.4, image_seconds=19.6, transcribe_x=9.2)
    assert score(with_apps).total == score(OWNER).total  # the total stays comparable with v1 and the leaderboard
    studio = next(a for a in apps_for(7.98, with_apps) if a.name == "Creative studio")
    assert studio.status == "ready" and "20 s" in studio.note and "9x" in studio.note and "21 frames/s" in studio.note
    small = next(a for a in apps_for(6, with_apps) if a.name == "Creative studio")
    assert small.status == "limited" and "8 GB" in small.note

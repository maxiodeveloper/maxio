import pytest


@pytest.fixture(autouse=True)
def _points_in_tmp(tmp_path, monkeypatch):
    """Tests must never write Maxio Points into the real data folder."""
    from maxio.points.ledger import LEDGER
    monkeypatch.setattr(LEDGER, "_path", tmp_path / "points.jsonl")

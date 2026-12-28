import json

from golazo.data import espn
from scripts import capture_live
from tests.conftest import FIXTURES
from tests.factory import BETTING_KEYS, BOOKMAKER, keys_at_every_depth, with_betting


def test_a_saved_summary_has_no_betting_keys(web, tmp_path, monkeypatch):
    raw = json.loads((FIXTURES / "summary_pre.json").read_text())
    # Among the parts that are kept, and not only beside them.
    assert "header" in capture_live.KEPT and "odds" in raw["header"]["competitions"][0]
    web.add("eng.1/summary?event=401879191", json.dumps(with_betting(raw)).encode())
    fetched = espn.summary("eng.1", "401879191")
    monkeypatch.setattr(capture_live, "FIXTURES", tmp_path)
    capture_live.save("eng.1", "401879191", "saved")
    saved = (tmp_path / "saved.json").read_bytes()
    assert BETTING_KEYS.isdisjoint(keys_at_every_depth(json.loads(saved)))
    assert BOOKMAKER.encode() not in saved
    # What is left is still all that the parser reads.
    web.add("eng.1/summary?event=401879191", saved)
    assert espn.summary("eng.1", "401879191") == fetched

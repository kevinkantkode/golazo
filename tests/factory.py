from dataclasses import replace
from datetime import UTC, datetime

from golazo.data.espn import Player, Side, Summary


def make_player(name: str, **overrides) -> Player:
    base = Player(
        athlete_id=name.lower().replace(" ", "-"), name=name, starter=True, position="CM",
        on_minute=None, off_minute=None, shots=0, shots_on_target=0, goals=0, assists=0,
        yellow=False, red=False,
    )
    return replace(base, **overrides)


def make_side(team_id: str, name: str, players=(), **overrides) -> Side:
    base = Side(team_id=team_id, name=name, formation="4-3-3", goals=0, players=tuple(players), totals={})
    return replace(base, **overrides)


def eleven(prefix: str) -> tuple[Player, ...]:
    return tuple(make_player(f"{prefix}{n}") for n in range(1, 12))


def make_summary(**overrides) -> Summary:
    base = Summary(
        event_id="1", league="eng.1", kickoff=datetime(2026, 12, 30, 19, 30, tzinfo=UTC),
        venue="Ground", state="pre", status="STATUS_SCHEDULED", clock=None,
        home=make_side("10", "Home", eleven("H")), away=make_side("20", "Away", eleven("A")),
        events=(), plays=(), recent={},
    )
    return replace(base, **overrides)

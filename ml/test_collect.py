from types import SimpleNamespace

import pytest

from . import collect as cf
from .audit import (
    PARTS,
    TEST,
    VALIDATION,
    WEEK,
    audit,
    check_extension,
    period,
    summarize,
)


def submission(sid, handle="Ada"):
    return {
        "id": sid,
        "creationTimeSeconds": cf.START + sid,
        "verdict": "OK",
        "problem": {
            "contestId": 42,
            "index": "A",
            "type": "PROGRAMMING",
            "rating": 2100,
        },
        "author": {"members": [{"handle": handle}], "participantType": "PRACTICE"},
    }


def test_solo_only():
    row = submission(1)
    assert cf.compact(row, "ada") == [1, cf.START + 1, 42, "A", "OK", "PRACTICE"]
    assert cf.compact(row, "bob") is None
    row["author"]["members"].append({"handle": "bob"})
    assert cf.compact(row, "ada") is None


def test_resume_and_deduplicate(monkeypatch, tmp_path):
    monkeypatch.setattr(cf, "PAGE", 2)
    calls = []

    def get(method, **params):
        calls.append((method, params.get("from")))
        if len(calls) == 2:
            raise RuntimeError("offline")
        if method == "user.rating":
            return [
                {
                    "contestId": 42,
                    "newRating": 1200,
                    "ratingUpdateTimeSeconds": cf.START + i,
                }
                for i in (0, 4)
            ]
        return [submission(i) for i in {1: [4, 3], 3: [3, 2], 5: [1]}[params["from"]]]

    args = SimpleNamespace(get=get), tmp_path, "ada", cf.START + 3
    with pytest.raises(RuntimeError, match="offline"):
        cf.history(*args)
    cf.history(*args)
    cf.history(*args)
    assert calls == [
        ("user.status", 1),
        ("user.status", 3),
        ("user.status", 3),
        ("user.status", 5),
        ("user.rating", None),
    ]
    assert [r[0] for r in cf.read(tmp_path / "submissions.gz")] == [1, 2, 3]
    assert cf.read(tmp_path / "ratings.gz") == [[cf.START, 1200, 42]]


def test_pacing_across_restarts_and_429(tmp_path, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(
        cf,
        "time",
        SimpleNamespace(
            time=lambda: clock[0],
            monotonic=lambda: clock[0],
            sleep=lambda s: clock.__setitem__(0, clock[0] + s),
        ),
    )
    starts = []

    def get(url, params):
        starts.append(clock[0])
        if len(starts) == 1:
            return SimpleNamespace(status_code=429, headers={"retry-after": "12"})
        return SimpleNamespace(
            status_code=200, json=lambda: {"status": "OK", "result": []}
        )

    for _ in range(2):
        assert cf.Client(SimpleNamespace(get=get), tmp_path).get("user.status") == []
    assert starts == pytest.approx([100, 112, 114.05])


def test_replacement_and_cache(tmp_path, capsys):
    cf.put(
        tmp_path / "roster.gz",
        {"pools": [[["gone", 800, 1], ["ada", 900, 1]]], "cutoff": cf.START + WEEK + 1},
    )

    def get(method, handle, **params):
        if handle == "gone":
            raise cf.MissingHandle
        return [submission(1)] if method == "user.status" else []

    cf.collect(SimpleNamespace(get=get, requests=3), tmp_path, 1)
    cf.collect(SimpleNamespace(requests=0), tmp_path, 1)
    audit(tmp_path, 1)
    report = capsys.readouterr().out
    assert "1 unavailable" in report and "ada" not in report
    assert "| Total | 1 | 1 | 1 | 1 | 1 |" in report


def test_seven_day_window():
    def row(i, delta, contest, verdict="OK"):
        return [i, cf.START + delta, contest, "A", verdict, "PRACTICE"]

    rows = [
        row(1, -1, 1, "WRONG_ANSWER"),
        row(2, 0, 1),
        row(3, 0, 2, "WRONG_ANSWER"),
        row(4, 0, 3, "WRONG_ANSWER"),
        row(5, 0, 4, "TESTING"),
        row(6, 1, 5),
        row(7, 2, 6),
        row(8, WEEK, 2),
        row(9, WEEK + 1, 3),
    ]
    c = summarize(rows, [[cf.START, 900, 42]], cf.START + WEEK + 1)
    assert (c["earlier"], c["immature"], c["pending"]) == (1, 1, 1)
    assert (c["eligible"], c["first_ok"], c["solved"], c["no_prior_rating"]) == (
        3,
        1,
        2,
        2,
    )
    with pytest.raises(ValueError, match="Duplicate"):
        summarize(rows + rows, [], cf.START + WEEK + 1)


def test_sampling_uses_latest_selected_pre_2025_rating(tmp_path):
    for contest, data in zip(
        cf.CONTESTS,
        [
            [["ada", cf.START - 10, 950], ["bob", cf.START, 1200]],
            [["Ada", cf.START - 1, 1400]],
            [["ada", cf.START + 5, 1600]],
        ],
        strict=True,
    ):
        cf.put(tmp_path / f"contest-{contest}.gz", data)
    sample = cf.roster(None, tmp_path)
    assert sample["pools"] == [[], [], [], [["Ada", 1400, cf.START - 1]], []]
    assert cf.roster(None, tmp_path) == sample


def test_denied_access_stops_collection(tmp_path):
    api = cf.Client(
        SimpleNamespace(get=lambda *a, **kw: SimpleNamespace(status_code=403)), tmp_path
    )
    with pytest.raises(RuntimeError, match="denied"):
        api.get("user.status")
    assert api.requests == 1


@pytest.mark.parametrize(
    "boundary,before,after",
    [(VALIDATION, "train", "validation"), (TEST, "validation", "test")],
)
def test_split_boundaries(boundary, before, after):
    assert period(boundary - WEEK - 1) == before
    assert period(boundary - WEEK) == "gap"
    assert period(boundary - 1) == "gap"
    assert period(boundary) == after


def test_gap_applies_even_to_immediate_success():
    times = [VALIDATION - WEEK, VALIDATION, VALIDATION + 1, TEST - WEEK, TEST]
    rows = [[i, t, i, "B", "OK", "PRACTICE"] for i, t in enumerate(times)]
    counts = summarize(rows, [], TEST + WEEK)
    assert counts["validation"] == 2 and counts["validation_users"] == 1
    assert counts["gap"] == 2 and counts["test"] == 1
    assert sum(counts[k] for k in PARTS) == counts["eligible"] == 5


def test_extension_freezes_membership_and_cutoff():
    pilot = {"users": [["0-00000", 900, 1]], "cutoff": 42}
    larger = {"users": [*pilot["users"], ["1-00000", 1050, 1]], "cutoff": 42}
    check_extension(larger, pilot, 1)
    with pytest.raises(ValueError, match="cutoff"):
        check_extension({**larger, "cutoff": 43}, pilot, 1)
    with pytest.raises(ValueError, match="sample"):
        check_extension({**larger, "users": larger["users"][::-1]}, pilot, 1)

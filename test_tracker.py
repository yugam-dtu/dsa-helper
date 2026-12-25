from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

import leetcode
import worker
from database import User, engine, get_db
from main import app

ago = datetime.now(UTC) - timedelta(days=10)
row = {
    "title": "Two Sum",
    "titleSlug": "two-sum",
    "timestamp": str(int(ago.timestamp())),
}
manual = {
    "slug": "two-sum",
    "solved_at": ago.isoformat(),
    "topic": "Arrays",
    "needed_hint": True,
}


@pytest.fixture
def client(monkeypatch):
    mock(monkeypatch, {"submission": []})
    # Each request commits a savepoint inside one disposable transaction.
    with engine.connect() as conn:
        outer = conn.begin()
        factory = sessionmaker(
            conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )

        def db():
            with factory() as session:
                yield session

        app.dependency_overrides[get_db] = db
        monkeypatch.setattr(worker, "Session", factory)
        try:
            with TestClient(app) as c:
                yield c
        finally:
            app.dependency_overrides.clear()
            outer.rollback()


def register(c):
    data = {
        "login": uuid4().hex,
        "password": "only-for-testing",
        "leetcode": "Public_User",
    }
    r = c.post("/signup", json=data)
    assert r.status_code == 201, r.text
    c.headers["Authorization"] = "Bearer " + r.json()["access_token"]
    return data


def mock(monkeypatch, body, code=200):
    def get(url, **kw):
        if url.endswith("/solved"):
            return httpx2.Response(
                200,
                json={
                    "solvedProblem": 7,
                    "easySolved": 3,
                    "mediumSolved": 3,
                    "hardSolved": 1,
                },
            )
        if url.endswith("/skill"):
            return httpx2.Response(
                200,
                json={
                    "fundamental": [
                        {"tagName": "Array", "tagSlug": "array", "problemsSolved": 5},
                        {"tagName": "Stack", "tagSlug": "stack", "problemsSolved": 1},
                    ],
                    "intermediate": [],
                    "advanced": [],
                },
            )
        if "/calendar?year=" in url:
            return httpx2.Response(200, json={"submissionCalendar": "{}"})
        assert url.endswith("/acSubmission?limit=20")
        return httpx2.Response(code, json=body)

    monkeypatch.setattr(leetcode.httpx2, "get", get)


def test_auth(client):
    assert client.get("/practice").status_code == 401
    data = register(client)
    assert "password" not in client.get("/me").text
    assert client.post("/signup", json=data).status_code == 409
    assert client.put("/me/leetcode", json={"leetcode": "../bad"}).status_code == 422
    assert (
        client.put("/me/leetcode", json={"leetcode": "new-name"}).json()["leetcode"]
        == "new-name"
    )
    data.pop("leetcode")
    assert client.post("/login", json=data).status_code == 200
    assert (
        client.post("/login", json=dict(data, password="wrongpassword")).status_code
        == 401
    )
    assert "short" not in client.post("/login", json=dict(data, password="short")).text
    client.headers["Authorization"] = "Bearer invalid"
    assert client.get("/me").status_code == 401


def test_manual_and_review(client):
    register(client)
    assert client.post("/problems", json=manual).status_code == 201
    assert client.post("/problems", json=manual).status_code == 409
    assert (
        client.post("/problems", json=dict(manual, solved_at="2030-01-01")).status_code
        == 422
    )
    r = client.get("/practice").json()
    assert r["due_now"] == ["two-sum"]
    assert r["weak_topics"] == [{"topic": "arrays", "hints": 1, "rated": 1}]
    path = "/problems/two-sum"
    assert client.patch(path, json={"topic": "Hash Table"}).json()["needed_hint"]
    for stage in [1, 2, 3, 4, 4]:
        assert (
            client.post(path + "/review", json={"needed_hint": False}).json()["stage"]
            == stage
        )
    assert not client.get("/practice").json()["weak_topics"]
    assert (
        client.post(path + "/review", json={"needed_hint": True}).json()["stage"] == 0
    )
    assert not client.get("/practice").json()["due_now"]
    register(client)
    assert client.get("/practice").json()["problems"] == []
    assert client.patch(path, json={"topic": None}).status_code == 404
    assert client.post(path + "/review", json={"needed_hint": True}).status_code == 404


def test_replay(client, monkeypatch):
    register(client)
    client.post("/problems", json=manual)
    client.post("/problems/two-sum/review", json={"needed_hint": True})
    later = dict(row, timestamp=int(ago.timestamp()) + 100)
    mock(
        monkeypatch,
        {
            "submission": [later, row]
            + [dict(row, titleSlug=f"slug-{i}") for i in range(22)]
        },
    )
    r = client.post("/sync").json()
    assert (r["added"], r["received"]) == (18, 20)
    before = client.get("/practice").json()
    assert client.post("/sync").json()["added"] == 0
    after = client.get("/practice").json()
    assert after["insights"].pop("updated") >= before["insights"].pop("updated")
    assert after == before
    p = before["problems"][-1]
    assert p["topic"] == "arrays" and p["needed_hint"]
    assert int(datetime.fromisoformat(p["solved_at"]).timestamp()) == later["timestamp"]
    assert before["weak_topics"][0]["rated"] == 1


@pytest.mark.parametrize(
    "code,body,expected",
    [
        (200, {"errors": [{"message": "That user does not exist."}]}, 404),
        (200, {"error": "private profile"}, 403),
        (403, {}, 403),
        (429, {}, 429),
        (500, {}, 503),
        (200, {"submission": [row, {}]}, 502),
        (200, {}, 502),
    ],
)
def test_failure(client, monkeypatch, code, body, expected):
    register(client)
    client.post("/problems", json=manual)
    before = client.get("/practice").json()
    mock(monkeypatch, body, code)
    assert client.post("/sync").status_code == expected
    assert client.get("/practice").json() == before
    if code == 429:
        mock(monkeypatch, {"submission": [row]})
        assert client.post("/sync").status_code == 429


def test_empty_and_timeout(client, monkeypatch):
    register(client)

    def get(url, **kwargs):
        return httpx2.Response(
            200,
            json={"submission": []} if "/acSubmission" in url else {"solvedProblem": 0},
        )

    monkeypatch.setattr(leetcode.httpx2, "get", get)
    assert client.post("/sync").json()["received"] == 0

    def timeout(*a, **kw):
        raise httpx2.ReadTimeout("timeout")

    monkeypatch.setattr(leetcode.httpx2, "get", timeout)
    assert client.post("/sync").status_code == 503


def test_worker(client, monkeypatch):
    import codeforces

    data = register(client)
    calls = []

    def fake_fetch(db, handle):
        calls.append(handle)
        return []

    monkeypatch.setattr(codeforces, "fetch", fake_fetch)
    monkeypatch.setattr(codeforces, "CACHE_AGE", timedelta(0))
    assert (
        client.put("/me/codeforces", json={"handle": "worker_test"}).status_code == 200
    )
    # Only expose this test's user to the worker, never other accounts.
    from sqlalchemy import event

    with worker.Session() as db:
        user_id = db.scalar(worker.select(User.id).where(User.login == data["login"]))

    @event.listens_for(worker.Session, "do_orm_execute")
    def scope(state):
        if (
            state.is_select
            and state.statement.column_descriptions[0].get("entity") is User
        ):
            state.statement = state.statement.where(User.id == user_id)

    mock(monkeypatch, {"submission": [row]})
    worker.tick()
    assert client.get("/practice").json()["due_now"] == ["two-sum"]
    mock(monkeypatch, {}, 500)
    worker.tick()
    assert "1 new" in client.get("/me").json()["status"]
    assert calls == ["worker_test", "worker_test"]


def test_bad_handle(client, monkeypatch):
    register(client)

    def missing(*args, **kwargs):
        return httpx2.Response(
            200, json={"errors": [{"message": "That user does not exist."}]}
        )

    monkeypatch.setattr(leetcode.httpx2, "get", missing)
    response = client.post(
        "/signup",
        json={
            "login": "bad_handle",
            "password": "only-for-testing",
            "leetcode": "absent",
        },
    )
    assert response.status_code == 404 and "does not exist" in response.text
    assert client.put("/me/leetcode", json={"leetcode": "absent"}).status_code == 404
    assert client.get("/me").json()["leetcode"] == "Public_User"


def test_personal_plan(client, monkeypatch):
    register(client)
    client.post("/problems", json=manual)
    assert client.post("/sync").status_code == 200
    stats = client.get("/practice").json()["insights"]
    assert stats["solved"]["solvedProblem"] == 7
    assert stats["groups"]["fundamental"]["total"] == 6
    assert stats["groups"]["fundamental"]["covered"] == 2
    assert [p["title"] for p in stats["plan"]] == [
        "Retry Two Sum",
        "Practice arrays",
        "Try Stack",
    ]

    def offline(username):
        raise leetcode.SyncError(503, "Unavailable")

    monkeypatch.setattr(leetcode, "profile_stats", offline)
    assert "unchanged" in client.post("/sync").json()["message"]
    assert client.get("/practice").json()["insights"] == stats


def test_current_streak():
    from practice import activity

    today = datetime(2026, 1, 2, tzinfo=UTC).date()
    days = ["2025-12-29", "2025-12-31", "2026-01-01"]
    assert activity(days, today)["current"] == 2
    assert activity(days + ["2026-01-02"], today)["current"] == 3
    assert activity(days[:-1], today)["current"] == 0
    assert len(activity([], today)["week"]) == 7


def test_demo_throttle(client, monkeypatch):
    import main

    monkeypatch.setenv("PUBLIC_DEMO", "1")
    monkeypatch.setattr(main, "requests_by_ip", {})
    for _ in range(4):
        assert client.post("/signup", json={}).status_code == 422
    assert client.post("/signup", json={}).status_code == 429
    assert client.get("/health").status_code == 200


def test_embedded_worker(monkeypatch):
    from threading import Event

    ran = Event()
    monkeypatch.setenv("EMBED_WORKER", "1")
    monkeypatch.setattr(worker, "tick", ran.set)
    with TestClient(app) as c:
        assert ran.wait(3)
        assert c.get("/health").status_code == 200


def test_cf_link_and_cache(client, monkeypatch):
    import codeforces

    path = "/me/codeforces"
    assert client.put(path, json={"handle": "student"}).status_code == 401
    register(client)
    assert client.get("/me").json()["codeforces"] is None
    assert client.put(path, json={"handle": "../bad"}).status_code == 422
    raw = {
        "id": 10,
        "problem": {"contestId": 20, "index": "B", "tags": ["dp"]},
        "creationTimeSeconds": int(ago.timestamp()),
        "verdict": "OK",
        "author": {"private": "omitted"},
    }
    calls = []
    waits = []
    original = httpx2.get

    def get(url, **kwargs):
        if url != codeforces.URL:
            return original(url, **kwargs)
        calls.append(kwargs["params"])
        return httpx2.Response(
            200,
            json={
                "status": "OK",
                "result": [
                    raw,
                    raw,
                    dict(raw, id=11),
                    dict(raw, id=12, verdict="WRONG_ANSWER"),
                    dict(raw, id=13, problem={"contestId": 21, "index": "B"}),
                ],
            },
        )

    monkeypatch.setattr(codeforces.httpx2, "get", get)
    monkeypatch.setattr(codeforces.time, "sleep", waits.append)
    result = client.put(path, json={"handle": "student"}).json()["codeforces"]
    assert result["submissions"] == 4 and result["solved"] == 2
    assert "rows" not in result
    assert client.post("/sync").json()["codeforces"] == result
    assert client.get("/practice").json()["problems"] == []
    assert calls == [{"handle": "student", "from": 1, "count": 100}]
    assert waits == [2]

    def missing(*args, **kwargs):
        return httpx2.Response(
            400, json={"status": "FAILED", "comment": "handle: User not found"}
        )

    monkeypatch.setattr(codeforces.httpx2, "get", missing)
    assert client.put(path, json={"handle": "missing"}).status_code == 404
    assert client.get("/me").json()["codeforces"] == result
    assert waits == [2, 2]
    assert client.put(path, json={"handle": None}).json()["codeforces"] is None


def test_cf_provider_isolation(client, monkeypatch):
    import codeforces

    register(client)
    calls = []

    def fetch(db, handle):
        calls.append(handle)
        if len(calls) == 2:
            raise codeforces.CodeforcesError(503, "Offline")
        return []

    monkeypatch.setattr(codeforces, "fetch", fetch)
    monkeypatch.setattr(codeforces, "CACHE_AGE", timedelta(0))
    linked = client.put("/me/codeforces", json={"handle": "tester"}).json()[
        "codeforces"
    ]
    mock(monkeypatch, {"submission": [row]})
    r = client.post("/sync").json()
    assert r["added"] == 1 and r["codeforces"]["error"] == "Offline"
    assert r["codeforces"]["synced_at"] == linked["synced_at"]
    mock(monkeypatch, {}, 500)
    assert client.post("/sync").status_code == 503
    assert len(calls) == 3
    assert client.get("/me").json()["codeforces"]["error"] is None
    register(client)
    assert client.get("/me").json()["codeforces"] is None


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (429, {}, 429),
        (403, {}, 403),
        (500, {}, 503),
        (200, {"status": "OK", "result": [{}]}, 502),
        (400, {"status": "FAILED", "comment": "Call limit exceeded"}, 429),
    ],
)
def test_cf_bad_responses(status, body, expected):
    import codeforces

    with pytest.raises(codeforces.CodeforcesError) as exc:
        codeforces.parse(httpx2.Response(status, json=body))
    assert exc.value.code == expected


def test_cf_concurrent_request_is_rejected(client):
    from sqlalchemy import text

    import codeforces

    register(client)
    with engine.begin() as conn:
        conn.execute(
            text("SELECT pg_advisory_xact_lock(:key)"), {"key": codeforces.REQUEST_LOCK}
        )
        r = client.put("/me/codeforces", json={"handle": "busy"})
        assert r.status_code == 429 and "busy" in r.text
    assert client.get("/me").json()["codeforces"] is None


def test_student_plan_and_deletion(client):
    assert client.post("/preview", json={"leetcode": "demo"}).json()["topics"] == [
        "Stack",
        "Array",
    ]
    assert client.get("/recommendations").status_code == 401
    data = register(client)
    assert client.post("/pilot/comment", json={"message": "test"}).status_code == 403
    assert client.post("/pilot").json()["joined"]
    assert client.post("/pilot/comment", json={"message": "test"}).status_code == 200
    picks = client.get("/recommendations").json()["problems"]
    assert len(picks) == 5 and all(p["probability"] is None for p in picks)
    for p, r in zip(
        picks, ["solved", "needed_hint", "too_easy", "too_hard"], strict=False
    ):
        body = {"result": r, "problem": p["id"]}
        assert client.post("/feedback", json=body).status_code == 200
        assert client.post("/feedback", json=body).status_code == 409
    assert len(client.get("/practice").json()["problems"]) == 2
    assert (
        client.request("DELETE", "/me", json={"password": "wrong"}).status_code == 403
    )
    assert (
        client.request("DELETE", "/me", json={"password": data["password"]}).status_code
        == 200
    )
    assert client.get("/me").status_code == 401


def test_cf_picks(client, monkeypatch):
    import codeforces
    import recommend

    register(client)
    monkeypatch.setattr(codeforces, "fetch", lambda *_: [])
    assert client.put("/me/codeforces", json={"handle": "demo"}).status_code == 200
    catalog = [
        {
            "contestId": i,
            "index": "A",
            "tags": ["dp"],
            "name": str(i),
            "rating": 1000,
            "type": "PROGRAMMING",
        }
        for i in range(1, 10)
    ]
    monkeypatch.setattr(
        codeforces,
        "history_and_catalog",
        lambda *_: ([], [[1, 1000, 1]], {(1, "A")}, catalog),
    )
    monkeypatch.setattr(recommend, "predict", lambda *_: 0.6)
    response = client.get("/recommendations").json()
    assert response["topic"] == "dp"
    assert len(response["problems"]) == 5
    assert all(
        p["probability"] == 0.6 and p["id"] != "cf:1:A" for p in response["problems"]
    )
    assert (
        client.post(
            "/feedback", json={"problem": "cf:2:A", "result": "solved"}
        ).status_code
        == 200
    )
    assert client.get("/recommendations").json()["problems"][0]["id"] == "cf:3:A"
    assert not client.get("/practice").json()["problems"]
    client.put("/me/codeforces", json={"handle": None})
    assert not client.get("/practice").json()["ratings"]


def test_no_forced_probability(monkeypatch):
    from types import SimpleNamespace

    import recommend

    monkeypatch.setattr(recommend, "predict", lambda *_: 0.99)
    pool = recommend.shortlist(
        [],
        [[1, 1000, 1]],
        set(),
        [
            {
                "contestId": 1,
                "index": "A",
                "tags": ["dp"],
                "name": "X",
                "rating": 1000,
                "type": "PROGRAMMING",
            }
        ],
        100,
    )
    assert pool[0][0]
    result = recommend.plan(
        SimpleNamespace(pilot=None, codeforces="a"),
        [{"id": "cf:1:A", "topic": "dp", "probability": None}],
    )
    assert not result["problems"] and result["alternatives"]


def test_return_and_pilot_limit(client):
    account = register(client)
    get_session = app.dependency_overrides[get_db]
    from sqlalchemy import select

    sessions = get_session()
    db = next(sessions)
    try:
        user = db.scalar(select(User).where(User.login == account["login"]))
        user.joined_at = datetime.now(UTC) - timedelta(days=6)
        for _ in range(10):
            db.add(
                User(
                    login=uuid4().hex,
                    password_hash="unused",
                    leetcode="demo",
                    next_sync=datetime.now(UTC),
                    pilot={"joined": True},
                )
            )
        db.commit()
        assert client.post("/pilot").status_code == 409
        client.get("/practice")
        db.refresh(user)
        assert not user.returned_day7
        user.joined_at = datetime.now(UTC) - timedelta(days=7)
        db.commit()
        client.get("/practice")
        db.refresh(user)
        assert user.returned_day7
    finally:
        sessions.close()


def test_preview_and_first_suggestion_agree(client):
    assert (
        client.post("/preview", json={"leetcode": "Public_User"}).json()["topics"][0]
        == "Stack"
    )
    register(client)
    picks = client.get("/recommendations").json()
    assert picks["topic"] == "stack"
    assert "solved 1 in Stack" in picks["problems"][0]["reason"]


def test_independent_practice_lists(client, monkeypatch):
    import codeforces

    register(client)
    cf = "/recommendations?source=codeforces"
    lc = "/recommendations?source=leetcode"
    assert client.get(cf).status_code == 409
    initial = client.get(lc).json()
    assert initial["source"] == "leetcode"
    monkeypatch.setattr(codeforces, "fetch", lambda *_: [])
    client.put("/me/codeforces", json={"handle": "demo"})

    def offline(*_):
        raise codeforces.CodeforcesError(503, "offline")

    monkeypatch.setattr(codeforces, "history_and_catalog", offline)
    assert client.get(cf).status_code == 503
    assert client.get(lc).json() == initial
    assert client.get("/recommendations?source=unknown").status_code == 422


def test_distinct_open_problems():
    from recommend import topic_stats

    rows = [[i, i, 42, "A", "WRONG_ANSWER", "PRACTICE"] for i in range(10)]
    catalog = [{"contestId": 42, "index": "A", "tags": ["dp"]}]
    totals, open_count = topic_stats(rows, catalog)
    assert totals["dp"] == open_count["dp"] == 1
    rows.append([11, 11, 42, "A", "OK", "PRACTICE"])
    assert topic_stats(rows, catalog)[1]["dp"] == 0


def test_sheet_marks_and_ten(client):
    import recommend

    assert len(recommend.CP_IDS) == 372
    assert sum(k.startswith("az:practice:") for k in recommend.SHEETS) == 453
    register(client)

    def mark(value, item="az:practice:37"):
        return client.put("/practice/sheet", json={"item": item, "done": value})

    assert mark(True, "bogus").status_code == 404
    path = "/recommendations?limit=10&source=leetcode"
    picks = lambda: [p["id"] for p in client.get(path).json()["problems"]]
    assert len(set(picks())) == 10 and "lc:two-sum" in picks()
    assert mark(True).status_code == 200
    assert mark(True).json()["sheet"] == ["az:practice:37"]
    assert "lc:two-sum" not in picks()
    assert mark(False).json()["sheet"] == []
    assert "lc:two-sum" in picks()
    assert client.get("/recommendations?limit=11").status_code == 422
    mark(True)
    register(client)
    assert client.get("/practice").json()["sheet"] == []


def test_cp_sheet_history(monkeypatch):
    from types import SimpleNamespace
    import codeforces

    user = SimpleNamespace(codeforces=None, cf_snapshot=None)
    rows = [{"verdict": "OK", "problem": {"contestId": 1862, "index": "B"}}]
    monkeypatch.setattr(codeforces, "fetch", lambda *args: rows)
    codeforces.refresh(None, user, "first")
    assert user.cf_snapshot["completed"] == ["cf:1862:B"]
    rows.clear()
    user.cf_snapshot["synced_at"] = ago.isoformat()
    codeforces.refresh(None, user, "first")
    assert user.cf_snapshot["completed"] == ["cf:1862:B"]
    codeforces.refresh(None, user, "other")
    assert not user.cf_snapshot["completed"]


def test_one_accept_cannot_complete_multiple_sheet_variants():
    import recommend

    matches = [key for key in recommend.SHEETS.values() if key.startswith("lc:")]
    assert len(matches) == len(set(matches)) == 274


def test_calendar_excludes_lessons_and_honors_undo(client):
    import recommend

    register(client)

    def mark(item, done):
        assert (
            client.put("/practice/sheet", json={"item": item, "done": done}).status_code
            == 200
        )

    mark(next(k for k in recommend.SHEETS if k.startswith("az:learning:")), True)
    mark("az:practice:37", True)
    mark("az:practice:37", True)
    assert client.get("/practice").json()["solve_dates"] == {
        "lc:two-sum": datetime.now(UTC).date().isoformat()
    }
    mark("az:practice:37", False)
    assert not client.get("/practice").json()["solve_dates"]


def test_cf_calendar_dates():
    import codeforces

    today = datetime.now(UTC)
    dates = codeforces.solve_dates(
        {},
        [
            (1, "A", today.timestamp(), "OK"),
            (1, "A", ago.timestamp(), "OK"),
            (1, "B", today.timestamp(), "WRONG_ANSWER"),
            (2, "A", (today - timedelta(days=365)).timestamp(), "OK"),
        ],
    )
    assert dates == {"cf:1:A": today.date().isoformat()}


def test_calendar_counts_are_not_solves(client, monkeypatch):
    register(client)
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    original = leetcode.read
    years = []

    def read(path):
        if "/calendar?" not in path:
            return original(path)
        year = int(path.split("=")[-1])
        years.append(year)
        dates = [today - timedelta(days=n) for n in (0, 364, 365)]
        return {"submissionCalendar": {
            str(int(day.timestamp())): 8 for day in dates if day.year == year
        }}

    monkeypatch.setattr(leetcode, "read", read)
    assert client.post("/sync").status_code == 200
    data = client.get("/practice").json()
    assert sorted(years) == [today.year - 1, today.year]
    assert data["leetcode_activity"] == {
        today.date().isoformat(): 8,
        (today.date() - timedelta(days=364)).isoformat(): 8,
    }
    assert data["solve_dates"] == {}
    assert data["problems"] == []

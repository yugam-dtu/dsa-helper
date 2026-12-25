"""Public Codeforces activity for the tracker. Never infer first attempts here."""

import time
from datetime import UTC, datetime, timedelta

import httpx2
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import text

URL = "https://codeforces.com/api/user.status"
WINDOW = 100
CACHE_AGE = timedelta(minutes=5)
# An application-specific advisory lock shared by web and worker processes.
REQUEST_LOCK = 73200419


class CodeforcesError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Problem(BaseModel):
    contestId: int | None = None
    index: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)


class Submission(BaseModel):
    id: int = Field(gt=0)
    creationTimeSeconds: int = Field(gt=0)
    problem: Problem
    verdict: str | None = None


def parse(response):
    if response.status_code == 429:
        raise CodeforcesError(429, "Codeforces rate limit reached. Please try later.")
    if response.status_code in (401, 403):
        raise CodeforcesError(403, "Codeforces denied access to public submissions.")
    if response.status_code >= 500:
        raise CodeforcesError(503, "Codeforces is unavailable. Try later.")
    try:
        body = response.json()
        if not isinstance(body, dict):
            raise TypeError
        if body.get("status") == "FAILED":
            msg = str(body.get("comment", "")).lower()
            if "not found" in msg or "does not exist" in msg:
                raise CodeforcesError(404, "Codeforces handle does not exist.")
            if "limit exceeded" in msg or "too many" in msg:
                raise CodeforcesError(
                    429, "Codeforces rate limit reached. Please try later."
                )
            raise CodeforcesError(502, "Codeforces could not complete that request.")
        if (
            response.status_code != 200
            or body.get("status") != "OK"
            or not isinstance(body.get("result"), list)
        ):
            raise ValueError
        unique = {}
        for raw in body["result"][:WINDOW]:
            row = Submission.model_validate(raw)
            if row.creationTimeSeconds > time.time() + 300:
                raise ValueError
            # Whitelist the fields we need. Never store full author or source objects.
            unique[row.id] = row.model_dump()
    except (TypeError, ValueError, ValidationError) as exc:
        raise CodeforcesError(502, "Unexpected public submission data.") from exc
    return list(unique.values())


def fetch(db, handle):
    # The transaction owns this lock until commit or rollback. Competing
    # requests fail fast instead of occupying the database connection pool.
    acquired = db.scalar(
        text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": REQUEST_LOCK}
    )
    if not acquired:
        raise CodeforcesError(
            429, "Codeforces sync is busy. Try again in a few seconds."
        )
    try:
        response = httpx2.get(
            URL,
            params={"handle": handle, "from": 1, "count": WINDOW},
            timeout=15,
            trust_env=False,
        )
        return parse(response)
    except httpx2.HTTPError as exc:
        raise CodeforcesError(503, "Codeforces is unreachable. Try later.") from exc
    finally:
        # Also space out failed calls. This is intentionally conservative.
        time.sleep(2)


def solve_dates(previous, events):
    """Keep the latest UTC acceptance per public problem for the trailing year."""
    today = datetime.now(UTC).date()
    start = (today - timedelta(days=364)).isoformat()
    dates = {k: v for k, v in previous.items() if start <= v <= today.isoformat()}
    for contest, index, stamp, verdict in events:
        if verdict != "OK" or not contest or not stamp:
            continue
        day = datetime.fromtimestamp(stamp, UTC).date().isoformat()
        key = f"cf:{contest}:{index}"
        if start <= day <= today.isoformat() and day > dates.get(key, ""):
            dates[key] = day
    return dates


def refresh(db, user, handle):
    now = datetime.now(UTC)
    if (
        user.cf_snapshot
        and user.codeforces == handle
        and now - datetime.fromisoformat(user.cf_snapshot["synced_at"]) < CACHE_AGE
    ):
        return
    rows = fetch(db, handle)
    from recommend import CP_IDS

    completed = (
        set((user.cf_snapshot or {}).get("completed", []))
        if user.codeforces == handle
        else set()
    )
    for row in rows:
        problem = row["problem"]
        key = f"cf:{problem['contestId']}:{problem['index']}"
        if row["verdict"] == "OK" and key in CP_IDS:
            completed.add(key)
    previous = (
        (user.cf_snapshot or {}).get("solve_dates", {})
        if user.codeforces == handle
        else {}
    )
    dates = solve_dates(
        previous,
        (
            (
                r["problem"]["contestId"],
                r["problem"]["index"],
                r.get("creationTimeSeconds"),
                r["verdict"],
            )
            for r in rows
        ),
    )
    user.codeforces = handle
    user.cf_snapshot = {
        "synced_at": datetime.now(UTC).isoformat(),
        "rows": rows,
        "completed": sorted(completed),
        "solve_dates": dates,
    }
    user.cf_error = None


def sync_linked(db, user):
    if user.codeforces:
        try:
            refresh(db, user, user.codeforces)
        except CodeforcesError as exc:
            user.cf_error = str(exc)


def summary(user):
    if not user.codeforces:
        return None
    snapshot = user.cf_snapshot or {}
    rows = snapshot.get("rows", [])
    problems = {
        (r["problem"]["contestId"], r["problem"]["index"])
        for r in rows
        if r["verdict"] == "OK" and r["problem"]["contestId"] is not None
    }
    return {
        "handle": user.codeforces,
        "synced_at": snapshot.get("synced_at"),
        "submissions": len(rows),
        "solved": len(problems),
        "window": WINDOW,
        "error": user.cf_error,
    }


def request(db, method, **params):
    if not db.scalar(
        text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": REQUEST_LOCK}
    ):
        raise CodeforcesError(429, "Codeforces is busy. Try again shortly.")
    try:
        response = httpx2.get(
            "https://codeforces.com/api/" + method,
            params=params,
            timeout=15,
            trust_env=False,
        )
        body = response.json()
        if (
            response.status_code != 200
            or not isinstance(body, dict)
            or body.get("status") != "OK"
        ):
            parse(response)
            raise ValueError
        return body["result"]
    except (ValueError, KeyError, httpx2.HTTPError) as exc:
        raise CodeforcesError(
            503, "Codeforces data unavailable. Try again later."
        ) from exc
    finally:
        time.sleep(2.05)


_catalog = None


def history_and_catalog(db, handle):
    """Transient full public history. Cache only the shortlist, dated solves and matching accepted sheet IDs."""
    from ml.collect import compact

    global _catalog
    try:
        seen = set()
        rows = {}
        for offset in range(1, 100001, 10000):
            page = request(
                db, "user.status", handle=handle, **{"from": offset, "count": 10000}
            )
            if not isinstance(page, list):
                raise TypeError
            for row in page:
                problem = row["problem"]
                seen.add((problem.get("contestId"), problem["index"]))
                record = compact(row, handle)
                if record:
                    rows[record[0]] = record
            if len(page) < 10000:
                break
        else:
            raise CodeforcesError(
                422, "History exceeds the current 100,000 submission limit."
            )
        ratings = sorted(
            [r["ratingUpdateTimeSeconds"], r["newRating"], r["contestId"]]
            for r in request(db, "user.rating", handle=handle)
        )
        if not _catalog or time.monotonic() - _catalog[0] > 21600:
            problems = request(db, "problemset.problems")["problems"]
            if not isinstance(problems, list) or not problems:
                raise ValueError
            _catalog = (time.monotonic(), problems)
        return (
            sorted(rows.values(), key=lambda r: (r[1], r[0])),
            ratings,
            seen,
            _catalog[1],
        )
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        raise CodeforcesError(
            502, "Incomplete Codeforces history. No predictions made."
        ) from exc

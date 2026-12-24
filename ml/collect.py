"""Download the Recall research cohort with a private, resumable disk cache."""

import argparse
import fcntl
import gzip
import json
import os
import random
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import httpx2

ROOT = Path(".cf-data")
API = "https://codeforces.com/api/"
CONTESTS = (2053, 2048, 2051)
START = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp())
PAGE = 10000
STAGES = (200, 2000, 5000, 10000)
BANDS = ("under 1000", "1000–1199", "1200–1399", "1400–1599", "1600+")


def band(rating):
    return sum(rating >= limit for limit in [1000, 1200, 1400, 1600])


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".partial")
    with gzip.open(temp, "wt", encoding="utf8", compresslevel=2) as f:
        json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
    temp.replace(path)


def read(path):
    with gzip.open(path, "rt", encoding="utf8") as f:
        return json.load(f)


class MissingHandle(Exception):
    pass


class Client:
    def __init__(self, client, root=ROOT):
        self.client = client
        self.clock = root / "next-request"
        self.requests = 0
        self.last_start = None

    def get(self, method, **params):
        for attempt in range(5):
            due = float(self.clock.read_text()) if self.clock.exists() else 0
            delay = due - time.time()
            if self.last_start is not None:
                delay = max(delay, self.last_start + 2.05 - time.monotonic())
            if delay > 0:
                time.sleep(delay)
            stamp = self.clock.with_suffix(".tmp")
            stamp.write_text(str(time.time() + 2.05))
            stamp.replace(self.clock)
            self.last_start = time.monotonic()
            self.requests += 1
            with (self.clock.parent / "requests.log").open("a") as f:
                print(f"{time.time():.6f}", method, file=f)
            wait = 2 ** (attempt + 2)
            try:
                response = self.client.get(API + method, params=params)
                if response.status_code == 429:
                    retry = response.headers.get("retry-after", "")
                    wait = max(wait, int(retry) if retry.isdigit() else 60)
                elif response.status_code == 403:
                    raise RuntimeError("Codeforces denied access. Collection paused.")
                else:
                    body = response.json()
                    if isinstance(body, dict):
                        if (
                            response.status_code == 200
                            and body.get("status") == "OK"
                            and isinstance(body.get("result"), list)
                        ):
                            return body["result"]
                        message = str(body.get("comment", "")).lower()
                        if "not found" in message and "handle" in message:
                            raise MissingHandle
                        if "limit exceeded" in message:
                            wait = max(wait, 60)
            except (httpx2.HTTPError, ValueError):
                pass
            self.clock.write_text(str(time.time() + wait))
            print(f"{method} failed, backoff {wait}s", flush=True)
        raise RuntimeError(f"{method} unavailable. Resume with the same command.")


def roster(api, root):
    file = root / "roster.gz"
    if file.exists():
        return read(file)
    users = {}
    for contest in CONTESTS:
        path = root / f"contest-{contest}.gz"
        if not path.exists():
            changes = api.get("contest.ratingChanges", contestId=contest)
            put(
                path,
                [
                    [x["handle"], x["ratingUpdateTimeSeconds"], x["newRating"]]
                    for x in changes
                ],
            )
        for handle, when, rating in read(path):
            if when < START and when > users.get(handle.casefold(), [0])[0]:
                users[handle.casefold()] = [when, rating, handle]
    pools = defaultdict(list)
    for when, rating, handle in users.values():
        pools[band(rating)].append([handle, rating, when])
    rng = random.Random(173)
    result = []
    for i in range(len(BANDS)):
        pool = sorted(pools[i])
        rng.shuffle(pool)
        result.append(pool)
    print("Sampling pool:", [len(p) for p in result], flush=True)
    put(file, {"pools": result, "cutoff": int(time.time()), "version": 1})
    return read(file)


def compact(row, handle):
    """Do not persist names, solutions, languages, run times or present-day ratings."""
    problem = row["problem"]
    people = row["author"]["members"]
    if len(people) != 1 or people[0]["handle"].casefold() != handle.casefold():
        return None
    if not problem.get("contestId") or problem.get("type") != "PROGRAMMING":
        return None
    return [
        int(row["id"]),
        int(row["creationTimeSeconds"]),
        int(problem["contestId"]),
        problem["index"],
        row.get("verdict"),
        row["author"]["participantType"],
    ]


def history(api, folder, handle, cutoff):
    path = folder / "submissions.gz"
    if not path.exists():
        offset = 1
        seen = {}
        while True:
            page = folder / f"page-{offset}.gz"
            if not page.exists():
                raw = api.get(
                    "user.status", **{"handle": handle, "from": offset, "count": PAGE}
                )
                rows = [x for r in raw if (x := compact(r, handle)) and x[1] <= cutoff]
                put(page, [len(raw), rows])
                del raw
            count, rows = read(page)
            n = len(seen)
            for row in rows:
                seen[row[0]] = row
            if count < PAGE:
                break
            if len(seen) == n and offset > 1:
                raise RuntimeError(
                    "Repeated submission page. Check pagination before continuing."
                )
            offset += count
        put(path, sorted(seen.values(), key=lambda row: (row[1], row[0])))
    ratings = folder / "ratings.gz"
    if not ratings.exists():
        changes = api.get("user.rating", handle=handle)
        put(
            ratings,
            sorted(
                [x["ratingUpdateTimeSeconds"], x["newRating"], x["contestId"]]
                for x in changes
                if x["ratingUpdateTimeSeconds"] <= cutoff
            ),
        )


def collect(api, root, target):
    sample = roster(api, root)
    pools = sample["pools"]
    done = []
    missing = Counter()
    indices = [0] * len(pools)
    for i in range(target):
        group = i % len(pools)
        while True:
            index = indices[group]
            indices[group] += 1
            if index >= len(pools[group]):
                raise RuntimeError(f"No remaining candidates in {BANDS[group]}")
            handle, anchor, when = pools[group][index]
            key = f"{group}-{index:05d}"
            folder = root / "users" / key
            if (folder / "missing.gz").exists():
                missing[group] += 1
                continue
            try:
                history(api, folder, handle, sample["cutoff"])
            except MissingHandle:
                put(folder / "missing.gz", True)
                missing[group] += 1
                continue
            done.append([key, anchor, when])
            break
        if (i + 1) % 10 == 0 or i == 0:
            print(
                f"{i + 1}/{target} complete, {sum(missing.values())} unavailable, {api.requests} new calls",
                flush=True,
            )
    put(
        root / f"cohort-{target}.gz",
        {"users": done, "cutoff": sample["cutoff"], "missing": dict(missing)},
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, choices=STAGES, default=200)
    args = parser.parse_args()
    os.umask(0o077)
    ROOT.mkdir(exist_ok=True)
    with (ROOT / "collector.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("A collector is running. Use ml.audit for a completed sample.")
        for prior in STAGES[: STAGES.index(args.users)]:
            if not (ROOT / f"cohort-{prior}.gz").exists():
                parser.error(f"Complete the {prior}-user sample first.")
        with httpx2.Client(timeout=60, trust_env=False) as client:
            collect(Client(client), ROOT, args.users)


if __name__ == "__main__":
    main()

"""Keep suggestions for unseen problems separate from the review queue."""

import json
from pathlib import Path
import re
from collections import Counter
from datetime import UTC, datetime

import codeforces
import practice
from ml.features import examples, position
from ml.predict import load, predict

SHEETS = {
    i["id"]: i.get("match") or i["id"]
    for i in json.loads(
        Path(__file__).with_name("static").joinpath("sheets.json").read_text()
    )
}
CP_IDS = {key for key in SHEETS if key.startswith("cf:")}

TOPICS = {
    "array": "two-sum contains-duplicate move-zeroes product-of-array-except-self best-time-to-buy-and-sell-stock",
    "string": "valid-anagram valid-palindrome longest-common-prefix group-anagrams isomorphic-strings",
    "binary search": "binary-search search-insert-position first-bad-version search-in-rotated-sorted-array find-minimum-in-rotated-sorted-array",
    "tree": "maximum-depth-of-binary-tree invert-binary-tree same-tree binary-tree-level-order-traversal balanced-binary-tree",
    "dynamic programming": "climbing-stairs house-robber coin-change unique-paths longest-increasing-subsequence",
    "graph": "number-of-islands clone-graph course-schedule flood-fill rotting-oranges",
    "stack": "valid-parentheses min-stack daily-temperatures evaluate-reverse-polish-notation next-greater-element-i",
    "linked list": "reverse-linked-list merge-two-sorted-lists linked-list-cycle middle-of-the-linked-list palindrome-linked-list",
    "hash table": "ransom-note happy-number word-pattern longest-consecutive-sequence intersection-of-two-arrays",
    "two pointers": "squares-of-a-sorted-array reverse-string container-with-most-water remove-duplicates-from-sorted-array 3sum",
}


def supported(name):
    name = name.lower()
    if name in TOPICS:
        return name
    return next((k for k in TOPICS if k == name.removesuffix("s")), None)


def topic_order(stats, rows):
    weak = [w["topic"] for w in practice.weak_topics(rows)]
    tags = sorted(
        (t["problemsSolved"], t["tagName"])
        for group in (stats or {}).get("skills", {}).values()
        for t in group
    )
    return list(dict.fromkeys(weak + [name for _, name in tags]))


def leetcode_choices(user, rows):
    order = topic_order(user.stats, rows)
    known = {p.slug for p in rows}
    hints = {w["topic"]: w for w in practice.weak_topics(rows)}
    counts = {
        t["tagName"]: t["problemsSolved"]
        for group in (user.stats or {}).get("skills", {}).values()
        for t in group
    }
    choices = []
    for name in [*order, *TOPICS]:
        key = supported(name)
        if not key:
            continue
        reason = f"Practice {key} with a problem outside your log."
        if name in hints:
            w = hints[name]
            reason = f"You needed hints on {w['hints']} of {w['rated']} rated {name} problems."
        elif name in counts:
            reason = f"You’ve solved {counts[name]} in {name}. It’s one of your least practiced topics in this list."
        for slug in TOPICS[key].split():
            if slug in known:
                continue
            known.add(slug)
            choices.append(
                {
                    "id": "lc:" + slug,
                    "title": slug.replace("-", " ").title(),
                    "topic": key,
                    "url": f"https://leetcode.com/problems/{slug}/",
                    "probability": None,
                    "reason": reason,
                }
            )
    return choices


def shortlist(rows, ratings, seen, catalog, now):
    scores = {
        int(x[1]): predict(x, load())
        for _, x, _ in examples(rows, ratings, now, range(27))
    }
    rating = next((r[1] for r in reversed(ratings) if r[0] < now), 1000)
    pool = []
    for p in catalog:
        contest, index = p.get("contestId"), p.get("index", "")
        if (
            not isinstance(contest, int)
            or not re.fullmatch("[A-Z][0-9]?", index)
            or (contest, index) in seen
        ):
            continue
        if (
            p.get("type") != "PROGRAMMING"
            or not p.get("rating")
            or not p.get("tags")
            or "*special" in p["tags"]
        ):
            continue
        distance = abs(p["rating"] - max(800, rating))
        if distance > 400:
            continue
        prob = scores.get(position(index))
        matched = prob is not None and 0.5 <= prob <= 0.7
        pool.append((not matched, distance, contest, index, p, prob))
        seen.add((contest, index))
    return sorted(pool, key=lambda t: t[:4])


def topic_stats(rows, catalog):
    """Each solo problem votes once per tag, even after many retries."""
    attempted = {(r[2], r[3]) for r in rows if r[4] not in (None, "TESTING")}
    solved = {(r[2], r[3]) for r in rows if r[4] == "OK"}
    total, open_count = Counter(), Counter()
    for problem in catalog:
        key = (problem.get("contestId"), problem.get("index"))
        if key in attempted:
            attempted.remove(key)
            tags = set(problem.get("tags") or [])
            total.update(tags)
            if key not in solved:
                open_count.update(tags)
    return total, open_count


def cf_choices(db, user):
    snap = user.cf_snapshot or {}
    now = datetime.now(UTC)
    if (
        snap.get("pick_version") == 4
        and snap.get("picks") is not None
        and (now - datetime.fromisoformat(snap["picked_at"])).total_seconds() < 3600
    ):
        return snap["picks"]
    rows, ratings, seen, catalog = codeforces.history_and_catalog(db, user.codeforces)
    pool = shortlist(rows, ratings, seen, catalog, int(now.timestamp()))
    totals, open_count = topic_stats(rows, catalog)

    def priority(tag):
        return (open_count[tag] / (totals[tag] + 5), -totals[tag])

    picks = []
    for fallback, distance, c, i, p, prob in pool:
        tag = max(p["tags"], key=priority)
        why = (
            f"{open_count[tag]} of your {totals[tag]} attempted {tag} problems have no accepted submission. "
            if open_count[tag]
            else f"You’ve attempted {totals[tag]} problems tagged {tag}. "
        )
        why += f"Problem rating {p['rating']}."
        picks.append(
            {
                "id": f"cf:{c}:{i}",
                "topic": tag,
                "title": p["name"],
                "url": f"https://codeforces.com/problemset/problem/{c}/{i}",
                "reason": why
                + (
                    " Chosen by rating proximity."
                    if fallback
                    else f" The model uses your prior results and problem position {i}."
                ),
                "probability": None if fallback else prob,
                "distance": distance,
            }
        )
    picks.sort(
        key=lambda p: (
            p["probability"] is None,
            -priority(p["topic"])[0],
            p["distance"],
        )
    )
    result = [p for p in picks if p["probability"] is not None][:40] + [
        p for p in picks if p["probability"] is None
    ][:40]
    user.cf_snapshot = {
        **snap,
        "pick_version": 4,
        "solve_dates": codeforces.solve_dates(
            snap.get("solve_dates", {}), ((r[2], r[3], r[1], r[4]) for r in rows)
        ),
        "completed": sorted(
            set(snap.get("completed", []))
            | (CP_IDS & {f"cf:{r[2]}:{r[3]}" for r in rows if r[4] == "OK"})
        ),
        "picks": result,
        "picked_at": now.isoformat(),
    }
    db.commit()
    return result


def plan(user, choices, source=None, limit=5):
    cf = (source == "codeforces") if source else bool(user.codeforces)
    feedback = (user.pilot or {}).get("ratings", {})
    excluded = set(feedback) | {
        SHEETS.get(k, k) for k in (user.pilot or {}).get("sheet", [])
    }
    unseen = [p for p in choices if p["id"] not in excluded]
    model = [p for p in unseen if p["probability"] is not None][:limit]
    rules = [p for p in unseen if p["probability"] is None][:limit]
    primary = model if cf else rules
    return {
        "source": "codeforces" if cf else "leetcode",
        "topic": next((p["topic"] for p in primary + rules), None),
        "problems": primary,
        "alternatives": rules if cf else [],
        "notice": "Experimental seven-day estimates. The 50–70% range is uncertain. Any extra picks use rating proximity."
        if cf
        else "Topic rules only. Problems missing from your log may already be solved on LeetCode.",
    }

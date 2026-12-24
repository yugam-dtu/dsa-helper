"""Check the frozen sample one account at a time. Print aggregate Markdown only."""

import argparse
from bisect import bisect_left
from collections import Counter
from datetime import UTC, datetime

from .collect import BANDS, ROOT, STAGES, START, band, read

WEEK = 7 * 86400
VALIDATION = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
TEST = int(datetime(2026, 7, 1, tzinfo=UTC).timestamp())
PARTS = ("train", "validation", "test", "gap")


def period(first):
    """Assign a mature example. The inclusive outcome must end before the next split."""
    for boundary, name in [(VALIDATION, "train"), (TEST, "validation")]:
        if first < boundary:
            return name if first + WEEK < boundary else "gap"
    return "test"


def check_extension(cohort, previous, size):
    if cohort["cutoff"] != previous["cutoff"]:
        raise ValueError("Snapshot cutoff changed")
    if len(previous["users"]) != size or cohort["users"][:size] != previous["users"]:
        raise ValueError("Earlier sample changed")


def print_split(total):
    print("## Chronological split before training\n")
    print(
        "Validation starts 1 January 2026 UTC. Testing starts 1 July 2026 UTC. "
        "The gap row contains examples excluded because their seven-day windows touch or cross a boundary.\n"
    )
    print("| Period | Users with examples | Examples |")
    print("|---|---:|---:|")
    for part in PARTS:
        print(f"| {part.title()} | {total[part + '_users']:,} | {total[part]:,} |")
    print(
        "\nA user may appear in multiple periods. Each example appears once. "
        "These counts precede any model-specific feature checks.\n"
    )


def summarize(rows, ratings, cutoff):
    counts = Counter(submissions=len(rows), rating_updates=len(ratings))
    times = [change[0] for change in ratings]
    if times != sorted(times) or any(t > cutoff for t in times):
        raise ValueError("Invalid rating history")
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("Duplicate submission")
    problems = {}
    previous = (-1, -1)
    for sid, when, contest, index, verdict, _ in rows:
        if when > cutoff or (when, sid) < previous:
            raise ValueError("Invalid submission chronology")
        previous = (when, sid)
        attempts = problems.setdefault((contest, index), [])
        if not attempts or when <= attempts[0][0] + WEEK:
            attempts.append((when, verdict))

    for attempts in problems.values():
        first, verdict = attempts[0]
        if first < START:
            counts["earlier"] += 1
            continue
        if first + WEEK > cutoff:
            counts["immature"] += 1
            continue
        if any(v in (None, "TESTING") for _, v in attempts):
            counts["pending"] += 1
            continue
        part = period(first)
        counts[part] += 1
        counts[part + "_users"] = 1
        counts["eligible"] += 1
        counts["first_ok"] += verdict == "OK"
        counts["solved"] += any(v == "OK" for _, v in attempts)
        counts["no_prior_rating"] += bisect_left(times, first) == 0
    counts["active"] = int(counts["eligible"] > 0)
    counts["empty_history"] = int(not rows)
    counts["empty_ratings"] = int(not ratings)
    return counts


def audit(root, target):
    cohort = read(root / f"cohort-{target}.gz")
    cutoff = cohort["cutoff"]
    users = cohort["users"]
    if len(users) != target or len({u[0] for u in users}) != target:
        raise ValueError("Incomplete or duplicate sample")
    for prior in STAGES:
        if prior < target:
            check_extension(cohort, read(root / f"cohort-{prior}.gz"), prior)
    groups = [Counter() for _ in BANDS]
    for key, rating, when in users:
        if when >= START or int(key.split("-")[0]) != band(rating):
            raise ValueError("Invalid sampling group or date")
        folder = root / "users" / key
        group = groups[band(rating)]
        group["users"] += 1
        ratings = read(folder / "ratings.gz")
        group["unmatched"] += int(
            not any(t == when and r == rating for t, r, _ in ratings)
        )
        group.update(summarize(read(folder / "submissions.gz"), ratings, cutoff))
    total = sum(groups, Counter())
    if target in STAGES and any(g["users"] != target // len(groups) for g in groups):
        raise ValueError("Unequal sampling groups")
    print(f"# Codeforces data check for {target:,} users\n")
    print(
        f"Snapshot cutoff was {datetime.fromtimestamp(cutoff, UTC):%Y-%m-%d %H:%M:%S UTC}. "
        "Each example starts at the first visible solo submission to a programming problem, "
        "on or after 1 January 2025 UTC. A solve means an OK verdict within seven days, including the first submission.\n"
    )
    print(
        "| Sampling rating | Users | With examples | Examples | First try OK | Solved in 7 days |"
    )
    print("|---|---:|---:|---:|---:|---:|")
    for label, c in [*zip(BANDS, groups), ("Total", total)]:
        print(
            f"| {label} | {c['users']:,} | {c['active']:,} | {c['eligible']:,} | {c['first_ok']:,} | {c['solved']:,} |"
        )
    if total["eligible"]:
        print(
            f"\n**{total['solved'] / total['eligible']:.1%}** of examples ended in a solve. "
            "Always predicting success would get that same share correct while failing to identify anyone who struggled. "
            "This is why we will measure ranking and calibration."
        )
    if target > STAGES[0]:
        print("\nPrevious samples and their snapshot cutoff were preserved.\n")
        print_split(total)
    print(f"""
The cache contains {total["submissions"]:,} individual programming submissions and {total["rating_updates"]:,} rating updates.
There were {sum(cohort["missing"].values()):,} unavailable handles replaced within their groups,
{total["empty_history"]:,} accounts with no retained submissions and {total["empty_ratings"]:,} with no rating updates.
For {total["unmatched"]:,} accounts the sampling rating and timestamp could not be confirmed against the downloaded rating history.

We excluded {total["earlier"]:,} user–problem pairs first seen before 2025,
{total["immature"]:,} without seven full days of follow-up and {total["pending"]:,} with unresolved verdicts in the window.
Of the remaining examples, {total["no_prior_rating"]:,} lacked a strictly earlier rating update.
{total["solved"] - total["first_ok"]:,} succeeded after an unsuccessful first submission.

These are historical counts. Model accuracy is still unknown. People who read a problem and never submit are invisible here.
Each rating group has the same number of users. Frequent submitters contribute more examples. Active contestants may behave differently from new students.
See [the study notes](../NOTES.md#milestone-12--codeforces-data-pilot) for sampling and limitations.""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=200, choices=STAGES)
    audit(ROOT, parser.parse_args().users)

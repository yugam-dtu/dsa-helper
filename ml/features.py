"""Generate one account's features in time order, using only mature prior outcomes."""

from bisect import bisect_left
from collections import defaultdict
from math import log1p

from .audit import START, WEEK, period
from .collect import read

NAMES = (
    "prior_rating",
    "index_position",
    "log_prior_problems",
    "prior_success",
    "recent_success",
    "log_same_position",
    "same_position_success",
    "days_since_mature_attempt",
    "rating_change",
)


def position(index):
    # This identifier is visible in the problem list before submission.
    letter = index[:1].upper()
    return ord(letter) - 64 if "A" <= letter <= "Z" else 0


def examples(rows, ratings, cutoff, candidates=()):
    problems = defaultdict(list)
    for _, t, contest, index, verdict, _ in rows:
        if t <= cutoff:
            problems[contest, index].append((t, verdict))
    matured = []
    for (_, index), attempts in problems.items():
        first = attempts[0][0]
        if first + WEEK > cutoff:
            continue
        results = [v for t, v in attempts if t <= first + WEEK]
        if None in results or "TESTING" in results:
            continue
        matured.append((first, position(index), int("OK" in results)))
    matured.extend((cutoff, pos, None) for pos in candidates)
    times = [r[0] for r in ratings]
    by_index = defaultdict(list)
    past = []
    cursor = 0
    wins = 0
    last = None
    for first, pos, label in matured:
        while cursor < len(matured) and matured[cursor][0] + WEEK < first:
            last, old_pos, old_label = matured[cursor]
            past.append(old_label)
            wins += old_label
            by_index[old_pos].append(old_label)
            cursor += 1
        split = period(first)
        end = bisect_left(times, first)
        if end and (
            label is None or (not candidates and first >= START and split != "gap")
        ):
            rating = ratings[end - 1][1]
            same = by_index[pos]
            recent = past[-20:]
            features = (
                rating,
                pos,
                log1p(cursor),
                (wins + 1) / (cursor + 2),
                (sum(recent) + 1) / (len(recent) + 2),
                log1p(len(same)),
                (sum(same) + 1) / (len(same) + 2),
                min((first - last) / 86400, 365) if last is not None else 365,
                rating - ratings[max(0, end - 6)][1],
            )
            yield split, features, label


def stream(root, cohort, reference):
    for user, (key, _, _) in enumerate(cohort["users"]):
        folder = root / "users" / key
        for split, x, y in examples(
            read(folder / "submissions.gz"),
            read(folder / "ratings.gz"),
            cohort["cutoff"],
        ):
            if split == "train" or user < reference:
                yield split, user, x, y

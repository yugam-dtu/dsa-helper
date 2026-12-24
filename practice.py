from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

import codeforces
import leetcode
from database import Problem, User

INTERVALS = (1, 3, 7, 14, 30)


def schedule(problem, when, stage):
    problem.stage = min(stage, len(INTERVALS) - 1)
    problem.due = when + timedelta(days=INTERVALS[problem.stage])


def weak_topics(problems):
    counts = defaultdict(lambda: [0, 0])
    for p in problems:
        if p.topic and p.needed_hint is not None:
            counts[p.topic][0] += int(p.needed_hint)
            counts[p.topic][1] += 1
    weak = [
        {"topic": topic, "hints": h, "rated": n}
        for topic, (h, n) in counts.items()
        if h
    ]
    return sorted(
        weak, key=lambda x: (-x["hints"] / x["rated"], -x["rated"], x["topic"])
    )


def sync(db, user_id, automatic=False):
    # Serialize syncs for this user, including across separate processes.
    user = db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    now = datetime.now(UTC)
    if automatic and user.next_sync > now:
        db.rollback()
        return
    if user.sync_status.startswith("Rate limited") and user.next_sync > now:
        codeforces.sync_linked(db, user)
        db.commit()
        raise leetcode.SyncError(429, "Rate limited. Wait until the next sync.")
    try:
        rows = leetcode.recent(user.leetcode)
    except leetcode.SyncError as exc:
        user.sync_status = str(exc)
        user.next_sync = now + timedelta(hours=1 if exc.code in (429, 502, 503) else 4)
        codeforces.sync_linked(db, user)
        db.commit()
        raise

    warning = ""
    try:
        user.stats = leetcode.profile_stats(user.leetcode)
    except leetcode.SyncError as exc:
        # Keep recent accepts usable even if a profile endpoint is down.
        warning = f" Profile stats unchanged. {exc}"
        if exc.code == 429:
            warning = "Rate limited. Profile stats unchanged."
    added = 0
    for slug, title, when in rows:
        stmt = insert(Problem).values(
            user_id=user.id,
            slug=slug,
            title=title,
            solved_at=when,
            due=when + timedelta(days=1),
        )
        created = db.scalar(stmt.on_conflict_do_nothing().returning(Problem.id))
        if created:
            added += 1
        else:
            p = db.scalar(
                select(Problem)
                .where(Problem.user_id == user.id, Problem.slug == slug)
                .with_for_update()
            )
            if when > p.solved_at:
                p.solved_at = when
                # A replay must not undo a review or erase a hint.
                if when + timedelta(days=1) > p.due:
                    schedule(p, when, 0)
    user.last_sync = now
    user.next_sync = now + timedelta(hours=4)
    user.sync_status = (
        f"{added} new problems from {len(rows)} recent accepts."
        if rows
        else "No visible recent accepts. History may be private or empty."
    )
    if warning.startswith("Rate limited"):
        user.next_sync = now + timedelta(hours=1)
        user.sync_status = warning + " " + user.sync_status
    elif warning:
        user.sync_status += warning
    codeforces.sync_linked(db, user)
    db.commit()
    return {
        "codeforces": codeforces.summary(user),
        "added": added,
        "received": len(rows),
        "message": user.sync_status,
    }


def activity(days, today):
    active = {date.fromisoformat(d) for d in days}
    cursor = today if today in active else today - timedelta(days=1)
    count = 0
    while cursor in active:
        count += 1
        cursor -= timedelta(days=1)
    week = [today - timedelta(days=i) for i in range(6, -1, -1)]
    return {
        "current": count,
        "today": today in active,
        "week": [{"date": d.isoformat(), "active": d in active} for d in week],
    }


def insights(stats, rows, now):
    stats = stats or {}
    groups = {}
    suggestions = []
    due = [p for p in rows if p.due <= now]
    if due:
        first = min(due, key=lambda p: (p.needed_hint is not True, p.due))
        why = (
            "You needed a hint last time."
            if first.needed_hint
            else "It has the oldest due date."
        )
        suggestions.append(
            {
                "title": "Retry " + first.title,
                "reason": why + " Try it without notes first.",
                "url": f"https://leetcode.com/problems/{first.slug}/",
            }
        )
    weak = weak_topics(rows)
    if weak:
        w = weak[0]
        suggestions.append(
            {
                "title": "Practice " + w["topic"],
                "reason": f"You needed hints on {w['hints']} of {w['rated']} rated problems. Solve one more independently.",
            }
        )
    for level in ("fundamental", "intermediate", "advanced"):
        if level not in stats.get("skills", {}):
            continue
        tags = stats["skills"][level]
        tags = sorted(tags, key=lambda t: (t["problemsSolved"], t["tagName"]))
        groups[level] = {
            "topics": tags,
            "covered": sum(t["problemsSolved"] > 0 for t in tags),
            "total": sum(t["problemsSolved"] for t in tags),
        }
        if tags:
            tag = tags[0]
            suggestions.append(
                {
                    "title": "Try " + tag["tagName"],
                    "reason": f"{tag['problemsSolved']} solved. Among your least practiced {level} topics reported by LeetCode. Try one new problem.",
                    "url": f"https://leetcode.com/tag/{tag['tagSlug']}/",
                }
            )
    return {
        "updated": stats.get("updated"),
        "solved": stats.get("solved"),
        "groups": groups,
        "plan": suggestions,
        "activity": activity(stats["days"], now.date()) if "days" in stats else None,
    }

"""The only adapter that knows alfa's URLs and response format."""

import json
import os
from datetime import UTC, datetime, timedelta

import httpx2
from pydantic import BaseModel, Field, ValidationError

BASE = os.environ["ALFA_URL"].rstrip("/")
SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class SyncError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Accepted(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    titleSlug: str = Field(pattern=SLUG, max_length=500)
    timestamp: int = Field(gt=0)


def read(path):
    try:
        response = httpx2.get(BASE + path, timeout=10, trust_env=False)
    except httpx2.HTTPError as exc:
        raise SyncError(503, "Sync service unreachable. Try later.") from exc
    code = response.status_code
    if code == 429:
        raise SyncError(429, "Rate limited. Wait at least an hour.")
    if code in (401, 403):
        raise SyncError(403, "Access denied. Check public visibility.")
    if code == 404:
        raise SyncError(404, "Profile or endpoint not found. Check username.")
    if code >= 500:
        raise SyncError(503, "Sync service unavailable.")
    try:
        data = response.json()
    except ValueError:
        data = None
    if (
        not isinstance(data, dict)
        or data.get("errors")
        or "error" in data
        or code != 200
    ):
        detail = response.text.lower()
        if "does not exist" in detail or "user not found" in detail:
            raise SyncError(
                404, "LeetCode username does not exist. Check the spelling."
            )
        if "private" in detail or "permission" in detail:
            raise SyncError(403, "Submissions are private or inaccessible.")
        if "rate limit" in detail or "too many request" in detail:
            raise SyncError(429, "Rate limited. Wait at least an hour.")
        raise SyncError(502, "Unexpected sync response. Try later.")
    return data


def recent(username):
    rows = read(f"/{username}/acSubmission?limit=20").get("submission")
    if not isinstance(rows, list):
        raise SyncError(502, "Missing submission list.")
    # alfa can also return [] for a nonexistent user.
    if not rows and not isinstance(
        read(f"/{username}/solved").get("solvedProblem"), int
    ):
        raise SyncError(502, "Could not confirm public profile.")
    result = []
    try:
        for row in rows[:20]:
            item = Accepted.model_validate(row)
            when = datetime.fromtimestamp(item.timestamp, UTC)
            if when > datetime.now(UTC) or "\x00" in item.title:
                raise ValueError
            result.append((item.titleSlug, item.title, when))
    except (ValueError, ValidationError, OverflowError, OSError) as exc:
        raise SyncError(502, "Invalid submission data. History unchanged.") from exc
    return result


class Solved(BaseModel):
    solvedProblem: int = Field(ge=0)
    easySolved: int = Field(ge=0)
    mediumSolved: int = Field(ge=0)
    hardSolved: int = Field(ge=0)


class Skill(BaseModel):
    tagName: str = Field(min_length=1, max_length=120)
    tagSlug: str = Field(pattern=SLUG, max_length=160)
    problemsSolved: int = Field(ge=0)


class Groups(BaseModel):
    fundamental: list[Skill]
    intermediate: list[Skill]
    advanced: list[Skill]


def verify_handle(username):
    try:
        return Solved.model_validate(read(f"/{username}/solved")).model_dump()
    except ValidationError as exc:
        raise SyncError(
            502, "Cannot verify this LeetCode profile. Try again later."
        ) from exc


def calendar_days(username, year):
    raw = read(f"/{username}/calendar?year={year}").get("submissionCalendar")
    if isinstance(raw, str):
        raw = json.loads(raw)
    if not isinstance(raw, dict):
        raise TypeError
    return {
        datetime.fromtimestamp(int(key), UTC).date()
        for key, count in raw.items()
        if int(count) > 0
    }


def profile_stats(username):
    today = datetime.now(UTC).date()
    try:
        solved = verify_handle(username)
        skills = Groups.model_validate(read(f"/{username}/skill")).model_dump()
        days = calendar_days(username, today.year)
        # Carry a New Year streak across the calendar boundary.
        year = today.year
        cursor = today if today in days else today - timedelta(days=1)
        while cursor in days:
            cursor -= timedelta(days=1)
        if cursor.year < year or today.timetuple().tm_yday < 7:
            days |= calendar_days(username, year - 1)
        return {
            "solved": solved,
            "skills": skills,
            "days": sorted(d.isoformat() for d in days),
            "updated": datetime.now(UTC).isoformat(),
        }
    except (ValueError, TypeError, OverflowError, OSError) as exc:
        raise SyncError(502, "Invalid public skill or calendar data.") from exc


def preview_stats(handle):
    try:
        return {
            "solved": verify_handle(handle),
            "skills": Groups.model_validate(read(f"/{handle}/skill")).model_dump(),
        }
    except ValidationError as exc:
        raise SyncError(502, "Could not read public skill totals.") from exc

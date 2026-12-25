import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import monotonic
from typing import Annotated, Literal

from fastapi import Query, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
)
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import auth
import codeforces
import leetcode
import practice
import recommend
import worker
from database import Problem, User, get_db
from leetcode import SLUG, SyncError


@asynccontextmanager
async def lifespan(app):
    # Single-process hosting only. Compose and local.sh have a separate worker.
    async with asyncio.TaskGroup() as group:
        job = None
        if os.getenv("EMBED_WORKER") == "1":
            job = group.create_task(worker.periodic())
        try:
            yield
        finally:
            if job:
                job.cancel()


app = FastAPI(title="DSA Practice Tracker", lifespan=lifespan)
requests_by_ip = {}


@app.middleware("http")
async def limit_sensitive_requests(request: Request, call_next):
    # One web process, one minute windows. Use a shared limiter before scaling out.
    route = request.url.path.rstrip("/")
    limits = {
        "/preview": 5,
        "/signup": 4,
        "/login": 12,
        "/sync": 4,
        "/me/leetcode": 4,
        "/me/codeforces": 4,
    }
    if (
        os.getenv("PUBLIC_DEMO") == "1"
        and route in limits
        and request.method in ("POST", "PUT")
    ):
        now = monotonic()
        key = (request.client.host if request.client else "unknown", route)
        start, count = requests_by_ip.get(key, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        if count >= limits[route]:
            return JSONResponse(
                {"detail": "Too many attempts. Wait one minute."},
                429,
                headers={"Retry-After": "60"},
            )
        if len(requests_by_ip) >= 4096:
            for old, (since, _) in list(requests_by_ip.items()):
                if now - since >= 60:
                    del requests_by_ip[old]
            if key not in requests_by_ip and len(requests_by_ip) >= 4096:
                return JSONResponse({"detail": "Please try again later."}, 429)
        requests_by_ip[key] = (start, count + 1)
    response = await call_next(request)
    if response.status_code >= 500:
        logging.getLogger("uvicorn.error").warning(
            "Recall service failure %s %s",
            getattr(request.scope.get("route"), "path", "unknown"),
            response.status_code,
        )
    return response


app.mount("/static", StaticFiles(directory="static"), name="static")
DB = Annotated[Session, Depends(get_db)]
Me = Annotated[User, Depends(auth.current_user)]
Handle = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$"
    ),
]
Topic = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=1,
        max_length=60,
        pattern=r"^[^\x00]+$",
    ),
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Credentials(Input):
    login: Handle
    password: SecretStr = Field(min_length=10, max_length=128)


class Profile(Input):
    leetcode: Handle


class CodeforcesProfile(Input):
    handle: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True,
                min_length=1,
                max_length=50,
                pattern=r"^[A-Za-z0-9_.-]+$",
            ),
        ]
        | None
    )


class Signup(Credentials, Profile):
    pass


class Rating(Input):
    topic: Topic | None = None
    needed_hint: bool | None = None


class Manual(Rating):
    slug: str = Field(pattern=SLUG, max_length=500)
    solved_at: AwareDatetime = Field(strict=False)


class Review(Input):
    needed_hint: bool


class HealthResponse(BaseModel):
    status: str


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    # Never echo a password in a validation error.
    errors = [f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()]
    return JSONResponse({"detail": " • ".join(errors)}, status_code=422)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse("static/index.html")


@app.get("/health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")


def checked_handle(handle):
    try:
        return {"solved": leetcode.verify_handle(handle)}
    except SyncError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


@app.post("/signup", status_code=201)
def signup(data: Signup, db: DB):
    try:
        stats = leetcode.preview_stats(data.leetcode)
    except SyncError as exc:
        raise HTTPException(exc.code, str(exc)) from exc
    user = User(
        login=data.login.lower(),
        joined_at=datetime.now(UTC),
        stats=stats,
        leetcode=data.leetcode,
        next_sync=datetime.now(UTC),
        password_hash=auth.hasher.hash(data.password.get_secret_value()),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Tracker login already taken")
    return auth.issue(user)


@app.post("/login")
def login(data: Credentials, db: DB):
    user = db.scalar(select(User).where(User.login == data.login.lower()))
    if not auth.verify(user, data.password.get_secret_value()):
        raise HTTPException(401, "Invalid login or password")
    return auth.issue(user)


@app.get("/me")
def profile(user: Me):
    return {
        "pilot": bool((user.pilot or {}).get("joined")),
        "login": user.login,
        "leetcode": user.leetcode,
        "codeforces": codeforces.summary(user),
        "status": user.sync_status,
        "last_sync": user.last_sync,
        "next_sync": user.next_sync,
    }


@app.put("/me/codeforces")
def set_codeforces(data: CodeforcesProfile, user: Me, db: DB):
    """A null handle unlinks this account and clears its cached submissions."""
    user = db.scalar(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if data.handle != user.codeforces and user.pilot:
        user.pilot = {
            **user.pilot,
            "ratings": {
                k: v
                for k, v in user.pilot.get("ratings", {}).items()
                if not k.startswith("cf:")
            },
        }
    if data.handle is None:
        user.codeforces = None
        user.cf_snapshot = None
        user.cf_error = None
    else:
        try:
            codeforces.refresh(db, user, data.handle)
        except codeforces.CodeforcesError as exc:
            db.rollback()
            raise HTTPException(exc.code, str(exc)) from exc
    db.commit()
    return profile(user)


@app.put("/me/leetcode")
def change_profile(data: Profile, user: Me, db: DB):
    user = db.scalar(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user.leetcode != data.leetcode:
        if user.sync_status.startswith(
            "Rate limited"
        ) and user.next_sync > datetime.now(UTC):
            raise HTTPException(
                429, "Please wait until the next sync to change handles."
            )
        user.stats = checked_handle(data.leetcode)
        user.leetcode = data.leetcode
        user.last_sync = None
        if not user.sync_status.startswith("Rate limited"):
            user.next_sync = datetime.now(UTC)
            user.sync_status = "Waiting for first sync"
        db.commit()
    return profile(user)


@app.post("/sync")
def sync_now(user: Me, db: DB):
    try:
        return practice.sync(db, user.id)
    except SyncError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


def owned(db, user, slug):
    p = db.scalar(
        select(Problem)
        .where(Problem.user_id == user.id, Problem.slug == slug)
        .with_for_update()
    )
    if not p:
        raise HTTPException(404, "Problem not found")
    return p


@app.post("/problems", status_code=201)
def manual(data: Manual, user: Me, db: DB):
    if data.solved_at > datetime.now(UTC):
        raise HTTPException(422, "Choose a past solve time")
    p = Problem(
        user_id=user.id, title=data.slug.replace("-", " ").title(), **data.model_dump()
    )
    practice.schedule(p, p.solved_at, 0)
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Already tracked. Edit its topic or hint instead.")
    return p


@app.patch("/problems/{slug}")
def annotate(slug: str, data: Rating, user: Me, db: DB):
    p = owned(db, user, slug)
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(p, name, value)
    db.commit()
    return p


@app.post("/problems/{slug}/review")
def review(slug: str, data: Review, user: Me, db: DB):
    p = owned(db, user, slug)
    p.needed_hint = data.needed_hint
    practice.schedule(p, datetime.now(UTC), 0 if p.needed_hint else p.stage + 1)
    db.commit()
    return p


def calendar_days(user, rows):
    """Combine known dates. A manual mark only fills a missing source date."""
    pilot = user.pilot or {}
    dates = {
        "lc:" + r.slug: r.solved_at.astimezone(UTC).date().isoformat() for r in rows
    }
    dates.update((user.cf_snapshot or {}).get("solve_dates", {}))
    for key, rating in pilot.get("ratings", {}).items():
        if rating.get("result") in ("solved", "needed_hint") and rating.get("date"):
            dates.setdefault(key, rating["date"])
    for key, date in pilot.get("sheet_dates", {}).items():
        if key in recommend.SHEETS and not key.startswith("az:learning:"):
            dates.setdefault(recommend.SHEETS[key], date)
    return dates


@app.get("/practice")
def dashboard(user: Me, db: DB):
    rows = db.scalars(
        select(Problem)
        .where(Problem.user_id == user.id)
        .order_by(Problem.due, Problem.slug)
    ).all()
    now = datetime.now(UTC)
    if (
        user.joined_at
        and not user.returned_day7
        and (now.date() - user.joined_at.date()).days == 7
    ):
        user.returned_day7 = True
        db.commit()
    return {
        "ratings": (user.pilot or {}).get("ratings", {}),
        "sheet": (user.pilot or {}).get("sheet", []),
        "solve_dates": calendar_days(user, rows),
        "leetcode_activity": (user.stats or {}).get("submissions"),
        "cf_dates": (user.cf_snapshot or {}).get("solve_dates", {}),
        "completed": (user.cf_snapshot or {}).get("completed", []),
        "problems": rows,
        "insights": practice.insights(user.stats, rows, now),
        "intervals": practice.INTERVALS,
        "weak_topics": practice.weak_topics(rows),
        "due_now": [p.slug for p in rows if p.due <= now],
    }


@app.post("/preview")
def preview(data: Profile):
    try:
        stats = leetcode.preview_stats(data.leetcode)
    except SyncError as exc:
        raise HTTPException(exc.code, str(exc)) from exc
    topics = [
        name for name in recommend.topic_order(stats, []) if recommend.supported(name)
    ]
    return {"topics": topics[:3], "solved": stats.get("solved")}


@app.get("/recommendations")
def recommendations(
    user: Me,
    db: DB,
    source: Literal["leetcode", "codeforces"] | None = None,
    limit: int = Query(5, ge=1, le=10),
):
    source = source or ("codeforces" if user.codeforces else "leetcode")
    cf = source == "codeforces"
    if cf:
        user = db.scalar(
            select(User)
            .where(User.id == user.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if not user or not user.codeforces:
            raise HTTPException(409, "Connect a Codeforces handle first.")
    try:
        choices = (
            recommend.cf_choices(db, user)
            if cf
            else recommend.leetcode_choices(
                user,
                db.scalars(select(Problem).where(Problem.user_id == user.id)).all(),
            )
        )
        if cf and not choices:
            raise HTTPException(
                422, "No unseen rated problems nearby. Sync again later."
            )
        result = recommend.plan(user, choices, source, limit)
        if cf:
            result["cf_dates"] = (user.cf_snapshot or {}).get("solve_dates", {})
            result["completed"] = (user.cf_snapshot or {}).get("completed", [])
        return result
    except codeforces.CodeforcesError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


class ResponseRating(Input):
    problem: str = Field(
        pattern=r"^(lc:[a-z0-9-]+|cf:[0-9]+:[A-Z][0-9]?)$", max_length=160
    )
    result: Literal["solved", "needed_hint", "too_easy", "too_hard"]


def locked_user(db, user):
    return db.scalar(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


class SheetMark(Input):
    item: str = Field(max_length=100)
    done: bool


@app.put("/practice/sheet")
def mark_sheet(data: SheetMark, user: Me, db: DB):
    if data.item not in recommend.SHEETS:
        raise HTTPException(404, "Unknown sheet item.")
    user = locked_user(db, user)
    pilot = user.pilot or {}
    marks = set(pilot.get("sheet", []))
    dates = dict(pilot.get("sheet_dates", {}))
    if data.done:
        if data.item not in marks and not data.item.startswith("az:learning:"):
            dates[data.item] = datetime.now(UTC).date().isoformat()
        marks.add(data.item)
    else:
        marks.discard(data.item)
        dates.pop(data.item, None)
    user.pilot = {**pilot, "sheet": sorted(marks), "sheet_dates": dates}
    db.commit()
    return {"sheet": sorted(marks)}


@app.post("/feedback")
def feedback(data: ResponseRating, user: Me, db: DB):
    user = locked_user(db, user)
    pilot = user.pilot or {}
    ratings = pilot.get("ratings", {})
    if data.problem.startswith("lc:"):
        slug = data.problem[3:]
        choices = recommend.leetcode_choices(
            user, db.scalars(select(Problem).where(Problem.user_id == user.id)).all()
        )
    else:
        choices = (user.cf_snapshot or {}).get("picks", [])
    choice = next((p for p in choices if p["id"] == data.problem), None)
    if not choice or data.problem in ratings:
        raise HTTPException(409, "Refresh your suggestions.")
    if data.problem.startswith("lc:") and data.result in ("needed_hint", "solved"):
        now = datetime.now(UTC)
        problem = Problem(
            user_id=user.id,
            slug=slug,
            title=choice["title"],
            topic=choice["topic"],
            needed_hint=data.result == "needed_hint",
            solved_at=now,
        )
        practice.schedule(problem, now, 0)
        db.add(problem)
    user.pilot = {
        **pilot,
        "ratings": {
            **ratings,
            data.problem: {
                "result": data.result,
                "date": datetime.now(UTC).date().isoformat(),
            },
        },
    }
    db.commit()
    return {"saved": True}


@app.post("/pilot")
def join_pilot(user: Me, db: DB):
    db.execute(text("SELECT pg_advisory_xact_lock(73200420)"))
    user = locked_user(db, user)
    if not (user.pilot or {}).get("joined"):
        count = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.pilot["joined"].as_boolean().is_(True))
        )
        if count >= 10:
            raise HTTPException(409, "All ten pilot places are taken.")
        user.pilot = {**(user.pilot or {}), "joined": True}
        db.commit()
    return {"joined": True}


class Comment(Input):
    message: str = Field(min_length=1, max_length=600, pattern=r"^[^\x00]+$")


@app.post("/pilot/comment")
def comment(data: Comment, user: Me, db: DB):
    user = locked_user(db, user)
    if not (user.pilot or {}).get("joined"):
        raise HTTPException(403, "Join the pilot first.")
    user.pilot = {**user.pilot, "comment": data.message}
    db.commit()
    return {"saved": True}


class Confirmation(Input):
    password: SecretStr = Field(min_length=1, max_length=128)


@app.delete("/me")
def remove_account(data: Confirmation, user: Me, db: DB):
    user = locked_user(db, user)
    if not auth.verify(user, data.password.get_secret_value()):
        raise HTTPException(403, "Incorrect tracker password.")
    db.execute(delete(Problem).where(Problem.user_id == user.id))
    db.delete(user)
    db.commit()
    return {"deleted": True}

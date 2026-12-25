# DSA Practice Tracker

Start with [README.md](README.md) to run the finished app. These chapters
follow the build in order. The first chapter describes our original small
app. The final version also needs the database and environment variables
that the launchers supply. The exercises are optional. Send me your edit
or say **check** and I'll inspect the change and run the relevant tests.

## Milestone 1 — Follow one request

Our first question is small. Can the app answer an HTTP request? A successful
health check tells us the web process can respond. It says nothing about
PostgreSQL or LeetCode.

### Try it

From this prepared Mac workspace, test the app and then start it if stopped.

```sh
./local.sh test
./local.sh
```

Open [the health check](http://127.0.0.1:8000/health) or
[the interactive docs](http://127.0.0.1:8000/docs). In the docs, expand
`GET /health`, select **Try it out**, then **Execute**. Look for HTTP
`200` and the JSON body `{"status":"ok"}`. Press Control+C in the terminal
to stop the server. Restart after editing the code.

### How a request travels today

```text
Browser ── GET /health ──> Uvicorn ──> FastAPI matches the method and path
                                               │
                                               ▼
                                        health() runs
                                               │
                                               ▼
Browser <── 200 + JSON ─── Uvicorn <── FastAPI serializes HealthResponse
```

### Read the code from top to bottom

**main.py** contains the application. One file lets us follow the whole
request. We can split routes into modules when we have several features.

1. `app = FastAPI(...)` creates the object that receives requests and keeps
   a list of routes. The title appears in the docs. FastAPI uses Python
   type hints to describe the API. Flask could also serve this route.
   We chose FastAPI for its built-in integration with Pydantic and API docs.
2. `class HealthResponse(BaseModel)` defines the shape of the reply.
   Inheriting from Pydantic v2's BaseModel gives us validation when we
   create an instance. `status: str` requires a string. A plain dictionary
   is shorter, but this class gives clients a documented field and type.
   Use a model when callers depend on the shape of the data.
3. `@app.get("/health")` is a decorator. When Python imports the file,
   the decorator registers the function below it for that path and method.
   GET is for reading. POST will make sense for asking the app to start a sync.
4. `def health() -> HealthResponse` defines an ordinary function. There is
   no asynchronous work to await here. The arrow is a return type hint.
   Python alone doesn't enforce it. FastAPI uses it to check and document
   the response. `HealthResponse(status="ok")` creates the object that
   FastAPI converts to JSON, a text format clients can read.

**Uvicorn** listens for HTTP traffic and passes requests to the app.
In `main:app`, the first name means the module main.py and the second
means its app variable. We bind to the local computer for development.
Hypercorn could serve the app too. Uvicorn covers this simple use case
with one command.

### How the test works

**test_main.py** keeps checks separate from the running app. **pytest**
finds files and functions starting with `test_`. Its plain Python
`assert` statements make the expected behavior visible. The standard
library's unittest would work too, with a test class and more setup.

FastAPI's **TestClient** uses **httpx2**, an HTTP client library, to send
a request directly to the app in memory. The `with` block opens and closes
the client. This lets us run tests without a listening server. Calling
`health()` directly would miss routing mistakes and JSON conversion.
A live request separately checks that Uvicorn can serve the app.

The first assertion checks the HTTP result. The second converts JSON to a
Python dictionary and checks every field. A server could return 200 with
the wrong data, so we check both.

### Setup files and choices

- **requirements.txt** started with the five packages above and now includes database and auth libraries. Each
  `==` selects the exact version tested here. A full lockfile could also
  pin their indirect dependencies. For this lesson the short list makes
  it easier to see what we use. Install it when setting up a fresh copy.
- **.gitignore** tells Git to skip local tools, the virtual environment,
  generated Python and pytest caches, and a possible future .env settings
  file. This avoids manually filtering generated files every time we commit.
  It cannot protect secrets already committed.
- **.venv/** holds the project's Python environment so installing packages
  here won't change another project's libraries. **.tools/** holds local
  setup tools. Neither directory is source code. We used **uv** to get
  Python 3.12 because the available system Python was 3.9.6. We can run a
  single route locally before introducing Docker Compose and PostgreSQL.

On another machine with Python 3.12 and pip, these commands install the Python packages
without uv. Use the README for the other services. Skip them on this configured machine.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### What broke and what we verified

- The sandbox blocked downloads and the local listening port. Running the
  setup and live check with network permission worked. When uv couldn't
  write its cache during cleanup, we used `--no-cache`.
- The first test passed with a warning. Starlette, the web library behind
  FastAPI's TestClient, recommended httpx2 over httpx. We switched packages
  and ran pytest with `-W error`, which turns warnings into failures.
  One test passed. The dependency compatibility check passed too.
- A real GET to /health returned 200 and `{"status":"ok"}`. GET /docs
  returned 200. We didn't test the docs in a browser. The server was
  stopped after the checks.

### Try it

Change the expected status in test_main.py to `"healthy"`. Run the tests
to see a failure. Make health() return that value and check again.
The HTTP code should still be 200.

## Milestone 2 — Save data between runs

### Where a problem goes

A Python list disappears when the process stops. **PostgreSQL** keeps
tables on disk, lets the API and worker write at the same time and enforces
rules even if a Python check is missing. SQLite is convenient for one
process. Testing with PostgreSQL also exercises the row locks and conflict
handling we'll depend on during sync.

```text
users                              problems
id  login  leetcode                user_id  slug      topic    needed_hint
 7  sam    sample_handle    ──┬──>       7  two-sum   arrays   true
                             └──>       7  3sum      null     null
 8  pat    another_handle   ─────>       8  two-sum   arrays   false
```

**database.py** holds the table definitions and opens sessions.

- **SQLAlchemy 2.0** maps Python classes to tables. `Mapped[int]` describes
  an integer column and `mapped_column(primary_key=True)` gives each row
  an identity. `User` stores the login, hash, public handle and sync state.
  `Problem` stores the latest solve, rating and next review. Plain SQL is
  useful for custom reports. Here the same definitions can drive queries
  and migration comparisons.
- **psycopg** is the driver that speaks PostgreSQL's network protocol.
  The `postgresql+psycopg` prefix picks it. The binary package avoids a local
  compiler setup. An asynchronous driver such as asyncpg is useful for
  async code. We use regular functions and synchronous sessions throughout.
- The **engine** manages connections. A **session** tracks changes for one
  unit of work. `get_db` yields a session and closes it when the request
  ends. `commit()` saves the transaction. `rollback()` discards unfinished
  work. Sharing a global session would mix concurrent requests.
- A foreign key requires a real user. The unique pair `(user_id, slug)`
  allows Sam and Pat to track Two Sum independently. A second insert for
  Sam conflicts. Checking with SELECT alone leaves a race between two
  simultaneous writers. The next_sync index helps find due accounts.
- `TIMESTAMP(timezone=True)` stores an instant. The API uses timezone-aware
  dates. The browser displays local time. A date alone would lose the hour.

### How we change tables

**Alembic** records ordered schema changes. Use it whenever the shape of
stored data changes. Calling create_all can create missing tables but
doesn't give us a reviewed history of changes to existing columns.

| File | Job and reason |
| --- | --- |
| alembic.ini | Locates migrations relative to the project. Credentials stay outside the file. |
| migrations/env.py | Connects the engine and gives Alembic Base.metadata, the table descriptions. A single online path is enough for this app. |
| migrations/script.py.mako | Template Alembic fills for a new Python revision. Keeping the generated template avoids hand-writing revision headers. |
| migrations/versions/470babbc21a0_users_and_problems.py | Creates users before problems because of the foreign key. The reverse operation drops problems first. |
| migrations/README | Short command reminder beside the migrations. |

For a future change, set DATABASE_URL in a development environment,
edit the model, then run `python -m alembic revision --autogenerate -m "describe change"`.
Read the generated operations. A rename can look like a drop and an add.
Run `python -m alembic upgrade head` to apply pending revisions and
`python -m alembic check` to detect differences. Downgrading this initial
revision deletes both tables. We tested that only on a disposable cluster.

**What broke.** The database executables were outside PATH. The sandbox
also blocked PostgreSQL shared memory and socket access. We used the
installed PostgreSQL 19 binaries with permission and a private socket in
the workspace. Existing system databases were left alone. Upgrade,
downgrade, re-upgrade and schema comparison passed.

**Interview.** What separates a migration from a model? The model describes
the desired shape. A migration describes steps to get there. Why a foreign
key? It prevents a problem from pointing at a missing user.

**Exercise.** In test_tracker.py, add an assertion that the second account
can create its own Two Sum after getting a 404 on the first user's entry.

## Milestone 3 — Know who is making the request

**main.py** now also defines Pydantic request models. `Signup` combines
tracker credentials with a public handle. `SecretStr` hides the password in
normal representations. We explicitly extract it only for hashing and
verification. The error handler omits submitted values. Unknown fields
are forbidden, so a client can't choose a user_id. Validation runs before
the route's main logic. Malformed fields get 422. We originally checked names at sync time. Milestone 8 now checks them
before saving, so signup requires the public service to respond.

**auth.py** separates identity checks from route code. A tracker password
is only for this app. **argon2-cffi** uses Argon2 to produce a salted,
one-way password hash. Verification checks a proposed password against
the saved hash. We don't need to recover the original password. A dummy
hash gives a missing login a similar verification step. Tracker logins
are normalized to lowercase to avoid two accounts differing only by case.

**PyJWT** signs a JSON Web Token with the server's secret. The subject
`sub` is the tracker user ID. `exp` is 12 hours later. The token travels
in the Authorization header. Its contents can be read, so it contains no
password. `HTTPBearer` extracts it. `current_user` checks the signature,
algorithm and expiry and loads the user. A server-side session table
would make immediate revocation easier. JWT lets the UI and /docs share
one header-based flow. Signing out clears the in-memory copy. A previously
copied token remains valid until expiry.

### Follow a protected request

```text
Edit Two Sum → PATCH /problems/two-sum + Bearer token + JSON
                           │
               Uvicorn → FastAPI
                           ├─ Pydantic checks the fields
                           ├─ Depends(get_db) opens a session
                           └─ Depends(current_user) verifies JWT → user 7
                                          │
                  owned() looks up user 7 AND slug two-sum
                           ├─ missing → 404
                           └─ update supplied fields → commit → JSON → browser
```

Authentication identifies the user. Authorization limits which rows
they can touch. Returning 404 for a different user's slug avoids disclosing
whether it exists. We use dependencies so every protected route shares
the same checks. Repeating them by hand invites missed checks.

**What broke.** No authentication failure surfaced during testing.
We deliberately tried bad credentials, an invalid token, a duplicate
login and cross-account edits. They returned 401, 401, 409 and 404.

**Interview.** Is a JWT encrypted? This one is signed and readable.
Why hash a password? A database lookup can verify a guess without
storing the original. Does a public handle prove ownership? No.

**Exercise.** Add a test signing in with the uppercase version of an
existing tracker login. Expect 200.

## Milestone 4 — Import recent accepted problems

### Sync diagram

```text
POST /sync → authenticated user ─────┐
                                     ├─→ practice.sync → lock user's row
worker.tick → accounts due now ──────┘           │
                                      read current public handle
                                                ↓
                                    leetcode.py → self-hosted alfa
                                                ↓
                                     public LeetCode data only
                                                ↓
                                validate at most 20 accepted rows
                                  │               │              │
                               errors           empty          valid
                                  ↓               ↓              ↓
                             save status    check /solved    insert or merge
                             keep history   verify handle    preserve ratings
                                  └───────────────┴──────────────┘
                                                ↓
                                   PostgreSQL stores next sync time
                                                ↓
                                      GET /practice → dashboard
```

**leetcode.py** owns the external calls. It uses **httpx2** for short,
synchronous GET requests with a 10-second network timeout. We already
use that library for testing. A second client such as requests would
duplicate the HTTP dependency. The address comes from ALFA_URL, never
from user input. Handles allow letters, digits, hyphens and underscores.
We send no tracker password, bearer token or LeetCode cookie to alfa.
The public handle can appear in alfa request logs.

We built the [pinned alfa source](https://github.com/alfaarghya/alfa-leetcode-api/tree/783321143eb21b847a9b0119a37920f04ba3324a).
Its [accepted query](https://github.com/alfaarghya/alfa-leetcode-api/blob/783321143eb21b847a9b0119a37920f04ba3324a/src/GQLQueries/recentAcSubmit.ts)
has title, slug and timestamp but no stable attempt ID or topic tags.
We call `/{username}/acSubmission?limit=20` and slice `rows[:20]`
as a second guard. Pydantic checks each item. The timestamp counts seconds
since 1970 UTC. We convert it to a timezone-aware datetime. We validate
the whole batch before changing a single practice row.

**practice.py** owns the database rules. We track mastery per problem.
A slug is the stable part of a problem URL, such as `two-sum`.
`ON CONFLICT DO NOTHING RETURNING id` tells us whether an insert created
a row. A newer solve updates the existing time and can move a too-early
review later. An older or equal timestamp changes nothing. A manual
duplicate returns 409 with instructions to edit the existing entry.
A separate table for every attempt could support richer statistics,
but these public fields can't reliably identify individual attempts.
If 25 accepts happen between syncs, at least five fall outside the
window. Add missing problems by hand.

**worker.py** runs independently of web requests. Its loop checks every
minute for up to 50 due accounts. Signup makes the first check due
immediately. Success schedules the next one four hours later. Keeping
next_sync in PostgreSQL lets the worker catch up after a restart. A
request background task would require someone to visit the site. Celery
and a broker would help a larger workload but require more services.

Both callers lock the user with `FOR UPDATE`. A worker that waited for a
manual sync checks the updated due time again. This small app holds a DB
connection during the network request. At larger scale, use a short job
lease and a queue to avoid waiting with a connection open. The upstream
service also has a shared quota. A per-user delay doesn't guarantee
capacity for a large group.

| Observation | What the app does |
| --- | --- |
| Wrong username | Inspect errors even inside HTTP 200. Return 404 when the user is explicitly missing. Correct the handle in the account dropdown. |
| Explicitly private or denied | Return 403. Keep existing data. Retry automatically in four hours. |
| Empty accepted list | Check the public solved count to detect missing users. Otherwise report that history may be private or empty. |
| 429 | Save a one-hour cooldown. Block manual retries during it. |
| Timeout, connection failure or server outage | Return 503. Schedule another check in an hour. |
| Unexpected format | Return 502. Reject the batch and retry in an hour. |

**What broke.** A made-up name and a real account both gave an empty
list. The public /solved endpoint gave an explicit missing-user error
for the made-up name. We added that fallback. In a live replay test,
20 accepts gave 19 distinct problems and then zero new ones. Both
imports ran inside an outer transaction that we rolled back.

**Interview.** What is idempotency? Replaying the same input doesn't
create new practice entries. Why check JSON after a 200? The transport
can succeed while the upstream query reports an error. Why a separate
worker? Scheduled work continues with no open browser.

**Exercise.** Add a test that returns HTTP 200 with an HTML error page
and checks for 502 with unchanged history. Use httpx2.Response with
`text=` instead of `json=`.

## Milestone 5 — Learn from practice

**Manual entry.** POST /problems takes a slug and a past time with a time
zone. The browser converts local time to an ISO string. We derive a title
from the slug so you can add problems even during an outage. No URL
lookup is required. A typo produces a different slug, so copy it carefully.
PATCH accepts just topic and needed_hint. `exclude_unset=True` distinguishes
an omitted value (keep it) from an explicit null (clear it).

**Weak topics.** Mark the main topic yourself with Edit. Use the same
spelling each time. We trim spaces and lowercase it. Unknown, true and
false are different values. An imported problem starts unknown because
LeetCode can't tell us about hints. For each tagged and rated problem,
`weak_topics` counts hints and total ratings. It ranks topics with at
least one hint by fraction, then by larger sample size, then by name.
Two hints in three arrays problems rank above one in four graph problems.
A single hint in one problem ranks first but is thin evidence. We display
both counts. Tracking all historical attempts or automatically fetching
tags could improve the analysis but would need more data or API requests.

**Revision.** The first review is one day after the solve, so an older
manual entry can be due immediately. The schedule is a simple learning
rule, not an estimate of your memory.

| Event | Days until next review |
| --- | --- |
| New solve or used a hint on review | 1 |
| First consecutive solo review | 3 |
| Second | 7 |
| Third | 14 |
| Fourth or later | 30 |

`schedule` clamps the stage to the last list index. A review is timed
from now. It changes the latest rating, so a successful solo review can
remove a problem from a weak count. Editing a label alone preserves the
due date. A fixed weekly reminder would treat easy and difficult problems
alike. A more elaborate spaced repetition algorithm needs more feedback.

**What broke.** No review failure surfaced in tests. We checked the cap,
hint reset, duplicate conflict and that an imported repeat preserves
a manual hint. During browser testing, Two Sum moved from one day to
three days after a solo review and arrays disappeared from the weak list.

**Interview.** Why nullable boolean? Unknown is different from a confirmed
solo solve. Why use a fraction? It accounts for how many problems in
the topic were actually rated. What is the cost of counting? One pass
over n problems and a sort of k topics, O(n + k log k).

**Exercise.** Change the second interval from three to four days.
Add a test that checks the actual due date after the first solo review,
allowing a few seconds for the request.

## Milestone 6 — Browser and HTTP reference

| File | When to open it and why |
| --- | --- |
| static/index.html | Change the sign-in form, dashboard, or problem dialog. Native forms provide keyboard controls without a UI library. |
| static/style.css | Change colors, spacing and the narrow-screen layout. CSS grid stacks the panels on smaller screens. A component kit would add another dependency. |
| static/app.js | Follow a click. The api helper sends JSON and a bearer header, refresh reads the profile and practice list, render builds the visible rows. textContent displays titles and topics as text. A frontend framework would add a build step for one page. |
| main.py | FileResponse serves the entry page. StaticFiles serves CSS and JS from the same origin, so no cross-site API setup is needed. |

A token lives in memory only. Page reload means signing in again. The
worker runs separately. An open dashboard checks for stored results every minute
while visible, skipping edits. This is separate from the four-hour import. The review buttons record a
new attempt immediately. Use Edit to fix an annotation.

| Request | Purpose |
| --- | --- |
| GET /health | Process responds, even when a dependency is down |
| POST /signup | Create account with login, password, leetcode and get a token |
| POST /login | Exchange login and password for a token |
| GET /me | Check public handle and sync times |
| PUT /me/leetcode | Correct handle, retaining all history |
| POST /sync | Fetch recent visible accepts for this account |
| POST /problems | Add a past solve |
| PATCH /problems/{slug} | Set or clear topic and hint |
| POST /problems/{slug}/review | Record a review with needed_hint true or false |
| GET /practice | Get problems in due order, due_now slugs and weak_topics |

Example body for POST /problems in /docs after authorizing

```json
{
  "slug": "two-sum",
  "solved_at": "2025-01-10T09:30:00+05:30",
  "topic": "arrays",
  "needed_hint": true
}
```

**What broke.** No blocker in the browser walkthrough. We tested account
creation, Sync now, the empty state, adding a problem, recording a solo
review and signing out. We removed the local test account afterward.

**Interview.** Why PATCH? Only supplied fields change. Why use
textContent? A title containing markup should be displayed as text.

**Exercise.** Display the original solve timestamp beside the review date
in render using the existing date function. Check it against the time you
entered for a manual problem. The stored solve time advances on newer imports.

## Milestone 7 — Run and verify the stack

### How to read the infrastructure

| File or tool | What it does, when to use it and why |
| --- | --- |
| README.md | Short launch guide and first session. Keep it handy for commands. This notebook explains the decisions in depth. |
| Dockerfile | Builds one Python 3.12 image. Installing requirements before copying source lets Docker reuse the slow layer when code changes. A numeric non-root user runs the program. Separate images for web and worker would duplicate setup. |
| .dockerignore | Starts by excluding everything and adds only build inputs. Local secrets, databases and dependency caches stay out of the build context. Git ignore rules alone do not control Docker. |
| compose.yaml | Describes five services, their private network and a persistent database volume. Compose saves starting each container by hand. The shared YAML block avoids repeating worker and API dependencies. |
| setup.sh | Generates random database and JWT secrets using OpenSSL, writes .env with restrictive permissions if absent and starts Compose. Fixed demo secrets would be shared by every copy. Keep .env private and don't replace it on each restart. |
| local.sh | Prepared Mac shortcut for a workspace without Docker. It creates a private PostgreSQL cluster, runs migrations, starts local alfa, worker and API, then cleans up child processes on exit. Test mode uses a different directory and port. This shortcut depends on prepared tools. Use Compose on a fresh machine. |
| test_tracker.py | Exercises real routes, JWT, PostgreSQL and the scheduled job. Use it when changing any of these. A mock database would miss PostgreSQL constraint behavior. |
| NOTES.md | Explains the project in build order. Update it together with a new feature so decisions and failures are easy to revisit. |

```text
Browser → localhost:8000 → api ──┬──→ db ← migrate (run once)
                                 └──→ alfa → public LeetCode
                          worker ───→ db and alfa
```

**Docker Compose** uses db and alfa as internal hostnames. PostgreSQL 18
in Compose stores its cluster under the named volume. The db health
check runs pg_isready. Once the database accepts connections, migrate
applies Alembic revisions. The API and worker wait for successful migration.
The alfa container builds its own Node application from the pinned Git
commit. Service start doesn't guarantee readiness. Temporary failures
are handled by the sync retry path. Only the API needs the JWT signing key.
On the Mac shortcut, PostgreSQL 19 accepts a private filesystem socket
and alfa listens on 127.0.0.1 port 3300. Don't delete .local or the Docker
volume when upgrading code. They hold different databases.

### Understand the tests

Run `./local.sh test` on this prepared Mac. For Compose see the README.
The pytest fixture opens a transaction, gives FastAPI and the worker
sessions bound to that connection, and rolls the outer transaction back
after every example. A savepoint is a checkpoint inside a transaction.
The app can commit its checkpoint without permanently saving the test
rows. Prefer a dedicated test database even with rollback. PostgreSQL
sequence counters can still advance.

`monkeypatch` temporarily replaces the HTTP client's get function. The
tests supply deterministic replies including empty, private, malformed,
offline and rate-limited cases. This lets us test without causing actual
rate limits. The worker test restricts queries to its disposable user and
runs two ticks immediately to prove that an account isn't imported again
before it is due. The health test remains independent of database queries.

**What broke and what remains unverified.** Docker and its engine were
unavailable on this Mac. We parsed the Compose YAML and checked the shell
scripts. We could run the complete application as local processes and
compile the pinned alfa TypeScript using Node and npm. We could not
verify container image builds, Compose networking or volume persistence.
We ran the scheduler logic directly without waiting four hours. Private
account replies, rate limits and outages were simulated. No user-specific
LeetCode credentials or account were needed.

**Interview.** What is an image? A packaged filesystem and startup
configuration. What is a container? A running or stopped instance of
that image. Why a volume? Data should survive replacing a database
container. Why both live and simulated tests? One checks the real
integration and the other can reproduce rare failures on demand.

**Exercise.** Add a test to test_main.py for GET / that checks status 200
and that the HTML contains the words "Tracker login". Run the suite and
compare the number of passing tests with the original 13.

## Milestone 8 — Personal recommendations and streaks

Open the dashboard, sign in and press **Sync now**. Expand each topic
group and **How are my revisions picked?**. The first seven chapters
describe the build in order. Here is the updated flow.

```text
Signup or edit → /solved → verify public username → save only if valid
Sync now or worker → leetcode.py → self-hosted alfa → public LeetCode
                          ├─ acSubmission → latest 20 accepts → problems
                          ├─ solved → all-time difficulty counts
                          ├─ skill → topic counts by level
                          └─ calendar → UTC days with submissions
                                   ↓
                       PostgreSQL users.stats
                                   ↓
GET /practice → combine saved stats, due problems and local hints
             → personal plan, topic lists, review dates and streak
```

**Username validation.** main.py calls checked_handle before signup or
saving a changed username. leetcode.py reads the public solved count.
Zero solved is valid. A confirmed missing user gets 404. A timeout gets
503 and leaves the existing handle unchanged. The tradeoff is that new
signups and handle changes need a working service. Login still works
offline against the tracker database. A real but mistyped username can
belong to another person. The check cannot prove ownership.

**Profile snapshot.** database.py and migrations/versions/020_profile_stats.py
add a nullable PostgreSQL JSONB column. This stores a structured Python
dictionary as one replaceable snapshot. Old accounts get data on the
next sync. Changing a handle replaces its stats while retaining practice
history. Separate topic tables would help with cross-user reporting.
Here we only read one person's snapshot at a time. Pydantic validates
the public data in leetcode.py. A failed skill or calendar request keeps
the previous snapshot and shows a warning. The last update time tells
you when those numbers were fetched. A visible dashboard reads the
database every minute. Only sync contacts alfa.

**Two different breakdowns.** Easy, Medium and Hard are problem
difficulties. Fundamental, Intermediate and Advanced classify topics.
If Two Sum is tagged Array and Hash Table, that one solve can contribute
twice to the tag totals. Each section displays the number of topics
with positive counts and the sum of the reported tag counts. Expand it
to see each count. The public skill summary doesn't connect specific
recent solves to their tags. Keep using Edit for personal topic ratings.

**Choosing practice.** In practice.py, insights first chooses a due
problem, preferring those marked as needing a hint and breaking ties by
earliest due time. Next it shows the topic with the highest hint fraction
among your labeled problems. Finally it sorts each public skill group by
solved count, then name, and links to a least-practiced topic in each.
A low count can mean a rare topic. It cannot establish that you are weak
at it. Topics absent from the public profile are unknown.

**When to revise.** The dashboard shows the starting time plus the interval
for every problem. A Monday 10 AM solve is due Tuesday 10 AM. If you
review on Wednesday at noon and solve alone, the next review is Saturday
at noon. Choosing Used hint instead schedules Thursday at noon.
The dashboard uses local time for dates and exact 24-hour days for gaps.
Recording a review changes the interval. Editing an annotation does not.

**Daily streak.** activity counts consecutive UTC dates with at least
one public submission. Start from today if active or yesterday while
today is still open. A missed full day breaks the streak. Local reviews
and manual entries do not count. Failed submissions count as practice.
We use the calendar to compute the current run instead of assuming a
reported streak is current. The adapter fetches the previous year if
needed for January or a continuous run. Runs spanning more than two
calendar years may be truncated. A cached or unavailable calendar can
delay credit. The seven-day strip shows which days counted.

**Browser files.** static/index.html provides the summary panels and
expandable explanations. static/style.css stacks them on small screens.
static/app.js renders the data from GET /practice and remembers which
groups were open across refreshes. Using the existing API avoids sending
separate requests to LeetCode on each browser refresh.

**Is this machine learning?** No. These rules are explicit and work on
the first day. A model could later estimate the probability of solving
without help after a given gap. We'd need a history of review dates,
outcomes and intervals, plus a comparison with the fixed schedule on
future reviews. The current latest rating alone isn't that history.

**What broke and how we checked it.** The replay test compared the new
snapshot timestamp as well as the practice data. Now it checks that
the timestamp can advance while everything else stays unchanged.
test_tracker.py also covers wrong handles, preserving the old profile,
personalized suggestions, a stats outage and streaks across January.
All 16 tests passed. The browser test used a sample public profile and
verified the wrong-name error, real profile totals, topic expansion,
calendar, practice plan and revision explanation.

**Interview.** Why cache the snapshot? To avoid a public API call on
every page refresh. Why use UTC? To count each calendar day consistently
across devices. Why separate topic counts from hint rates? One measures
exposure. The other measures reported need for help.

**Exercise.** In practice.py change the seven-day strip to 14 days.
Update the matching assertion in test_current_streak, then run
`./local.sh test`. Ask me to check both files when ready.

## Milestone 9 — Prepare Git and Railway

Git records versions locally. A commit is a named snapshot. Pushing sends
commits to a remote such as GitHub. Deployment builds and starts that version
on a host. These are separate actions. The first local snapshot uses a project
author because this Mac's default Git identity contained the machine name.
.gitignore excludes local secrets, database storage, exports and tools.

For the hosted demo, use the Railway instructions in README.md. The existing
local Mac and Compose commands still use a standalone worker.

```text
GitHub → Railway Docker build → Alembic upgrade → web app + optional worker
                                                      ├─ PostgreSQL
                                                      └─ private alfa → LeetCode
```

- railway.toml describes the Docker build, migration, port, health probe and
  restart settings. It keeps the web deployment settings alongside the code.
  Compose remains useful for local containers.
- database.py selects psycopg 3 for a hosted PostgreSQL URL and hides query
  parameters in database errors. This avoids manually editing a connection
  string containing a password.
- main.py uses FastAPI's lifespan hook to start one optional task. worker.py
  runs the existing tick in a thread so network waits do not block the event
  loop. When EMBED_WORKER is 1, it checks on startup and every 15 minutes.
  It still honors each user's four-hour due time. A sleeping host delays work.
  A separate always-on worker would cost another service.
- PUBLIC_DEMO enables a one-minute request counter for each client address
  and sensitive route. It returns 429 after too many requests. A shared
  store would be needed for multiple web processes. A proxy can cause
  several people to share an address.
- test_tracker.py verifies that the embedded job starts and that excessive
  signup requests are throttled without blocking the health endpoint.

**What changed during setup.** A separate worker would exceed the free
three-service limit after the trial. Combining it with the web process
keeps the app, database and alfa within that count. All 18 local tests
passed. A successful local run cannot verify a remote build or outbound
access from a limited trial.

**Interview.** Does git commit put a website online? No, it saves a local
version. Why run migrations before serving? New code can require new
columns. Why keep alfa private? Only the tracker needs to call it.

**Exercise.** In the demo limiter change the signup allowance to five per
minute, then update test_demo_throttle and run ./local.sh test.

## Milestone 10 — Public demo and walkthrough

The landing page now explains the problem before asking for an account.
static/index.html includes a small Two Sum example, the video player,
a text walkthrough and an account dialog. The example buttons in
static/app.js change only sample text. They never write to the database.
static/style.css rearranges the columns for smaller screens. static/mark.svg
is the Recall icon.

static/recall.mp4 is an original 23-second silent motion graphic. The
scenes use drawn shapes, animated type, clicks, camera moves and wipes.
static/poster.jpg shows the opening before playback. The player loads
the clip on demand. test_main.py requests the first 32 bytes to check
that a browser can seek through the video. A full video loaded at startup
would waste bandwidth on visitors who only want to sign in.

README.md uses docs/cover.svg for the title and docs/tour.gif for a
short looping preview linked to the MP4. GitHub can display the GIF
without a custom script. docs/SETUP.md keeps installation details
separate from the introductory walkthrough.

**Deployment.** The live instance uses Railway PostgreSQL, the author's
alfa Docker image at version 2.0.4 and a Python 3.12 web service. The
Railway integration couldn't access the GitHub repo directly. The live
service downloads a pinned public GitHub archive, checks its SHA-256
digest, installs dependencies, runs Alembic and starts Uvicorn. Updating
main alone does not update that pinned release. Change the pinned
revision and digest together for each release. A connected GitHub
deployment using the Dockerfile and railway.toml would move installation
to build time. Remove the archive startup override when switching.

**What broke.** A passing health check missed an internal network
problem. Signup returned 503 until we set PORT=3000 explicitly on alfa.
A live sample then returned 20 acceptances, 19 unique problems and zero
new entries on replay. Verify signup and the sync flow after deployments.

**Interview.** Why use an immutable commit? We can identify the exact
code running. Why test byte ranges? A player can request part of the
file without downloading it all again.

**Exercise.** Update the example feedback for a hint to explain which
part of Two Sum to recall. Click both choices and check that neither
changes a real account.

## Milestone 11 — Connect a Codeforces account

**Try it.** Sign in to Recall, open **Connect Codeforces (optional)** and
enter a public handle. Save and sync reads up to 100 recent submissions.
The panel shows the number of submissions, distinct solved contest problems
and the last successful update. **Unlink** clears the stored handle and
snapshot. Signing up still requires a public LeetCode handle in this step.

### What travels where

```text
Signed-in student → PUT /me/codeforces → validate public handle
                                               ↓
Manual or scheduled sync → practice.py → codeforces.py
                                               ↓
                           five-minute cache or official user.status
                                               ↓
                       keep IDs, timestamps, verdicts and problem tags
                                               ↓
                 PostgreSQL users row → GET /me → summary for that user
```

- **main.py** reuses the existing JWT identity and database session.
  Send `{"handle":"tourist"}` to link or `{"handle":null}` to unlink.
  A caller cannot provide another person's tracker ID. A public handle
  lookup cannot establish account ownership. An invalid replacement leaves
  the original connection untouched.
- **codeforces.py** uses the [official user.status method](https://codeforces.com/apiHelp/methods#user.status).
  HTTPX2 sends the handle as a query parameter. No Codeforces key, cookie,
  password or source code is required. Pydantic checks fields and omits
  unused author details. One provider-specific file keeps changes to its
  response format away from LeetCode and review scheduling.
- **database.py** and **migrations/versions/030_codeforces.py** add a handle,
  JSONB snapshot and last error. Nullable columns let existing accounts
  keep working. A rolling snapshot is cheap to replace and unlink. A table
  with one row per submission would be better for complete histories.
  No existing practice row is repurposed.
- **practice.py** calls the adapter from the same path used by both the
  Sync now button and worker.py. The providers can fail independently.
  A Codeforces error retains the last good snapshot. A failed LeetCode
  sync can still return an HTTP error even when Codeforces updated.
- **static/index.html**, **static/app.js** and **static/style.css** add the
  optional panel to the existing dashboard. This step keeps the current
  frontend until the React milestone. The panel shows exactly what was
  counted and never adds Codeforces rows to the LeetCode review list.
- **test_tracker.py** checks access control, invalid handles, unlinking,
  caching, malformed data, concurrent calls, worker timing, missing
  upstream services and duplicate IDs. It replaces network calls with
  controlled responses, so tests don't spend the external request quota.

**Two ways of counting.** A submission ID identifies a single attempt.
Problem 100A and problem 101A are different because their contest IDs
differ. A wrong answer plus two accepted submissions on 100A give three
attempts but one solved problem. An exact replay of the same submission
ID adds nothing. The solved count requires an OK verdict and a contest ID.
This is a recent public snapshot, not a lifetime total.

**Request pacing.** A PostgreSQL advisory lock is a shared numbered lock
with a meaning we choose. Every tracker process on the same database uses
the same number. On a cache miss, one transaction gets the lock and keeps
it for two seconds after the network call, including on errors. Another
concurrent request gets 429 and can retry. A Python-only lock would miss
the separate worker process. Holding a connection while waiting is a
trade-off for this small pilot. Independent installations do not share
this lock. Repeated requests for the same linked account within five
minutes reuse its snapshot. This is separate from a resumable training cache.

**What we checked.** The development Mac reported arm64 and 16 GiB RAM.
Python parsed a real sample of 100 Codeforces submissions. All 27 local
tests passed using PostgreSQL. A simulated provider outage kept previously
saved data. The worker test runs due checks directly without a four-hour wait.

### Why training needs its own history

A sample of the last 100 attempts can start halfway through a problem's
history. Calling the first visible submission the first-ever attempt could
create the wrong start date and the wrong seven-day outcome. Never train
from these profile snapshots alone. A model of a new attempt also cannot
use that attempt's verdict, language or any later ratings.

**Planned checkpoints, not measured results.** Use a resumable, paced,
CPU-only pilot of 200 public histories before scaling. Define one example
per first user/problem attempt. Use only information available strictly
before that attempt. Exclude examples with fewer than seven observed days.
Use chronological splits with a seven-day gap for outcomes to mature.
Compare a rating-only baseline, logistic regression and LightGBM using
AUC, log loss and calibration at 2,000, 5,000 and 10,000 users. Keep test
dates and evaluation populations comparable. Report poor performance and
inspect leakage, missing history and rating coverage. Do not claim success
probabilities until validated. Keep revision reminders separate.

The student pilot still needs a React onboarding preview, Today view,
difficulty feedback, a progress view, deletion, backups, error reporting
and day-seven retention measurement. Start with ten students, ask what
confused them and address that feedback before expanding.

**Interview questions.** Why validate before saving? To keep a working
connection if a replacement is wrong. Why use a cache? To avoid repeating
a slow external call. What is leakage? A prediction using information that
would have been unavailable when the decision was made.

**Exercise.** In test_cf_link_and_cache, add a fourth unique submission
that is accepted on a different contest with the same problem index.
Update the expected counts. Run `./local.sh test` and ask me to check it.

## Milestone 12 — Codeforces data pilot

### What are we trying to learn?

Before someone submits code for the first time on a problem, can we estimate their chance of an accepted submission within seven days? This step checks whether we can build useful examples from public records. The [pilot report](docs/codeforces-200.md) contains counts. Recall still uses its existing review schedule. No success predictions appear in the app.

An **example** is one person trying one problem. A **label** is the answer we later observe. A **feature** is a fact we could have known when making the prediction. For example, a rating published yesterday could be a feature. Tomorrow’s accepted submission can establish the label. Giving that answer to the model as a feature is called data leakage.

### Where the data goes

```mermaid
flowchart TD
  A[Student connects handle] --> B[FastAPI checks login]
  B --> C[Existing Codeforces sync]
  C --> D[PostgreSQL account snapshot]
  E[Three public contest rating lists] --> F[Pick 40 people per group]
  F --> G[Download public submissions and rating updates]
  G --> H[Private compressed files on the Mac]
  H --> I[Check one user at a time]
  I --> J[Aggregate Markdown report]
```

The live sync needs only a small recent snapshot. Using its 100 submissions to find first attempts could turn a retry into a new problem. The research command therefore pages back through public history. It runs in this repo on the Mac, outside the web request and the scheduled account sync. It does not sample tracker accounts or need anyone’s login.

### Files and choices

- **`ml/__init__.py`** tells Python these files form a package. Use `python -m ml.collect` from the project folder so both commands share the same code. Putting a long download in FastAPI would tie up the server.
- **`ml/collect.py`** uses the existing HTTP client `httpx2` to call [contest.ratingChanges](https://codeforces.com/apiHelp/methods#contest.ratingChanges), [user.status](https://codeforces.com/apiHelp/methods#user.status) and [user.rating](https://codeforces.com/apiHelp/methods#user.rating). The endpoints supply contest results, submissions and historical rating changes. We avoid scraping profile pages because the API provides structured fields and timestamps.
- **Sampling** uses contests 2053, 2048 and 2051. We found 35,069 distinct handles ignoring letter case. For each we use the last rating among those events dated before 1 January 2025 UTC. This determines a sampling group only. Selecting people by today’s rating would let later performance influence selection. Historical records fetched today can still reflect renames, removals or corrections.
- **`random.Random(173)`** shuffles each sorted group in a repeatable order. We take turns across five groups. At 200 this gives 40 each. The larger runs reuse those people and extend the sample. If a handle is explicitly missing, the next candidate comes from that group. A random sample of all participants would preserve the natural mix better but give fewer examples for smaller groups. Equal user counts still let very active users contribute more examples. Report both per-user and per-example results later.
- **Pacing** uses `time.monotonic()` to measure elapsed time and saves the next permitted wall-clock time across restarts. The collector starts calls at least 2.05 seconds apart and retries temporary errors up to five total attempts. A rate limit can increase the wait. Access denied stops the job. Python’s `fcntl` lock keeps two local collectors from running together on macOS or Linux. A shared service would need coordination across machines. This lock covers the offline job only.
- **Storage** uses Python’s `pathlib` for paths, `json` for simple lists and `gzip` to shrink them. Each finished file replaces a temporary file. On restart a missing file gets fetched again. Pages contain up to 10,000 submissions. The collector merges overlapping pages by submission ID and sorts by time then ID. It holds one history at a time. Keeping everything in memory would grow with the sample. A database could help with concurrent queries later.
- **`.gitignore`** keeps `.cf-data/` and PyCharm’s `.idea/` out of Git. The local roster contains public handles and the cache includes linkable IDs. Treat them as personal data. Compression is reversible. Only publish totals. The existing Docker allowlist leaves the research cache out of the image.
- **`ml/audit.py`** uses `Counter` to add totals and `bisect_left` to count rating updates strictly earlier than a submission. A tied timestamp gives no evidence the rating was available. The audit rejects duplicate IDs, unordered histories and dates beyond the snapshot. The report is generated from the cache so it needs no network.
- **`ml/test_collect.py`** uses pytest’s temporary folders, a fake clock and invented API responses. We can simulate an outage, a 429 response and a restart without consuming API requests. **`test_tracker.py`** also checks that problem B in two different contests counts as two distinct problems in account sync.
- **`README.md`**, **`docs/codeforces-200.md`** and **`static/index.html`** link the commands, results and app FAQ so readers can see what is currently measured. A prediction badge would be premature.

### How to read a seven-day example

1. Keep visible individual programming submissions with a contest ID. Use the pair of contest ID and problem index to identify a problem. Shared problems across different contest IDs may still appear twice. Team submissions and unseen private attempts are outside this definition.
2. Find the earliest retained submission over the whole history. Only then check whether it falls in 2025 or later. Otherwise a December failure and a January retry could look like a brand-new attempt.
3. Suppose a first submission was Monday at noon UTC. Count an OK verdict on that submission or any submission through the following Monday at noon. Even an immediate success needs the full observation window for inclusion. Otherwise recent fast successes would skew the data. Drop windows containing missing or TESTING verdicts. Verdicts are what the API reported when downloaded. A later rejudge could change them.
4. Keep the first verdict, future retries, and future ratings out of prediction inputs. We did not save current problem difficulty or tags as historical features. We need evidence of when a value was known. Codeforces cannot tell us who opened a problem and never submitted. The eventual prediction is conditional on submitting.
5. For later training, split examples by date with seven days for outcomes to mature before each boundary. Keep the evaluation dates and users fixed across sizes. Compare a rating-only baseline, logistic regression and LightGBM. Check ranking with AUC, probability errors with log loss and whether predicted percentages match observed frequencies with calibration.

### Running and resuming

```sh
.venv/bin/python -m ml.collect --users 200
.venv/bin/python -m ml.audit --users 200
.venv/bin/python -m pytest ml -q -W error
./local.sh test
```

Use the same collection command after an interruption. The roster freezes the cutoff once. A rerun in an empty folder will have a different cutoff. Check the report before increasing the size to 2000, then 5000, then 10000. Each stage requires the preceding collection to exist. Two calls per user at 2.05 seconds apart mean about 11 hours 23 minutes for 10,000 users from scratch, before extra pages, retries or outages.

### What broke and how we checked the fix

The sampling test initially expected the contest response order of handle, time, rating. The saved roster uses handle, rating, time. We checked both layouts and corrected the assertion. A simulated outage after page one confirmed the next run starts from page two. A repeated ID in two pages contributes once. A fake 429 with a twelve-second wait checks that retries respect the delay.

### Interview practice

- **Why keep inactive users in the report?** Dropping them hides how many sampled people the model cannot learn from.
- **Why use a date split?** A random split can let later behavior help predict the past.
- **Why keep revision separate?** A previously solved problem tests recall. Our proposed model targets first submissions on new problems.
- **Why test a small sample first?** A broken rule can waste hours of downloads and invalidate every comparison.

**Your exercise.** In `ml/test_collect.py`, in `test_seven_day_window`, move the successful retry for contest 3 from `WEEK + 1` to `WEEK`. Predict which expected count changes. Edit that count and run the offline tests. Ask me to check the diff.

### Pilot verification

On the arm64 Mac the collector logged 403 calls including the three contest lists. The shortest recorded interval was 2.05058 seconds. Repeating the command used zero new calls. All 200 sampling ratings and timestamps matched the corresponding histories. The 8.2 MB cache held 218,245 submissions and 9,985 rating updates. Of 200 people, 188 contributed 31,557 eligible examples. There were 29,248 successes and 2,309 failures. The remaining 12 people had no eligible example. Another 128 user–problem pairs were too recent to label. All 34 project tests passed. We cannot verify invisible attempts, historical verdict changes or performance on new students. The 92.7% solve rate makes raw accuracy misleading. No model was trained in this step.

## Milestone 13 — Scaling to 2,000 users

### What changes and why

We keep the same 200 people and add 1,800 from the original shuffled lists. Each of five rating groups grows from 40 to 400 people. Keeping the original sample helps us see how much evidence we gain as the dataset grows. Drawing a fresh sample could change both the people and the amount of data at the same time. The roster came from historical rated contests, so the results may still differ for a student who has never competed.

### How to repeat this step

Run from the project directory on the Mac after the 200-user pilot.

```sh
caffeinate -i .venv/bin/python -u -m ml.collect --users 2000
.venv/bin/python -m ml.audit --users 2000
.venv/bin/python -m pytest ml -q -W error
./local.sh test
```

The first command uses the same collector and HTTP client. macOS provides `caffeinate -i` to prevent idle sleep while the command runs. Closing a laptop lid can still interrupt it. On Linux omit `caffeinate -i`. Python’s `-u` shows progress without buffering. Run the same command after interruption. It reads completed pages before making requests. Starting concurrent collectors would violate the intended request spacing.

### What each change does

- **`ml/audit.py`** checks the larger sample against every smaller saved sample. `check_extension` compares the original ordered user keys, sampling ratings, dates and the cutoff. A change raises an error before printing the report. Equal group sizes are checked separately. A matching head count alone could hide a swap.
- **`period(first)`** assigns a mature example using only its first submission time. UTC dates avoid daylight saving differences. Validation starts at midnight on 1 January 2026. Test starts at midnight on 1 July 2026. These fixed boundaries let us repeat the experiment at 5,000 and 10,000 users. A random split could put later submissions into training while evaluating earlier ones.
- **`print_split`** counts examples and contributing users in each period. The same user can be in more than one period. Our question concerns future problems for users with history. Holding out entire people answers a different question about brand-new users. We should evaluate that separately before promising results for beginners.
- **`ml/test_collect.py`** uses pytest’s `parametrize` to run one boundary test for both dates. Tests also simulate changed users, a changed cutoff, and immediate successes in the gap. The existing Python libraries are enough for counting and date arithmetic. A dataframe library would add a dependency without simplifying this one-user-at-a-time check.

### Why a gap is necessary

A user submits on 25 December 2025 at midnight UTC. Their seven-day outcome can include a solve exactly at midnight on 1 January. At that instant validation has already started. The rule `first + WEEK < boundary` keeps this example out of training. An attempt one second earlier would finish its window in time. Apply the rule even to immediate successes so that the choice to keep an example never depends on its answer.

```mermaid
flowchart LR
 A[First visible submission] --> B{Seven days observed?}
 B -->|No| C[Leave out]
 B -->|Yes| D{Window touches next period?}
 D -->|Yes| E[Gap]
 D -->|No| F[Assign by first submission date]
 F --> G[Train]
 F --> H[Validation]
 F --> I[Test]
```

Use training data to fit the model, validation data to choose settings, and the test period to measure the chosen model. Freeze the evaluation population for comparisons across sizes. This audit only counts examples. Future feature generation must still check when each input was available.

### Interview practice

- **Can the same person appear in training and testing?** Yes, when evaluating future attempts for returning users and respecting time order.
- **Why count users as well as attempts?** A few frequent submitters can dominate an attempt-level result.
- **Does a time split prevent every leak?** No. Current ratings, revised tags and future verdicts could still leak into historical features.

**Your exercise.** Add an assertion to `test_split_boundaries` for `period(boundary + 1)`. Predict which group it belongs to, then run the offline tests.

### Verification and fixes

The [2,000-user audit](docs/codeforces-2000.md) found 2,326,759 retained submissions. All original users, rating anchors and the cutoff matched. One user–problem pair had an unresolved verdict, 1,272 were too recent and 6,139 touched date boundaries. We excluded them. The remaining 367,085 rows split into 268,066 training, 59,509 validation and 39,510 test examples. Membership and cutoff checks now stop the report if a sample changes.

## Milestone 14 — Measuring the recommender

### How to reproduce it

Install the project requirements first. The Mac uses native arm64 wheels and CPU training. Homebrew’s OpenMP runtime lets LightGBM share work across CPU cores. The web process can run without it.

```sh
brew install libomp
.venv/bin/python -m pip install --only-binary=:all: -r ml/requirements.txt
.venv/bin/python -m ml.train --users 2000
.venv/bin/python -m ml.report > docs/results.md
```

Repeat collection, audit and training at 5000 and 10000. Keep the same roster, cutoff and source versions. Training writes private model files to `.cf-data/`. The initial compact tree file in `ml/model.json` came from the 2,000-user run. Milestone 17 describes the final deployment choice. A larger model should earn deployment through an independent check. Repeated comparisons on one test period make it less useful for future tuning.

### What is inside

- **`ml/requirements.txt`** keeps numerical packages out of FastAPI. NumPy stores dense numbers, SciPy supplies numerical routines used by scikit-learn, and scikit-learn fits linear models, scales columns and measures predictions. LightGBM fits small trees. Threadpoolctl limits numerical parallelism. We use four CPU threads. GPUs and a deep network would add setup for a small table of numeric features.
- **`ml/features.py`** reads one sorted account at a time. A moving cursor admits a past outcome only when its entire seven-day window ended strictly before the next attempt. Binary search finds ratings published strictly earlier. We never use the target verdict, runtime, language or next submission as inputs. A rejudge of historical data is still possible. Training rows are assembled into compact float32 arrays. The learner fits the selected rows in memory. It is not an incremental trainer.
- The nine features are prior rating, position letter as a number, log of one plus mature attempt count, historical success fraction, last 20 success fraction, log of one plus count at this letter, success at this letter, days since the last mature attempt capped at 365 and rating change over up to five updates. We add one pretend win and one pretend loss to smooth small fractions. Log counts reduce the influence of exceptionally active accounts. The letter is visible before opening the problem. Difficulty differs between divisions, so this proxy is imperfect.
- **`ml/train.py`** first fits a sigmoid to the prior user rating alone. This is a reproducible baseline. An Elo-style gap would require a trusted historical problem rating. Logistic regression then learns a weighted sum of all standardized features and maps it to a probability. Scaling is fitted only on training data. LightGBM adds 120 small trees of up to 15 leaves to capture interactions such as a different effect of position for different experience levels. Settings were fixed for comparison.
- For all three, a separate logistic curve maps raw scores to probabilities on validation examples. This is called Platt scaling. It uses two parameters. An isotonic curve would be more flexible but can become unstable in sparse ranges. Test data never fits this curve. Previously observed outcomes can inform later examples after seven days, as in a running app. The rating and model coefficients stay separate. Ratings can change while the fitted model stays fixed.
- **`ml/predict.py`** follows numeric tree branches, sums leaf scores and applies the validation curve. Plain JSON avoids loading executable pickle files and installing the training stack on Railway. The training script compares the small evaluator against native LightGBM on every 37th test row. **`ml/test_features.py`** checks future corrections, same-second ratings, immature history and equality between online and offline feature construction.
- **`ml/report.py`**, **`docs/metrics-*.json`** and **[the comparison](docs/results.md)** give reproducible results. AUC is the chance a random success ranks above a random failure, with ties counting half. Log loss punishes confident wrong predictions. ECE compares average predictions to actual outcomes by probability band. A lower ECE can hide a bad band. We also average loss per person to avoid letting frequent competitors dominate every metric. Calibration and test rows stay fixed to the first 2,000 people across runs.

### What broke

The Mac lacked OpenMP. Installing libomp enabled the arm64 wheel. A scikit-learn warning identified a deprecated regularization setting. Switching from C to its reciprocal alpha produced the same scores. The 2,000-user LightGBM model improves AUC and ordinary log loss over rating alone. Only 63 test examples landed at 50–70% and 51 succeeded. A plausible reason is that participants choose problems they expect to solve. Difficulty information is coarse and very few difficult attempts remain in this band. A useful follow-up is to measure errors by division and validate on a later student sample. Do not rescale scores just to fill five slots.

**Quiz.** Why could a model with excellent average calibration mislead a user who asks for a 60% problem?

**Exercise.** In `ml/test_features.py` add a third future rating and show the first training row is unchanged.

## Milestone 15 — Student pilot

### Product decisions

Students discussing [review habits](https://www.reddit.com/r/leetcode/comments/1bu8xwb/) describe forgetting previous solves. A [Codeforces discussion](https://www.reddit.com/r/codeforces/comments/1p9nszr/how_to_hide_tags_when_upsolving_a_question/) explains how tags can spoil practice. These are anecdotes. We kept a single due review visible and hid reasons and focus tags behind a disclosure. Direct pilot feedback is still needed. We do not collect contact details from those threads.

```mermaid
flowchart TD
 A[React preview] --> B[FastAPI preview]
 B --> C[Public LeetCode skill totals]
 D[Signed-in Today page] --> E[Due review from PostgreSQL]
 D --> F[Recommendations]
 F --> G[LeetCode rules]
 F --> H[Codeforces public history and catalog]
 H --> I[Remove attempted problems]
 I --> J[Score by position with prior history]
 J --> K[Up to five experimental matches and separate alternatives]
 D --> L[Feedback and optional pilot comment]
 L --> M[Same authenticated PostgreSQL account]
```

### Files, decisions and alternatives

- **`ui/today.jsx`** uses React components for Preview, Today, Progress, Pilot and DeleteAccount. State stores pending requests and results. An effect updates suggestions when the linked account changes. Existing **`static/app.js`** supplies the authenticated request helper, memory-only token and refresh. **`static/index.html`** mounts those components alongside the existing practice log. This avoids rewriting working login and editor flows. **`static/today.css`** stacks the daily cards on a phone. The chart counts logged LeetCode solves by UTC date. The streak uses public submission days and has a different meaning.
- **`ui/package.json`** declares React, React DOM and esbuild. **`ui/package-lock.json`** records exact package versions. Build with `cd ui && npm ci && npm run build`. **`static/today.js`** and its license notice are generated. Edit the JSX and rebuild. Serving local assets removes the need for a second web host. **`.gitignore`** excludes installed modules. **`Dockerfile`** and **`.dockerignore`** include the model package but omit the private data cache.
- **`leetcode.py`** calls the self-hosted service to preview public solve counts and topic totals. No account is saved. Low counts suggest low exposure and cannot establish low skill. **`codeforces.py`** reads [public submissions, rating changes and the problem catalog](https://codeforces.com/apiHelp/methods#problemset.problems) under the existing database request lock. Full history is transient. The app keeps a bounded shortlist for one hour and clears it on snapshot replacement. The public catalog is cached for six hours. The latest 100 submissions alone cannot reliably exclude older solves. Over 100,000 submissions triggers an explicit limit.
- **`recommend.py`** removes attempted contest/index pairs, considers current catalog ratings within 400 of the user’s rating (floor 800), and prioritizes tags on recent unresolved problems. The current rating filters candidates only. For an unrated account we use 1,000 as a starting point for rules. Only actual model scores in the requested band enter the probability list. Other options carry no probability. For LeetCode the curated list prioritizes hints and low counts and skips known solved slugs. Private or old unlogged solves may still appear. The Today page takes two new picks and at most one due review. No due review means rest until the next due date.
- **`main.py`** adds preview, recommendations, problem feedback, voluntary pilot enrollment and a short comment. Sign in with the existing JWT. A database lock prevents two people taking the tenth place together. Feedback hides rated picks. Solved or solved-with-hint LeetCode picks enter the review schedule. Codeforces feedback stays separate. Difficulty buttons record subjective difficulty. They do not retrain the classifier automatically. Deletion rechecks the tracker password then deletes owned problems and the account together. Backups can retain earlier copies until expiry.
- **`database.py`** and **`migrations/versions/040_pilot.py`** add nullable signup time, return flag and JSONB feedback. Existing users have unknown signup dates. PostgreSQL JSONB keeps the small pilot simple. A separate event table would make sense for detailed analytics. **`ops/retention.sql`** counts accounts opening the practice dashboard exactly seven UTC calendar days after signup. It excludes unfinished day-seven windows and deleted accounts. A second query reads pilot comments privately. Never publish raw comments.
- **`ops/backup.sh`** creates a restricted PostgreSQL archive and checks its directory with pg_restore. Supply PGHOST, PGDATABASE, PGUSER, credentials via .pgpass and a private BACKUP_DIR outside Git. Test a restore into an empty scratch database with `pg_restore -e -d scratch file.dump`. Archive checks alone do not prove recoverability. The script needs a scheduler and secure storage to protect production. Railway received the schedule and manual backup requests but returned INVALID_ARGUMENT for both. No paid plan change was made.
- **`test_tracker.py`** checks anonymous preview, authenticated picks, filtering, rating buttons, pilot feedback, deletion and unlinked data. The app logs service failures using route templates and response codes. Avoid printing handles, request bodies, tokens and passwords. Railway captures server output.

### What we checked

A local dump restored into a separate database with schema revision 040_pilot. The retention query correctly found no eligible accounts in the empty test database. Headless Chrome exercised preview, signup and feedback with mock responses at 375 and 1280 pixels. No horizontal overflow was detected. Mocked UI tests cannot measure a live provider’s latency. Ten volunteers have not yet been confirmed.

**Quiz.** Why exclude accounts that have not finished their seventh day from the return rate?

**Exercise.** Change the wording of the two empty states in Today so a beginner understands the difference between no review due and no new pick. Rebuild the bundle and ask me to check it.

### Live check and first correction

The preview took 0.4 seconds in one production check. It returned rare tags including Iterator and Suffix Array, which had no matching starter exercise. The preview now ranks topics we can actually suggest and the signup request obtains the same public skill counts. The suggestion explains the count or hint record. A regression test checks the first choice against the preview. The live Codeforces check took 8.7 seconds, produced zero in-band problems and five clearly unscored alternatives for the QA handle. We removed the test link afterward. These are single timings, not service guarantees. Additional tests simulate the tenth pilot place being filled and a dashboard visit on days six and seven.

## Milestone 16 — 5,000-user comparison

The [audit](docs/codeforces-5000.md) retained 930,323 examples from 4,731 people. Of these, 675,424 were eligible for training. The full sample contains 93,216 test-period examples, but the [comparison](docs/results.md) uses the original 39,510. Otherwise a change in test difficulty might look like a model improvement. We also kept the original 59,509 calibration rows.

The same CPU trainer wrote [the new calibration bins](docs/metrics-5000.json). LightGBM AUC rose from 0.6864 to 0.6873. Log loss fell from 0.2070 to 0.2067. That is a small change. We have not established statistical significance. Only 54 test predictions from 29 users fell between 50% and 70%, and 42 were accepted. Despite collecting more people, representation in this band remains poor. The comparison uses rolling histories, so later features may use earlier outcomes only after their windows finish.

**Interview question.** Why can a larger training set produce similar results? A limited set of features can miss important information such as difficulty differences across contests. More rows do not supply that missing information.

**Exercise.** Find the smaller equal-user log loss for the two richer 5,000-user models in the table. Explain why this differs from choosing the best average loss per attempt.

## Milestone 17 — 10,000 users and deployment check

The [final audit](docs/codeforces-10000.md) confirms 2,000 people per rating group, 11,698,143 submission records, 530,236 rating updates and 1,896,222 eligible first attempts. Of 10,000 accounts, 9,495 contributed at least one example and 9,417 contributed training examples. The cache used 383 MB on this Mac. The 20,045 logged calls were spaced at least two seconds apart. Replaying the collector needed zero network calls. The lock blocked an accidental second collector during collection. We improved the message to explain how to read existing reports while a download runs.

**How we chose the release.** Read [all nine comparisons](docs/results.md) and [the 10,000-user calibration bins](docs/metrics-10000.json). The final model used 1,367,180 training rows. The 5,000 and 10,000 runs used the original validation and test populations. The larger LightGBM model showed small gains in ranking, average loss and ECE. Equal weighting per user still favors logistic regression over LightGBM. Larger samples alone have not fixed our limited difficulty signal.

**Second check.** Run `.venv/bin/python -m ml.check_release` after the three training commands. This reads cached histories for the remaining 8,000 accounts and runs the actual lightweight tree evaluator for the 2,000 and 10,000 models on their later test examples. [The output](docs/release-check.json) contains only aggregates. The larger model had slightly better AUC and average log loss, although equal-user loss was slightly worse. For a practice recommender that ranks attempts, we chose the 10,000-user model and kept the uncertainty warning. It still returns fewer than five predictions when the evidence is weak. A separate future cohort is needed to check new students.

**Deployment.** We copied the verified compact file from `.cf-data/10000-LightGBM.json` to `ml/model.json`. The model contains numeric splits and leaf scores. The private roster and raw histories stay out of Git. Rebuild the report with `.venv/bin/python -m ml.report > docs/results.md`. The written interpretation describes this frozen run. Recheck it if you change the data.

**Interview question.** Does 69.3% success across a group of predictions prove that every 60% estimate is accurate? No. A group average can hide errors for particular ratings or problem types.

**Exercise.** In `ml/test_features.py`, add a rating update one second after the attempt and confirm the earlier feature vector stays unchanged. Run `.venv/bin/python -m pytest ml -q`.

## Milestone 18 — Two practice lists and a new tour

**What changed.** Connecting Codeforces used to replace LeetCode suggestions. Today requests both independently through the same JWT login. Try `GET /recommendations?source=leetcode` or `GET /recommendations?source=codeforces`. Omitting the source preserves older clients. A missing link returns 409 for the explicit Codeforces request. The review stays separate.

**Why these picks.** In `recommend.py`, LeetCode uses hints and public skill counts. Codeforces joins visible solo attempts to catalog tags. Each contest and problem index counts once. A later acceptance closes it. A topic with three open problems in ten attempts scores 3 / (10 + 5). The extra five reduce the influence of very small samples. This is a ranking rule, independent of the model’s probability. Tags can overlap. Missing catalog entries, private data and the existing 100,000-submission limit constrain coverage. The cache version prevents old shortlists from masking the change.

**How it works.** `main.py` selects a source. `ui/today.jsx` has one request per list, so a provider error leaves the other available. `static/today.css` highlights each focus. Rebuild `static/today.js` with npm run build inside ui. The new tests in `test_tracker.py` simulate a provider outage and ten retries.

**Presentation.** `docs/index.html` is a standalone GitHub Pages showcase. `docs/.nojekyll` enables plain static delivery. Railway serves the authenticated app and film. `README.md` embeds the animated preview and model frame with links to detailed results. The new `motion/tour.py` animates vector shapes, camera moves, button presses and text with skia-python and sends raw frames to imageio-ffmpeg for H.264 encoding. Run it from the root with those two packages installed. The film uses macOS fonts, lasts 26 seconds and has no audio. The GIF is a short preview for readers who cannot play embedded video. The stills and poster come from the film. `static/index.html` supplies the text walkthrough. A screen recording would be easier to maintain but gives less control over camera movement. The first browser check also matched the walkthrough text. Restricting it to the Today cards fixed the test.

**Quiz.** Why should ten wrong submissions on the same problem count as one open problem? **Exercise.** Add a second unsolved problem to the topic-count test and predict the new totals.

## Milestone 19 — Retro desktop design

The homepage and GitHub Pages showcase take visual cues from [Meet Mac](https://mac-template.webflow.io/). Recall has its own drawing of a smiling computer holding a pencil. The large heading, gray menu, four quick links and outlined windows help a visitor find the preview and practice tools. The previous film remains available in color.

- **static/index.html and docs/index.html** keep the working app and static project page separate. The app uses its existing sign-in, preview, demo and feedback controls. The showcase links to Railway because GitHub Pages only serves static files.
- **retro.css** loads after the base styles. It sets the frame, repeating dot pattern, menu, windows, mobile layout and keyboard focus. At small widths the hero stacks and the shortcuts form a two-by-two grid. Both hosts have copies of the same theme assets. Keeping them local avoids a cross-site dependency.
- **buddy.svg and mac.svg** are original vector drawings for the mascot and menu icon. The eyes blink with CSS unless the visitor prefers reduced motion. An SVG scales cleanly without downloading a video for the effect. **baloo.ttf** provides rounded lettering from the [Baloo 2 family](https://github.com/google/fonts/tree/main/ofl/baloo2). **OFL.txt** carries the license.
- **ui/today.jsx** fixes the singular label for one remaining exercise. Rebuild **static/today.js** with npm run build in ui.

The first browser check caught a missing watch button ID. Restoring it on the tour shortcut fixed the event handler. A screenshot also revealed white text on the redesigned white dashboard. We switched those headings and chart labels to black and repeated the desktop and phone checks.

**Quiz.** Why does a missing HTML ID stop JavaScript from registering later buttons? **Exercise.** Change the mascot hover rotation in retro.css and check that reduced-motion mode still feels comfortable.

## Milestone 20 — Window alignment and retro tour

The old stylesheet used ID selectors to set horizontal padding to zero. These selectors won over the newer section class. The striped bar’s negative margin then pushed it through both borders. We matched the selectors in both copies of retro.css. Each window now reserves 28 pixels on desktop and 20 on phones. Its stripes sit 7 or 6 pixels inside the border. The three explanation columns share rows on desktop and stack on mobile. Hiding overflow alone would leave text against the border.

The first retro release still played the earlier green film. The new motion/tour.py loads the same Baloo font, mac.svg and buddy.svg as the website. It draws monochrome windows, zooms into each example and shows the review changing to three days. Skia renders the vector art and imageio-ffmpeg encodes 1,560 frames at 60 fps. The film is a silent illustration with example accounts. We regenerated the poster, GIF and GitHub stills from the new film. The HTML uses versioned asset links so browsers can pick up the replacement.

**Quiz.** Why can an older CSS rule win even when a newer stylesheet loads last? **Exercise.** Inspect the FAQ padding in browser developer tools at 375 and 1024 pixels.

## Milestone 21 — Signed-in retro layout

**What broke.** Short sample names looked fine. A 50-character handle and 60-character topic pushed the expanded dashboard past a phone screen. The week wrapped into multiple rows. Some counts still used green, orange or brown and the action buttons wrapped unevenly.

**How the fix works.** The app loads `static/tracker.css` last in `static/index.html`. It sets consistent window spacing, long-word wrapping, aligned form controls, monochrome borders and larger tap targets. Dialogs scroll on short screens. A seven-column grid keeps the week together. In `static/app.js`, a date and submission label accompany each day. CSS puts the check mark above its label. Hiding horizontal overflow would have concealed some text and controls.

**How to check it.** Install Chrome and run `npm ci --prefix ui` from the repository root. Run `node ui/layout.cjs` and `node ui/layout.cjs stress`. The UI package and lock file include Playwright Core as a development tool. It drives Chrome against local files and invented account data so no real progress changes. The test expands the account, Today, Codeforces, pilot, deletion and topic panels, checks the current window insets and colors, opens the problem editor and tests the due filter. Twelve widths from 320 to 1440 pixels exercise the layout. Real phone keyboards and other browser engines still require separate checks.

**Interview question.** Why try a maximum-length name? An unbroken word can force a column beyond the viewport even if its container uses a percentage width.

**Exercise.** Add a 412-pixel viewport to the width list and rerun the stress check.

## Milestone 22 — Topic sheets and the next ten

**Start here.** Today keeps one due review separate from the next ten suggestions for the selected platform. Try two of them. Open Why & feedback to record the outcome. Topics is a checklist, Reviews is your timed queue, Progress shows skill counts and Account contains handles and deletion. The earlier page stacked these workflows and repeated problems below the fold. The new navigation shows one at a time.

**Data.** static/sheets.json is a local index of public titles, topics and links from [CP-31 by Priyansh Agarwal](https://www.tle-eliminators.com/cp-sheet), [Codeforces tags](https://codeforces.com/api/problemset.problems) and [Striver A2Z](https://takeuforward.org/prep-hub/strivers-a2z-dsa-sheet). It has 372 CP exercises across 12 ratings, 453 A2Z exercises and 41 distinct lessons. Basic Hashing appears twice in the syllabus. We count it once and omit contest placeholders. Five ambiguous CP names were checked by opening the original links. One primary tag keeps totals additive. Search includes secondary tags. A live catalog fetch would add an external dependency to every visit. Refresh this snapshot separately when the source curriculum changes. Some links need provider access and lessons without their own public URL lead to the syllabus.

**Flow.** ui/today.jsx asks main.py for a limit of ten. Five remains the API default. recommend.py removes prior feedback and manual marks, ranks new suggestions and caches matching accepted CP IDs from eligible solo history. codeforces.py merges recent accepts on sync and resets automatic matches when the handle changes. Recommendations can return fewer when the eligible pool runs out. The ratings-based backup is labeled separately from predictions.

**Progress.** ui/Sheets.jsx compares 274 distinct mapped A2Z entries against the Recall LeetCode log. Each sync sees at most 20 recent accepts. Missing history can be checked manually. A sheet mark does not create a review or submit code to either platform. PUT /practice/sheet validates the ID and updates a set under the account row lock. The existing JSONB field keeps these small checklists simple. At higher write volume use a row per user and item with a unique constraint. Manual marks belong to the tracker account across handle changes. Imported log entries remain part of that account. Deleting the account removes marks.

**Tests and maintenance.** test_tracker.py covers account isolation, bounded results, repeated marks and CF handle changes. ui/layout.cjs switches panels and searches a CP title at twelve widths. static/index.html and static/tracker.css supply the panels and responsive grids. Rebuild static/today.js from ui with npm run build. Avoid editing the bundle directly.

**Interview check.** Why use contest ID and index? Titles repeat. Why PUT? Repeating the same checked state leaves the same result. Why separate lessons? Watching a lesson provides no evidence of an accepted submission. Exercise — change the sheet page size and check the final partial page.

**Correction after checking shared links.** The source listed 289 LeetCode links, including 15 repeated targets. For example, an ordinary inorder traversal and its Morris variant linked to the same judge. Keep one automatic mapping per slug and let students check the other techniques manually on Take U Forward. The catalog test now rejects duplicate automatic mappings.

## Milestone 23 — A simpler workspace and seven-day charts

**Goal.** Make the first action obvious. The public page starts with a LeetCode handle preview. Students can try it without giving Recall an account password. On the signed-in page, a review and the next ten suggestions stay separate. Topics holds CP-31, Striver A2Z and the lessons. Account holds both handles, feedback and deletion.

**Design.** static/index.html and docs/index.html use the same type, spacing and line chart style. The project page links into the running app for account actions. static/studio.css replaces the previous stacked stylesheets on the app. Its copy in docs keeps GitHub Pages independent of the app server. Copy it after editing and check both sites. Each site bundles steps.svg, the Patrick Hand font and hand-OFL.txt. Only the plotted labels use handwriting. Normal text stays readable in forms, search results and long problem lists. The old design used a mascot and many boxed panels that made long pages harder to scan.

**How the graph works.** ui/today.jsx builds seven UTC date keys, counts each saved problem by its latest solved_at, then adds the counts from left to right. For daily counts 1, 2, 0 the plotted totals are 1, 3, 3. The page renders a small SVG directly without a chart dependency. The landing chart is an example. The private graph is derived from your own log. It counts problem rows, so a later solve can move a problem into a different day. It cannot reconstruct every submission or review. Checkboxes alone do not create dated solve rows. A separate event table would be needed for a permanent timeline. The public LeetCode streak measures activity separately.

**What broke.** A narrow layout let the review card cover the graph. Explicit grid placement separates the blocks. A React portal was mounted inside Today and disappeared on Progress. The two views now mount their graphs independently. ui/layout.cjs checks visibility, running totals, overflow, review overlap, preview-to-signup and all five views, including unusually long values. Run node ui/layout.cjs and node ui/layout.cjs stress under Chrome after rebuilding static/today.js from ui.

**Film.** motion/tour.py uses Skia to draw six example scenes and imageio-ffmpeg to encode 26 seconds of silent 1080p video at 30 fps. The progress line and pointer are animated from time, so frame rate changes do not alter the duration. static/recall.mp4 and static/poster.jpg are for the app. docs/plan.jpg and docs/tour.gif are the project previews. The example data contains no student accounts. A real screen recording would require a separate sanitized demo account.

**Interview practice.** Why use UTC? Everyone gets the same day boundaries. Why keep the text summary? It explains the line even if someone cannot see the graph. Why test overlap as well as width? Two elements can fit horizontally and still cover each other. Exercise — sketch the graph for 0, 1, 0, 2, 0, 0, 1 before checking the running sum.

## Milestone 24 — Choosing a problem and reading the calendar

**Finding a sheet.** Students had to guess that Topics contained CP-31. The app and project page (static/index.html and docs/index.html) link directly to #cp31 and #a2z. static/app.js opens sign-in when necessary. ui/today.jsx reads the requested sheet after login. Both studio.css files give each source a consistent colour and a written name. A mobile rule hid all navigation links except one. Scoping it to the header restored the sheet links.

**Choosing today's work.** ui/Sheets.jsx shares sheet progress with Today. It checks saved marks and known solves before choosing an unfinished exercise in sheet order. Try the CP-31 rating filter to narrow the list. The other two cards use LeetCode topic rules and Codeforces predictions or rating matches. A revision is a separate decision about something you already solved. Only a model estimate is a predicted probability.

**Two ways to practise.** static/sheets.json stores TUF paths and available LeetCode matches for Striver exercises. CP-31 opens the original Codeforces problem. Expand Related A2Z practice when offered to try a different exercise on the same topic. Matching by title alone could send a student to a different task and falsely mark both solved. Each problem keeps its own identity.

**Reading the heatmap.** codeforces.py and recommend.py collect dated accepts. main.py combines known dates with saved feedback and new sheet checks. calendar_days keeps the latest known solve per problem, groups by UTC day and sends counts to ui/Heatmap.jsx. A repeat can move a square's count. Failed submissions do not make it darker. Older undated marks and missed LeetCode solves outside the last 20 cannot be reconstructed. A full attempt log would support repeat counts but needs historical data. Tap a square for its exact count. Phones show shorter windows so days stay readable.

**Checking changes.** static/today.js is the built React bundle. motion/tour.py renders the updated example in static/recall.mp4 and docs/tour.gif. test_tracker.py checks date handling. All 52 tests passed. ui/layout.cjs ran with typical and long text at 12 browser widths from 320 to 1440 pixels, including signing back in via the CP-31 link.

**Interview practice.** Why use a map keyed by problem ID? Multiple sources can report one solve. Why retain a date instead of a boolean? A check tells us completion but cannot tell us which day to colour. Exercise — predict the calendar counts if A was solved Monday and again Tuesday and B was solved Tuesday. Check your answer against calendar_days.

## Milestone 25 — Profile history in the heatmap

**Why three views?** A submission is a try. A solve means an accepted answer. Three wrong attempts and one success give four submissions and one solve. Adding the two measures would make the total misleading.

**Sync workflow.** The scheduled worker and Sync now both use leetcode.py. We used to keep only active dates for streaks. Now we request this year and the previous year, decode the public submissionCalendar and keep counts for the last 365 UTC days. January needs the previous year too. The existing stats JSON stores the counts without a schema change. If a profile request fails, practice.py keeps the previous snapshot. Public counts cannot reconstruct old problem names or verdicts. Recent accepted imports stay limited to 20 per sync.

**Where to look.** main.py returns the signed-in user's counts and cached Codeforces dates. ui/today.jsx passes them to ui/Heatmap.jsx, which switches between logged solves, LeetCode submissions and Codeforces solves. The existing recommendation request fills in eligible public Codeforces history. A problem solved twice contributes only its latest acceptance. A separate submission history table would help track retries but would need additional data. The buttons use static/studio.css. static/index.html loads the rebuilt static/today.js.

**Testing and interview practice.** test_tracker.py checks the 365-day cutoff and that attempts never create reviews. ui/layout.cjs switches sources across phone and desktop sizes. Why distinguish missing from empty data? A missing calendar needs a sync. An empty calendar can be a successful sync with zero activity. Exercise — change the test to 12 submissions and predict which counts should stay zero.

## Incident — Railway 404 after a GitHub rename

Railway still mapped the domain to port 8000, but no web process was running. The restart logs showed Archive mismatch before FastAPI started. GitHub returned the same repository ID for dsa-tracker and dsa-helper. Renaming the top-level folder changed the compressed bytes even though all 94 tracked paths and file contents matched commit 6ce21f4.

We kept the original download URL and commit, verified the new archive against Git, updated its pinned SHA-256 in Railway and stopped assuming a fixed extracted directory name. The process still checks the archive before running it. A future rename or archive repack could require a fresh checksum. Building a Docker image once and restarting that image would remove the dependency on GitHub downloads at boot.

Interview question — Why did restarting alone fail? Each restart repeated the same failed integrity check. Check the deployment logs and the public health route separately.

## Testing GitHub deployments

A GitHub push updates the branch. Railway separately needs a linked GitHub contributor account and permission for its GitHub App to read this repo. Local Git permissions alone cannot grant that access.

Use a harmless link change to test delivery. Compare the new main commit with the Railway deployment's commit, then check that the public page serves the changed link. The /health route can still return OK from the previous release. A manual deploy would test the build but would leave the automatic trigger untested.

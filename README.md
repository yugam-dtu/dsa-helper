<div align="center">

# ↻ Recall

**Open a practice sheet, try a personal suggestion or review a past solve.**

[Open Recall ↗](https://recall-production-ca6f730a.up.railway.app/) · [Watch the 26-second film](https://recall-production-ca6f730a.up.railway.app/#film) · [API playground](https://recall-production-ca6f730a.up.railway.app/docs)

[![Recall tour with review scheduling, Codeforces picks and topic practice](docs/tour.gif)](https://recall-production-ca6f730a.up.railway.app/#film)

</div>

| 🟢 Review | 🟠 LeetCode | 🔵 Codeforces |
|---|---|---|
| **Two Sum** | **Daily Temperatures** | **Watermelon** |
| You needed a hint yesterday. Try it from memory. | Stacks needed hints on 3 of 5 rated solves. | Two math problems still need an accepted solution. |

*Illustrative plan.* [Preview your topics](https://recall-production-ca6f730a.up.railway.app/) with a public LeetCode username. Sign up, open **Account** and choose **Connect Codeforces** to see both lists. Open **Why this problem?** for the reasoning.

## Find your next problem

[CP-31 · 372 problems](https://recall-production-ca6f730a.up.railway.app/#cp31) · [Striver A2Z · 453 problems](https://recall-production-ca6f730a.up.railway.app/#a2z)

Today shows the next unchecked problem on each sheet alongside LeetCode and Codeforces suggestions. Filter CP-31 by rating and topic. A2Z includes TUF links and 274 LeetCode matches. Related A2Z exercises on a CP-31 row are separate practice.

The LeetCode calendar shows daily public submission counts, including unsuccessful attempts. Codeforces shows the latest known acceptance per eligible problem. Logged solves uses the latest known dated solve per problem over 365 UTC days. Tap a day for its count. Older LeetCode history may be incomplete because each sync sees only 20 recent accepts.

## How well does it predict a solve?

[![LightGBM test AUC of 0.688 on a study of 10,000 accounts](docs/model.jpg)](docs/results.md)

| Rating alone | Logistic regression | LightGBM |
|:---:|:---:|:---:|
| 0.558 AUC | 0.677 AUC | **0.688 AUC** |

The model estimates acceptance within seven days of a first Codeforces submission. Only 44 of 39,510 test attempts scored 50–70%. Recall labels those estimates experimental and separates unscored alternatives. LeetCode uses hints and topic counts.

[View all nine results](docs/results.md) · [Training guide](NOTES.md#milestone-14--measuring-the-recommender) · [Setup](docs/SETUP.md)

<details><summary><strong>Explore review scheduling, architecture and local setup</strong></summary>

## How a review works

Imagine solving Two Sum on Monday at 10 AM. Your first review is due Tuesday at 10 AM. You actually revisit it Wednesday at noon. What happens then?

| Your Wednesday result | Next review | Why |
| --- | --- | --- |
| Used a hint | Thursday at noon | Bring the idea back in one day |
| Solved alone | Saturday at noon | Space the next attempt three days out |

Subsequent independent reviews extend the gap to **7, 14 and 30 days**. A hint resets it to one day. Each row shows the date and interval behind the decision.

## What to practice today

| Dashboard signal | How Recall uses it |
| --- | --- |
| Overdue solves | Prioritizes due problems with hints, then the earliest due date |
| Hints by topic | Ranks tagged problems by the fraction needing help. Unrated solves stay out of the denominator |
| Fundamental, Intermediate and Advanced | Suggests a less-practiced topic in each reported skill group. Low exposure alone doesn't prove weakness |
| Easy, Medium and Hard | Shows the public profile totals separately from overlapping skill tags |
| Seven-day calendar | Counts consecutive UTC days with public submissions, including failed attempts |

LeetCode reviews use explicit rules. A trained model estimates seven-day success for new Codeforces problems. The [walkthrough in NOTES.md](NOTES.md) includes examples, trade-offs, debugging notes and exercises.

## Under the hood

```mermaid
flowchart LR
    A[Browser] -->|HTTPS + JWT| B[FastAPI]
    B -->|Sync now| C[Sync logic]
    D[Scheduled worker] --> C
    C --> CF[codeforces.py] --> API[Official Codeforces API]
    C --> E[leetcode.py]
    E --> F[Self-hosted alfa]
    F --> G[Public LeetCode data]
    C -->|Insert or merge| H[(PostgreSQL)]
    B <-->|SQLAlchemy| H
    H --> I[Due dates and hints]
    I --> B
```

- [FastAPI and Pydantic](main.py) validate input. [Argon2 and JWT](auth.py) handle passwords and signed sessions.
- [SQLAlchemy 2.0](database.py) maps rows to Python objects. [Alembic](migrations/versions) versions the schema. Each tracker user can have only one row per problem slug.
- [The adapter](leetcode.py) keeps upstream response formats in one place. [The scheduler](worker.py) and manual requests share [the same import and review rules](practice.py).
- [HTML, CSS and JavaScript](static) serve the app from the same origin as the API.

## Run it locally

With Docker Compose, OpenSSL and a POSIX shell installed, run the following commands.

```sh
git clone https://github.com/yugam-dtu/dsa-tracker.git
cd dsa-tracker
./setup.sh
docker compose ps -a
docker compose exec api python -m pytest -q -p no:cacheprovider
```

Open [localhost:8000](http://127.0.0.1:8000/) or the [local API docs](http://127.0.0.1:8000/docs).
See the [setup guide](docs/SETUP.md) for database storage, deployment and shutdown. The test suite exercises authentication, account isolation, duplicate prevention, review timing, calendar boundaries, throttling and upstream errors against PostgreSQL.

## Limits and privacy

- The public tracker is a learning project. Use a unique password. Refreshing the page signs you out. There is no email recovery.
- A public handle check confirms existence, not ownership. Recall stores the public handle, a tracker password hash, practice history and cached public stats. The hosted database is separate from local copies.
- The [self-hosted alfa API](https://github.com/alfaarghya/alfa-leetcode-api) returns a rolling window of accepted submissions. More than 20 between syncs can leave gaps. An empty result can also mean private history.
- Sync targets a four-hour interval while the service is running. Hosting sleep, limited trial credits, caches and rate limits can delay updates. A manual sync can refresh the list sooner.


</details>

Built by [Yugam Grover](https://github.com/yugam-dtu) · [Learning notes](NOTES.md) · [React source](ui/today.jsx) · [Motion design](motion/tour.py)

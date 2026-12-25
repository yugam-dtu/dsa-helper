[![Recall · Know what to solve again](docs/cover.svg)](https://recall-production-ca6f730a.up.railway.app/)

<div align="center">

**[Open Recall](https://recall-production-ca6f730a.up.railway.app/)** &nbsp; · &nbsp; **[Watch the 23-second film](https://recall-production-ca6f730a.up.railway.app/#film)** &nbsp; · &nbsp; [API playground](https://recall-production-ca6f730a.up.railway.app/docs) &nbsp; · &nbsp; [Build notes](NOTES.md)

</div>

## Why I built Recall

Two weeks after getting *Accepted* on Two Sum, could you still find the complement in one pass? The green check doesn't tell you whether you needed a hint or when to try again.

**Recall turns a LeetCode history into a short daily practice plan.** It brings back problems when they are due, makes the ones you needed help with easy to find, and explains the reason behind each recommendation.

<div align="center">

[![Animated preview of reviewing Two Sum and scheduling the next attempt](docs/tour.gif)](https://recall-production-ca6f730a.up.railway.app/static/recall.mp4)

[Play the full 1080p video](https://recall-production-ca6f730a.up.railway.app/static/recall.mp4) · Silent, 23 seconds · Illustrative data

</div>

## Try it in a minute

1. **[Open the app](https://recall-production-ca6f730a.up.railway.app/)** and try the Two Sum example. Click **Used a hint**, then **Solved alone** to see how the date changes. No account is required for the example.
2. **Start practicing** with a separate tracker login and your public LeetCode username. Never enter a LeetCode password or session cookie.
3. **Sync now** to import your latest 20 accepted submissions and load your all-time stats. Use **Add problem** to fill older gaps.
4. **Open Due only** and retry a problem from memory. Choose a result after you finish. Use **Edit** to correct a topic or hint without starting a new review.

## Optional Codeforces sync

After signing in, expand **Connect Codeforces** and save a public handle.
Recall reads the latest 100 public submissions through the official API.
**Sync now** and scheduled checks update both providers. The snapshot is
cached for five minutes. Unlink to remove it. These counts are separate
from LeetCode reviews.

## Today and the student pilot

Preview your least-practiced LeetCode topics before signup. After signing in, **Today** shows one due review when available and up to two fresh practice problems. Open **Why this problem?** when you want a topic hint. Record how it went, see your weekly chart, or join the first ten volunteers under **Student pilot**. We ask what confused you. Please leave private information out of feedback.

The experimental Codeforces model trained on 1,367,180 examples from a sample of 10,000 accounts. It reached 0.688 AUC on the fixed test set versus 0.558 for the rating-only baseline. The model uses historical ratings and practice patterns. It rarely produces five trustworthy matches in the 50–70% range. Recall lists unscored alternatives separately. LeetCode suggestions use topic rules. Review dates always follow the existing schedule.

**[Model results and calibration](docs/results.md)** · [Pilot data](docs/codeforces-200.md) · [10,000-user audit](docs/codeforces-10000.md) · [Training instructions](NOTES.md#milestone-14--measuring-the-recommender)

For UI changes, run `cd ui && npm ci && npm run build`. The compiled React assets ship with FastAPI. Use **Delete account and data** to remove your tracker account. See [pilot operations](NOTES.md#milestone-15--student-pilot) for retention definitions, backups and limitations.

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

Built by [Yugam Grover](https://github.com/yugam-dtu).

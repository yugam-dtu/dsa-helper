# Recall setup guide

## Original development workspace only

From the project directory, run `./local.sh` if the app is stopped. Keep the
terminal open. Control+C stops this launcher and its services. Run
`./local.sh test` in a second terminal for a separate test database.
The shortcut uses the prepared .venv and .tools/alfa build, PostgreSQL 19
under /Library and Node from PATH or the local ChatGPT installation.
Practice data and a signing key live in **.local/**. Keep that folder.

## Fresh checkout with Docker Compose

Use a running Docker engine with Compose v2, a POSIX shell and OpenSSL.
On macOS, start Docker Desktop first. Run from this folder.

```sh
./setup.sh
docker compose ps -a
docker compose logs --tail=30 api worker migrate
docker compose exec api python -m pytest -q -p no:cacheprovider
```

The first build needs internet. The script creates a private .env once and
starts the stack. A completed migration should exit with code 0. Only the
API publishes a host port. If port 8000 is occupied, stop the local launcher
first. Re-run `./setup.sh` after changing code. Stop with `docker compose down`.
Keep the .env and volume. Adding `-v` would erase the database.
The Docker volume and Mac shortcut have independent accounts and histories.

## First session

1. Create a tracker login, a separate password (10–128 characters) and
   enter your public LeetCode username. Never supply LeetCode credentials.
2. Click **Sync now**. Use the account dropdown to fix the username.
   Sync runs roughly every four hours while the worker runs. A sleeping Mac
   can't run jobs. The visible dashboard checks for saved results every minute.
3. **Edit** a problem to add a topic and whether you needed help. Use
   **Add problem** for older solves. For the URL ending in /problems/two-sum/
   enter `two-sum`. Each user has one row per slug.
4. **Due only** shows your revision queue. After re-solving, choose **Used
   hint** or **Solved alone** to schedule the next review. Editing a label
   alone doesn't count as a review.
5. Reloading signs you out. Your data stays in PostgreSQL.

For /docs, execute POST /signup or POST /login, copy just access_token
into **Authorize**, then try GET /practice. Keep the token private.

This is a local learning app. Before a public deployment, add HTTPS, login
and signup throttling, credential recovery, monitoring and database backups.

## Personal dashboard

Signup and handle changes require the public username check to succeed.
After upgrading, reload the page, sign in and click **Sync now**. Expand
Fundamental, Intermediate and Advanced for topic counts. Tag totals
overlap. The daily streak counts UTC days with any public LeetCode
submission. Read **What to practice today** for recommendations and
**How are my revisions picked?** for the schedule. See milestone 8 in
[NOTES.md](../NOTES.md) for the rules and a full example.

## Railway demo deployment

Use one web replica and three services. Keep the database and alfa private.
The cloud database starts empty. Local accounts, passwords and history
stay on the Mac. Never commit a .env file or paste secrets into the README.

1. Add a Railway PostgreSQL service named `Postgres`.
2. Use the Docker image `alfaarghya/alfa-leetcode-api:2.0.4` or build the [alfa service](https://github.com/alfaarghya/alfa-leetcode-api)
   from its own Dockerfile as `alfa`, using the revision pinned in
   compose.yaml where possible. Set PORT to 3000 and keep it private.
3. In the existing Recall web service, connect `yugam-dtu/dsa-helper` on
   branch `main` and enable automatic deployments. Give the Railway GitHub
   App access to this repository. Leave the commit unpinned. Keep the
   PostgreSQL and alfa sources unchanged. Use these service variables.
   Set JWT_SECRET to a fresh random value of at least 32 characters using a
   secret generator. Keep it stable between deploys.

   | Variable | Value |
   | --- | --- |
   | DATABASE_URL | `${{Postgres.DATABASE_URL}}` |
   | ALFA_URL | `http://${{alfa.RAILWAY_PRIVATE_DOMAIN}}:3000` |
   | EMBED_WORKER | `1` |
   | PUBLIC_DEMO | `1` |

4. railway.toml runs migrations before starting the app. Confirm the build,
   private database connectivity and ability to fetch public data from alfa.
   Only the web service needs a public HTTPS domain. Test an invalid handle,
   signup, login and two consecutive syncs before sharing the URL.

Verify the source change by pushing to main and matching the deployment
commit to `git rev-parse HEAD`. Check the Docker build, migration output,
`/health` and a real sign-in. Remove any legacy archive download command
from the web service once the repository build is configured. A restart
should run Uvicorn from the built image. If a release fails, inspect the
build and runtime logs and verify the previous healthy deployment before
retrying. Avoid rolling back a database migration without checking that
the earlier application can read the new schema.

On a sleeping service, sync resumes when it wakes. Free credits can run
out. See [Railway's plan limits](https://docs.railway.com/pricing/free-plan).
The in-memory demo limiter resets on restart and depends on the client
address reported by the server. It is intended for a small demo. Before
a wider rollout verify proxy settings, add shared abuse controls, backups,
monitoring, and account recovery.

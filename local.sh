#!/bin/sh
# Shortcut for the prepared Mac workspace. For a fresh clone, use setup.sh.
set -eu
cd "$(dirname "$0")"
umask 077
export PATH="$PWD/.venv/bin:/Library/PostgreSQL/19/bin:$PATH:/Applications/ChatGPT.app/Contents/Resources"
state=.local
port=55433
if [ "${1:-}" = test ]; then
  state=.tools
  port=55432
fi
mkdir -p "$state"
db="$PWD/$state/db"
if [ ! -f "$db/PG_VERSION" ]; then
  initdb -D "$db" --auth-local=trust --auth-host=reject -U tracker -E UTF8 --locale=C
fi
if [ ! -f "$state/key" ]; then openssl rand -hex 32 > "$state/key"; fi
export DATABASE_URL="postgresql+psycopg://tracker@/postgres?host=$db&port=$port"
export ALFA_URL=http://127.0.0.1:3300
export JWT_SECRET="$(cat "$state/key")"
pg_ctl -D "$db" -l "$PWD/$state/pg.log" -o "-k '$db' -h '' -p $port" start
cleanup() {
  if [ -n "${worker:-}" ]; then kill "$worker" 2>/dev/null || true; fi
  if [ -n "${alfa:-}" ]; then kill "$alfa" 2>/dev/null || true; fi
  pg_ctl -D "$db" stop
}
trap cleanup EXIT
trap 'exit 0' INT TERM
python -m alembic upgrade head
if [ "${1:-}" = test ]; then
  python -m alembic check
  python -m pytest -q -W error
  exit
fi
(cd .tools/alfa && exec node -e "require('./dist/app').default.listen(3300,'127.0.0.1')") &
alfa=$!
for attempt in 1 2 3 4 5; do
  if curl -fs http://127.0.0.1:3300/ >/dev/null; then break; fi
  sleep 1
done
kill -0 "$alfa"
python worker.py &
worker=$!
python -m uvicorn main:app --host 127.0.0.1 --port 8000

#!/bin/sh
set -eu
umask 077
if [ ! -e .env ]; then
  password=$(openssl rand -hex 24)
  secret=$(openssl rand -hex 32)
  (set -C; printf 'POSTGRES_PASSWORD=%s\nJWT_SECRET=%s\n' "$password" "$secret" > .env)
fi
docker compose up --build -d

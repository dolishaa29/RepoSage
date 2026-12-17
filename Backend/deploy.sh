#!/usr/bin/env bash
set -euo pipefail
exec 9>"$HOME/.gitaudit.lock"
flock -w 300 9
image="gitaudit:$1"
envfile="$HOME/gitaudit.env"
docker run --rm --env-file "$envfile" "$image" alembic upgrade head
old=$(docker inspect -f '{{.Image}}' gitaudit-api 2>/dev/null || true)
start_api() {
  docker run -d --restart unless-stopped --name gitaudit-api \
    --env-file "$envfile" -p 127.0.0.1:8000:8000 "$1"
}
if [[ -n "$old" ]]; then docker rm -f gitaudit-api; fi
if start_api "$image"; then
  for attempt in {1..30}; do
    if curl -fsS --max-time 2 http://127.0.0.1:8000/health | grep -q '"status":"ok"'; then
      exit 0
    fi
    sleep 2
  done
fi
docker rm -f gitaudit-api || true
if [[ -n "$old" ]]; then start_api "$old"; fi
exit 1

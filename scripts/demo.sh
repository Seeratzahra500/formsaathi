#!/usr/bin/env bash
# Start the whole stack and expose the backend at a public HTTPS URL.
#   ./scripts/demo.sh         start (builds if needed) and print the URL
#   ./scripts/demo.sh stop    stop everything
# Needs Docker and a filled-in .env (copy .env.example). The URL changes on every start.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "stop" ]; then
  docker compose --profile tunnel down
  exit 0
fi

[ -f .env ] || { echo "Missing .env: run  cp .env.example .env  and fill in DATABASE_URL and GEMINI_API_KEY." >&2; exit 1; }

docker compose --profile tunnel up -d --build

echo "Waiting for the tunnel URL..."
url=""
for _ in $(seq 1 30); do
  url=$(docker compose --profile tunnel logs tunnel 2>/dev/null | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1 || true)
  [ -n "$url" ] && break
  sleep 2
done
[ -n "$url" ] || { echo "No tunnel URL found. Check:  docker compose --profile tunnel logs tunnel" >&2; exit 1; }

echo "Waiting for the backend to answer through the tunnel (first start loads the model)..."
for _ in $(seq 1 60); do
  curl -fsS -o /dev/null "$url/docs" && break
  sleep 3
done

cat <<MSG

Public backend:  $url
API docs:        $url/docs
Companion site:  http://localhost:8080   (enter the URL above in its backend field)
Extension:       set the backend URL in its options page to $url

Stop with:  ./scripts/demo.sh stop
MSG

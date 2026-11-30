#!/usr/bin/env bash
cd "$(dirname "$0")/Dashboard" || exit 1
if ! command -v node >/dev/null 2>&1; then
  echo "No se encontró Node.js. Instálalo desde https://nodejs.org (versión LTS)."
  exit 1
fi
( sleep 1; (xdg-open http://localhost:3001 || open http://localhost:3001) >/dev/null 2>&1 ) &
exec node server.js

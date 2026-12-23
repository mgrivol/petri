#!/usr/bin/env bash
# Start the petri service and the live-reloading interface. Ctrl+C stops both.
#
#   ./dev.sh
#   PETRI_DATA_DIR=.petri-dev ./dev.sh          keep development data separate
#   PETRI_API_PORT=8001 PETRI_WEB_PORT=5174 ./dev.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

export PETRI_API_PORT="${PETRI_API_PORT:-8000}"   # also read by vite.config.ts
web_port="${PETRI_WEB_PORT:-5173}"
api_url="http://127.0.0.1:$PETRI_API_PORT"
web_url="http://127.0.0.1:$web_port"

fail() { echo "dev.sh: $*" >&2; exit 1; }

# Node: fall back to fnm's default when the one on PATH is another version.
wanted_node="$(cat .node-version)"
node_major() { node -p 'process.versions.node.split(".")[0]' 2>/dev/null || true; }
if [[ "$(node_major)" != "$wanted_node" ]]; then
  PATH="$HOME/.local/share/fnm/aliases/default/bin:$PATH"
  [[ "$(node_major)" == "$wanted_node" ]] || fail "Node $wanted_node is required (see docs/development.md)"
fi
command -v uv >/dev/null || fail "uv is required (see docs/development.md)"

port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
for port in "$PETRI_API_PORT" "$web_port"; do
  if port_in_use "$port"; then
    fail "port $port is already in use. petri may already be running: try $web_url
Otherwise stop that program, or set PETRI_API_PORT / PETRI_WEB_PORT."
  fi
done

[[ -d frontend/node_modules ]] || npm --prefix frontend ci
uv sync --locked --quiet
data_dir="$(uv run --locked python -c 'from petri.config import Settings; print(Settings.from_environment().data_dir.resolve())')"

# Job control gives each server its own process group, so that Ctrl+C reaches
# only this script, which then stops them in order.
set -m
pids=()
cleanup() {
  trap - EXIT
  trap '' INT TERM HUP
  echo
  echo "Stopping petri..."
  # Signal each server once, not its whole group: uvicorn's reloader stops its
  # own worker, and can deadlock if a second signal arrives.
  for pid in "${pids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
  for _ in {1..50}; do
    [[ -n "$(jobs -pr)" ]] || break
    sleep 0.1
  done
  # Whatever is left did not stop within five seconds.
  for pid in "${pids[@]}"; do kill -KILL -- "-$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

# Run directly: `uv run` would forward a second copy of the stop signal.
.venv/bin/uvicorn petri.api:app --host 127.0.0.1 --port "$PETRI_API_PORT" --reload --reload-dir backend/src </dev/null &
pids+=($!)
(cd frontend && exec node_modules/.bin/vite --host 127.0.0.1 --port "$web_port" --strictPort) </dev/null &
pids+=($!)

# Ready once the interface can reach the service through its proxy. The service
# is checked first because Vite logs an error for each failed proxy request.
healthy() { curl -fs --noproxy '*' --max-time 2 -o /dev/null "$1/api/health"; }
ready=
for _ in {1..120}; do
  for pid in "${pids[@]}"; do
    kill -0 "$pid" 2>/dev/null || fail "a server stopped during startup; see the output above"
  done
  if healthy "$api_url" && healthy "$web_url"; then ready=1; break; fi
  sleep 0.25
done
[[ -n "$ready" ]] || fail "the servers did not become ready; see the output above"

cat <<INFO

  petri is running

    Open in browser   $web_url
    API               $api_url/api
    Data directory    $data_dir

  Press Ctrl+C to stop.

INFO

# If either server exits, stop the other.
wait -n "${pids[@]}" || true
fail "a server stopped unexpectedly; see the output above"

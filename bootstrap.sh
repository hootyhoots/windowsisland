#!/usr/bin/env bash
# Windows Island — one-command install + run for macOS / Linux dev users.
#
#   ./bootstrap.sh           # set up + launch
#   ./bootstrap.sh --reset   # recreate the venv
#   ./bootstrap.sh --dev     # also install dev dependencies
#   ./bootstrap.sh --no-run  # set up only

set -euo pipefail
cd "$(dirname "$0")"

reset=0
dev=0
norun=0
extra=()
for arg in "$@"; do
  case "$arg" in
    --reset)  reset=1 ;;
    --dev)    dev=1 ;;
    --no-run) norun=1 ;;
    *)        extra+=("$arg") ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 (3.11+) is required. Install it and re-run." >&2
  exit 1
fi

VENV=".venv"
if [[ $reset -eq 1 && -d "$VENV" ]]; then
  rm -rf "$VENV"
fi
if [[ ! -x "$VENV/bin/python" ]]; then
  echo "Creating virtual environment in $VENV/ ..."
  python3 -m venv "$VENV"
fi

python_bin="$VENV/bin/python"
hash_input="$(cat requirements.txt)"
[[ $dev -eq 1 ]] && hash_input+="$(cat requirements-dev.txt)"
req_hash="$(printf '%s' "$hash_input" | shasum 2>/dev/null | awk '{print $1}' \
            || printf '%s' "$hash_input" | sha1sum | awk '{print $1}')"

marker="$VENV/.req-hash"
if [[ ! -f "$marker" || "$(cat "$marker")" != "$req_hash" ]]; then
  echo "Installing dependencies (one-time)..."
  "$python_bin" -m pip install --upgrade pip --quiet
  "$python_bin" -m pip install -r requirements.txt
  [[ $dev -eq 1 ]] && "$python_bin" -m pip install -r requirements-dev.txt
  echo "$req_hash" > "$marker"
fi

if [[ $norun -eq 1 ]]; then
  echo
  echo "Setup complete. Launch with:  $python_bin run.py"
  exit 0
fi

exec "$python_bin" run.py "${extra[@]}"

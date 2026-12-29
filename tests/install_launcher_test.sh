#!/usr/bin/env bash
# Runs iso/cachyos/install-rbi-os with stand-ins for the network, pacman and Calamares, and checks that it never
# fails silently: offline, a failed update, a failed setup and a crashed installer each say what happened.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
script="$here/../iso/cachyos/install-rbi-os"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
fail() { echo "✗ $*" >&2; exit 1; }

mkdir -p "$work/bin" "$work/home"
touch "$work/live"
stub() { printf '#!/bin/sh\n%s\n' "$2" > "$work/bin/$1"; chmod +x "$work/bin/$1"; }
stub curl '[ "$NET" = up ]'
stub sudo 'while [ "${1#-}" != "$1" ]; do shift; done; exec "$@"'
stub pacman '[ "$PACMAN" = ok ]'
stub pacman-key 'exit 0'
stub timedatectl 'exit 0'
stub rm 'exit 0'
stub python3 '[ "$SETUP" = ok ]'
stub pkexec-wrapper 'echo "calamares started" >> "$HOME/started"; [ "$CALAMARES" = ok ]'
stub calamares 'exit 0'
stub kdialog 'echo "$*" >> "$HOME/dialogs"'

run() {   # NET PACMAN SETUP CALAMARES -> output in $work/out, exit code in $code
    rm -f "$work/home/started" "$work/home/dialogs"
    HOME="$work/home" PATH="$work/bin:/usr/bin:/bin" RBI_LIVE_MARKER="$work/live" \
        NET="$1" PACMAN="$2" SETUP="$3" CALAMARES="$4" bash "$script" > "$work/out" 2>&1 < /dev/null
    code=$?
}

run down ok ok ok
[ "$code" = 1 ] || fail "offline should stop (exit $code)"
grep -q "isn't online" "$work/out" || fail "offline: no message in the window"
grep -q "Wi-Fi" "$work/home/dialogs" || fail "offline: no dialog saying to connect"
[ ! -e "$work/home/started" ] || fail "offline: the installer was started anyway"

run up ok ok ok
[ "$code" = 0 ] || fail "everything working should succeed (exit $code): $(cat "$work/out")"
grep -q "up to date" "$work/out" && [ -e "$work/home/started" ] || fail "the installer wasn't opened"
grep -q "Firmware:" "$work/home/rbi-os-install.log" || fail "the log has no details"

run up broken ok ok
[ "$code" = 0 ] && [ -e "$work/home/started" ] || fail "a failed update should fall back to the installer on the stick"
grep -q "using the installer on this stick" "$work/out" || fail "a failed update isn't mentioned"

run up ok broken ok
[ "$code" = 1 ] && grep -q "Couldn't set the installer up" "$work/out" || fail "a failed setup should stop with a message"
[ ! -e "$work/home/started" ] || fail "a failed setup still started the installer"

run up ok ok broken
[ "$code" = 1 ] && grep -q "closed with an error" "$work/home/dialogs" || fail "a crashed installer should say so"

HOME="$work/home" PATH="$work/bin:/usr/bin:/bin" RBI_LIVE_MARKER="$work/nope" bash "$script" > "$work/out" 2>&1 < /dev/null
grep -q "live system" "$work/out" || fail "outside the live system it should say so"
echo "✓ install-rbi-os: says what it is doing, and why it stopped, in every case"

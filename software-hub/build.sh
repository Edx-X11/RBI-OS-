#!/usr/bin/env bash
set -euo pipefail
out="${1:?usage: build.sh OUTPUT.jar}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/classes" "$(dirname "$out")"
javac --release 21 -encoding UTF-8 -d "$work/classes" "$root/src/SoftwareHub.java"
jar --create --file "$out" --main-class SoftwareHub -C "$work/classes" .

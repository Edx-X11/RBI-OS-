#!/bin/sh
# Builds each tests/unit/*_test.rbis as a Linux program (rbis build --target linux), runs it, and compares what it
# prints with the .out file next to it. The kernel's logic runs here without booting anything.
# usage: sh tests/run_unit.sh path/to/rbis.jar
set -e
jar="$(cd "$(dirname "${1:-rbis.jar}")" && pwd)/$(basename "${1:-rbis.jar}")"
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
python3 "$here/../tools/embed-programs.py" "java -jar $jar" > /dev/null   # kernel/programs.rbis, which os.rbis imports
failed=0
for t in "$here"/unit/*_test.rbis; do
  name="$(basename "$t" .rbis)"
  if ! java -jar "$jar" build "$t" --target linux -o "$work/$name" > "$work/$name.build" 2>&1; then
    echo "✗ $name didn't build:"; grep -v "^Picked up" "$work/$name.build"; failed=1; continue
  fi
  "$work/$name" > "$work/$name.txt"
  if diff -u "$here/unit/$name.out" "$work/$name.txt" > "$work/$name.diff"; then
    echo "✓ $name ($(wc -l < "$here/unit/$name.out") lines)"
  else
    echo "✗ $name printed something else:"; cat "$work/$name.diff"; failed=1
  fi
done
exit $failed

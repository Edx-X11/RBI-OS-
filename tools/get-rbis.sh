#!/bin/sh
# Puts rbis.jar (RBIScript, with rbis build) at the path given, for CI.
# rbis build is on RBIScript's bare-metal-2 branch until it's in a release; then this downloads the release instead.
set -e
out="${1:-/tmp/rbis.jar}"
ref="${RBIS_REF:-bare-metal-2}"
src="$(mktemp -d)"
git clone -q --depth 1 --branch "$ref" https://github.com/Edx-X11/RBIScript "$src"
mvn -B -ntp -q -DskipTests -f "$src/pom.xml" package
cp "$src/target/rbis.jar" "$out"
java -jar "$out" version

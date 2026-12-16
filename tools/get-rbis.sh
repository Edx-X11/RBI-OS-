#!/bin/sh
# Puts rbis.jar (RBIScript, with rbis build) at the path given, for CI and build.sh.
# By default it downloads the latest RBIScript release. Set RBIS_REF to a branch or tag to build
# that from source instead (needs Maven), e.g. RBIS_REF=main tools/get-rbis.sh
set -e
out="${1:-/tmp/rbis.jar}"
if [ -z "$RBIS_REF" ]; then
  curl -fsSL --retry 3 -o "$out" https://github.com/Edx-X11/RBIScript/releases/latest/download/rbis.jar
else
  src="$(mktemp -d)"
  git clone -q --depth 1 --branch "$RBIS_REF" https://github.com/Edx-X11/RBIScript "$src"
  mvn -B -ntp -q -DskipTests -f "$src/pom.xml" package
  cp "$src/target/rbis.jar" "$out"
fi
java -jar "$out" version

#!/bin/sh
# Puts rbis.jar (RBIScript, with rbis build) at the path given, for CI and build.sh.
# By default it downloads the latest RBIScript release. Set RBIS_REF to a branch or tag to build
# that from source instead (needs Maven), e.g. RBIS_REF=main tools/get-rbis.sh
#
# The kernel needs an rbis that can put files on the boot image (--module, module_count()). If the latest
# release is older than that, this builds RBIS_NEWER_REF from source instead; once a release has them, the
# download is used again.
set -e
out="${1:-/tmp/rbis.jar}"
newer="${RBIS_NEWER_REF:-limine-modules}"

from_source() {
  src="$(mktemp -d)"
  # The branch may have been merged and deleted by now: main then has what it had.
  git clone -q --depth 1 --branch "$1" https://github.com/Edx-X11/RBIScript "$src" 2> /dev/null ||
    git clone -q --depth 1 --branch main https://github.com/Edx-X11/RBIScript "$src"
  mvn -B -ntp -q -DskipTests -f "$src/pom.xml" package
  cp "$src/target/rbis.jar" "$out"
}

if [ -z "$RBIS_REF" ]; then
  curl -fsSL --retry 3 -o "$out" https://github.com/Edx-X11/RBIScript/releases/latest/download/rbis.jar
  probe="$(mktemp -d)"
  printf '@entry\nfn kmain() {\n    asm!("mov rax, 0x48; ltr ax; .byte 0x90")\n    put_int(module_count())\n    halt()\n}\n' > "$probe/probe.rbis"
  if ! java -jar "$out" build "$probe/probe.rbis" -o "$probe/probe.elf" > /dev/null 2>&1; then
    echo "get-rbis: the latest RBIScript release can't load boot modules yet; building '$newer' from source."
    from_source "$newer"
  fi
  rm -rf "$probe"
else
  from_source "$RBIS_REF"
fi
java -jar "$out" version

#!/bin/bash
# Build mtkloader.bin. MMU off means device memory: no SIMD, strict alignment, no builtins.
# Extra arguments go to the compiler (e.g. -DXNU_CORES=8).
#
# The historical tree used the Zig-provided ld.lld.  That path is not part of a normal
# checkout, so use an installed ld.lld when it is absent.  Set LD_LLD to override either.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"

if [ -x "$ROOT/xnu-deps/host/zig/zig" ]; then
    LLD="$ROOT/xnu-deps/host/zig/zig ld.lld"
else
    LLD="${LD_LLD:-ld.lld}"
fi
if ! command -v clang >/dev/null 2>&1; then
    echo "build.sh: clang not found" >&2
    exit 1
fi
if [ "$LLD" = "ld.lld" ] && ! command -v ld.lld >/dev/null 2>&1; then
    echo "build.sh: ld.lld not found; install LLVM or set LD_LLD" >&2
    exit 1
fi

CFLAGS="--target=aarch64-linux-gnu -ffreestanding -nostdlib -fno-builtin -mgeneral-regs-only -mstrict-align -Os -Wall -Wextra"

clang $CFLAGS "$@" -c "$HERE/start.S" -o "$HERE/start.o"
clang $CFLAGS "$@" -c "$HERE/mtkloader.c" -o "$HERE/mtkloader.o"
# shellcheck disable=SC2086
$LLD -T "$HERE/link.ld" --oformat binary "$HERE/start.o" "$HERE/mtkloader.o" -o "$HERE/mtkloader.bin"
ls -la "$HERE/mtkloader.bin"

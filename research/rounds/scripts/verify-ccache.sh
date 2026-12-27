#!/bin/bash
# Verify (and if needed repair) that gcc/clang calls really go through ccache.
#
# The first attempt exported PATH with the shim prepended inside a sourced file,
# but the smoke test still showed 0 hits / 0 misses: the shell had already hashed
# /usr/bin/gcc, so the later PATH entry did not take effect.
set -u

export CCACHE_DIR=/home/builder/.ccache
export CCACHE_MAXSIZE=20G
export CCACHE_COMPRESS=1
export CCACHE_COMPRESSLEVEL=6
export CCACHE_SLOPPINESS=file_stat_matches,time_macros
export CCACHE_COMPILERCHECK=content
export CCACHE_BASEDIR=/home/builder/hakios/YukinoXNU
export CCACHE_NOHASHDIR=1
SHIM=/home/builder/hakios/ccache-shim
export PATH="$SHIM:$PATH"
hash -r

echo "== which gcc resolves to =="
command -v gcc
command -v clang 2>/dev/null || true

echo
echo "== ccache stats before =="
ccache -s 2>/dev/null | grep -E 'Hits|Misses' | head -4

echo
echo "== two identical compiles =="
printf 'int main(void){return 0;}\n' > /tmp/cc_smoke.c
gcc /tmp/cc_smoke.c -o /tmp/cc_smoke1
gcc /tmp/cc_smoke.c -o /tmp/cc_smoke2

echo
echo "== ccache stats after =="
ccache -s 2>/dev/null | grep -E 'Hits|Misses|hit rate|Cache size' | head -6

echo
echo "== is the compiler a ccache shim? =="
readlink -f "$SHIM/gcc"

#!/bin/bash
# Does the ccache shim actually forward to the compiler and record a result?
set -u
export CCACHE_DIR=/home/builder/.ccache
export CCACHE_LOGFILE=/tmp/ccache-debug.log
export CCACHE_DEBUG=1
SHIM=/home/builder/hakios/ccache-shim
export PATH="$SHIM:/usr/local/bin:/usr/bin:/bin:/usr/local/sbin:/usr/sbin:/sbin"

echo "== PATH resolution =="
command -v gcc
command -v ccache

echo
echo "== compile once =="
echo 'int main(void){return 0;}' > /tmp/cc_smoke.c
gcc -c /tmp/cc_smoke.c -o /tmp/cc_smoke.o
echo "rc=$?"
ls -la /tmp/cc_smoke.o 2>/dev/null

echo
echo "== ccache stats =="
ccache -s 2>/dev/null | head -12

echo
echo "== debug log (last 30 lines) =="
tail -30 /tmp/ccache-debug.log 2>/dev/null || echo "(no log)"

#!/usr/bin/env bash
# Does lld honour -static (no LC_LOAD_DYLINKER), and what does the wrapper's
# stripping of -static cost us?
set -uo pipefail
cd /tmp || exit 1
cat > s.c <<'EOF'
int _start(void) { return 0; }
EOF
clang --target=arm64-apple-ios16.5 -c s.c -o s.o 2>&1 | head -3

echo "== plain lld link (no -static) =="
ld64.lld -arch arm64 -platform_version ios 16.5 16.5 -e __start -o s1 s.o 2>&1 | head -3
llvm-objdump --macho --private-headers s1 2>/dev/null | grep -oE 'cmd LC_[A-Z_]+' | sort -u | tr '\n' ' '; echo

echo
echo "== with -static =="
ld64.lld -arch arm64 -platform_version ios 16.5 16.5 -static -e __start -o s2 s.o 2>&1 | head -3
llvm-objdump --macho --private-headers s2 2>/dev/null | grep -oE 'cmd LC_[A-Z_]+' | sort -u | tr '\n' ' '; echo

echo
echo "== the wrapper drops -static =="
grep -n 'static)' /home/builder/hakios/xnu-kernel-mtk-helio-main/kernel/host/llvm/ld

echo
echo "== our built init =="
llvm-objdump --macho --private-headers /home/builder/hakios/xnu-kernel-mtk-helio-main/userland/obj/init 2>/dev/null |
  grep -oE 'cmd LC_[A-Z_]+' | sort -u | tr '\n' ' '; echo

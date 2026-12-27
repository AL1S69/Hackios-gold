#!/usr/bin/env bash
# Does the upstream toolchain link a static, dylinker-free program?
set -uo pipefail
U=/home/builder/hakios/original-mtk-20F66
cd /tmp || exit 1
cat > s.c <<'EOF'
void _start(void) { for (;;) ; }
EOF
export XNU_SDK_VERSION=16.5
export XNU_CLANG_DIR=/usr/lib/llvm-21/bin
$U/xnu-deps/host/bin/xnu-clang -arch arm64 -Os -static -nostdlib -ffreestanding \
    -fno-stack-protector -fno-builtin -Wl,-e,__start -Wl,-pagezero_size,0x100000000 \
    -o s.out s.c || exit 1
file s.out
llvm-objdump --macho --private-headers s.out | grep -oE 'cmd LC_[A-Z_]+' | sort -u | tr '\n' ' '
echo
printf 'dylinker present? '; llvm-objdump --macho --private-headers s.out | grep -c LC_LOAD_DYLINKER

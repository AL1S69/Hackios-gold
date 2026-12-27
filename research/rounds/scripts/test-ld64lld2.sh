#!/usr/bin/env bash
cat > /tmp/t.c <<'EOF'
int main(void) { return 0; }
EOF
clang --target=arm64-apple-macos11 -c /tmp/t.c -o /tmp/t.o 2>&1 | head -3
echo "== link with -platform_version only (baseline) =="
ld64.lld -arch arm64 -platform_version macos 11.0 11.0 -o /tmp/t.out /tmp/t.o 2>&1 | head -3
echo "baseline rc=$?"

echo
echo "== now add -image_base =="
ld64.lld -arch arm64 -platform_version macos 11.0 11.0 -image_base 0xfffffff007004000 -o /tmp/t2.out /tmp/t.o 2>&1 | head -3
echo "image_base rc=$?"

echo
echo "== now add -segment_order =="
ld64.lld -arch arm64 -platform_version macos 11.0 11.0 -segment_order __TEXT:__DATA:__LINKEDIT -o /tmp/t3.out /tmp/t.o 2>&1 | head -3
echo "segment_order rc=$?"

echo
echo "== now add -static =="
ld64.lld -arch arm64 -platform_version macos 11.0 11.0 -static -o /tmp/t4.out /tmp/t.o 2>&1 | head -3
echo "static rc=$?"

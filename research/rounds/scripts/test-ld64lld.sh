#!/usr/bin/env bash
echo "== ld64.lld version =="
ld64.lld --version 2>&1 | head -2

echo
echo "== flags XNU passes to the linker =="
for f in -image_base -segment_order -static -fixup_chains -platform_version; do
  printf '%-16s ' "$f"
  if ld64.lld --help 2>&1 | grep -q -- "$f"; then echo "listed in --help"; else echo "NOT in --help"; fi
done

echo
echo "== try an actual link with -image_base and -segment_order =="
cat > /tmp/t.c <<'EOF'
int main(void) { return 0; }
EOF
clang --target=arm64-apple-darwin -c /tmp/t.c -o /tmp/t.o 2>&1 | head -3
ld64.lld -image_base 0xfffffff007004000 -arch arm64 -o /tmp/t.out /tmp/t.o 2>&1 | head -5
echo "link rc=$?"

echo
echo "== -static and -segment_order =="
ld64.lld -static -arch arm64 -o /tmp/t2.out /tmp/t.o 2>&1 | head -3
ld64.lld -segment_order __TEXT:__DATA:__LINKEDIT -arch arm64 -o /tmp/t3.out /tmp/t.o 2>&1 | head -3

#!/usr/bin/env bash
cd /mnt/c/Users/builder/Desktop || exit 1
ls -lh hakios-gold-build.tar.gz
echo "== key entries =="
tar -tzf hakios-gold-build.tar.gz > /tmp/pkglist.txt
for p in README-BUILD.md WORKLOG.md \
         hakios-gold-build/patches/llvm-ld/ld \
         hakios-gold-build/patches/llvm-ld/place-kernel.py \
         hakios-gold-build/patches/chainboot.py \
         hakios-gold-build/repo/devices/gold/board.toml \
         hakios-gold-build/repo/soc/mt6833.toml \
         hakios-gold-build/sdk/iPhoneOS16.5.sdk/usr/include/stdio.h \
         hakios-gold-build/xnu-src/Makefile \
         hakios-gold-build/deps-src/libdispatch/README.md ; do
  printf '%-62s ' "$p"
  grep -qxF "$p" /tmp/pkglist.txt && echo present || echo MISSING
done
echo "== totals =="
echo "entries: $(wc -l < /tmp/pkglist.txt)"
grep -c 'xnu-src/' /tmp/pkglist.txt | sed 's/^/xnu-src files: /'

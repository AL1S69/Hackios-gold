#!/usr/bin/env bash
cd /mnt/c/Users/builder/Desktop || exit 1
tar -tzf hakios-gold-build.tar.gz > /tmp/pkglist.txt
echo "== top-level entries =="
grep -E '^hakios-gold-build/[^/]+/?$' /tmp/pkglist.txt | sort
echo
for p in hakios-gold-build/README-BUILD.md \
         hakios-gold-build/WORKLOG.md \
         hakios-gold-build/patches/llvm-ld/ld \
         hakios-gold-build/patches/llvm-ld/place-kernel.py \
         hakios-gold-build/scripts/make-payload.sh ; do
  printf '%-58s ' "$p"
  grep -qxF "$p" /tmp/pkglist.txt && echo present || echo MISSING
done
echo
echo "== README section check (卡在哪一步) =="
mkdir -p /tmp/pkgchk && tar -xzf hakios-gold-build.tar.gz -C /tmp/pkgchk hakios-gold-build/README-BUILD.md
grep -n "本机构建实际卡在哪一步" /tmp/pkgchk/hakios-gold-build/README-BUILD.md | head -3
grep -n "must specify -platform_version" /tmp/pkgchk/hakios-gold-build/README-BUILD.md | head -3
grep -c "" /tmp/pkgchk/hakios-gold-build/README-BUILD.md | sed 's/^/README lines: /'

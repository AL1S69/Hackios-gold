#!/bin/bash
set -uo pipefail
G=/home/builder/hakios/gold-hakios
echo "=== boot args actually embedded in the loader ==="
strings -a "$G/mtkloader/mtkloader.bin" | grep -E 'debug=0x8' | sed 's/^/  /'
echo
echo "=== and in the packed image ==="
strings -a "$G/out-gold-touch.img" | grep -m2 -E 'debug=0x8' | sed 's/^/  /'
echo
echo "=== image ==="
ls -la "$G/out-gold-touch.img" | sed 's/^/  /'
sha256sum "$G/out-gold-touch.img" | sed 's/^/  /'
echo
echo "=== touch driver symbols in the installed kernel ==="
nm -g "$G/xnu-src-gold/xnu-8796.121.2/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" 2>/dev/null | grep -i gt9916 | sed 's/^/  /' || \
strings -a "$G/out-kernels/mach.gold.bcm2837" | grep -c 'goodix:' | sed 's/^/  goodix strings: /'

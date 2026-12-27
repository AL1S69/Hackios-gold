#!/bin/bash
# nm(1) cannot read this Mach-O; llvm-nm can. Check for the persona syscall entry points properly.
set -uo pipefail
O=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2/BUILD/obj/DEVELOPMENT_ARM64_BCM2837
sleep 2

echo "=== the 08:01 unstripped kernel ==="
ls -la "$O/mach.development.bcm2837.unstripped" 2>/dev/null | sed 's/^/  /'
echo "  persona symbols:"
llvm-nm "$O/mach.development.bcm2837.unstripped" 2>/dev/null | grep -i persona | head -10 | sed 's/^/    /'
echo "  total persona symbols: $(llvm-nm "$O/mach.development.bcm2837.unstripped" 2>/dev/null | grep -ci persona)"

echo
echo "=== sysent table should name them ==="
strings -a "$O/mach.development.bcm2837" 2>/dev/null | grep -E '^persona_' | head -8 | sed 's/^/  /'

echo
echo "=== current config state ==="
echo "  option in config: $(grep -c 'config_personas' "$O/bsd/DEVELOPMENT/config.DEVELOPMENT_ARM64" 2>/dev/null || echo 0)"
echo "  PERSONA in .CFLAGS: $(grep -c CONFIG_PERSONAS "$O/bsd/DEVELOPMENT/.CFLAGS" 2>/dev/null || echo 0)"

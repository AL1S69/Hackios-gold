#!/bin/bash
# Did sys_persona.c actually get compiled, and is CONFIG_PERSONAS defined in the generated config?
set -uo pipefail
OBJ=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2/BUILD/obj/DEVELOPMENT_ARM64_BCM2837

echo "=== sys_persona object built? ==="
find "$OBJ" -name 'sys_persona*.o' 2>/dev/null | sed 's/^/  /' || echo "  none"
echo
echo "=== generated config mentions config_personas now? ==="
grep -n 'config_personas' "$OBJ/bsd/DEVELOPMENT/config.DEVELOPMENT_ARM64" 2>/dev/null | sed 's/^/  /' || echo "  not in the generated config"
echo
echo "=== CONFIG_PERSONAS in generated headers ==="
grep -rn 'CONFIG_PERSONAS' "$OBJ"/bsd/DEVELOPMENT/*.h 2>/dev/null | head -5 | sed 's/^/  /' || echo "  no header defines it"
echo
echo "=== does the kernel link persona syscall entry points? ==="
nm "$OBJ/bsd/DEVELOPMENT/kernel" 2>/dev/null | grep -i 'persona' | head -8 | sed 's/^/  /'

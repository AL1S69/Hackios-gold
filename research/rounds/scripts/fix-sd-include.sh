#!/bin/bash
# Move the sd.h include after the lexer/print helpers it uses, then rebuild.
set -uo pipefail
L=/home/builder/hakios/gold-hakios/mtkloader

python3 - "$L/mtkloader.c" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

# drop the early include
s = s.replace('#include "mt6360_pwr.h"\n#include "sd.h"', '#include "mt6360_pwr.h"', 1)

# put it just before the SD probe, where out/out_hex/out_dec/wr32/rd32 all exist
anchor = "/*\n * The SD card slot (MSDC1)."
assert anchor in s, "probe comment anchor"
if '#include "sd.h"' not in s:
    s = s.replace(anchor, '#include "sd.h"\n\n' + anchor, 1)
p.write_text(s)
print("  include moved")
PY

grep -n '#include "sd.h"' "$L/mtkloader.c" | sed 's/^/  /'
grep -n 'static void out_dec' "$L/mtkloader.c" | sed 's/^/  /'
grep -n 'static void msdc1_probe' "$L/mtkloader.c" | sed 's/^/  /'

echo
echo "=== build ==="
cd "$L" || exit 1
LD_LLD=$(command -v ld.lld) ./build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_CORES=1 -DMSDC_TEST=1 2>&1 | tail -8 | sed 's/^/  /'
ls -la mtkloader.bin 2>/dev/null | sed 's/^/  /'
sha256sum mtkloader.bin 2>/dev/null | sed 's/^/  /'

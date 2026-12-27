#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);D=$(mktemp -d "$G/gold27sd.XXXXXXXX"); echo "$D";cd "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
B=$XNU_SRC/bsd/dev;C=$XNU_SRC/iokit/Kernel/RedwoodMali.cpp
cmp "$W/../gold15/redwood_gt9916.c" "$B/redwood_gt9916.c";cmp "$W/../gold16/redwood_mali.c" "$B/redwood_mali.c";cmp "$W/../gold23/RedwoodMali.cpp" "$C";cmp "$W/redwood_ufs.c" "$B/redwood_ufs.c";cmp "$W/redwood_emmc.c" "$B/redwood_emmc.c"
mkdir orig; cp "$B"/redwood_{gt9916,mali,ufs,emmc}.c "$C" orig/
trap 'cp "$D"/orig/*.c "$B/";cp "$D/orig/RedwoodMali.cpp" "$C"' EXIT
python3 - "$W" <<'PY'
import sys,difflib
from pathlib import Path
W=Path(sys.argv[1]);
for n in ['redwood_emmc.c','redwood_ufs.c']:
 old=s=(W/n).read_text()
 if n=='redwood_emmc.c':
  s=s.replace('void\nredwood_emmc_devfs(void)\n{','static void gv_init(void);\nvoid\nredwood_emmc_devfs(void)\n{\n\tgv_init();')
  s=s.replace('for (uint32_t left = blocks * 512 / 4; left;) {','if(sdrd(SDC_RESP0)&0xfff98008u)return sd_fail("R1 read");\n\tfor (uint32_t left = blocks * 512 / 4; left;) {',1) if s.count('for (uint32_t left = blocks * 512 / 4; left;) {')==1 else s
  s=s.replace('(void)sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR);\n\t\t(void)sd_wait_idle();','if(!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)||!sd_wait_idle())return false;')
  s+='\n'+(W/'layout.h').read_text()+'\n'+(W/'storage.h').read_text();assert 'gv_init();' in s
 else:
  key='void\nredwood_var_save_on_return(void)';s=s.replace(key,'extern bool gold_sd_active(void);\nbool gold_var_claimed(void);\nbool gold_var_claimed(void){return ufs_var_busy_pid==proc_selfpid();}\n'+key).replace('if (!ufs_ready || ufs_write_part < 0 || ufs_var_save != VAR_SAVE_IDLE)', 'if ((!gold_sd_active() && (!ufs_ready || ufs_write_part < 0)) || ufs_var_save != VAR_SAVE_IDLE)');assert 'gold_var_claimed(void){' in s
 Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY
cp "$W/../gold23/ft.c" "$B/redwood_gt9916.c";cp "$G/gold27.Vt6R7z5t/redwood_mali.c" "$B/";cp "$W/RedwoodMali.cpp" "$C";cp redwood_{ufs,emmc}.c "$B/"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/buildsd.log";exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G27 SD verified',b'G27 config JM=',b'G27 JS%u',b'G24 triangle closed',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY

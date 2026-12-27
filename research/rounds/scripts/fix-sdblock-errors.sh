#!/bin/bash
# Fix the compile errors in the SD block device and the IOKit hook.
set -uo pipefail
K=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2
F=$K/bsd/dev/redwood_emmc.c
I=$K/iokit/bsddev/IOKitBSDInit.cpp

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

# 1) SDC_RESP0 is not defined in this file
if "#define SDC_RESP0" not in s:
    s = s.replace("#define SD_RSP_R2           (2u << 7)",
                  "#define SDC_RESP0           0x40\n#define SD_RSP_R2           (2u << 7)", 1)

# 2) IOSleep -> delay (kern/clock.h is already included here)
s = s.replace("\t\tIOSleep(10);", "\t\tdelay(10);")

# 3) rename the counter that collides with the function
s = s.replace("static uint64_t sd_reads, sd_read_blocks;",
              "static uint64_t sd_reads, sd_total_blocks;")
s = s.replace("\t\tsd_read_blocks += blocks;", "\t\tsd_total_blocks += blocks;")
p.write_text(s)
print("  emmc.c: RESP0, delay, counter name")
PY

python3 - "$I" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
# the goto must not jump over an initialisation: declare the emmc variable before the sd block
old = """	extern int redwood_sd_root(dev_t * root);
	uint32_t sdRoot = 0;"""
new = """	extern int redwood_sd_root(dev_t * root);
	uint32_t emmcRoot = 0;
	uint32_t sdRoot = 0;"""
assert old in s, "sd block head"
s = s.replace(old, new, 1)
# drop the later declaration (now a redefinition)
old2 = """	uint32_t emmcRoot = 0;
	if (PE_parse_boot_argn("emmc_root", &emmcRoot, sizeof(emmcRoot)) && emmcRoot) {"""
new2 = """	if (PE_parse_boot_argn("emmc_root", &emmcRoot, sizeof(emmcRoot)) && emmcRoot) {"""
assert old2 in s, "emmc decl"
s = s.replace(old2, new2, 1)
p.write_text(s)
print("  IOKitBSDInit: variable moved above the gotos")
PY

echo
echo "=== rebuild (retry loop) ==="
LOG=/home/builder/hakios/logs/kbuild-sdroot.log
pkill -f xnu-build.sh 2>/dev/null; sleep 2
cd /home/builder/hakios/gold-hakios || exit 1
: > "$LOG"
nohup bash -c '
cd /home/builder/hakios/gold-hakios
export XNU_SRC=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2
export LIBTOOL=/home/builder/hakios/libtool-shim/libtool
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
for pass in 1 2 3 4 5 6; do
    echo "=== pass $pass ===" >> /home/builder/hakios/logs/kbuild-sdroot.log
    bash ./xnu-build.sh -j2 >> /home/builder/hakios/logs/kbuild-sdroot.log 2>&1
    rc=$?
    echo "PASS_${pass}_RC=$rc" >> /home/builder/hakios/logs/kbuild-sdroot.log
    if [ $rc -eq 0 ]; then echo "BUILD_OK" >> /home/builder/hakios/logs/kbuild-sdroot.log; break; fi
    sleep 5
done
echo "BUILD_DONE" >> /home/builder/hakios/logs/kbuild-sdroot.log
' >/dev/null 2>&1 &
sleep 55
echo "  errors: $(grep -c 'error:' "$LOG" 2>/dev/null || echo 0)"
grep -n 'error:' "$LOG" 2>/dev/null | head -6 | cut -c1-170 | sed 's/^/  /'

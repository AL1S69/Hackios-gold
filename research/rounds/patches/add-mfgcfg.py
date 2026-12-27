#!/usr/bin/env python3
"""Add the GPU clock/power block found in the vendor sources to soc/mt6833.toml.

Evidence: drivers/gpu/mediatek/gpufreq/v2/gpufreq_mt6833.c writes
MFG_TIMESTAMP 0x13FBF130, MFG_QCHANNEL_CON 0x13FBF0B4, MFG_ASYNC_CON 0x13FBF020,
MFG_GLOBAL_CON 0x13FBF0B0, MFG_ASYNC_CON_1 0x13FBF024, MFG_DEBUG_SEL 0x13FBF170,
MFG_I2M_PROTECTOR_CFG_00 0x13FBFF60 — all inside one 0x13FBF000 block.

Run: python3 add-mfgcfg.py <repo>/soc/mt6833.toml
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
if "mfgcfg" in s:
    print("mfgcfg already present")
    sys.exit(0)

anchor = "mali = 0x13000000"
if anchor not in s:
    sys.exit("anchor line not found")

lines = s.splitlines(keepends=True)
out = []
for line in lines:
    out.append(line)
    if line.startswith(anchor):
        out.append("mfgcfg = 0x13fbf000                  # gpufreq_mt6833.c: MFG_TIMESTAMP 0x13FBF130,\n")
        out.append("                                     # MFG_QCHANNEL_CON 0x13FBF0B4, MFG_ASYNC_CON 0x13FBF020\n")
p.write_text("".join(out), encoding="utf-8")
print("added mfgcfg = 0x13fbf000")

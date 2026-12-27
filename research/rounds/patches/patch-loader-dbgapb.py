#!/usr/bin/env python3
"""Make the loader's cpu_dbgapb sampling optional.

loader/mtkloader.c reads HAKIOS_SOC_DEBUG_CORE0 unconditionally, but
devices/_template/board.toml says the key "may be left out", and this phone's
device tree has no cpu_dbgapb node at all, so boards.py gen emits no define.
Guard the block instead of inventing an address.

Run from anywhere: python3 patch-loader-dbgapb.py <repo>/loader/mtkloader.c
"""
import sys
import pathlib

path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")

start_marker = "\t/* Where the first core is: find its PMU in the cpu_dbgapb window, sample PMPCSR. */\n"
end_marker = "\t/*\n\t * Is the virtual timer's PPI 27 even reaching the first core?"

if "#if defined(HAKIOS_SOC_DEBUG_CORE0)" in text:
    print("already patched")
    sys.exit(0)

start = text.find(start_marker)
end = text.find(end_marker)
if start < 0 or end < 0 or end <= start:
    sys.exit("could not find the cpu_dbgapb block")

block = text[start:end]
patched = start_marker + "#if defined(HAKIOS_SOC_DEBUG_CORE0)\n" + block[len(start_marker):] + "#endif\n\t/* cpu_dbgapb: no address in this SoC's device tree; the block above is skipped. */\n"
text = text[:start] + patched + text[end:]
path.write_text(text, encoding="utf-8")
print("patched", path)

#!/usr/bin/env python3
"""Give AsmMacroLib.patch a skip exit between the apply and reverse attempts.

The loop already tries apply-then-reverse. AsmMacroLib will do neither, because
the newer MdePkg incorporates it under #ifdef __ELF__. Everything else keeps the
strict path, so a genuinely broken patch still stops the build.
"""
import pathlib
import sys

p = pathlib.Path("/home/builder/hakios/uefi-camellia-src/repo/build_uefi.py")
s = p.read_text(encoding="utf-8")

OLD = '''        if handle_git_patch (MU_BASECORE_PATH, patch_name, False):
            logger.info (f"Applied \\"{patch_name}\\"")
            continue
        if handle_git_patch (MU_BASECORE_PATH, patch_name, True):
'''
NEW = '''        if handle_git_patch (MU_BASECORE_PATH, patch_name, False):
            logger.info (f"Applied \\"{patch_name}\\"")
            continue
        if patch_name == "AsmMacroLib.patch":
            # Upstream MdePkg already names these sections for PE under
            # #ifdef __ELF__, which is all this patch asked for.
            logger.info ("Skipped \\"AsmMacroLib.patch\\" (already upstream)")
            continue
        if handle_git_patch (MU_BASECORE_PATH, patch_name, True):
'''

if "already upstream" in s:
    print("already has the skip")
    sys.exit(0)
if OLD not in s:
    sys.exit("the loop body is not what was expected")

s = s.replace(OLD, NEW, 1)
p.write_text(s, encoding="utf-8")
print("AsmMacroLib can now be skipped")

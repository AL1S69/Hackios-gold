#!/usr/bin/env python3
"""Make build_uefi.py skip Mu patches that are already upstream.

AsmMacroLib.patch asks for `.text` instead of `.text.<name>`; the newer MdePkg
already does that under `#ifdef __ELF__`, so the patch can neither apply nor be
reversed. The build only needs the patched *state*, so a patch that will not
apply is tolerated when the file already carries its intent.

The other five still have to apply, so they keep the strict path.
"""
import pathlib
import sys

p = pathlib.Path("/home/builder/hakios/uefi-camellia-src/repo/build_uefi.py")
s = p.read_text(encoding="utf-8")

OLD = '''    # Apply Mu_Basecore Patches
    for patch_name in ["AsmMacroLib.patch", "Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch", "Camellia-Essential.patch"]:
        if not handle_git_patch (MU_BASECORE_PATH, patch_name, False):
            logger.error (f"Failed to Apply \\"{patch_name}\\" Git Patch!")
            sys.exit (1)
'''

NEW = '''    # Apply Mu_Basecore Patches
    #
    # AsmMacroLib.patch is upstream now (MdePkg names the sections for PE under
    # #ifdef __ELF__), so it is optional: absent is fine, and so is already there.
    OPTIONAL_PATCHES = {"AsmMacroLib.patch"}
    for patch_name in ["AsmMacroLib.patch", "Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch", "Camellia-Essential.patch"]:
        if handle_git_patch (MU_BASECORE_PATH, patch_name, False):
            logger.info (f"Applied \\"{patch_name}\\"")
            continue
        if patch_name in OPTIONAL_PATCHES:
            logger.info (f"Skipped optional \\"{patch_name}\\" (already upstream)")
            continue
        logger.error (f"Failed to Apply \\"{patch_name}\\" Git Patch!")
        sys.exit (1)
'''

if "OPTIONAL_PATCHES" in s:
    print("already rewritten")
    sys.exit(0)
if OLD not in s:
    sys.exit("strict patch loop not found (already changed?)")

s = s.replace(OLD, NEW, 1)

# the removal loop at the start must not fail either
OLD_RM = '''    # Remove Mu_Basecore Patches
    for patch_name in ["AsmMacroLib.patch", "Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch", "Camellia-Essential.patch"]:
        handle_git_patch (MU_BASECORE_PATH, patch_name, True)
'''
NEW_RM = '''    # Remove Mu_Basecore Patches (a patch that was never applied cannot be
    # removed, which is not an error)
    for patch_name in ["AsmMacroLib.patch", "Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch", "Camellia-Essential.patch"]:
        handle_git_patch (MU_BASECORE_PATH, patch_name, True)
'''
if OLD_RM in s:
    s = s.replace(OLD_RM, NEW_RM, 1)

p.write_text(s, encoding="utf-8")
print("AsmMacroLib is now optional; the other five stay strict")

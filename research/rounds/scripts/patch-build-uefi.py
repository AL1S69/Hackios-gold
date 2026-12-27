#!/usr/bin/env python3
"""Make build_uefi.py tolerate Mu patches that are already in place.

The script applies six patches with `git apply` and exits on the first failure.
Two of them do not apply to the newer release/202608 trees:

  AsmMacroLib.patch    already incorporated upstream (MdePkg now has the
                       #ifdef __ELF__ that picks PE-friendly section names)
  Auth-Service.patch   applies only with a fuzz factor (GNU patch --fuzz=3)

So the tree is patched once by apply-mu-patches.sh, and this rewrite makes the
loop treat "already applied" (git apply -R succeeds) as success instead of
failing, while still failing on a patch that is genuinely missing.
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
    # A patch that is already in the tree (git apply -R would succeed) counts as
    # done: the release trees move ahead of these patches, and AsmMacroLib is
    # incorporated upstream outright.
    for patch_name in ["AsmMacroLib.patch", "Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch", "Camellia-Essential.patch"]:
        if handle_git_patch (MU_BASECORE_PATH, patch_name, False):
            logger.info (f"Applied \\"{patch_name}\\"")
            continue
        if handle_git_patch (MU_BASECORE_PATH, patch_name, True):
            logger.info (f"\\"{patch_name}\\" was already applied")
            continue
        logger.error (f"Failed to Apply \\"{patch_name}\\" Git Patch!")
        sys.exit (1)
'''

if NEW in s:
    print("already rewritten")
    sys.exit(0)
if OLD not in s:
    sys.exit("the patch loop was not found; build_uefi.py changed")

s = s.replace(OLD, NEW, 1)
p.write_text(s, encoding="utf-8")
print("patch loop now tolerates already-applied patches")

#!/usr/bin/env python3
"""Make handle_git_patch fall back to GNU patch with fuzz.

`git apply --3way` needs the pre-image blob recorded in the patch, which a
shallow clone of Mu_Basecore does not have, so patches whose context drifted
(camellia pinned older Mu trees) fail even though GNU patch applies them with
--fuzz=3.
"""
import pathlib
import sys

p = pathlib.Path("/home/builder/hakios/uefi-camellia-src/repo/build_uefi.py")
s = p.read_text(encoding="utf-8")

OLD = '''    # Apply/Undo Path
    return subprocess.run (cmd, cwd=submodule_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
'''

NEW = '''    # Apply/Undo Path
    if subprocess.run (cmd, cwd=submodule_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        return True

    # Fall back to GNU patch: git apply wants exact context (or the recorded
    # blob, which a shallow clone does not carry), while these patches were
    # written against older Mu trees.
    fuzzy = ["patch", "-p1", "--fuzz=3", "--batch", "--forward", "--silent"]
    if remove:
        fuzzy.insert (2, "-R")
    fuzzy.extend (["-i", absolute_patch_path])
    return subprocess.run (fuzzy, cwd=submodule_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
'''

if "GNU patch: git apply wants exact context" in s:
    print("already has the fallback")
    sys.exit(0)
if OLD not in s:
    sys.exit("the end of handle_git_patch is not what was expected")

s = s.replace(OLD, NEW, 1)
p.write_text(s, encoding="utf-8")
print("handle_git_patch now falls back to patch --fuzz=3")

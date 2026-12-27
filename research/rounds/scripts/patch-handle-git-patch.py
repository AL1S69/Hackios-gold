#!/usr/bin/env python3
"""Make build_uefi.py's handle_git_patch use `git apply --3way`.

The script undoes every patch at the start and re-applies it before compiling.
Plain `git apply` fails when the Mu trees have drifted ahead of the patches
(release/202608 vs what camellia pinned), and AsmMacroLib is already in the
tree outright. `--3way` merges instead of requiring exact context, so a patch
that is already present is reported as such rather than aborting the build.

Called with remove=True it reverses the patch; --3way works there too.
"""
import pathlib
import sys

p = pathlib.Path("/home/builder/hakios/uefi-camellia-src/repo/build_uefi.py")
s = p.read_text(encoding="utf-8")

OLD = '''    # Set Git Command
    cmd = [
        "git",
        "apply",
        absolute_patch_path
    ]

    # Append Undo Flag
    if remove:
        cmd.append ("-R")
'''

NEW = '''    # Set Git Command
    #
    # --3way merges against the recorded blobs instead of demanding exact
    # context, which the newer Mu trees no longer match.
    cmd = [
        "git",
        "apply",
        "--3way",
        absolute_patch_path
    ]

    # Append Undo Flag
    if remove:
        cmd.append ("-R")
'''

if "--3way" in s:
    print("already has --3way")
    sys.exit(0)
if OLD not in s:
    sys.exit("handle_git_patch body was not found")

s = s.replace(OLD, NEW, 1)
p.write_text(s, encoding="utf-8")
print("handle_git_patch now uses git apply --3way")

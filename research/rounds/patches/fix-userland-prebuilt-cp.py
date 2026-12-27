#!/usr/bin/env python3
"""Make userland/build.sh survive a prebuilt/ that lacks some programs.

Line 297 copies seven dynamic programs unconditionally:

    cp obj/hello_dyn obj/svc_test obj/surf_test obj/rwtouch obj/cputop obj/nullxpc obj/mg_test root/bin/

but the published prebuilt/userland has no cputop and no nullxpc, so
`set -e` aborts the whole build at that line. The lines right after it already
guard with `[ -f ... ] && cp ...`, so do the same here, one program at a time.

Run: python3 fix-userland-prebuilt-cp.py <repo>/userland/build.sh
"""
import pathlib
import sys

OLD = ("\tcp obj/hello_dyn obj/svc_test obj/surf_test obj/rwtouch obj/cputop "
       "obj/nullxpc obj/mg_test root/bin/\n")
NEW = ("\tfor prog in hello_dyn svc_test surf_test rwtouch cputop nullxpc mg_test; do\n"
       "\t\t[ -f obj/$prog ] && cp obj/$prog root/bin/      # (a prebuilt/ without some of them)\n"
       "\tdone\n")

path = pathlib.Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
if NEW in text:
    print("already patched")
    sys.exit(0)
if OLD not in text:
    sys.exit("the unconditional copy line was not found; build.sh changed upstream")
path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
print("patched", path)

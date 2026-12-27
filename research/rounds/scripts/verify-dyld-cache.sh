#!/usr/bin/env bash
# Verify the dyld shared cache the RAM root will depend on: the right number of
# files, the main cache's header, and that it is the iOS 16.5 / arm64 build.
set -uo pipefail
C=/home/builder/hakios/xnu-kernel-mtk-helio-main/system/20F66__iPhone10,3_6
cd "$C" || exit 1

echo "== file count (fetch.sh requires 43) =="
ls | wc -l
echo "sub-caches (.01 .02 ...): $(ls | grep -cE '^dyld_shared_cache_arm64\.[0-9]+$')"

echo
echo "== total size =="
du -sh .
echo "sum: $(du -cb . | tail -1 | cut -f1) bytes"

echo
echo "== main cache header =="
ls -la dyld_shared_cache_arm64
file dyld_shared_cache_arm64
python3 - <<'PY'
import struct
p = "dyld_shared_cache_arm64"
d = open(p, "rb").read(0x400)
magic = d[:16]
print("magic:", magic)
# dyld_cache_header: magic[16], mappingOffset u32, mappingCount u32,
# imagesOffsetOld u32, imagesCountOld u32, dyldBaseAddress u64,
# codeSignatureOffset u64, codeSignatureSize u64, slideInfoOffsetUnused u64, slideInfoSizeUnused u64,
# localSymbolsOffset u64, localSymbolsSize u64, uuid[16], cacheType u64, branchPoolsOffset u32,
# branchPoolsCount u32, accelerateInfoAddr u64, accelerateInfoSize u64, imagesTextOffset u64, imagesTextCount u64
off = 16
mapping_offset, mapping_count = struct.unpack_from("<II", d, off)
off += 8
images_offset, images_count = struct.unpack_from("<II", d, off)
print("mapping count:", mapping_count, " images (old) count:", images_count)
print("first 16 bytes of sub-cache .01:", open("dyld_shared_cache_arm64.01","rb").read(4))
PY

echo
echo "== no .symbols files (fetch.sh excludes them) =="
ls | grep -c symbols || echo 0

echo
echo "== a few names =="
ls | head -10

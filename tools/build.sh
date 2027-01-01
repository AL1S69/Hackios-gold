#!/usr/bin/env bash
# Offline packaging and reproducibility checks. No device I/O.
set -euo pipefail
R=$(cd "$(dirname "$0")/.." && pwd);cd "$R"
D=$(mktemp -d "${TMPDIR:-/tmp}/gold-package.XXXXXXXX");echo "Work: $D"
I=${GOLD_INPUTS:-$R/local/inputs};P=${GOLD_RELEASE:-$R/local/release};mkdir -p out
case ${1:-test} in
 test)
   gcc -O2 -fsanitize=undefined -fno-sanitize-recover=all loader/test.c -o "$D/test"
   "$D/test" > "$D/menu.raw"; test "$(stat -c %s "$D/menu.raw")" = 10368000
   cp kernel/overlay/bsd/dev/redwood_audio.c kernel/overlay/iokit/Kernel/MiniIOMobileFramebuffer.cpp "$D/"
   (cd "$D";python3 "$R/tests/test42.py" .)
   gcc -O2 -Wall -Werror tests/battery.c -o "$D/battery"; "$D/battery"
   gcc -O2 -Wall -Werror tests/wifi52.c -o "$D/wifi52"; "$D/wifi52"
   gcc -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/wifi54.c -o "$D/wifi54"; "$D/wifi54"
   gcc -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/scan57.c -o "$D/scan57"; "$D/scan57"
   gcc -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/event58.c -o "$D/event58"; "$D/event58"
   gcc -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/flow62.c -o "$D/flow62"; "$D/flow62"
   gcc -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/dns63.c -o "$D/dns63"; "$D/dns63"
   gcc -O2 -Wall -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/tx66.c -o "$D/tx66"; "$D/tx66"
   bash -n tools/kernel.sh;bash -n sd/gold-sd-check.sh
   ;;
 loader)
   cp -r loader "$D/loader";mkdir "$D/xnuloader";cp "$I/xnuloader/identity.h" "$D/xnuloader/";cp "$I/loader/touchfw.h" "$D/loader/"
   cp kernel/overlay/bsd/dev/gold_scan58.h "$D/loader/"
   cp kernel/overlay/bsd/dev/gold_soc22.h "$D/loader/"
   python3 tools/fw57.py out/root.apfs "$I/wifi" "$D/loader/fw57.h"
   sha256sum out/root.apfs > "$D/root.sha256"
   (cd "$D/loader";bash build.sh -DMENU_DEFAULT_XNU=0 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=1 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"810"' -DXNU_EXTRA_ARGS='"cpus=7 small_cores_after=0 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=1 fbshot=0 fb_hz=60 gold_hz=60 fb_threads=5 fb_queue=2 fb_beat=1 gold_vib=2 gold_keys=1 gold_rtc=1 gold_slots=1 gold_dirty=0 gold_mailbox=1 gold_board=6833 gold_wrap=0x10026000 gold_kpd=0x10010000 gold_diag=1 gold_spm=0x10006000 gold_dsi=0x14013000 sb_wallpaper=1 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"')
   python3 - "$D/loader/mtkloader.bin" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes();assert b'GOLD67-SDROOT' in b
Path('out/mtkloader.bin').write_bytes(b)
PY
   cp "$D/root.sha256" out/loader-root.sha256
   ;;
 root)
   mkdir -p "$D/deps/sdk"
   if [[ -n ${GOLD_SDK_DIR:-} ]]; then
     test -f "$GOLD_SDK_DIR/usr/include/resolv.h"
     ln -s "$GOLD_SDK_DIR" "$D/deps/sdk/iPhoneOS16.5.xnu.sdk"
   else
     tar -xf "${GOLD_DEPS_TAR:-$R/local/deps.tar}" -C "$D/deps" sdk/iPhoneOS16.5.xnu.sdk
   fi
   tar --same-permissions -xf "${GOLD_TEMPLATE:-$R/local/root-template.tar}" -C "$D"
   CL=(clang -Iuserland/src -target arm64-apple-ios16.5 -isysroot "$D/deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -lobjc -dynamiclib)
   "${CL[@]}" -framework IOKit -install_name /redwood/lib/libredwood-sb.dylib -o "$D/root/lib/libredwood-sb.dylib" userland/gold/inject_sb.c
   "${CL[@]}" -Ikernel/overlay/bsd/dev -framework Foundation -framework UIKit -framework SystemConfiguration -install_name /redwood/lib/libredwood-tweaks.dylib -o "$D/root/lib/libredwood-tweaks.dylib" userland/gold/inject_tweaks.c userland/gold/ax.m
   clang -Ikernel/overlay/bsd/dev -target arm64-apple-ios16.5 -isysroot "$D/deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit -o "$D/root/bin/health41" userland/gold/health43.c
   clang -target arm64-apple-ios16.5 -isysroot "$D/deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -fobjc-arc -O1 -fuse-ld=lld -framework Foundation -framework SystemConfiguration -o "$D/root/bin/goldnet" userland/gold/goldnet.m
   python3 tools/network60.py "$D/root"
   python3 tools/wifi52.py "$I/wifi" "$D/root/fw/connsys"
   cp userland/wallpapers/*.jpg "$D/root/share/"
   if [[ -f "$I/wallpaper.jpg" ]]; then cp "$I/wallpaper.jpg" "$D/root/share/wallpaper.jpg"; fi
   python3 tools/apfs/mkapfs.py -z --plain fw -o "$D/root.apfs" redwood="$D/root";cp "$D/root.apfs" out/root.apfs;;
 pack|reference)
   K=$R/out; version=GOLD67; if [[ $1 == reference ]];then K=$P;version=GOLD50;fi
   if [[ $1 == pack ]];then sha256sum -c out/loader-root.sha256;fi
   python3 tools/check.py "$K/kernel"
   echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $P/boot_a.base.img" | sha256sum -c -
   python3 tools/pack_xaga.py --base "$P/boot_a.base.img" --android "$P/boot_a.base.img" --loader "$K/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$K/root.apfs" --flashboot "$P/flashboot.apfs" --out "$D/${version}.img" --manifest "$D/build.json"
   python3 tools/check.py "$D/${version}.img";python3 tools/verify-chain.py "$D/${version}.img"
   if [[ $1 == reference ]];then cmp "$D/${version}.img" "$P/${version}.img";fi
   cp "$D/${version}.img" "out/${version}-$1.img";;
 *) echo 'test | loader | root | pack | reference' >&2;exit 2;;
esac

#!/usr/bin/env bash
# Independent GitHub-hosted build, without non-Gold panel firmware.
set -eo pipefail
R=$(cd "$(dirname "$0")/.." && pwd)
W=${GOLD_WORK:?Set GOLD_WORK to an empty Linux build directory}
[[ $W == /* && $W != *' '* ]] || exit 2
mkdir -p "$W"; cd "$W"
export XNU_SRC=$W/xnu XNU_CLANG_DIR=/usr/lib/llvm-18/bin
export PATH=$XNU_CLANG_DIR:$PATH
JOBS=${JOBS:-4};case "$JOBS" in 1|2|4|8) ;; *) exit 2;; esac
fetch(){
 local dest=$1 url=https://github.com/$2.git rev=$3
 echo "Fetching $2 @ $rev"
 git init -q "$dest";git -C "$dest" fetch -q --depth=1 "$url" "$rev"
 git -C "$dest" checkout -q --detach FETCH_HEAD;test "$(git -C "$dest" rev-parse HEAD)" = "$rev"
}
case "$1" in
source)
 fetch xnu apple-oss-distributions/xnu c54f35ca767986246321eb901baf8f5ff7923f6a
 git -C xnu apply --whitespace=nowarn "$R/kernel/base.patch"
 cp -r "$R/kernel/overlay/." xnu/
 # Remove only optional non-Gold panel translation units and their init calls.
 sed -i -E '/^bsd\/dev\/redwood_(goodix|nvt)\.c[[:space:]]/d' xnu/bsd/conf/files
 sed -i -E '/^[[:space:]]*redwood_(goodix|nvt)_init\(\);/d' xnu/bsd/dev/redwood_input.c
 grep -q 'redwood_gt9916_init();' xnu/bsd/dev/redwood_input.c
 grep -q 'G15 FT3683G' xnu/bsd/dev/redwood_gt9916.c
 cp "$R/kernel/"xnu-*.sh .;mkdir -p xnu-deps/host/bin;cp -r "$R/kernel/cloud/"{hostinc,iig-impl,host} xnu-deps/
 cp "$R/kernel/host/"* xnu-deps/host/bin/;chmod +x xnu-deps/host/bin/*
 cd xnu-deps
 for h in loader.h nlist.h fat.h;do cp "$XNU_SRC/EXTERNAL_HEADERS/mach-o/$h" hostinc/mach-o/;done
 ln -sf xnu-clang host/bin/xnu-clang++
 # xcrun only searches host/bin and /usr/bin, not Ubuntu's LLVM prefix.
 test -x "$XNU_CLANG_DIR/dsymutil"
 ln -sf "$XNU_CLANG_DIR/dsymutil" host/bin/dsymutil
 for t in nm strip lipo;do ln -sf "$XNU_CLANG_DIR/llvm-$t" host/bin/$t;done
 ln -sf /usr/bin/tcsh host/bin/csh;ln -sf /usr/bin/tcsh host/bin/tcsh
 fetch AvailabilityVersions apple-oss-distributions/AvailabilityVersions 5d9baee345b3bc72b26c71adc65f94f2d5e9ced2
 fetch libdispatch apple-oss-distributions/libdispatch a641558f447659d90ad002ef0ee6f0212273fbfc
 fetch libpthread apple-oss-distributions/libpthread a6c70ca0e544347a0377babf748f831577ec24f9
 fetch mig-src markmentovai/bootstrap_cmds f337e600741638896fb6056ce87c6479f74b89a3
 ;;
tools)
 cd xnu-deps
 (cd mig-src; autoreconf --install; sh configure --prefix="$W/xnu-deps/host";make -j"$JOBS";make install)
 test -x host/bin/migcom
 mkdir -p sdk/Platforms/iPhoneOS.platform build/pthread/inc
 cp "$R/kernel/cloud/TargetConditionals.h" build/pthread/inc/
 cp "$R/kernel/cloud/pthread.sh" build/pthread/build.sh
 sdk=sdk/iPhoneOS16.5.xnu.sdk/usr/local
 mkdir -p "$sdk"/{include/kernel/os,include/os,lib/kernel,libexec}
 install -m755 AvailabilityVersions/availability.pl "$sdk/libexec/availability.pl"
 unifdef -DOS_FIREHOSE_SPI=1 -DKERNEL=1 libdispatch/os/firehose_buffer_private.h > "$sdk/include/kernel/os/firehose_buffer_private.h" || test $? = 1
 cp libdispatch/src/firehose/firehose_types.defs "$sdk/include/kernel/os/"
 curl -fsSL --retry 3 https://github.com/joseluisq/macosx-sdks/releases/download/13.3/MacOSX13.3.sdk.tar.xz -o sdk.tar.xz
 echo '518e35eae6039b3f64e8025f4525c1c43786cc5cf39459d609852faf091e34be  sdk.tar.xz' | sha256sum -c -
 tar xJf sdk.tar.xz --wildcards '*MacOSX13.3.sdk/System/Library/Frameworks/Kernel.framework*'
 test -d MacOSX13.3.sdk/System/Library/Frameworks/Kernel.framework/Headers/DriverKit
 ;;
libs)
 source ./xnu-env.sh;export LIBTOOL=$XNUDEPS/host/bin/libtool
 bash xnu-build.sh -j"$JOBS" SOURCE_DIR="$XNU_SRC" exporthdrs > headers.log 2>&1 || { tail -80 headers.log;exit 1; }
 cd "$XNUDEPS";hdrs=$XNU_SRC/BUILD/obj/EXPORT_HDRS;lib=$XNU_SDK_PATH/usr/local/lib/kernel
 xnu-clang -arch arm64 -c -Os -mkernel -nostdinc -fno-builtin -DKERNEL=1 -DKERNEL_PRIVATE=1 -DXNU_KERNEL_PRIVATE=0 -DPRIVATE=1 -D__DARWIN_64_BIT_INO_T=1 -DDISPATCH_USE_DTRACE=0 -DOS_ATOMIC_CONFIG_MEMORY_ORDER_DEPENDENCY=1 -DOS_ATOMIC_CONFIG_STARVATION_FREE_ONLY=0 -DOS_FIREHOSE_SPI=1 -DARM64_BOARD_CONFIG_BCM2837 -Ilibdispatch -Ilibdispatch/src -Ilibdispatch/src/firehose -I$hdrs/osfmk -I$hdrs/bsd -I$hdrs/libkern -I$hdrs/pexpert -I$hdrs/iokit -I$hdrs/security -I$XNU_SRC/libkern/firehose -I$hdrs/libkern/os -I$XNU_SRC/EXTERNAL_HEADERS -I$XNU_SDK_PATH/usr/local/include/kernel -o firehose.o libdispatch/src/firehose/firehose_buffer.c
 libtool -static -o "$lib/libfirehose_kernel.a" firehose.o
 bash build/pthread/build.sh
 ;;
build)
 export LIBTOOL=$W/xnu-deps/host/bin/libtool
 (while sleep 20;do echo "[XNU] $(find xnu/BUILD/obj -type f -name '*.o' | wc -l) objects · ${SECONDS}s elapsed";done) & ticker=$!
 trap 'kill "$ticker" 2>/dev/null || true' EXIT
 bash xnu-build.sh -j"$JOBS" SOURCE_DIR="$XNU_SRC" 2>&1 | tee build.log | awk '!/Entering directory|Leaving directory/{print;fflush()}'
 mkdir -p "$R/out";cp xnu/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837 "$R/out/kernel"
 ;;
*) exit 2;;
esac

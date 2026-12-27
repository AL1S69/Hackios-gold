#!/usr/bin/env bash
# Build only in a new Linux work tree. No in-place edits to an upstream checkout.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
BASE=c54f35ca767986246321eb901baf8f5ff7923f6a
OUT=${OUT:-$ROOT/out}; mkdir -p "$OUT"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/hakios-gold.XXXXXXXX")
echo "Build tree: $WORK"
export XNU_SRC=$WORK/xnu
mkdir "$XNU_SRC"
if [[ -f local/xnu-base.tar.gz ]]; then
  tar -xzf local/xnu-base.tar.gz -C "$XNU_SRC"
else
  git init -q "$XNU_SRC"
  git -C "$XNU_SRC" fetch --depth=1 https://github.com/apple-oss-distributions/xnu.git "$BASE"
  git -C "$XNU_SRC" checkout --detach FETCH_HEAD
  test "$(git -C "$XNU_SRC" rev-parse HEAD)" = "$BASE"
fi
git -C "$XNU_SRC" apply --whitespace=nowarn "$ROOT/kernel/base.patch"
cp -r kernel/overlay/. "$XNU_SRC/"
if [[ ${1:-} == --assemble ]];then echo 'XNU source assembled; no SDK or firmware used';exit 0;fi
INPUTS=${GOLD_INPUTS:-$ROOT/local/inputs}
for n in redwood.nvt_fw.h redwood_focaltech_fw.h;do
  test -s "$INPUTS/bsd/dev/$n" || { echo "Missing private header $n" >&2;exit 1; }
  cp "$INPUTS/bsd/dev/$n" "$XNU_SRC/bsd/dev/"
done
DEPS=${GOLD_DEPS_TAR:-$ROOT/local/deps.tar}
test -s "$DEPS" || { echo 'Missing prepared Linux XNU deps.tar; see docs/BUILD.md' >&2;exit 1; }
mkdir -p "$WORK/xnu-deps/sdk/Platforms/iPhoneOS.platform"
tar -xf "$DEPS" -C "$WORK/xnu-deps"
cp kernel/xnu-*.sh "$WORK/"
cp kernel/host/* "$WORK/xnu-deps/host/bin/"
chmod +x "$WORK/xnu-deps/host/bin/"*
export LIBTOOL=$WORK/xnu-deps/host/bin/libtool
cd "$WORK";bash xnu-build.sh -j"${JOBS:-2}" SOURCE_DIR="$XNU_SRC" 2>&1 | tee "$WORK/build.log"
K=$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837
python3 "$ROOT/tools/check.py" "$K"
cp "$K" "$OUT/kernel"; (cd "$OUT" && sha256sum kernel > kernel.sha256)

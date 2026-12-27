#!/usr/bin/env bash
# Generate installer and optionally run a sparse-file-only simulation. No ADB.
set -euo pipefail
R=$(cd "$(dirname "$0")/.." && pwd)
cd "$R"; mkdir -p out
T=$(mktemp -d "${TMPDIR:-/tmp}/gold-sd.XXXXXXXX");echo "Work: $T"
cp sd/{make_deploy.py,deploy.in,fat20.gz.b64,test_deploy.py} "$T/"
cp "${GOLD_SD_AUX:-local/sd/gold25-root.apfs}" "$T/gold25-root.apfs"
python3 "$T/make_deploy.py"
if [[ ${1:-} == --test ]];then
  if [[ $(id -u) == 0 ]];then echo 'Run the sparse test as a non-root user.' >&2;exit 1;fi
  python3 "$T/test_deploy.py"
fi
cp "$T/gold-ios-deploy.sh" out/gold-ios-deploy.sh

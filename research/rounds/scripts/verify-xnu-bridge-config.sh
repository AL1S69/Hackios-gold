#!/bin/bash
# Confirm the resolved XNU source lists now contain all three bridges.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
make --no-print-directory -s -f build/config.mk DEVICE_CONFIG=devices/mediatek/xiaomi-gold/device.mk \
  | python3 -c '
import json,sys
d=json.load(sys.stdin)
plat=d.get("XNU_PLATFORM_SOURCES","")
dev=d.get("XNU_DEVICE_SOURCES","")
mp=d.get("XNU_SOURCE_MAP","")
for name,need in [("platform console","xnu_console.c"),("platform storage","xnu_storage.c"),("device buttons","xnu_buttons.c"),("device touch","xnu_touch.c")]:
    print(f"  {name:20} in XNU_*_SOURCES:", need in plat or need in dev)
print("  storage->platform_xnu_storage mapping:", "platform_xnu_storage" in mp)
print("  console->yukino_display mapping:", "yukino_display" in mp)
'

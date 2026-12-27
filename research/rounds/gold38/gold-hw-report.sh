#!/system/bin/sh
# Android shell only. Read-only, no audio capture, no network scans or firmware reads.
export LC_ALL=C
printf 'GOLD native hardware inventory v1\n'
product=$(getprop ro.product.device)
case "$product" in gold|goldin) ;; *) echo "Unexpected product: $product; stopped";exit 2;;esac
printf 'product=%s platform=%s\n' "$product" "$(getprop ro.board.platform)"
for f in /sys/bus/i2c/devices/*/name /sys/bus/platform/devices/*/sound/card*/id /sys/class/sound/card*/id /sys/class/leds/vibrator/max_brightness /sys/class/backlight/*/max_brightness /sys/class/backlight/*/actual_brightness /sys/class/drm/card*-DSI-*/modes;do
 [ -r "$f" ] || continue
 case "$f" in */i2c/*) n=$(cat "$f");case "$n" in *[aA][wW]87*|*sia*|*sipa*|*tfa*|*speaker*|*amp*|*mt63*) printf '%s %s driver=%s\n' "$f" "$n" "$(readlink -f "${f%/*}/driver")";;esac;; *) printf '%s: ' "$f";cat "$f";; esac
done
for f in /proc/asound/cards /proc/asound/pcm;do [ ! -r "$f" ] || cat "$f";done
if [ -r /proc/modules ];then awk 'tolower($1) ~ /wlan|conninfra|mtk_wmt|btif|btmtk|sipa|sia81|aw87|vibrator|mt6359|panel_n17|mt6833_afe/ {print "module",$1}' /proc/modules;fi
for f in /sys/class/net/wlan0/device/driver /sys/class/bluetooth/hci0/device/driver /sys/class/leds/vibrator/device/driver;do [ ! -L "$f" ] || readlink -f "$f";done
for f in /sys/class/regulator/regulator.*/name;do [ -r "$f" ] || continue;case "$(cat "$f")" in *vibr*|*VIBR*) printf 'VIBR: ';cat "$f";for j in state microvolts;do [ ! -r "${f%/*}/$j" ] || cat "${f%/*}/$j";done;;esac;done
for f in /vendor/firmware/*soc2_2* /vendor/firmware/*sipa* /vendor/firmware/*aw87*;do [ ! -f "$f" ] || printf 'vendor file: %s\n' "${f##*/}";done
printf 'end\n'

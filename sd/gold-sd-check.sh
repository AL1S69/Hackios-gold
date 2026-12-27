#!/system/bin/sh
# Phase 1: Android read-only survey. No partition, mount or block writes.
set -eu
export LC_ALL=C
[ "$(id -u)" = 0 ] || { echo 'Run with root'; exit 1; }
[ "$(getprop ro.product.device)" = gold ] && [ "$(getprop ro.board.platform)" = mt6833 ] || { echo 'Not gold/mt6833'; exit 1; }
base=/sys/block/mmcblk0
dev=/dev/block/mmcblk0
[ -b "$dev" ] && [ "$(cat "$base/device/type")" = SD ] || { echo 'No matching external SD; stopped'; exit 1; }
[ "$(cat "$base/queue/logical_block_size")" = 512 ] || { echo 'Unexpected sector size'; exit 1; }
size=$(cat "$base/size")
start=50331648
# Android mksh uses signed 32-bit arithmetic. Keep all constants in sectors.
end=$((start+4936616))
[ "$end" -gt "$start" ] && [ "$end" -eq 55268264 ] || exit 1
[ "$size" -ge "$end" ] || { echo 'SD smaller than expected'; exit 1; }
umask 077
report=/data/local/tmp/gold-sd-layout-$(date +%Y%m%d-%H%M%S)-$$.txt
set -C
exec 3>"$report"
echo "Report: $report"
hex() {
  data=$(dd if="$dev" bs=512 skip="$1" count=1 2>/dev/null | od -An -v -tx1 | tr -d '[:space:]')
  [ "${#data}" -eq 1024 ] || { echo 'short read'; return 1; }
  printf '%s' "$data" | cut -c "$2"
}
{
 echo 'GOLD SD survey v1 (LBA, end exclusive)'
 echo "disk=$dev sectors=$size removable=$(cat "$base/removable") ro=$(cat "$base/ro")"
 echo "system=$start..$end"
 echo "MBR entries and signature: $(hex 0 893-1024)"
 echo "LBA1 header: $(hex 1 1-16)"
 echo "last sector header: $(hex $((size-1)) 1-16)"
 magic=$(hex "$start" 65-80)
 echo "APFS NXSB+blocksize=$magic expected=4e58534200100000"
 parts=0;maxend=0;overlap=0
 for part in "$base"/mmcblk0p*; do
   [ -r "$part/partition" ] || continue
   parts=$((parts+1));p=${part##*/};s=$(cat "$part/start");n=$(cat "$part/size");e=$((s+n))
   echo "$p start=$s sectors=$n end=$e"
   if [ "$e" -gt "$maxend" ];then maxend=$e;fi
   if [ "$s" -lt "$end" ] && [ "$e" -gt "$start" ];then echo "WARNING: $p overlaps raw iOS system";overlap=1;fi
   if command -v blkid >/dev/null; then blkid "/dev/block/$p" 2>/dev/null | tr ' ' '\n' | grep '^TYPE=' || :;fi
   echo "sector metadata bytes 11..39: $(hex "$s" 23-80)"
 done
 echo "parts=$parts max_partition_end=$maxend overlap=$overlap"
 tailstart=$maxend; if [ "$tailstart" -lt "$end" ];then tailstart=$end;fi
 tailstart=$(((tailstart+2047)/2048*2048))
 echo "upper_bound_tail_MiB=$(((size-tailstart)/2048)) (not verified free)"
 echo 'Mounts:'; grep -E 'mmcblk0|/mnt/media_rw/|/dev/block/vold/public:' /proc/mounts | cut -d' ' -f1-3 || :
 df -k /mnt/media_rw/* 2>/dev/null || :
 echo 'Available tools:';for c in sfdisk parted fdisk blkid blockdev fsck_msdos mkfs.fat resize.fat fatresize; do command -v "$c" || :;done
 echo 'END; no partition changes'
} >&3 2>&3
exec 3>&-
cat "$report"

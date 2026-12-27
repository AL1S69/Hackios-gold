#!/bin/bash
# Verify the rebuilt image, then start the kernel build (the goodix gate change) detached.
set -uo pipefail
G=/home/builder/hakios/gold-hakios
AP=$G/tools/apfs/apfs.py
IMG=$G/userland/system.apfs

echo "=== the three links now ==="
for p in var tmp etc; do
    line=$(python3 "$AP" ls "$IMG" / 2>/dev/null | grep -E "[[:space:]]${p}([[:space:]]|$)" | head -1)
    printf "  %-5s %s\n" "$p" "${line:-MISSING}"
done

echo
echo "=== and the essentials still there ==="
for p in /sbin/launchd /sbin/launchd.ios /usr/lib/dyld; do
    python3 "$AP" stat "$IMG" "$p" 2>/dev/null | awk '/size/ {print "  " p " " $2}' p="$p" | head -1
done
python3 "$AP" ls "$IMG" /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld 2>/dev/null | wc -l | sed 's/^/  dsc files: /'

echo
echo "=== start the kernel build (gate fix) ==="
cat > /home/builder/run-kernel.sh <<'EOF'
#!/bin/bash
cd /home/builder/hakios/gold-hakios || exit 1
export XNU_SRC=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2
export LIBTOOL=/home/builder/hakios/libtool-shim/libtool
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export TMPDIR=/home/builder/hakios/tmp
LOG=/home/builder/hakios/logs/kbuild-gate.log
{
    echo "=== start $(date +%H:%M:%S) ==="
    for pass in 1 2 3 4; do
        echo "=== pass $pass ==="
        bash ./xnu-build.sh -j2
        rc=$?
        echo "PASS_${pass}_RC=$rc"
        [ $rc -eq 0 ] && { echo BUILD_OK; break; }
        sleep 5
    done
    echo "=== end $(date +%H:%M:%S) ==="
} > "$LOG" 2>&1
EOF
chmod +x /home/builder/run-kernel.sh
echo "  /home/builder/run-kernel.sh written"

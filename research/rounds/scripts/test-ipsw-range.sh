#!/usr/bin/env bash
URL='https://updates.cdn-apple.com/2023SpringFCS/fullrestores/032-85130/6AB0D10A-8AF9-4F6C-8CF5-A1B315CABE88/iPhone10,3,iPhone10,6_16.5_20F66_Restore.ipsw'
echo "== range request on the real IPSW (this is what fetch.sh uses) =="
timeout 60 curl -sS -r 0-1048575 -o /tmp/ipsw_probe.bin -w 'status=%{http_code} got=%{size_download}B speed=%{speed_download}B/s\n' "$URL" 2>&1 | tail -2
ls -la /tmp/ipsw_probe.bin 2>/dev/null
rm -f /tmp/ipsw_probe.bin

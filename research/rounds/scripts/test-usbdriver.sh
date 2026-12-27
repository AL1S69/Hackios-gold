#!/usr/bin/env bash
REF=/work/gold/_ref
cd "$REF"
for u in \
  "https://mirrors.cloud.tencent.com/AndroidSDK/usb_driver_r13-windows.zip" \
  "https://mirrors.cloud.tencent.com/AndroidSDK/usb_driver_r14-windows.zip" \
  "https://dl.google.com/android/repository/usb_driver_r13-windows.zip" ; do
  printf '%-78s ' "$u"
  timeout 25 curl -sS -o /dev/null -w '%{http_code} %{speed_download}B/s\n' "$u" 2>/dev/null || echo fail
done

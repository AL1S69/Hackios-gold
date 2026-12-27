#!/usr/bin/env bash
for url in \
  "https://dl.google.cn/android/repository/platform-tools-latest-windows.zip" \
  "https://mirrors.cloud.tencent.com/AndroidSDK/platform-tools-latest-windows.zip" \
  "https://mirrors.aliyun.com/android.googlesource.com/platform-tools/platform-tools-latest-windows.zip" ; do
  printf '%-100s ' "$url"
  timeout 20 curl -sS -o /dev/null -w '%{http_code} %{speed_download}B/s\n' "$url" 2>/dev/null || echo fail
done

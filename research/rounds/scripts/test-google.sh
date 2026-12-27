#!/usr/bin/env bash
timeout 30 curl -sS -o /dev/null -w 'google=%{http_code} speed=%{speed_download}B/s\n' \
  https://dl.google.com/android/repository/platform-tools-latest-windows.zip || echo "google unreachable"

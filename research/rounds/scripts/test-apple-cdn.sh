#!/usr/bin/env bash
URL='https://updates.cdn-apple.com/2023SpringFCS/fullrestores/032-85130/6AB0D10A-8AF9-4F6C-8CF5-A1B315CABE88/'
echo "== can this WSL reach Apple's CDN? =="
timeout 30 curl -sS -o /dev/null -w 'HEAD status=%{http_code} size=%{size_download}\n' -I "$URL" 2>&1 | tail -2
echo
echo "== the IPSW name the fetcher builds =="
sed -n '15,35p' /home/builder/hakios/xnu-kernel-mtk-helio-main/system/fetch-from-ipsw.py

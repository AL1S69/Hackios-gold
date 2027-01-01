#!/usr/bin/env python3
"""Collect only Gold wireless diagnostics; never print Wi-Fi identifiers or passwords."""
import argparse, pathlib, re, subprocess, time, os

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adb',default='adb');parser.add_argument('--files',type=pathlib.Path,help='offline folder with both ramoops files')
    parser.add_argument('--port',type=int,default=5037)
    args=parser.parse_args()
    def adb(*a):return subprocess.check_output([args.adb,'-P',str(args.port),*a],timeout=45)
    if not args.files:
        if adb('shell','getprop','ro.product.device').strip()!=b'gold':raise SystemExit('Not Gold')
    lines=[]
    for name in ('console-ramoops-0','pmsg-ramoops-0'):
        data=(args.files/name).read_bytes() if args.files else adb('exec-out','su','-c','cat /sys/fs/pstore/'+name)
        if len(data)<256:raise SystemExit('Missing or inaccessible '+name)
        lines.append('--- '+name+' ---');seen=set()
        for raw in data.splitlines():
            m=re.search(rb'(GOLD(?:5[789]|6[01234567])-SDROOT|G67 (?:monitor|process|exit) |G66 (?:TX|app) |G65 |G64 |G63 |G37 frames=|G42 (?:queue |slot=|N17 )|G41 (?:DSI |ui )|G44 motor |G47 long press|G24 triangle closed|G32 desktop mode=|G62 (?:system DNS|TCP |HTTPS |flow |metrics |result |DHCP )|G61 (?:IP coordinator|wlan node)|userspace panic: unexpected exec of non-platform binary|G60 (?:station|network|IPConfiguration|DHCP|en0|starting native|wifid exec|no radio|Settings|services)|panic: Console I/O|connsys: (?:step 17|carried|step 15 \[)|G5[56789] (?:scan |join |invalid handoff|en0 |adoption |live scan |firmware |CONN |WiFi |MCU |WMT |PDMA |ROM |RAM |driver own|SCAN_|BSS |Settings |system |free mblock|FW |soc2_2 |staging ROM|passive scan|scan incomplete|STOP |radio preflight)|G41 net |G25 compositor gate=|Jumping to XNU|\*\*\* loader fault:)',raw)
            if not m:continue
            s=raw[m.start():m.start()+210].split(b'\0')[0].decode('ascii','replace')
            if s not in seen:lines.append(s);seen.add(s)
    out=pathlib.Path(__file__).resolve().parents[1]/'out';out.mkdir(exist_ok=True)
    path=out/time.strftime('gold-wifi-%Y%m%d-%H%M%S.txt');
    with path.open('x',encoding='utf8') as f:f.write('\n'.join(lines)+'\n')
    print(path)
if __name__=='__main__':main()

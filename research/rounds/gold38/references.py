import urllib.request as u,json,base64,hashlib,concurrent.futures as c
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'refs';R.mkdir(exist_ok=True)
def fetch(arg):
 repo,sha,path,blob=arg;out=R/(repo.split('-')[-1]+'-'+path.replace('/','_'))
 if out.exists():return
 for url in [f'https://raw.githubusercontent.com/{repo}/{sha}/{path}',f'https://api.github.com/repos/{repo}/git/blobs/{blob}']:
  try:
   b=u.urlopen(url,timeout=25).read();b=base64.b64decode(json.loads(b)['content']) if 'api.github' in url else b
   assert hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==blob
   out.write_bytes(b);return
  except Exception as e:err=e
 print(path,err)
items=[]
for repo in ['printlndarling/hakios-thyme','lizi600jin/hakios-xaga']:
 t=json.loads((W/(repo.split('/')[1]+'.json')).read_bytes());
 for i in t['tree']:
  p=i['path'];
  if i['type']!='blob' or 'reference/' in p or 'headset-wip/' in p:continue
  if p in ['README.md','docs/RECENT-MILESTONES.md','docs/display/XAGA-SCANOUT-PLAN.md','docs/audio-module/README.md','tree/xnu/files/iokit/Kernel/MiniIOMobileFramebuffer.cpp','tree/mtk/loader/mtkloader.c','devices/thyme/docs/ram-boot.md','devices/thyme/docs/wifi-status.md','devices/thyme/drivers/display/README.md','devices/thyme/docs/official-speaker-mic-loopback.md','devices/thyme/docs/official-haptic-probe.md','devices/thyme/docs/official-audio-probe.md','devices/thyme/drivers/audio/hakios.thyme_guard.c','devices/thyme/drivers/bluetooth/hakios.thyme_bluetooth.c','devices/thyme/drivers/haptic/hakios.thyme_haptic.c'] or p.endswith(('mt6895_audio_router.c','mt6895_audio_pace.c','mt6895_afe_dl1_pcm.c','mt6895_disp_hz.c','mt6895_disp_async.c','mt6895_backlight.c','mt6895_bt.c','mt6895_connsys.c','mt6895_wireless.c','mt6895_audio_spk.c','mt6895_headset.c','hakios.power.c','mt6895_chg_arbiter.c')):items.append((repo,t['sha'],p,i['sha']))
with c.ThreadPoolExecutor(5) as ex:list(ex.map(fetch,items))
print('verified',len(list(R.iterdir())),'requested',len(items))

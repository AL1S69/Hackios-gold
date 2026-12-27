import re,sys,statistics
from pathlib import Path
s=Path(sys.argv[1]).read_bytes().decode('utf8','ignore')
r=[tuple(map(int,x)) for x in re.findall(r'G(?:35|37) frames=(\d+) ms=(\d+) fps10=(\d+) draw_us=(\d+) wait_gpu_us=(\d+) late=(\d+) dropped=(\d+) workers=(\d+)',s)]
for label,data in [('all',r),('5-5.5s windows', [x for x in r if 5000<=x[1]<=5500]),('5-5.5s and >=100 updates',[x for x in r if 5000<=x[1]<=5500 and x[0]>=100])]:
 if data:
  fps=[x[0]*1000/x[1] for x in data];print(label,'N',len(data),'median FPS',round(statistics.median(fps),2),'peak',round(max(fps),2),'median display us',statistics.median(x[3] for x in data),'late',sum(x[5] for x in data),'dropped',sum(x[6] for x in data))
print('Caution: swap windows include idle periods; not display scan rate.')

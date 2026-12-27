from pathlib import Path
from PIL import Image, ImageFont, ImageDraw
import math
w=Path(__file__).resolve().parent
out=[]; total=0
def mask(name,im):
 global total
 pix=[(v+8)//17 for v in im.tobytes()];data=[];i=0
 while i<len(pix):
  v=pix[i];j=i+1
  while j<len(pix) and pix[j]==v and j-i<271:j+=1
  n=j-i;data.append(v*16+min(n-1,15))
  if n>=16:data.append(n-16)
  i=j
 total+=len(data);out.append('static const unsigned char m_'+name+'[]={'+','.join(map(str,data))+'};\nstatic const struct art '+name+'={%d,%d,m_%s};'%(im.width,im.height,name))
def text(name,s,size,font='msyh'):
 f=ImageFont.truetype('C:/Windows/Fonts/'+font+('.ttc' if 'msyh' in font else '.ttf'),size);a,b,c,d=f.getbbox(s);im=Image.new('L',(c-a,d-b));ImageDraw.Draw(im).text((-a,-b),s,255,font=f);mask(name,im)
for i,(title,sub) in enumerate(zip(['Android','Recovery','Fastboot','iOS'],['默认系统','恢复模式','引导加载程序','16.5   /   SD 卡'])):
 text('title'+str(i),title,62,'seguisb');text('sub'+str(i),sub,32)
 im=Image.new('L',(264,264));d=ImageDraw.Draw(im);a=255
 if i==0:
  d.pieslice((20,88,244,308),180,360,fill=a)
  for x,t in [(82,51),(182,213)]:d.line((x,104,t,49),a,10);d.ellipse((x-9,145,x+9,163),0)
 if i==1:
  d.arc((35,35,229,229),-135,146,fill=a,width=17);d.polygon([(25,117),(42,41),(104,107)],a);d.rounded_rectangle((119,76,145,188),7,a);d.rounded_rectangle((76,119,188,145),7,a)
 if i==2:d.polygon([(149,14),(42,148),(116,148),(96,250),(222,108),(145,108),(171,14)],a)
 if i==3:
  d.rounded_rectangle((49,17,215,247),45,outline=a,width=16);d.rounded_rectangle((106,40,158,54),7,a);d.rounded_rectangle((103,214,161,225),5,a)
 mask('icon'+str(i),im.resize((88,88),Image.Resampling.LANCZOS))
for i,c in enumerate('0123456789:-'):
 for size,k in [(117,'big'),(42,'sm')]:
  f=ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf',size);im=Image.new('L',(int(size*.61),size));ImageDraw.Draw(im).text((im.width//2,round(size*.84)),c,255,font=f,anchor='ms');mask(k+str(i),im)
for n,s,z,f in [('brand','H A K I O S    /    G O L D',28,'seguisb'),('zone','上海时间   UTC+8',31,'msyh'),('bat','电池温度',31,'msyh'),('deg','°C',39,'seguisb'),('head','选择启动项',60,'msyhbd'),('note','REDMI NOTE 13  5G',27,'seguisb'),('autoa','秒后自动启动 Android',34,'msyh'),('vol','音量键  切换',33,'msyhbd'),('power','电源键  确认',33,'msyhbd'),('go','正在启动',42,'msyhbd'),('fail','切换失败，返回 Android',35,'msyh'),('num','BOOT   /   04',26,'seguisb')]:text(n,s,z,f)
for name,items in [('titles','title'),('subs','sub'),('icons','icon'),('big','big'),('sm','sm')]:out.append('static const struct art *const '+name+'[]={'+','.join('&'+items+str(i) for i in range(12 if name in ('big','sm') else 4))+'};')
(w/'art.h').write_text('\n'.join(out)+'\n');print('RLE bytes',total)

from pathlib import Path
import numpy as np
from PIL import Image
w,h=750,1624
y,x=np.mgrid[0:h,0:w].astype('float32');x/=w;y/=h
def gradient(a,b,f):
 f=np.clip(f,0,1)[...,None];return np.array(a)*(1-f)+np.array(b)*f
img=gradient((10,21,62),(32,48,123),y*1.2)
for cx,cy,rx,ry,col,edge in [(.94,.48,1.11,.41,(101,50,185),(245,117,173)),(-.25,.26,1.25,.37,(27,39,129),(85,150,253)),(.98,.91,1.15,.47,(29,28,108),(151,100,244)),(-.25,1.06,1.45,.51,(5,18,55),(30,162,201)),(1.17,1.22,1.12,.46,(9,19,51),(39,78,180))]:
 d=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)
 layer=gradient(col,edge,np.exp(-np.abs(1-d)*6.5));a=np.clip((1-d)*480,0,1)[...,None];img=img*(1-a)+layer*a
img*=1-.24*np.exp(-((y-.025)/.16)**2)[...,None];img+=np.random.default_rng(34).normal(0,.65,(h,w,1));p=Path(__file__).with_name('wallpaper.jpg');Image.fromarray(np.uint8(np.clip(img,0,255))).save(p,quality=93,optimize=True);print(p.stat().st_size)

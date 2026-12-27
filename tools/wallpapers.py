"""Generate two original Gold static wallpapers. Requires numpy and Pillow."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
y,x=np.mgrid[0:1624,0:750]/750.
for name,palette in [('aurora', ['071632','164586','48e0cf','125097','322f85','0b1837']),('dusk',['261337','862f62','ff9772','c64268','642d6a','27193d'])]:
    colors=np.array([list(bytes.fromhex(c)) for c in palette]);img=colors[0]+np.minimum(1,y[:,:,None]*1.3)*(colors[1]-colors[0]);
    for i in range(4):
        d=y-(.67+i*.285+.24*np.sin(x*2.8+i*1.25)+.12*x)
        light=np.exp(-np.maximum(0,d)*4)[:,:,None];alpha=np.clip(d*100+0.5,0,1)[:,:,None]
        img=img*(1-alpha)+alpha*(colors[i+2]*light+colors[0]*(1-light))
    Image.fromarray(np.clip(img,0,255).astype('uint8')).save(out/(name+'.jpg'),quality=94)

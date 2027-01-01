from pathlib import Path
import sys,subprocess as sp
D=Path(sys.argv[1]);f=(D/'MiniIOMobileFramebuffer.cpp').read_text();s=(D/'redwood_audio.c').read_text();src='''#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
struct MiniIOSurface {struct {unsigned planeCount,bytesPerElement,width,height,bytesPerRow,allocSize,pixelFormat;}info;int uses,drops;bool ready;};
'''+f[f.index('#define SWAP_SIZE'):f.index('#define kFBNotifyVSync')]+f[f.index('static uint32_t\nswapWord('):f.index('\n}',f.index('static uint32_t\nswapWord('))+2]+'\n'+f[f.index('static bool full42('):f.index('void\nIOMobileFramebuffer::presenter(void)')]+s[s.index('struct gold42_pcm_stats'):s.index('\n}',s.index('static void account42'))+2]+'''
#define SWAP_QUEUE 3
static uint8_t fSwap[3][SWAP_SIZE];static MiniIOSurface *fSwapSurfaces[3][4];static unsigned fSwapsWaiting,fSwapFirst,merged42,backlog42,goldBlank,fSwapsShown=8,fWidth=750,fHeight=1624,gMailbox42=1,gSwapInUse=1,fFlip=0,gGoldDirty=0;
static unsigned board63=0;static int lock=1;static MiniIOSurface surf[3];
#define IOLockLock(a) assert(++lock==1)
#define IOLockUnlock(a) assert(--lock==0)
#define IOLockWakeup(a,b,c) assert(lock==1)
static bool MiniIOSurfaceDrawn(MiniIOSurface *s,int){assert(!lock);return s->ready;}
static void MiniIOSurfaceUse(MiniIOSurface *s,int v){assert(!lock);s->uses+=v;}
static void MiniIOSurfaceDrop(MiniIOSurface *s){assert(!lock);s->drops++;}
static void put(int slot,int off,int val){memcpy(fSwap[slot]+off,&val,4);}
static void init(int head,int n){memset(fSwap,0,sizeof(fSwap));fSwapFirst=head;fSwapsWaiting=n;merged42=0;backlog42=0;goldBlank=0;
 for(int i=0;i<3;i++){
  surf[i]={{0,4,750,1624,3072,3072*1624,1},1,0,true};fSwapSurfaces[i][0]=&surf[i];put(i,SWAP_SURFACE(0),i+1);put(i,SWAP_LAYERS_SET,1);put(i,SWAP_ENABLED(0),1);
  for(int r=0;r<2;r++){int off=r?SWAP_SOURCE(0):SWAP_DEST(0);put(i,off+8,750);put(i,off+12,1624);}
 }}
static void run(){
'''+f[f.index('if(fSwapsWaiting>1)backlog42++'):f.index('uint64_t dt42=')]+'''
assert(lock==1);}
int main(){for(int head=0;head<3;head++)for(int n=1;n<=3;n++){
 init(head,n);run();assert(fSwapsWaiting==1&&merged42==n-1&&fSwapFirst==(head+n-1)%3);
 for(int i=0;i<n;i++){auto &s=surf[(head+i)%3];assert(s.uses==(i==n-1)&&s.drops==(i!=n-1));}}
 fFlip=1;init(0,2);run();assert(fSwapsWaiting==2&&!merged42);board63=6833;run();assert(fSwapsWaiting==1&&merged42==1&&surf[0].drops==1);
 for(int k=0;k<12;k++){init(0,2);switch(k){case 0:goldBlank=1;break;case 1:put(0,SWAP_SURFACE(1),2);break;case 2:put(1,SWAP_LAYERS_CLEARED,1);break;case 3:put(1,SWAP_DEST(0)+8,720);break;case 4:surf[1].ready=false;break;case 5:surf[0].ready=false;break;case 6:surf[0].info.allocSize=1;break;case 7:fSwapSurfaces[1][0]=nullptr;break;case 8:put(0,SWAP_SURFACE(0),0);break;case 9:surf[1].info.pixelFormat=3;break;case 10:fSwapSurfaces[1][0]=&surf[0];break;case 11:gMailbox42=0;break;}run();assert(fSwapsWaiting==2&&!merged42&&!surf[0].drops);}
 account42(&pcm42,256,0,false,15,9);account42(&pcm42,512,256,true,1,400);account42(&pcm42,256,999,true,220,2);assert(pcm42.unrouted==256&&pcm42.offered==1024&&pcm42.accepted==512&&pcm42.peak_l==220&&pcm42.peak_r==400);
 puts("PASS queue wrapping, reference balance, 12 fallback scenarios, PCM accounting");}
''';Path('queue.cpp').write_text(src);sp.run(['g++','-O2','-fsanitize=undefined','-fno-sanitize-recover=all','queue.cpp','-o','queue'],check=True);sp.run(['./queue'],check=True)

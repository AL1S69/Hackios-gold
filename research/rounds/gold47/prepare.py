from pathlib import Path
import difflib
w=Path(__file__).resolve().parent
r=w.parent
def replace(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)
def save(n,old,s):
 Path(n).write_text(s); (w/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
old=s=(r/'gold46/keys44orig.c').read_text()
s=replace(s,'#include <sys/systm.h>','#include <sys/systm.h>\n#include <sys/conf.h>\n#include <miscfs/devfs/devfs.h>\n#include <sys/uio.h>')
s=replace(s,'static void key34(','''/* Only the key thread owns motor state. No user-specified duration or voltage. */
static unsigned tap47;
static int open47(__unused dev_t d,__unused int f,__unused int t,__unused struct proc *p){return 0;}
static int write47(__unused dev_t d,struct uio *u,__unused int flags){
    unsigned char b[2];if(uio_resid(u)!=2)return EINVAL;
    int err=uiomove((caddr_t)b,2,u);if(err)return err;
    if(b[0]!=0xaa || b[1]!=1)return EINVAL;
    return __atomic_exchange_n(&tap47,1u,__ATOMIC_ACQ_REL)?EBUSY:0;
}
static const struct cdevsw motor47={
    .d_open=open47,.d_close=open47,.d_read=eno_rdwrt,.d_write=write47,
    .d_ioctl=eno_ioctl,.d_stop=eno_stop,.d_reset=eno_reset,.d_select=eno_select,
    .d_mmap=eno_mmap,.d_strategy=eno_strat,.d_type=0
};
static void key34(''')
s=replace(s,'    prev=top;\n    redwood_host_keep_add', '''    if(pulse37){
        int major=cdevsw_add(-1,&motor47);
        int ready=major>=0 && devfs_make_node(makedev(major,0),DEVFS_CHAR,501,GID_WHEEL,0200,"redwood-haptic-motor")!=NULL;
        redwood_host_keep_add("G47 motor node=%d",ready);
    }
    prev=top;
    redwood_host_keep_add''')
s=replace(s,'        if(cool41)cool41--;','''        if(cool41)cool41--;
        if(__atomic_exchange_n(&tap47,0u,__ATOMIC_ACQ_REL) && pm && pulse37 && !cool41){
            redwood_host_keep_add("G47 long press -> PMIF");vibr37();
        }''')
save('keys34.c',old,s)
old=s=(r/'gold44/inject_sb.c').read_text();assert 'G42 brightness UI=' in s
a=s.index('/*\n * H28:');b=s.index('typedef void (*gesture_state_fn)',a)
s=s[:a]+'''/* Reuse the existing SpringBoard long-press recognizer, not a global HID hook. */
static void xaga_haptic_trigger(void){
    int saved=errno;
    int fd=open("/dev/redwood-haptic-motor",O_WRONLY|O_NONBLOCK|O_CLOEXEC);
    unsigned char req[]={0xaa,1};int rc=fd<0?-1:(int)write(fd,req,sizeof(req));
    int err=rc==2?0:errno;if(fd>=0)close(fd);
    static unsigned logs;if(__atomic_fetch_add(&logs,1u,__ATOMIC_RELAXED)<10)gold_note("G47 SB long press write=%d errno=%d",rc,err);
    errno=saved;
}

'''+s[b:]
s=replace(s,'say("XAGA SB HAPTIC: long press -> direct /dev/redwood-haptic (one 30 ms pulse, 250 ms minimum)\\n");','gold_note("G47 SB long press installed");')
save('inject_sb.c',old,s)

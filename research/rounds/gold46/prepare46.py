from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
old=(W/'keys44orig.c').read_text();s=old
s=s.replace('#include <sys/systm.h>', '#include <sys/systm.h>\n#include <libkern/OSAtomic.h>\n#include <sys/conf.h>\n#include <miscfs/devfs/devfs.h>', 1)
anchor='static void vibr37(void){'
assert s.count(anchor)==1
s=s.replace(anchor,(W/'haptic46.h').read_text()+'\n'+anchor)
anchor='void redwood_xaga_keys_init(void){'
assert s.count(anchor)==1
s=s.replace(anchor,r'''
/* Requests only come from a separate finite node. This 12 ms follower thread owns
 * PMIF, and still owns every rail check, duration, restore and cooldown. */
static int haptic46_node;
static int haptic46_write(__unused dev_t dev,struct uio *uio,__unused int ioflag){
    if(uio_resid(uio)!=2)return EINVAL;
    unsigned char b[2];int e=uiomove((caddr_t)b,sizeof(b),uio);if(e)return e;
    if(b[0]!=0xAA || b[1]!=0x01)return EINVAL;
    haptic46_request();return 0;
}
static const struct cdevsw haptic46_cdevsw={
    .d_open=NULL,.d_close=NULL,.d_read=eno_rdwrt,.d_write=haptic46_write,
    .d_ioctl=eno_ioctl,.d_stop=eno_stop,.d_reset=eno_reset,.d_select=eno_select,
    .d_mmap=eno_mmap,.d_strategy=eno_strat,.d_type=0
};

'''+anchor)
anchor='    if(!PE_parse_boot_argn("gold_board",&board,sizeof(board)) || board!=6833)return;'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
    if(__atomic_exchange_n(&haptic46_node,1,__ATOMIC_ACQ_REL)==0){
        int major=cdevsw_add(-1,&haptic46_cdevsw);
        if(major<0 || devfs_make_node(makedev(major,0),DEVFS_CHAR,UID_ROOT,GID_WHEEL,0666,"redwood-haptic-motor")==NULL){
            haptic46_node=0;printf("G46 haptic device unavailable\\n");
        }else printf("G46 haptic device ready; bounded requests only\\n");
    }''')
anchor='        if(cool41)cool41--;'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'''
        if(__atomic_exchange_n(&haptic46_pending,0u,__ATOMIC_ACQ_REL) && pulse37 && !cool41 && hits41<6){
            redwood_host_keep_add("G46 haptic pending -> PMIF");vibr37();
        }''')
assert s!=old
(W/'keys34.c').write_text(s)
(W/'keys34.c.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
old=(W/'inject_sb.c.orig').read_text();s=old
s=s.replace(' *   - The phone is "activated".', ' *   - GOLD46 opt-in haptic bridge: HID event dispatch queues a finite motor request.\n *   - The phone is "activated".', 1)
anchor='\tinstall_xaga_haptic_hook();'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'\n\tinstall_gold46();')
anchor='static void\ninstall_xaga_haptic_hook(void)'
assert s.count(anchor)==1
prefix=(W/'haptic_sb.inc').read_text()
prefix=prefix.replace('static void install_gold46','static void install_gold46')
s=s.replace(anchor,prefix+anchor)
assert s!=old
(W/'inject_sb.c').write_text(s)
(W/'inject_sb.c.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))

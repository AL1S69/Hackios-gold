from pathlib import Path
import difflib,sys
w=Path(__file__).resolve().parent;d=Path(sys.argv[1]);d.mkdir(exist_ok=True)
def save(name,old,s):
 (d/name).write_text(s);(w/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
s=old=(w/'RedwoodMali.cpp').read_text()
s=s.replace('#include <sys/systm.h>', '''#include <sys/systm.h>
#include <kern/task.h>
#include <sys/proc.h>
#include <sys/vnode.h>
#include <sys/kauth.h>
extern "C" void redwood_host_keep_add(const char *, ...) __printflike(1,2);
extern "C" unsigned int gold23_gate;
extern "C" unsigned int gold23_retired;
/* Like ios4zircon: check executable vnode, uid and launchd parent, not a process name. */
static int goldRole(void) {
    proc_t p=proc_self(); if(!p)return 0;
    int uid=kauth_cred_getuid(kauth_cred_get());
    int role=uid==0?1:(uid==501 && proc_ppid(p)==1?2:0);
    vnode_t exe=role?proc_getexecutablevnode(p):nullptr;proc_rele(p);
    if(!exe)return 0;
    vnode_t ref=nullptr; bool match=false;
    if(!vnode_lookup(role==1?"/redwood/bin/gl_test":"/usr/libexec/backboardd",0,&ref,vfs_context_kernel())) {
        match=exe==ref;vnode_put(ref);
    }
    vnode_put(exe);return match?role:0;
}''')
s=s.replace('struct mali_buffer *    fBuffers;', 'uint64_t fOwner; int fRole;\n\tstruct mali_buffer *    fBuffers;')
s=s.replace('if (!redwood_mali_ready() || !IOUserClient::start(provider)) {','''fRole=goldRole();fOwner=get_task_uniqueid(current_task());
    if (!fOwner || !fRole || (fRole==2 && gold23_gate!=1) || (fRole==1 && gold23_gate!=0))return false;
    redwood_host_keep_add("G23 client role=%d",fRole);
    if (!redwood_mali_ready() || !IOUserClient::start(provider)) {''')
for k in ['RedwoodMaliUserClient::clientMemoryForType','RedwoodMaliUserClient::externalMethod']:
 i=s.index('{',s.index(k))+1;s=s[:i]+'\n    if(fOwner!=get_task_uniqueid(current_task()))return kIOReturnNotPermitted;'+s[i:]
s=s.replace('MiniIOSurface * s = MiniIOSurfaceCopy(request->surface);','''if(fRole!=2)return kIOReturnNotPermitted;
    MiniIOSurface * s = MiniIOSurfaceCopy(request->surface);''')
s=s.replace('size = round_page_64(s->info.allocSize);','''if (!s->memory || !s->info.width || !s->info.height || !s->info.bytesPerRow || s->info.allocSize>MALI_BUFFER_MAX ||
        s->info.offset>=s->info.allocSize || s->info.planeCount ||
        (uint64_t)s->info.height*s->info.bytesPerRow>s->info.allocSize-s->info.offset ||
        round_page_64(s->info.allocSize)+PAGE_SIZE>s->memory->getLength()) {
        MiniIOSurfaceDrop(s);return kIOReturnUnsupported;
    }
    size = round_page_64(s->info.allocSize);''')
s=s.replace('if (fSubmits != 0) {','''if(fRole==1 && gold23_gate==0) {
        extern bool gold23_triangle_ok(void);
        gold23_gate=(fSubmits && gold23_retired==3 && !fFailed && gold23_triangle_ok())?1:2;
        redwood_host_keep_add("G23 triangle closed gate=%u slots=%u",gold23_gate,gold23_retired);
    }
    if (fSubmits != 0) {''').replace('extern bool gold23_triangle_ok(void);','').replace('extern "C" unsigned int gold23_gate;', 'extern "C" bool gold23_triangle_ok(void);\nextern "C" unsigned int gold23_gate;')
save('RedwoodMali.cpp',old,s)
s=old=(w/'redwood_mali23.c').read_text();s=s.replace('static uint32_t user_said;', '''uint32_t gold23_gate, gold23_retired;
SYSCTL_UINT(_kern_redwood, OID_AUTO, gold23_gate, CTLFLAG_RD | CTLFLAG_LOCKED, &gold23_gate, 0, "1: G57 triangle retired and read back");
static uint32_t user_said;''')
s=s.replace('static uint32_t gl_said, gl_middle;', 'static uint32_t gl_said, gl_middle;')
i=s.index('static inline uint32_t\nrd(');s=s[:i]+'''bool gold23_triangle_ok(void);
bool gold23_triangle_ok(void){return gl_said==1026 && gl_middle==0x47323350 && !gMaliFailed;}
'''+s[i:]
s=s.replace('if (finished && gMaliSubmits<=8)', '''if (finished && !rd(mali,MMU_INT_RAWSTAT) && !(rd(mali,GPU_INT_RAWSTAT)&0x81)) gold23_retired|=1u<<slot;
        else { gold23_gate=2; finished=false; }
        if (finished && (gMaliSubmits<=8 || gMaliSubmits==64 || gMaliSubmits==512))''')
s=s.replace('if (!PE_parse_boot_argn("mali", &on, sizeof(on)) || on != 23)', 'if (!PE_parse_boot_argn("mali", &on, sizeof(on)) || on != 23)')
save('redwood_mali.c',old,s)
PY=None

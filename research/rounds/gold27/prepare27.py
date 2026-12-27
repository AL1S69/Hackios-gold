from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
def save(name,s):
 old=(W/name).read_text();assert old!=s;Path(name).write_text(s);(W/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
def sub(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
s=(W/'gl_test.c').read_text();sub('#include "geometry.h"','#include "geometry.h"\n#include "compute.h"');sub('        if(pass){','        compute27();\n        if(pass){');sub('G25 triangle ','G27 triangle ');save('gl_test.c',s)
s=(W/'inject.c').read_text();sub('G25 compositor gate=', 'G27 compositor gate=');save('inject.c',s)
s=(W/'mtkloader.c').read_text();assert Path('mtkloader.c').read_text()==s
s=s.replace('GOLD26','GOLD27');sub('#include "fast.h"','#include "fast.h"\n#include "layout.h"')
sub('int gold23_gpu=0;',r'''int gold23_gpu=0;
    /* md0 has already been loaded: never use its storage as a scratch buffer now. */
    static uint32_t gv_probe[128] __attribute__((aligned(64)));
    int gv_ok=sdh.inited && sdh.rca==1 && sdh.block_addressed && sdh.capacity_sectors==61067264u &&
        (sd_rd(SDC_CFG)&SDC_CFG_BUSWIDTH)==(1u<<16) && sd_read(0,1,gv_probe) && gv_mbr((uint8_t*)gv_probe) &&
        sd_read(GV_LABEL,1,gv_probe) && gv_label_ok((uint8_t*)gv_probe);
    out(gv_ok?"G27 SD layout valid; request var store\n":"G27 SD not deployed or unavailable; RAM only\n");plog_flush();''')
sub('if(gold23_gpu){', '''if(gv_ok){
        for(unsigned k=0;k+10<sizeof(XNU_BOOT_ARGS);k++) {
            unsigned j=0;while(j<10 && ba->commandLine[k+j]==" goldvar=0"[j])j++;
            if(j==10){ba->commandLine[k+9]='1';break;}
        }
    }
    if(gold23_gpu){''');save('mtkloader.c',s)
s=(W/'var_store.c').read_text();s=s.replace('/dev/rufs_iosdata','/dev/rgold_var').replace('the kernel takes writes with ufs_write=1','SD archive unavailable')
sub('static int fd = -1;', '''static int fd = -1;
static void gv_note(const char *s){(void)sysctlbyname("kern.redwood.host_keep",NULL,NULL,s,strlen(s));}
static int gv_bad_header;
static int gv_load_ok;
#define GV_READY "/private/var/.gold27-ready"
''')
sub('"tmp",                  /*','".gold27-ready", "redwood-jobs",\n\t"tmp",                  /*')
s=s.replace('if (!device_read(slot_at(slot), block, BLOCK)) {','if (!device_read(slot_at(slot), block, BLOCK)) {\n        gv_bad_header=1;',1)
sub('h->head_crc != head_checksum(h)) {','h->head_crc != head_checksum(h)) {\n        for(unsigned i=0;i<BLOCK;i++)if(block[i]){gv_bad_header=1;break;}')
sub('best = newest(&old);','best = newest(&old);\n    if(gv_bad_header && best<0)return 0;')
sub('printf("var_store: no store yet:', 'if(gv_bad_header){gv_note("G27 VAR invalid headers, writes blocked");return 0;}\n        gv_note("G27 VAR empty slots");gv_load_ok=1;\n        printf("var_store: no store yet:')
sub('h = other;', 'h = other;gv_note("G27 VAR restored older slot; writes blocked pending repair");')
sub('if (relative[0] != 0 && !pack_one(relative, &st)) {','if (strcmp(relative,".gold27-ready")==0 || strcmp(relative,"redwood-jobs")==0)return 1;\n    if (relative[0] != 0 && !pack_one(relative, &st)) {')
sub('if (short_files != 0) {','''if(!short_files && h.slot==(uint32_t)best){gv_load_ok=1;gv_note("G27 VAR restored CRC verified");}
    if (short_files != 0) {''')
sub('if (make && !whole_path(relative, e.pathlen)) {\n\t\tmake = 0;               /* read past it: an archive is not to make names of its own choosing */\n\t}', '''if (!whole_path(relative,e.pathlen) || strlen(relative)!=e.pathlen || e.kind<1 || e.kind>5) return 0;
    if(make) {
        struct stat st;
        for(unsigned k=sizeof(ROOT);path[k];k++)if(path[k]=='/'){
            path[k]=0;int safe=lstat(path,&st)==0 && (st.st_mode&S_IFMT)==S_IFDIR;path[k]='/';
            if(!safe)return 0;
        }
        if(e.kind!=ENT_SYMLINK && lstat(path,&st)==0 && (st.st_mode&S_IFMT)==S_IFLNK)return 0;
    }''')
sub('out_fd = open(path, O_WRONLY | O_CREAT | O_TRUNC,','out_fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | 0x100 /* O_NOFOLLOW */,')
sub('ok = load();','''ok = load();
        if(ok && gv_load_ok){
            int marker=open(GV_READY,O_WRONLY|O_CREAT|O_EXCL,0600);
            if(marker>=0){close(marker);gv_note("G27 VAR load complete; saves enabled");}
        } else gv_note("G27 VAR restore incomplete; no autosave");''')
sub('static int\nwatch(int seconds)\n{','''static int
watch(int seconds)
{
    struct stat st;
    if(lstat(GV_READY,&st)!=0 || (st.st_mode&S_IFMT)!=S_IFREG || st.st_uid!=0) {gv_note("G27 VAR RAM only; no restore marker");return 0;}
    gv_note("G27 VAR watcher started");''')
sub('int ok = save_once();','int ok = save_once();\n            gv_note(ok?"G27 VAR commit verified":"G27 VAR save failed");')
sub('if (strcmp(what, "stamp") == 0) {','if (!boot_arg_is("goldvar","1"))return 0;\n    if (strcmp(what, "stamp") == 0) {')
sub('ok = claim() && erase();','ok = 0;')
sub('if (!device_write(slot_at(slot), block, BLOCK)) {\n\t\treturn 0;\n\t}\n\tprintf("var_store: slot %d: generation', '''if (!device_write(slot_at(slot), block, BLOCK)) {
        return 0;
    }
    struct head verify;
    if(!read_head(slot,&verify)||memcmp(&h,&verify,sizeof(h)))return 0;
    printf("var_store: slot %d: generation''')
save('var_store.c',s)

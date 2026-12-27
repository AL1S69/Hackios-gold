"""Generate a gold-only XNU driver from the saved G15 tree, never edit the baseline."""
from pathlib import Path
import sys,difflib
W=Path(__file__).resolve().parent
s=old=(W.parent/'gold16/redwood_mali.c').read_text()
def replace(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
def section(a,b,text):
 global s
 i=s.index(a);j=s.index(b,i);s=s[:i]+text+s[j:]
section('#define TOPCKGEN_PHYS','SYSCTL_DECL', '''#define MFGCFG_PHYS 0x13fbf000u
#define MALI_PHYS 0x13000000u

''')
replace('static vm_offset_t topckgen, infracfg, spm, mfgcfg, mali;', 'static vm_offset_t mfgcfg, mali;')
section('/* ---- power ----','#define GPU_ID','/* GOLD23: power and interconnect are owned by the loader. */\n')
replace('job[4] = (2u << 1) | 1u | (1u << 16);','job[4] = (2u << 1) | (1u << 16);')
replace('ok = *target == 0xc0ffee01u;', '''ok = *target == 0xc0ffee01u && job[0] == 1 && rd(mali, JOB_INT_RAWSTAT) == 2 &&
            !rd(mali, 0x2000) && !(rd(mali, GPU_INT_RAWSTAT)&0x81) && !rd(mali, AS0+AS_FAULTSTATUS);
        redwood_host_keep_add("G23 JS1 ok=%u irq=%x status=%x mmu=%x word=%x",ok?1u:0u,rd(mali,JOB_INT_RAWSTAT),job[0],rd(mali,0x2000),*target);''')
section('/*\n * The format Linux', '#define PTE_TABLE', '''/* G57: L0 entry 0 covers the entire restricted 35-bit allocator window.
 * pt_top remains L1 for existing map, unmap and diagnostics. Only AS0 receives L0. */
''')
replace('#define PTE_TABLE           3ull','#define PTE_TABLE           0x403ull')
replace('#define PTE_SH_INNER        (3ull << 8)','#define PTE_SH_INNER        0ull')
section('#define TRANSCFG_WALK_WB','static uint64_t *pt_top;', '''static int mali_fastmap = 0;
#define TRANSCFG_AARCH64_4K 0x42000006u
static uint64_t *gold_root;
''')
replace('if (pt_top == NULL && (pt_top = pt_page(&pt_top_phys)) == NULL) {\n\t\treturn false;\n\t}', '''if ((gpu | phys) & 4095 || gpu >= (1ull<<35) || phys >= (1ull<<40)) return false;
        if (!pt_top) {
            uint64_t l1pa;
            gold_root=pt_page(&pt_top_phys);
            if (!gold_root || pt_top_phys >= (1ull<<40)) return false;
            pt_top=pt_page(&l1pa);
            if (!pt_top || l1pa >= (1ull<<40)) return false;
            gold_root[0]=l1pa|PTE_TABLE;
            FlushPoC_DcacheRegion((vm_offset_t)gold_root,4096);
        }''')
replace('*phys = kvtophys(page);','*phys = kvtophys(page);\n\tif (!*phys || *phys >= (1ull<<40)) return NULL;')
section('/*\n * Two jobs:', '/* ---- what the service', r'''/* Keep the test page wired while AS0 exists. No identity mapping. */
static vm_offset_t test_page;
static void mali_up(void)
{
    vm_offset_t spm=ml_io_map(0x10006000,0x1000),infra=ml_io_map(0x10001000,0x1000);
    if (!spm || !infra || (rd(spm,0x16c)&rd(spm,0x170)&0x3c)!=0x3c ||
        (rd(infra,0x228)&0x600000) || (rd(infra,0x258)&0x200000) || (rd(infra,0x724)&0xe0))return;
    for(unsigned i=0;i<4;i++)if(rd(spm,0x308+4*i)!=0xd)return;
    reached=2;
    mfgcfg=ml_io_map(MFGCFG_PHYS,0x1000);
    if(!mfgcfg || (rd(mfgcfg,0)&1))return;
    mali=ml_io_map(MALI_PHYS,0x4000);
    if(!mali)return;
    gpu_id=rd(mali,GPU_ID);shader_mask=rd(mali,SHADER_PRESENT);
    redwood_host_keep_add("G23 XNU id=%x shader=%x mmu=%x",gpu_id,shader_mask,rd(mali,0x14));
    if(gpu_id!=0x90930010 || shader_mask!=5 || rd(mali,0x14)!=0x2830 || rd(mali,0x18)!=255 ||
       rd(mali,0x1c)!=7 || rd(mali,TILER_PRESENT)!=1 || rd(mali,L2_PRESENT)!=1)return;
    reached=3;
    wr(mali,GPU_INT_MASK,0);wr(mali,GPU_INT_CLEAR,0x100);wr(mali,GPU_CMD,1);
    if(!wait_for(mali,GPU_INT_RAWSTAT,0x100,0x100,100))return;
    wr(mali,GPU_INT_CLEAR,0x100);wr(mali,TILER_PWRON,1);
    if(!wait_for(mali,L2_READY,1,1,100)||!wait_for(mali,TILER_READY,1,1,100))return;
    wr(mali,SHADER_PWRON,5);if(!wait_for(mali,SHADER_READY,5,5,100))return;
    reached=4;
    wr(mali,0x2008,0);wr(mali,0x2004,0x10001);
    if(kmem_alloc(kernel_map,&test_page,PAGE_SIZE,KMA_KOBJECT|KMA_ZERO|KMA_DATA,VM_KERN_MEMORY_IOKIT)!=KERN_SUCCESS)return;
    if(!map_page(0x100000,kvtophys(test_page)))return;
    as0_update(pt_top_phys,TRANSCFG_AARCH64_4K);
    if(rd(mali,AS0+AS_STATUS)&1 || rd(mali,AS0+AS_TRANSTAB_LO)!=(uint32_t)pt_top_phys ||
       rd(mali,AS0+AS_TRANSTAB_HI)!=(uint32_t)(pt_top_phys>>32))return;
    reached=5;
    if(run_write_job(test_page,0x100000,"G23 four-level AS0"))reached=6;
}

''')
replace('wr(mali, L2_PWRON, rd(mali, L2_PRESENT));','/* Tiler also brings up L2 on G57 JM. */')
replace('mali_up();','mali_up();\n\tredwood_host_keep_add("G23 XNU reached=%u",reached);')
replace('delay(60 * 1000 * 1000);','IOSleep(60000);')
replace('extern void RedwoodMaliStart(void);','extern void RedwoodMaliStart(void);\nextern void IOSleep(unsigned int);')
replace('|| on == 0)', '|| on != 23)')
replace('if (!finished) {','''if (finished && gMaliSubmits<=8) redwood_host_keep_add("G23 retired JS%u raw=%x mmu=%x",slot,rd(mali,JOB_INT_RAWSTAT),rd(mali,MMU_INT_RAWSTAT));
        if (!finished) {
            redwood_host_keep_add("G23 failed JS%u raw=%x mmu=%x fault=%x",slot,rd(mali,JOB_INT_RAWSTAT),rd(mali,MMU_INT_RAWSTAT),rd(mali,AS0+AS_FAULTSTATUS));''')
assert 'domain_on(' not in s and 'as0_update(0, 2)' not in s
Path(sys.argv[1]).write_text(s)
(W/'mali23.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))

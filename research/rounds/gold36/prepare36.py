from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for name in ('mtkloader.c','redwood_emmc.c'):
 s=old=(W/name).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 def span(a,b,v):
  global s
  i=s.index(a);j=s.index(b,i);s=s[:i]+v+s[j:]
 if name=='mtkloader.c':
  sub('&& !XNU_ROOT_SD && !XNU_ROOT_EMMC','&& XNU_ROOT_SD && !XNU_ROOT_EMMC')
  sub('"rd=md0 sd_root=1"','"rd=md0 sd_root=1 gold_sd36=1"')
  span('/* Re-identify after any ambiguous ACMD6','static int gold_wide(void)','')
  span('#include "fast.h"','\tout("sd: powering', '''#include "layout.h"
_Static_assert(SD_SYS_LBA==GV_END && SD_SYS_BYTES%4096==0 && SD_SYS_LBA+SD_SYS_BYTES/512<=GV_LABEL,"SD p2 bounds");
static int gold36_check_sd(void)
{
''')
  span('\t/* Same 4 KiB at both widths.', '#include "gold16_probe.h"',r'''    /* Scratch is outside all live loader payloads and is NOT reserved in XNU. */
    uint32_t *a=(uint32_t *)(uintptr_t)SYSTEM_PA,*b=a+1024;
    if(!sdh.inited || !sdh.block_addressed || sdh.rca!=1 || sdh.capacity_sectors!=61067264ull ||
       !sd_read(0,1,a) || !gv_mbr((const uint8_t *)a) ||
       !sd_read(GV_LABEL,1,a) || !gv_label_ok((const uint8_t *)a))return 0;
    if(!sd_read(GV_END,8,a)||a[8]!=0x4253584e||a[9]!=4096||a[11]!=0||!a[10]||a[10]>SD_SYS_BYTES/4096)return 0;
    if(!gold_wide() || !sd_read(GV_END,8,b))return 0;
    for(unsigned i=0;i<1024;i++)if(a[i]!=b[i])return 0;
    if(!sd_read(GV_END+SD_SYS_BYTES/512-8,8,b))return 0;
    out("G36 p2 layout NXSB and final block OK; SDHC 4-bit; no system preload\n");
    return 1;
}

''')
  sub('GOLD35-SDF SD->RAM: return by 840s, watcher 870s including preload','GOLD36-SDROOT p2 read-only: return by 840s, watcher 870s')
  sub('uint64_t sys_size = load_system_from_sd();\n\tif (!sys_size || gold_elapsed() >= 840)', 'if (!rd_size || !gold36_check_sd() || gold_elapsed() >= 840)')
  sub('GOLD19b SD preload failed or timed out; not booting small root','G36 SD p2 validation failed; abort to Android')
  sub('G31 GPU only; SD archive disabled','G36 sd0 APFS system; archive off')
  span('\tuint64_t sys_pa = sys_size ?', '\tuint64_t ba_pa =', '''    uint64_t dt_pa=rd_pa+rd_size;
    uint32_t dt_len=build_device_tree(dt_pa,rd_pa,rd_size,0,0);
''')
  span('\tout("md0 ");','\tout("\\nframebuffer ','''    out("G36 root=sd0 auxiliary md1=");out_hex(rd_pa);out(" top=");out_hex(top);
    if(top>=SYSTEM_PA){plog_flush();reset_board();}
''')
  sub('GOLD35 elapsed s:', 'GOLD36 elapsed s:')
  sub('if (left > 600) left = 600;', 'if (left > 810) left = 810;')
  sub('decimal placeholder 600', 'decimal placeholder 810')
 else:
  sub('static void gv_init(void);','');sub('\tgv_init();','\tredwood_sd_devfs();')
  # Remove legacy SD logger and raw save backend entirely for this read-only image.
  s=s[:s.index('\n}',s.index('redwood_sd_devfs(void)'))+2]+'''
void redwood_sdlog_putc(char c);
void redwood_sdlog_putc(__unused char c){}
bool gold_sd_active(void);
bool gold_sd_active(void){return false;}
'''
  sub('static void redwood_sdlog_init(void);', '''extern void redwood_host_keep_add(const char *,...) __printflike(1,2);
'''+(W/'layout.h').read_text().split('static int gv_range')[0]+'''
_Static_assert(SD_IMAGE_LBA==GV_END && SD_IMAGE_BYTES%4096==0 && SD_IMAGE_LBA+SD_IMAGE_BYTES/512<=GV_LABEL,"SD p2 bounds");
static uint32_t hdr36[1024] __attribute__((aligned(64)));
static bool gold36_valid(void){
    unsigned long status=0;
    if(sd_rca!=1 || !sd_cmd(13,sd_rca<<16,CMD_RSP_R1,&status) || (status&0xfff98008u) || (status&0x1f00)!=0x900)return false;
    if(!sd_read_blocks(0,1,hdr36)||!gv_mbr((const uint8_t*)hdr36))return false;
    if(!sd_read_blocks(GV_LABEL,1,hdr36)||!gv_label_ok((const uint8_t*)hdr36))return false;
    return sd_read_blocks(GV_END,8,hdr36) && hdr36[8]==0x4253584e && hdr36[9]==4096 && !hdr36[11] && hdr36[10] && hdr36[10]<=SD_IMAGE_BYTES/4096;
}
static bool gold36_range(uint64_t lba,uint32_t blocks){
    return lba>=SD_IMAGE_LBA && blocks>0 && blocks<=SD_MAX_BLOCKS && lba-SD_IMAGE_LBA<SD_IMAGE_BYTES/512 && blocks<=SD_IMAGE_BYTES/512-(lba-SD_IMAGE_LBA);
}
''')
  sub('if (!sd_identify()) {\n\t\tprintf("sd: %s', '''int direct=0;
    if(!PE_parse_boot_argn("gold_sd36",&direct,sizeof(direct))||direct!=1)return ENXIO;
    sd_rca=1;
    if(((sdrd(SDC_CFG)&SD_CFG_BUSWIDTH)!=(1u<<16) || !gold36_valid()) && (!sd_identify() || !gold36_valid())) {
        printf("sd: %s''')
  sub('redwood_sdlog_init();','''sd_card_ready=true;
    printf("G36 sd0: p2 read-only APFS LBA %llu blocks %llu; no md0 copy\\n",sd_lba,sd_blocks);
    redwood_host_keep_add("G36 sd0 p2 verified; system demand read; reserved=0 MiB");''')
  sub('sd_init_hw();\n\n\tfor (uint32_t d', 'sd_init_hw();\n    sdwr(SDC_CFG,sdrd(SDC_CFG)&~SD_CFG_BUSWIDTH);\n\tfor (uint32_t d')
  sub('for (int attempt = 0; attempt < 3; attempt++) {\n\t\tif (sd_read_blocks','''if(!sd_card_ready || !gold36_range(lba,blocks))return false;
    for (int attempt = 0; attempt < 3; attempt++) {
        if (sd_read_blocks''')
  sub('(void)sd_identify();','''sd_window_lba=~0ull;sd_window_blocks=0;sd_next_lba=~0ull;
        if(attempt==2 || !sd_identify() || !gold36_valid()){sd_card_ready=false;return sd_fail("p2 recovery failed");}''')
  sub('for (uint32_t left = blocks * 512 / 4; left;) {\n\t\tuint32_t fifo = sdrd', '''if(sdrd(SDC_RESP0)&0xfff98008u)return sd_fail("R1 read");
    for (uint32_t left = blocks * 512 / 4; left;) {
        uint32_t fifo = sdrd''')
  sub('for (uint32_t i = 0; i < words; i++) {\n\t\t\t*dst++ = sdrd(MSDC_RXDATA);\n\t\t}', '''uint32_t i=0;
        for(;i+8<=words;i+=8){
            uint32_t a=sdrd(MSDC_RXDATA),b=sdrd(MSDC_RXDATA),c=sdrd(MSDC_RXDATA),d=sdrd(MSDC_RXDATA);
            uint32_t e=sdrd(MSDC_RXDATA),f=sdrd(MSDC_RXDATA),g=sdrd(MSDC_RXDATA),h=sdrd(MSDC_RXDATA);
            dst[0]=a;dst[1]=b;dst[2]=c;dst[3]=d;dst[4]=e;dst[5]=f;dst[6]=g;dst[7]=h;dst+=8;
        }
        for(;i<words;i++)*dst++=sdrd(MSDC_RXDATA);''')
  sub('uint32_t ask = SD_WINDOW_BLOCKS;','uint32_t ask = blocks<=8 ? 64u : SD_WINDOW_BLOCKS;')
  sub('if (sd_read_retrying(want_lba, ask,','sd_window_lba=~0ull;sd_window_blocks=0;\n                if (sd_read_retrying(want_lba, ask,')
  sub('if (block >= sd_blocks) {','if (count && !data){error=EFAULT;goto out;}\n    if (block >= sd_blocks) {')
  sub('lck_mtx_lock(&sd_lock);\n\twhile (done', '''lck_mtx_lock(&sd_lock);
    if (!sd_card_ready) error=EIO;
    while (done''')
  sub('sd_reads++;\n\t\tsd_total_blocks += blocks;','')
  sub('lck_mtx_unlock(&sd_lock);\n\tbuf_setresid', '''sd_reads++;sd_total_blocks+=done/512;
    if(sd_reads==1 || !(sd_reads%8192))redwood_host_keep_add("G36 sd0 requests=%llu MiB=%llu retry=%llu",sd_reads,sd_total_blocks>>11,sd_retries);
    lck_mtx_unlock(&sd_lock);
    buf_setresid''')
  sub('0640, "sd0"','0400, "sd0"');sub('0640, "rsd0"','0400, "rsd0"')
  assert 'sdlog_write' not in s and 'gv_wr' not in s
 Path(name).write_text(s);(W/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))

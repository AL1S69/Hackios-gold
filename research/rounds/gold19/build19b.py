"""Build in an isolated copy; retain GOLD19's tested userland, CPU and timer."""
from pathlib import Path
import difflib
p=Path('gpu19.h');original=s=p.read_text()
def sub(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
sub('static int g19_bus(int on)', '''/* Only bit 11 is toggled. Bit 12 must stay set. Bit 0 was observed
 * on GOLD19 and has no documented GPU function. Preserve and recheck it;
 * reject every other unrecognised bit. */
static int g19_way_known(uint32_t v)
{
    return (v & 0x1000u) && !(v & ~0x1801u);
}
static int g19_bus(int on, uint32_t initial)''')
sub('    /* Never issue a whole-word write if unrelated WAY bits are set. */','    /* Never clear unrelated bits or attempt a transition after state drift. */')
sub('if(way!=0x1000 && way!=0x1800)return 0;', 'if(!g19_way_known(way) || ((way^initial)&~0x800u))return 0;')
sub('uint32_t target=on?0x1800:0x1000;', 'uint32_t target=on?(way|0x800u):(way&~0x800u);')
sub('if(!g19_wait(G19_WAY,0x1800,target))return 0;', '''if(!g19_wait(G19_WAY,~0u,target))return 0;
    g16_field(on?"G19b WAY on=":"G19b WAY off=",rd32(G19_WAY));out("\\n");plog_flush();''')
sub('static int g19_ready(void)','static int g19_ready(uint32_t initial)')
sub('rd32(G19_WAY)==0x1800;', 'rd32(G19_WAY)==(initial|0x800u);')
sub('if(way!=0x1000 && way!=0x1800){','if(!g19_way_known(way)){')
sub('if(g19_bus(1)) {','if(g19_bus(1,way)) {')
sub('if(!g19_bus(0)||','if(!g19_bus(0,way)||')
sub('if(g19_ready() && g18_rail_ok()) {','if(g19_ready(way) && g18_rail_ok() && g19_ready(way)) {')
sub('&& g19_ready()) {','&& g19_ready(way)) {')
sub('uint32_t cg=rd32(G16_CFG);','uint32_t cg=rd32(G16_CFG);g16_field("G19b BG3D=",cg);out("\\n");plog_flush();')
sub('if(!g18_baseline(&s)||rd32(G19_WAY)!=way||!g18_rail_ok())return -1;', '''g16_field("G19b final WAY=",rd32(G19_WAY));out("\\n");plog_flush();
    /* Do not reopen a disabled path while the islands are off. */
    if(!g18_baseline(&s)||rd32(G19_WAY)!=way||!g18_rail_ok())return -1;''')
sub('return g18_ack(g19_mask(i+1)) &&','int ready=g18_ack(g19_mask(i+1)) &&')
sub('g19_wait(G18_CON+4*i,~0u,G18_ON);','''g19_wait(G18_CON+4*i,~0u,G18_ON);
    g16_field("G19b PWR_CON=",rd32(G18_CON+4*i));g16_field(" ACK=",rd32(G18_ACK));g16_field(" ACK2=",rd32(G18_ACK2));out("\\n");plog_flush();
    return ready;''')
p.write_text(s);Path('way.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),s.splitlines(True))))
p=Path('mtkloader.c');s=p.read_text();assert 'GOLD19 watcher' in s;p.write_text(s.replace('GOLD19 ', 'GOLD19b '))
p=Path('test19.c');s=p.read_text().replace('mode<=9','mode<=13').replace('way=mode==3?0:0x1000;', 'way=mode==3?0:mode==10?0x1801:mode==11?0x1001:mode==12?0x1803:mode==13?0xffffffff:0x1000;')
s=s.replace('assert(v==0x1000||v==0x1800);way=v;', 'assert((v^way)==0x800);assert((v&1)==(way&1));way=v;')
s=s.replace('way==0x1800','(way&0x1800)==0x1800').replace('if(i==1&&mode==9)','if(i==1&&(mode==9||mode==11))')
s=s.replace('if(mode>=1&&mode<=3)','if((mode>=1&&mode<=3)||mode>=12)').replace('else if(mode==9)assert(r==1);','else if(mode==9||mode==11)assert(r==1);')
s=s.replace('if(mode!=4)assert(ack==0);','if(mode==10||mode==11)assert(verified && way==0x1001 && gpu==8);if(mode!=4)assert(ack==0);')
p.write_text(s)

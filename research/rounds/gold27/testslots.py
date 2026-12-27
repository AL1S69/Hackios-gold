# Exercise actual Xaga archive header/CRC, read/write stream and newest() against a sparse temp file.
from pathlib import Path
import subprocess as sp,tempfile,sys
s=Path(sys.argv[1]).read_text()
def part(x,y):return s[s.index(x):s.index(y,s.index(x))]
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'test.c';p.write_text('''#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <string.h>
#include <assert.h>
#include <stdlib.h>
#include <errno.h>
'''+part('#define BLOCK','#define ROOT')+part('#define HEAD_MAGIC','struct entry {')+part('static uint32_t crc_table','static void gv_note')+'static int gv_bad_header;\n'+part('static uint8_t *buffer;', '/* ---- packing ----')+'''
int main(void){
 fd=open("slots",O_RDWR|O_CREAT|O_EXCL,0600);assert(fd>=0 && !ftruncate(fd,2*SLOT_BYTES));crc_init();buffer=malloc(BUFFER);already=malloc(BUFFER);assert(buffer&&already);
 struct head h={0};assert(newest(&h)==-1 && !gv_bad_header);unsigned char b[4096]={0},test[12345];
 for(int i=0;i<2;i++){
   memset(test,i+9,sizeof(test));stream_start(i,0);assert(out(test,sizeof(test))&&out_flush(1));
   memset(&h,0,sizeof(h));memcpy(h.magic,HEAD_MAGIC,8);h.version=1;h.slot=i;h.generation=i+1;h.bytes=stream_bytes;h.crc=stream_crc^0xffffffffu;h.head_crc=head_checksum(&h);memcpy(b,&h,sizeof(h));assert(device_write(slot_at(i),b,sizeof(b)));assert(newest(&h)==i);
   stream_start(i,h.bytes);memset(test,0,sizeof(test));assert(in(test,sizeof(test)) && (stream_crc^0xffffffffu)==h.crc);for(unsigned j=0;j<sizeof(test);j++)assert(test[j]==i+9);
 }
 b[49]^=1;assert(device_write(slot_at(1),b,sizeof(b)));assert(newest(&h)==0 && h.generation==1);
 memset(b,0,sizeof(b));assert(device_write(slot_at(1),b,sizeof(b)));assert(newest(&h)==0);
 puts("PASS sparse slots A/B, CRC roundtrip, corrupt and interrupted header recovery");
}
''');sp.run(['clang','-O1','-o','test',str(p)],cwd=td,check=True);sp.run(['./test'],cwd=td,check=True)

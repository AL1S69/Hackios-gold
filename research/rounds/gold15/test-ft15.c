#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <string.h>
#define FT_TEST
#include "ft15.h"
int main(void){
 uint8_t rx[93]={0}, *b=rx+7;struct ft_sample s={0};
 assert(ft_crc((const uint8_t*)"123456789",9)==0x6f91);
 uint16_t c=ft_crc(b,84);rx[91]=c;rx[92]=c>>8;assert(ft_valid(rx,84));rx[3]=0xa0;assert(!ft_valid(rx,84));rx[3]=0;b[0]^=1;assert(!ft_valid(rx,84));
 b[1]=0x22;b[4]=2;b[5]=28;b[6]=4;b[7]=176;b[12]=0x84;b[13]=56;b[14]=0x19;b[15]=96;
 assert(ft_parse(b,&s)&&s.active==3&&s.x[0]==32767&&s.y[0]==32767&&s.x[1]==65535&&s.y[1]==65535);
 b[12]=0x44;assert(ft_parse(b,&s)&&s.active==1);b[14]=9;assert(!ft_parse(b,&s));b[14]=0xa9;assert(!ft_parse(b,&s));b[1]=0x2b;assert(!ft_parse(b,&s));b[1]=0xff;assert(!ft_parse(b,&s));
 memset(b,255,84);b[1]=1;b[2]=0;b[3]=0;b[4]=0;b[5]=0;assert(ft_parse(b,&s)&&s.active==1&&s.x[0]==0&&s.y[0]==0);b[1]=0;b[2]=0x40;assert(ft_parse(b,&s)&&!s.active);
 memset(b,0,84);assert(!ft_parse(b,&s));puts("PASS FT CRC, status rejection, v2 multi, default, edges, release, invalid frames");
}

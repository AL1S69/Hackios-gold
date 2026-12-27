#include <assert.h>
#include <stdio.h>
#include "../kernel/overlay/bsd/dev/gold_voltage.h"
int main(void){
    assert(gold_mv(0xcc30)==3750 && gold_estimate(3750)==23);
    assert(gold_mv(0xffff)==-1 && gold_mv(0x4c30)==-1 && gold_mv(0x8000)==-1);
    int prior=0;
    for(int mv=2800;mv<=4550;mv++){
        int v=gold_estimate(mv);assert(v>=prior && v<=100);prior=v;
    }
    assert(gold_estimate(2799)==-1 && gold_estimate(4551)==-1);
    puts("PASS voltage ready/range, GOLD49 sample, monotonic display estimate");
}

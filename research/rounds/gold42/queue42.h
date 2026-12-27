/* GOLD42: coalesce only explicit, complete, equivalent single-plane swaps.
 * No switching OVL addresses; this is a software mailbox, not physical page flip. */
static bool full42(const uint8_t *p, MiniIOSurface *s){
    if(!s || swapWord(p,SWAP_LAYERS_SET)!=1 || swapWord(p,SWAP_LAYERS_CLEARED)!=0 || !swapWord(p,SWAP_SURFACE(0)))return false;
    for(unsigned i=1;i<SWAP_LAYERS;i++)if(swapWord(p,SWAP_SURFACE(i)))return false;
    if(s->info.planeCount || s->info.bytesPerElement!=4 || s->info.width!=750 || s->info.height!=1624 || s->info.bytesPerRow<3000 || (uint64_t)s->info.bytesPerRow*1624>s->info.allocSize)return false;
    for(unsigned k=0;k<2;k++){
        unsigned o=k?SWAP_DEST(0):SWAP_SOURCE(0);
        if(swapWord(p,o)||swapWord(p,o+4)||swapWord(p,o+8)!=750||swapWord(p,o+12)!=1624)return false;
    }
    return true;
}
static bool pair42(const uint8_t *a,MiniIOSurface *u,const uint8_t *b,MiniIOSurface *v){
    return full42(a,u)&&full42(b,v)&&u!=v && u->info.pixelFormat==v->info.pixelFormat && swapWord(a,SWAP_ENABLED(0))==swapWord(b,SWAP_ENABLED(0));
}

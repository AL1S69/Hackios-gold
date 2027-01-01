/* Count packets, not payloads, addresses or names. RX excludes group traffic. */
struct flow62 {unsigned arp,dns,tcp,syn,https,dhcp;};
static void classify62(struct flow62 *c,const unsigned char *p,unsigned n){
    if(n<14 || p[12]!=8)return;
    if(p[13]==6){if(n>=42)c->arp++;return;}
    if(p[13]||n<34||(p[14]>>4)!=4)return;
    unsigned h=(p[14]&15)*4,sz=256u*p[16]+p[17];
    if(h<20||sz>n-14||sz<h+8||(p[20]&31)||p[21])return;
    const unsigned char *s=p+14+h;
    unsigned a=256u*s[0]+s[1],b=256u*s[2]+s[3];
    if(p[23]==17){if(a==53||b==53)c->dns++;if(a==67||b==67)c->dhcp++;}
    if(p[23]==6&&sz>=h+20){c->tcp++;if(s[13]&2)c->syn++;if(a==443||b==443)c->https++;}
}

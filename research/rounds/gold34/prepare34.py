from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ['inject.c','inject_sb.c','mtkloader.c','rc.jobs']:
 p=Path('root/etc/rc.jobs' if n=='rc.jobs' else n);s=old=(W/n).read_text()
 if p.exists():assert p.read_text()==old
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='inject.c':
  sub('static int (*orig_is_ready)(void *display);','''/* MT6833 panel remains in LK mode. Only the iOS 20F66 software cadence
 * is selected here; check each original function before replacing it.
 * Slot signatures from lizi600jin/hakios-xaga, tree/userland/src/inject.c. */
static double gold_period(void *display){(void)display;return 1.0/60.0;}
static uint32_t gold_quantum(void *display){(void)display;return 1;}
static void gold_cadence(void){
    setenv("CA_HEARTBEAT_RATE","60",1);
    setenv("CA_MINIMUM_FRAME_DURATION","0p0166667",1);
    setenv("CA_ENABLE_ALL_FRAME_RATES","1",1);
    setenv("CA_ENABLE_REDUCED_SERVER_VSYNC_RENDER","0",1);
    setenv("CA_DISABLE_APT","1",1);
    static const uintptr_t off[]={0x2c0,0x2c8,0x2d8,0x2e0,0x2e8};
    static const uintptr_t orig[]={0x188527514UL,0x1882b5518UL,0x1882d3930UL,0x1882b3ae0UL,0x1883a3d7cUL};
    unsigned matches=0,installed=0;
    for(unsigned i=0;i<5;i++)if(*(uintptr_t *)(VSLOT(VT_APPLE_CLCD_DISPLAY,off[i])+slide)==orig[i]+slide)matches|=1u<<i;
    if(matches==31)for(unsigned i=0;i<5;i++){
        if(replace_virtual("gold34 cadence",VSLOT(VT_APPLE_CLCD_DISPLAY,off[i]),orig[i],i<3?(void*)gold_period:(void*)gold_quantum))installed|=1u<<i;
    }
    gold_note("G34 target=60 matched=%x installed=%x",matches,installed);
}
static int (*orig_is_ready)(void *display);''')
  sub('gold_note("G32 desktop mode=%u gate=%u",g32,gate);','gold_note("G32 desktop mode=%u gate=%u",g32,gate);\n        if(gate==1 && strstr(arguments," gold_hz=60 "))gold_cadence();')
 elif n=='inject_sb.c':
  sub('if (strstr(line,"hang"))','if (strstr(line,"hang") || strstr(line,"wallpaper:"))')
  sub('image = SEND1(id, objc_getClass("UIImage"), "imageWithContentsOfFile:", id, path);','image = SEND1(id, objc_getClass("UIImage"), "imageWithContentsOfFile:", id, path);\n        if(path)CFRelease((CFTypeRef)path);')
  sub('cg = SEND(id, image, "CGImage");','cg = SEND(id, image, "CGImage");\n    if(!cg){gold_note("G34 wallpaper: invalid image");return;}')
  sub('if (strstr(name, "Wallpaper") != NULL) {','if (strstr(name, "Wallpaper") != NULL && !strstr(name,"Effect")) {')
  sub('if (put != 0 || attempt >= 6) {','if(put)gold_note("G34 wallpaper: attached=%d attempt=%d",put,attempt);\n    if (put != 0 || attempt >= 6) {')
  sub('dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 15 * NSEC_PER_SEC)', 'dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC)')
  sub('dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 10 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{\n\t\tput_wallpaper', 'dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{\n\t\tput_wallpaper')
  s=s.replace('((void (*)(id, SEL, typeof(bounds)))objc_msgSend)(layer, sel_registerName("setFrame:"), bounds);','if(!root || !layer || bounds.w<1 || bounds.h<1)continue;\n            ((void (*)(id, SEL, typeof(bounds)))objc_msgSend)(layer, sel_registerName("setFrame:"), bounds);')
 elif n=='rc.jobs':
  sub('wait 35 button home wait 45 button home wait 65 button home wait 55 button home wait 60 button home &','wait 35 button home &')
 else:s=s.replace('GOLD33','GOLD34')
 assert old!=s;p.write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))

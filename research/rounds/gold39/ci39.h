/* SpringBoard only, 20F66. See SLNeko-XNU docs/metal.md: CI::GLContext::init +204.
 * Never give SpringBoard a GPU user client. Retain the hardware compositor in backboardd. */
static id (*ci39_make)(id,SEL,id,id);
static unsigned ci39_notes;
static _Thread_local int ci39_busy;
static id ci39_default(id cls,SEL sel,id options){
    (void)sel;
    if(ci39_busy || !ci39_make)return nil;
    ci39_busy=1;
    id gl=SEND(id,objc_getClass("EAGLContext"),"alloc");
    gl=SEND1(id,gl,"initWithAPI:",unsigned long,3ul);
    id result=gl?ci39_make(cls,sel_registerName("contextWithEAGLContext:options:"),gl,options):nil;
    if(gl)SEND(void,gl,"release");
    ci39_busy=0;
    if(__atomic_fetch_add(&ci39_notes,1,__ATOMIC_RELAXED)<5)gold_note("G39 CoreImage context=%d",result!=nil);
    return result;
}
static id gold39_dict;
static id (*loc39_orig)(id,SEL,id,id,id);
static __thread int loc39_busy;
static id loc39_string(id bundle,SEL selector,id key,id value,id table){
    if(!loc39_busy && key && loc39_orig){
        loc39_busy=1;
        id path=SEND(id,bundle,"bundlePath");
        id tab=table && SEND(unsigned long,table,"length")?table:(id)CFSTR("Localizable");

        id file=path?SEND1(id,gold39_dict,"objectForKey:",id,path):nil;
        id strings=file?SEND1(id,file,"objectForKey:",id,tab):nil;
        id answer=strings?SEND1(id,strings,"objectForKey:",id,key):nil;
        loc39_busy=0;
        if(answer)return answer;
    }
    return loc39_orig(bundle,selector,key,value,table);
}
static void install39(void){
    char args[1024]={0};size_t z=sizeof(args)-1;
    if(sysctlbyname("kern.bootargs",args,&z,NULL,0))return;
    if(strstr(args," gold_local=1 ")){
        gold39_dict=SEND1(id,objc_getClass("NSDictionary"),"dictionaryWithContentsOfFile:",id,(id)CFSTR("/redwood/share/gold-zh.plist"));
        Method m=class_getInstanceMethod(objc_getClass("NSBundle"),sel_registerName("localizedStringForKey:value:table:"));
        if(gold39_dict && m && method_getNumberOfArguments(m)==5){
            SEND(id,gold39_dict,"retain");loc39_orig=(id(*)(id,SEL,id,id,id))method_getImplementation(m);
            if(loc39_orig)method_setImplementation(m,(IMP)loc39_string);
        }
        gold_note("G39 zh bundles=%lu hook=%d",gold39_dict?SEND(unsigned long,gold39_dict,"count"):0ul,loc39_orig!=NULL);
    }
    if(!strstr(args," gold_ci=1 "))return;
    Class ci=objc_getClass("CIContext"),gl=objc_getClass("EAGLContext");
    Method a=ci?class_getClassMethod(ci,sel_registerName("contextWithOptions:")):NULL;
    Method b=ci?class_getClassMethod(ci,sel_registerName("contextWithEAGLContext:options:")):NULL;
    if(!a || !b || !gl || !class_getInstanceMethod(gl,sel_registerName("initWithAPI:")) || (uintptr_t)method_getImplementation(a)!=0x19497eeecUL+slide || method_getNumberOfArguments(b)!=4){gold_note("G39 CI signature mismatch");return;}
    if(setenv("OSMESA_SOFTWARE","1",1) || !dlopen(REDWOOD_GL,RTLD_NOW|RTLD_LOCAL)){gold_note("G39 CI bridge unavailable");return;}
    ci39_make=(id(*)(id,SEL,id,id))method_getImplementation(b);
    if(ci39_make)method_setImplementation(a,(IMP)ci39_default);
    gold_note("G39 CI explicit EAGL=%d",ci39_make!=NULL);
}

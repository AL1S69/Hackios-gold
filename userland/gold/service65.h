/* Use the current en0 Wi-Fi service if present. Never alter other interfaces.
 * See hakios-xaga 96a3f2c tree/userland/src/net_test.m, ensure_service. */
#include <dlfcn.h>
static int ensure65(void){
    typedef const void *Ref;
    #define API65(ret,fn,...) ret (*fn)(__VA_ARGS__)=(ret (*)(__VA_ARGS__))dlsym(RTLD_DEFAULT,#fn);if(!fn){note("G65 SC unavailable %s",#fn);return -1;}
    API65(CFArrayRef,SCNetworkInterfaceCopyAll,void)
    API65(CFStringRef,SCNetworkInterfaceGetBSDName,Ref)
    API65(CFStringRef,SCNetworkInterfaceGetInterfaceType,Ref)
    API65(Ref,SCPreferencesCreate,CFAllocatorRef,CFStringRef,CFStringRef)
    API65(Boolean,SCPreferencesLock,Ref,Boolean)
    API65(Boolean,SCPreferencesUnlock,Ref)
    API65(Boolean,SCPreferencesCommitChanges,Ref)
    API65(Boolean,SCPreferencesApplyChanges,Ref)
    API65(Ref,SCNetworkSetCopyCurrent,Ref)
    API65(Ref,SCNetworkSetCreate,Ref)
    API65(Boolean,SCNetworkSetSetCurrent,Ref)
    API65(Boolean,SCNetworkSetSetName,Ref,CFStringRef)
    API65(Boolean,SCNetworkSetContainsInterface,Ref,Ref)
    API65(Ref,SCNetworkServiceCreate,Ref,Ref)
    API65(Boolean,SCNetworkServiceSetName,Ref,CFStringRef)
    API65(Boolean,SCNetworkServiceEstablishDefaultConfiguration,Ref)
    API65(Boolean,SCNetworkSetAddService,Ref,Ref)
    #undef API65
    CFArrayRef list=SCNetworkInterfaceCopyAll();if(!list)return -2;
    Ref target=NULL,prefs=NULL,set=NULL,svc=NULL;int result=-3;Boolean locked=false;
    for(CFIndex i=0;i<CFArrayGetCount(list);i++){
        Ref iface=CFArrayGetValueAtIndex(list,i);CFStringRef name=SCNetworkInterfaceGetBSDName(iface);
        if(!name||!CFEqual(name,CFSTR("en0")))continue;
        CFStringRef type=SCNetworkInterfaceGetInterfaceType(iface);
        if(type&&(CFEqual(type,CFSTR("IEEE80211"))||CFEqual(type,CFSTR("AirPort"))||CFEqual(type,CFSTR("Wi-Fi"))))target=iface;
        break;
    }
    if(!target)goto done;
    result=-4;prefs=SCPreferencesCreate(NULL,CFSTR("Gold Wi-Fi"),NULL);
    if(!prefs||!(locked=SCPreferencesLock(prefs,false)))goto done;
    set=SCNetworkSetCopyCurrent(prefs);
    if(!set){
        result=-5;set=SCNetworkSetCreate(prefs);
        if(!set||!SCNetworkSetSetName(set,CFSTR("Automatic"))||!SCNetworkSetSetCurrent(set))goto done;
    }
    if(SCNetworkSetContainsInterface(set,target)){result=1;goto done;}
    result=-6;svc=SCNetworkServiceCreate(prefs,target);
    if(!svc||!SCNetworkServiceSetName(svc,CFSTR("Wi-Fi"))||!SCNetworkServiceEstablishDefaultConfiguration(svc)||!SCNetworkSetAddService(set,svc))goto done;
    if(station()<0||managed62()!=0){result=-7;goto done;}
    result=-8;if(!SCPreferencesCommitChanges(prefs))goto done;
    result=SCPreferencesApplyChanges(prefs)?2:-9;
done:
    if(locked)SCPreferencesUnlock(prefs);
    if(svc)CFRelease(svc);if(set)CFRelease(set);if(prefs)CFRelease(prefs);CFRelease(list);return result;
}

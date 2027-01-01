/* Read-only diagnostics. No network discovery, mic capture, radio or file writes. */
#include <CoreFoundation/CoreFoundation.h>
#include <IOKit/IOKitLib.h>
#include <mach/mach.h>
#include <sys/sysctl.h>
#include <sys/stat.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netinet/in.h>
#include <unistd.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <time.h>
static void note(const char *fmt,...){char b[180];va_list a;va_start(a,fmt);int n=vsnprintf(b,sizeof b,fmt,a);va_end(a);if(n<=0)return;size_t z=strnlen(b,sizeof b-1);if(sysctlbyname("kern.redwood.host_keep",NULL,NULL,b,z)){write(2,b,z);write(2,"\n",1);}}
static int service(const char *name){CFMutableDictionaryRef q=IOServiceMatching(name);if(!q)return -1;io_service_t s=IOServiceGetMatchingService(0,q);if(!s)return 0;IOObjectRelease(s);return 1;}
static int has(const char *path){struct stat s;return stat(path,&s)==0;}
static int val(const char *k){int n=-1;size_t z=sizeof(n);return sysctlbyname(k,&n,&z,NULL,0)?-1:n;}
#include "cpu43.h"
#include "gold_scan58.h"
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <errno.h>
static void wifi58(int t){
    struct gold58_report r={0};size_t size=sizeof r;
    int ok=!sysctlbyname("kern.redwood.gold_wifi_scan",&r,&size,NULL,0)&&size==sizeof r&&valid58(&r);
    unsigned index=if_nametoindex("en0");int power=-1,rc=-1;
    int ctl=service("IO80211Controller"),wlan=service("RedwoodWLAN");
    if(index && ctl==1 && wlan==1){
        int sock=socket(AF_INET,SOCK_DGRAM,0);
        if(sock>=0){
            uint32_t data[6]={1,0,0,0,0,0};
            struct {char name[16];int type,val;unsigned len;void *ptr;} req={"en0",19,0,sizeof data,data};
            _Static_assert(sizeof(req)==40,"Apple80211 ABI");
            rc=ioctl(sock,0xc02869c9u,&req)?errno:0;
            if(!rc&&data[0]==1&&data[1]>0)power=(int)data[2];close(sock);
        }
    }
    note("G58 system +%d report=%d stage=%u reason=%u count=%u en0=%u controller=%d wlan=%d power_ioctl=%d power=%d",t,ok,r.stage,r.reason,r.total,index,ctl,wlan,rc,power);
}
#include "apps67.h"
int main(void){
    pthread_t monitor;if(!pthread_create(&monitor,NULL,watch67,NULL))pthread_detach(monitor);
    const int times[]={10,40,100,170,245,330,450,600,755};int last=0;
    note("G41 health begin uid=%u",(unsigned)getuid());
    for(unsigned i=0;i<sizeof(times)/sizeof(times[0]);i++){
        unsigned t=times[i]-last;while(t)t=sleep(t);last=times[i];
        mach_port_t h=mach_host_self();cpu43(h,last);vm_statistics64_data_t v={0};mach_msg_type_number_t n=HOST_VM_INFO64_COUNT;vm_size_t page=0;
        kern_return_t kr=host_statistics64(h,HOST_VM_INFO64,(host_info64_t)&v,&n);host_page_size(h,&page);mach_port_deallocate(mach_task_self(),h);
#define MB(c) ((unsigned)(((uint64_t)(c)*page)>>20))
        note("G41 vm +%d kr=%d page=%u free=%u active=%u inactive=%u wired=%u compressor=%u pageins=%llu",last,kr,(unsigned)page,MB(v.free_count),MB(v.active_count),MB(v.inactive_count),MB(v.wire_count),MB(v.compressor_page_count),(unsigned long long)v.pageins);
        note("G41 ui +%d epoch=%lld brightness_request=%d soc=%d present=%d charger=%d",last,(long long)time(NULL),val("kern.redwood.backlight"),val("kern.redwood.battery_soc"),val("kern.redwood.battery_present"),val("kern.redwood.battery_charger_present"));
        wifi58(last);
        note("G66 app +%d local=%d docs=%d provider=%d photosdb=%d thumb=%d webkit=%d",last,has("/System/Library/Frameworks/FileProvider.framework/PlugIns/LocalStorageFileProvider.appex/Info.plist"),has("/private/var/mobile/Documents"),has("/private/var/mobile/Library/FileProvider"),has("/private/var/mobile/Media/PhotoData/Photos.sqlite"),has("/private/var/mobile/Media/PhotoData/Thumbnails"),has("/System/Cryptexes/OS/System/Library/Frameworks/WebKit.framework/XPCServices/com.apple.WebKit.Networking.xpc/com.apple.WebKit.Networking"));
        struct ifaddrs *list=NULL;int rc=getifaddrs(&list),up=0,en=0,ip=0;
        if(!rc){for(struct ifaddrs *p=list;p;p=p->ifa_next){if(!p->ifa_name||strcmp(p->ifa_name,"en0")||!p->ifa_addr||(p->ifa_flags&IFF_LOOPBACK))continue;en|=!strncmp(p->ifa_name,"en",2);up|=!!(p->ifa_flags&IFF_UP);ip|=p->ifa_addr->sa_family==AF_INET;}freeifaddrs(list);}
        note("G41 net +%d if_rc=%d en=%d up=%d v4=%d wifi=%d bt=%d BTtransport=%d",last,rc,en,up,ip,service("RedwoodWLAN"),service("IOBluetoothHCIController"),service("IOBluetoothHostControllerTransport"));
        if(i<3)note("G41 dev +%d audio=%d mic=%d haptic=%d batteryIO=%d sd=%d archive=%d wifid=%d bluetoothd=%d",last,has("/dev/redwood-audio"),has("/dev/redwood-mic"),has("/dev/redwood-haptic"),service("RedwoodBattery"),has("/dev/sd0"),has("/dev/rgold_var"),has("/usr/sbin/wifid"),has("/usr/sbin/bluetoothd"));
    }return 0;
}

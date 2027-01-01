/* en0 lease coordinator. IPConfiguration owns leases, routes and DNS.
 * No saved SSIDs, passwords, hardcoded addresses or forced reachability. */
#import <Foundation/Foundation.h>
#include <mach/mach.h>
#include <mach/ndr.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/sysctl.h>
#include <net/if.h>
#include <netinet/in.h>
#include <ifaddrs.h>
#include <errno.h>
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include <stdarg.h>
extern mach_port_t bootstrap_port;
extern kern_return_t bootstrap_look_up(mach_port_t,const char *,mach_port_t *);
typedef const struct __SCDynamicStore *SCDynamicStoreRef;
extern SCDynamicStoreRef SCDynamicStoreCreate(CFAllocatorRef,CFStringRef,void *,void *);
extern CFPropertyListRef SCDynamicStoreCopyValue(SCDynamicStoreRef,CFStringRef);
static void note(const char *fmt,...){char buf[180];va_list va;va_start(va,fmt);vsnprintf(buf,sizeof buf,fmt,va);va_end(va);sysctlbyname("kern.redwood.host_keep",NULL,NULL,buf,strlen(buf));}
static int station(void){
    if(!if_nametoindex("en0"))return -ENXIO;
    int fd=socket(AF_INET,SOCK_DGRAM,0);if(fd<0)return -errno;
    struct {char name[16];int type,value;unsigned len;void *data;} q={"en0",13,0,0,NULL};
    _Static_assert(sizeof(q)==40,"Apple80211 request");
    int r=ioctl(fd,0xc02869c9u,&q)?-errno:q.value;close(fd);return r;
}
static int flagsUp(void){
    struct ifreq r={0};strlcpy(r.ifr_name,"en0",sizeof r.ifr_name);
    int fd=socket(AF_INET,SOCK_DGRAM,0);if(fd<0)return errno;
    int rc=ioctl(fd,SIOCGIFFLAGS,&r);
    if(!rc&&!(r.ifr_flags&IFF_UP)){r.ifr_flags|=IFF_UP;rc=ioctl(fd,SIOCSIFFLAGS,&r);}
    int status=rc?errno:0;close(fd);return status;
}
static int ipv4(void){
    struct ifaddrs *a=NULL;int valid=0;if(getifaddrs(&a))return 0;
    for(struct ifaddrs *p=a;p;p=p->ifa_next){
        if(!p->ifa_name||strcmp(p->ifa_name,"en0")||!p->ifa_addr||p->ifa_addr->sa_family!=AF_INET||!(p->ifa_flags&IFF_UP))continue;
        unsigned ip=ntohl(((struct sockaddr_in*)p->ifa_addr)->sin_addr.s_addr);
        if(ip && (ip>>16)!=0xa9fe && (ip>>24)!=127)valid=1;
    }freeifaddrs(a);return valid;
}
/* ipconfig_set_service (bootp MIG), as in userland/src/net_test.m.
 * Dedicated reply right and a finite timeout, independent of SpringBoard. */
#pragma pack(push,4)
struct req60 {mach_msg_header_t h;mach_msg_body_t b;mach_msg_ool_descriptor_t data;NDR_record_t ndr;char name[16];mach_msg_type_number_t n;};
struct rep60 {mach_msg_header_t h;NDR_record_t ndr;kern_return_t result;char service[128];int status;mach_msg_max_trailer_t tail;};
#pragma pack(pop)
static int request(void){
    NSData *d=[NSPropertyListSerialization dataWithPropertyList:@{@"ConfigMethod":@"DHCP"} format:NSPropertyListBinaryFormat_v1_0 options:0 error:NULL];
    mach_port_t server=MACH_PORT_NULL,reply=MACH_PORT_NULL;
    kern_return_t kr=bootstrap_look_up(bootstrap_port,"com.apple.network.IPConfiguration",&server);
    if(kr||!d){note("G60 IPConfiguration lookup=%d",kr);return -1;}
    union {struct req60 q;struct rep60 a;} m={0};int result=-2;
    if(!mach_port_allocate(mach_task_self(),MACH_PORT_RIGHT_RECEIVE,&reply)){
        m.q.h.msgh_bits=MACH_MSGH_BITS_COMPLEX|MACH_MSGH_BITS(MACH_MSG_TYPE_COPY_SEND,MACH_MSG_TYPE_MAKE_SEND_ONCE);
        m.q.h.msgh_size=sizeof(m.q);m.q.h.msgh_remote_port=server;m.q.h.msgh_local_port=reply;m.q.h.msgh_id=20011;
        m.q.b.msgh_descriptor_count=1;m.q.data.address=(void*)d.bytes;m.q.data.size=(unsigned)d.length;m.q.data.copy=MACH_MSG_VIRTUAL_COPY;m.q.data.type=MACH_MSG_OOL_DESCRIPTOR;
        m.q.ndr=NDR_record;memcpy(m.q.name,"en0",4);m.q.n=(unsigned)d.length;
        kr=mach_msg(&m.q.h,MACH_SEND_MSG|MACH_RCV_MSG|MACH_SEND_TIMEOUT|MACH_RCV_TIMEOUT,sizeof(m.q),sizeof(m),reply,3000,MACH_PORT_NULL);
        if(!kr && m.a.h.msgh_id==20111 && !(m.a.h.msgh_bits&MACH_MSGH_BITS_COMPLEX) && m.a.h.msgh_size>=offsetof(struct rep60,tail) && m.a.result==0)result=m.a.status;
        note("G60 DHCP setservice kr=%d result=%d",kr,result);
        mach_port_mod_refs(mach_task_self(),reply,MACH_PORT_RIGHT_RECEIVE,-1);
    }
    mach_port_deallocate(mach_task_self(),server);return result;
}
extern CFArrayRef SCDynamicStoreCopyKeyList(SCDynamicStoreRef,CFStringRef);
static int managed62(void){
    SCDynamicStoreRef sc=SCDynamicStoreCreate(NULL,CFSTR("Gold62"),NULL,NULL);
    if(!sc)return -1;
    NSArray *keys=CFBridgingRelease(SCDynamicStoreCopyKeyList(sc,CFSTR("Setup:/Network/Service/[^/]+/Interface")));
    int managed=keys?0:-1;
    for(NSString *key in keys){
        id iface=CFBridgingRelease(SCDynamicStoreCopyValue(sc,(__bridge CFStringRef)key));
        if([iface isKindOfClass:NSDictionary.class]&&[iface[@"DeviceName"] isEqual:@"en0"]){managed=1;break;}
    }
    CFRelease(sc);return managed;
}
#include "service65.h"
static void report(int elapsed,int ip){
    SCDynamicStoreRef sc=SCDynamicStoreCreate(NULL,CFSTR("Gold60"),NULL,NULL);
    if(!sc){note("G60 network t=%d IPv4=%d store=0",elapsed,ip);return;}
    id global=CFBridgingRelease(SCDynamicStoreCopyValue(sc,CFSTR("State:/Network/Global/IPv4")));
    id dns=CFBridgingRelease(SCDynamicStoreCopyValue(sc,CFSTR("State:/Network/Global/DNS")));
    BOOL primary=[global isKindOfClass:NSDictionary.class]&&[global[@"PrimaryInterface"] isEqual:@"en0"];
    BOOL router=primary&&[global[@"Router"] isKindOfClass:NSString.class];
    BOOL servers=[dns isKindOfClass:NSDictionary.class]&&[dns[@"ServerAddresses"] isKindOfClass:NSArray.class]&&[dns[@"ServerAddresses"] count]>0;
    note("G60 network t=%d IPv4=%d store=1 primary=%d router=%d dns=%d",elapsed,ip,primary,router,servers);CFRelease(sc);
}
int main(int argc,char **argv){
    if(argc!=2||strcmp(argv[1],"ip"))return 1;
    note("G61 IP coordinator uid=%u",(unsigned)getuid());
    int waited=0;
    while(station()<0 && waited++<90)sleep(1);
    if(station()<0){note("G60 no radio; skip IP job");return 0;}
    @autoreleasepool {
        int managed=managed62();
        for(int i=0;i<10 && managed!=1;i++){usleep(500000);managed=managed62();}
        int action=0;
        if(managed==0&&station()==0){
            action=ensure65();
            for(int i=0;i<20 && action>0 && managed!=1;i++){usleep(500000);managed=managed62();}
        }
        note("G65 SC en0 managed=%d action=%d",managed,action);
    }
    int prev=-1,elapsed=0,last=-1,submitted=0;
    for(int i=0;i<810;i++){@autoreleasepool{
        int state=station();
        if(state!=prev){note("G60 station=%d",state);prev=state;}
        if(state==4){
            if(!elapsed)note("G60 en0 flags rc=%d",flagsUp());
            int ip=ipv4();
            /* Let the real Wi-Fi service finish its lease, including on roam. */
            if(!ip && !submitted && (elapsed==8||elapsed==40) && station()==4){
                int managed=managed62();note("G62 DHCP t=%d managed=%d",elapsed,managed);
                if(managed==0&&!ipv4()){submitted=1;(void)request();}
            }
            if(ip!=last||elapsed==6||elapsed==20||elapsed==45||elapsed%120==119)report(elapsed,ip);
            last=ip;elapsed++;
        }else if(state==0||state<0){elapsed=0;last=-1;submitted=0;}
        sleep(1);
    }}return 0;
}

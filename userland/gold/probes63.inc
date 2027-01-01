#include "dns63.h"
#include <stdlib.h>
extern CFPropertyListRef SCDynamicStoreCopyValue(const void *,CFStringRef);
#include "resolve65.h"
static int direct63(unsigned char addresses[2][4],int *count){
    CFPropertyListRef value=SCDynamicStoreCopyValue(NULL,CFSTR("State:/Network/Global/DNS"));
    if(!value)return ENOENT;
    id dict=(id)value;id servers=[dict isKindOfClass:NSDictionary.class]?dict[@"ServerAddresses"]:nil;
    unsigned idx=if_nametoindex("en0");int result=EADDRNOTAVAIL,attempts=0;
    if(idx&&[servers isKindOfClass:NSArray.class])for(id server in servers){
        struct sockaddr_in dst={.sin_len=sizeof(dst),.sin_family=AF_INET,.sin_port=htons(53)};
        if(![server isKindOfClass:NSString.class]||inet_pton(AF_INET,[server UTF8String],&dst.sin_addr)!=1)continue;
        unsigned ip=ntohl(dst.sin_addr.s_addr);if(!ip||(ip>>24)==127||(ip>>24)>=224)continue;
        if(++attempts>2)break;
        int fd=socket(AF_INET,SOCK_DGRAM,0);if(fd<0){result=errno;break;}
        unsigned token=arc4random_uniform(65536);
        uint8_t query[12+sizeof(question63)]={token>>8,token,1,0,0,1},answer[1536];memcpy(query+12,question63,sizeof question63);
        if(setsockopt(fd,IPPROTO_IP,IP_BOUND_IF,&idx,sizeof idx)||connect(fd,(struct sockaddr*)&dst,sizeof dst)||send(fd,query,sizeof query,0)!=(ssize_t)sizeof query)result=errno?errno:EIO;
        else{
            struct pollfd f={fd,POLLIN,0};int rc=poll(&f,1,3500);result=rc<0?errno:ETIMEDOUT;
            if(rc>0){ssize_t n=recv(fd,answer,sizeof answer,MSG_DONTWAIT);result=n<0?errno:reply63(answer,(unsigned)n,token);if(!result)*count=addresses65(answer,(unsigned)n,token,addresses);}
        }
        close(fd);if(!result)break;
    }
    CFRelease(value);return result;
}
static int numeric63(const unsigned char addr[4]){
    struct sockaddr_in dst={.sin_len=sizeof(dst),.sin_family=AF_INET,.sin_port=htons(443)};
    memcpy(&dst.sin_addr,addr,4);
    return tcp62(&dst);
}

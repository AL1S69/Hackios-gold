#include <dns_sd.h>
#include <sys/stat.h>
static void found65(DNSServiceRef ref,DNSServiceFlags flags,uint32_t index,DNSServiceErrorType err,const char *host,const struct sockaddr *addr,uint32_t ttl,void *ctx){
    if(err)*(int*)ctx=err;
    else if((flags&kDNSServiceFlagsAdd)&&addr&&addr->sa_family==AF_INET)*(int*)ctx=0;
}
static int service65(void){
    struct stat st;int sock=!stat("/var/run/mDNSResponder",&st)&&S_ISSOCK(st.st_mode);
    unsigned idx=if_nametoindex("en0");if(!idx)return ENXIO;
    DNSServiceRef ref=NULL;int answer=INT_MIN;
    DNSServiceErrorType rc=DNSServiceGetAddrInfo(&ref,0,idx,kDNSServiceProtocol_IPv4,"www.apple.com.",found65,&answer);
    note49("G65 dnssd socket=%d start=%d",sock,rc);
    if(rc||!ref)return rc?rc:EIO;
    int fd=DNSServiceRefSockFD(ref);
    if(fd<0)answer=EBADF;
    for(int i=0;i<4&&answer==INT_MIN;i++){
        struct pollfd p={fd,POLLIN,0};int n=poll(&p,1,2000);
        if(n<0){answer=errno;break;}
        if(n>0){rc=DNSServiceProcessResult(ref);if(rc)answer=rc;}
    }
    DNSServiceRefDeallocate(ref);return answer;
}

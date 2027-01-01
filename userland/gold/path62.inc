/* One user-triggered test of the same Apple host, never a substitute for TLS. */
#include <netdb.h>
#include <fcntl.h>
#include <poll.h>
#include <mach/mach_time.h>
static int tcp62(const struct sockaddr_in *dst){
    unsigned idx=if_nametoindex("en0");if(!idx)return ENXIO;
    int s=socket(AF_INET,SOCK_STREAM,0);if(s<0)return errno;
    int rc=0;
    if(setsockopt(s,IPPROTO_IP,IP_BOUND_IF,&idx,sizeof idx)||fcntl(s,F_SETFL,O_NONBLOCK)<0)rc=errno;
    else if(connect(s,(const struct sockaddr*)dst,sizeof(*dst))){
        rc=errno;
        if(rc==EINPROGRESS){
            struct pollfd p={s,POLLOUT,0};int result=poll(&p,1,4000);socklen_t n=sizeof rc;
            if(result<0)rc=errno;else if(!result)rc=ETIMEDOUT;else if(getsockopt(s,SOL_SOCKET,SO_ERROR,&rc,&n))rc=errno;
        }
    }
    close(s);return rc;
}
@interface GoldMetrics62 : NSObject <NSURLSessionTaskDelegate>
@end
@implementation GoldMetrics62
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task didFinishCollectingMetrics:(NSURLSessionTaskMetrics *)metrics {
    NSURLSessionTaskTransactionMetrics *t=metrics.transactionMetrics.lastObject;
    note49("G62 metrics requests=%u dns=%d/%d connect=%d/%d tls=%d/%d response=%d reused=%d",(unsigned)metrics.transactionMetrics.count,t.domainLookupStartDate!=nil,t.domainLookupEndDate!=nil,t.connectStartDate!=nil,t.connectEndDate!=nil,t.secureConnectionStartDate!=nil,t.secureConnectionEndDate!=nil,t.responseStartDate!=nil,t.reusedConnection);
}
@end
#include "probes63.inc"
#include "service65.inc"
static NSString *phase62(int value){return value==0?@"通过":value==INT_MIN?@"等待超时":[NSString stringWithFormat:@"错误 %d",value];}
static void check60(UIViewController *vc){
    NSString *original=ip60();if(!original||ctl59(0,13,NULL,0)!=4)return;
    NSURL *url=[NSURL URLWithString:@"https://www.apple.com/library/test/success.html"];
    __block int dns=INT_MIN,tcp=INT_MIN,direct=INT_MIN,sd=INT_MIN;__block BOOL completed=NO;__block NSInteger http=0,err=0;__block BOOL verified=NO;
    static int busy;if(__atomic_exchange_n(&busy,1,__ATOMIC_ACQ_REL)){info59(vc,@"正在测试，请稍候。");return;}
    dispatch_group_t group=dispatch_group_create();
    dispatch_group_enter(group);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{@autoreleasepool{
        struct addrinfo hints={0},*list=NULL;hints.ai_family=AF_INET;hints.ai_socktype=SOCK_STREAM;
        int d=getaddrinfo("www.apple.com","443",&hints,&list);
        note49("G63 system DNS rc=%d",d);
        if(list)freeaddrinfo(list);
        dispatch_async(dispatch_get_main_queue(),^{dns=d;dispatch_group_leave(group);});
    }});
    dispatch_group_enter(group);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{@autoreleasepool{
        unsigned char ips[2][4]={{0}};int count=0,c=-999;
        int value=direct63(ips,&count);note49("G65 direct DNS rc=%d usable=%d",value,count);
        dispatch_async(dispatch_get_main_queue(),^{direct=value;});
        for(int i=0;i<count&&[original isEqualToString:ip60()]&&ctl59(0,13,NULL,0)==4;i++){
            c=numeric63(ips[i]);note49("G65 Apple TCP443 attempt=%d rc=%d",i+1,c);if(!c)break;
        }
        dispatch_async(dispatch_get_main_queue(),^{tcp=c;dispatch_group_leave(group);});
    }});
    dispatch_group_enter(group);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{
        int value=service65();note49("G65 dnssd result=%d",value);
        dispatch_async(dispatch_get_main_queue(),^{sd=value;dispatch_group_leave(group);});
    });
    dispatch_group_enter(group);
    NSURLSessionConfiguration *cfg=[NSURLSessionConfiguration ephemeralSessionConfiguration];
    cfg.allowsCellularAccess=NO;cfg.timeoutIntervalForRequest=14;cfg.timeoutIntervalForResource=18;
    cfg.requestCachePolicy=NSURLRequestReloadIgnoringLocalCacheData;cfg.URLCache=nil;cfg.HTTPShouldSetCookies=NO;
    NSURLSession *session=[NSURLSession sessionWithConfiguration:cfg delegate:[[[GoldMetrics62 alloc] init] autorelease] delegateQueue:[NSOperationQueue mainQueue]];
    [[session dataTaskWithURL:url completionHandler:^(NSData *data,NSURLResponse *resp,NSError *error){
        completed=YES;http=[resp isKindOfClass:NSHTTPURLResponse.class]?[(NSHTTPURLResponse*)resp statusCode]:0;err=error.code;
        verified=!error&&http==200&&[resp.URL.scheme isEqual:@"https"]&&[resp.URL.host isEqual:url.host]&&data.length>0&&data.length<8192&&[data rangeOfData:[@"Success" dataUsingEncoding:NSUTF8StringEncoding] options:0 range:NSMakeRange(0,data.length)].location!=NSNotFound;
        NSError *cause=error.userInfo[NSUnderlyingErrorKey];
        note49("G62 HTTPS ok=%d http=%ld error=%ld underlying=%ld",verified,(long)http,(long)err,(long)cause.code);
        dispatch_group_leave(group);
    }] resume];[session finishTasksAndInvalidate];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{
        long timeout=dispatch_group_wait(group,dispatch_time(DISPATCH_TIME_NOW,32*NSEC_PER_SEC));
        dispatch_async(dispatch_get_main_queue(),^{
            __atomic_store_n(&busy,0,__ATOMIC_RELEASE);
            BOOL same=[original isEqualToString:ip60()]&&ctl59(0,13,NULL,0)==4;
            note49("G62 result same=%d timeout=%d dns=%d tcp=%d HTTPS=%d",same,!!timeout,dns,tcp,verified);
            NSString *result=!completed?@"Apple HTTPS 等待超时":verified?@"Apple HTTPS 测试通过":[NSString stringWithFormat:@"Apple HTTPS 未通过（HTTP %ld，错误 %ld）",(long)http,(long)err];
            info59(vc,same?[NSString stringWithFormat:@"系统 DNS：%@\n网络 DNS 直查：%@\nDNS-SD：%@\nApple TCP 443：%@\n%@",phase62(dns),phase62(direct),phase62(sd),tcp==-999?@"无可用地址":phase62(tcp),result]:@"测试期间网络发生变化，请重新测试。");
        });
    });
    dispatch_release(group);
}

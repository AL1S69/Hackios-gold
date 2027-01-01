/* Real Apple80211 ioctls only; no persistent network or password file. */
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <net/if.h>
#include <errno.h>
static int ctl59(int set,int type,void *p,unsigned n){
    int fd=socket(AF_INET,SOCK_DGRAM,0);if(fd<0)return -errno;
    struct {char name[16];int type,value;unsigned len;void *data;} r={"en0",type,0,n,p};
    _Static_assert(sizeof(r)==40,"80211 ABI");
    int ret=ioctl(fd,set?0x802869c8u:0xc02869c9u,&r)?-errno:r.value;close(fd);return ret;
}
static void info59(UIViewController *vc,NSString *s){
    if(!vc.view.window||vc.presentedViewController)return;
    UIAlertController *a=[UIAlertController alertControllerWithTitle:@"Gold · Wi-Fi" message:s preferredStyle:UIAlertControllerStyleAlert];
    [a addAction:[UIAlertAction actionWithTitle:@"好" style:UIAlertActionStyleCancel handler:nil]];
    [vc presentViewController:a animated:YES completion:nil];
}
#include <ifaddrs.h>
#include <arpa/inet.h>
static NSString *ip60(void){
    struct ifaddrs *all=NULL;NSString *ip=nil;
    if(getifaddrs(&all))return nil;
    for(struct ifaddrs *p=all;p;p=p->ifa_next){
        if(!p->ifa_addr||!p->ifa_name||strcmp(p->ifa_name,"en0")||!(p->ifa_flags&IFF_UP)||p->ifa_addr->sa_family!=AF_INET)continue;
        struct in_addr addr=((struct sockaddr_in*)p->ifa_addr)->sin_addr;
        uint32_t n=ntohl(addr.s_addr);char text[INET_ADDRSTRLEN];
        if(n&&(n>>16)!=0xa9fe&&(n>>24)!=127&&inet_ntop(AF_INET,&addr,text,sizeof text)){ip=[NSString stringWithUTF8String:text];break;}
    }
    freeifaddrs(all);return ip;
}
static NSString *address60(void){
    NSString *ip=ip60();return ip?[NSString stringWithFormat:@"已关联 · IPv4 %@",ip]:@"已关联，正在等待 DHCP 分配 IPv4 地址。";
}
static void check60(UIViewController *vc){
    if(ctl59(0,13,NULL,0)!=4||!ip60())return;
    NSURLSessionConfiguration *cfg=[NSURLSessionConfiguration ephemeralSessionConfiguration];
    cfg.allowsCellularAccess=NO;cfg.timeoutIntervalForRequest=8;cfg.timeoutIntervalForResource=12;
    NSURLSession *session=[NSURLSession sessionWithConfiguration:cfg];
    NSURL *target=[NSURL URLWithString:@"https://www.apple.com/library/test/success.html"];
    [[session dataTaskWithURL:target completionHandler:^(NSData *data,NSURLResponse *response,NSError *error){
        NSInteger status=[response isKindOfClass:NSHTTPURLResponse.class]?[(NSHTTPURLResponse*)response statusCode]:0;
        BOOL ok=!error&&status==200&&[response.URL.host isEqual:target.host]&&data.length>0&&data.length<8192&&[data rangeOfData:[@"Success" dataUsingEncoding:NSUTF8StringEncoding] options:0 range:NSMakeRange(0,data.length)].location!=NSNotFound&&ctl59(0,13,NULL,0)==4&&ip60()!=nil;
        note49("G60 Settings HTTPS ok=%d http=%ld error=%ld",ok,(long)status,(long)error.code);
        dispatch_async(dispatch_get_main_queue(),^{info59(vc,ok?@"Apple HTTPS 测试页访问成功。":[NSString stringWithFormat:@"未通过 Apple HTTPS 测试。HTTP %ld，错误 %ld。",(long)status,(long)error.code]);});
    }] resume];[session finishTasksAndInvalidate];
}
static void join59(UIViewController *vc,NSData *record,NSString *title){
    UIAlertController *a=[UIAlertController alertControllerWithTitle:title message:@"仅连接你获准使用的 WPA2 个人热点。密码仅在本机本次使用。" preferredStyle:UIAlertControllerStyleAlert];
    [a addTextFieldWithConfigurationHandler:^(UITextField *f){f.secureTextEntry=YES;f.autocorrectionType=UITextAutocorrectionTypeNo;f.placeholder=@"热点密码";}];
    UITextField *field=a.textFields.firstObject;
    [a addAction:[UIAlertAction actionWithTitle:@"取消" style:UIAlertActionStyleCancel handler:nil]];
    [a addAction:[UIAlertAction actionWithTitle:@"连接" style:UIAlertActionStyleDefault handler:^(UIAlertAction *action){
        const uint8_t *b=record.bytes;uint32_t packet[148]={1};uint8_t *bytes=(uint8_t*)packet;
        NSUInteger size=[field.text lengthOfBytesUsingEncoding:NSUTF8StringEncoding];int ret=-EINVAL;
        if(size>=8&&size<=63 && [field.text getCString:(char*)bytes+72 maxLength:64 encoding:NSUTF8StringEncoding]){
            packet[3]=b[96];memcpy(bytes+16,b+97,b[96]);memcpy(bytes+48,b+28,6);
            packet[14]=1;packet[15]=(uint32_t)size;packet[16]=10;
            ret=ctl59(1,20,packet,sizeof packet);
        }
        field.text=@"";memset_s(packet,sizeof packet,0,sizeof packet);
        note49("G59 Settings join submitted rc=%d",ret);
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{
            int result=ret;for(int i=0;i<60&&!result;i++){usleep(250000);result=ctl59(0,21,NULL,0);}
            int state=ctl59(0,13,NULL,0);note49("G59 Settings join result=%d state=%d",result,state);
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW,400*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
                info59(vc,result==1&&state==4?address60():[NSString stringWithFormat:@"未确认连接。结果 %d，状态 %d。",result,state]);
            });
        });
    }]];[vc presentViewController:a animated:YES completion:nil];
}
static void scan59(UIViewController *vc){
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{@autoreleasepool{
        uint32_t req[1364]={1};req[13]=1;int rc=ctl59(1,10,req,sizeof req);
        NSMutableArray *results=[NSMutableArray array];
        if(!rc){
            usleep(500000);int state=1;
            for(int i=0;i<50&&state==1;i++){state=ctl59(0,13,NULL,0);if(state==1)usleep(250000);}
            if(state<0||state==1)rc=state<0?state:-ETIMEDOUT;
        }
        if(!rc)for(int i=0;i<48;i++){
            uint32_t words[291]={1};uint8_t *p=(uint8_t*)words;p[139]=4;
            int err=ctl59(0,11,p,sizeof words);if(err){if(err!=-EIO)rc=err;break;}
            if(p[96]&&p[96]<=32&&words[2]>=1&&words[2]<=11)[results addObject:[NSData dataWithBytes:p length:sizeof words]];
        }
        note49("G59 Settings scan rc=%d visible=%u",rc,(unsigned)results.count);
        dispatch_async(dispatch_get_main_queue(),^{
            if(vc.presentedViewController||!vc.view.window)return;
            if(rc||!results.count){info59(vc,[NSString stringWithFormat:@"未取得可用热点（%d）。请检查 2.4 GHz 热点和启动报告。",rc]);return;}
            UIAlertController *menu=[UIAlertController alertControllerWithTitle:@"选择热点" message:@"2.4 GHz · 信道 1–11 · 仅支持 WPA2 个人网络连接" preferredStyle:UIAlertControllerStyleAlert];
            for(NSData *d in results){const uint8_t *b=d.bytes;NSString *name=[[[NSString alloc] initWithBytes:b+97 length:b[96] encoding:NSUTF8StringEncoding] autorelease];if(!name.length)continue;
                NSString *label=[NSString stringWithFormat:@"%@ · CH%u",name,b[8]];
                UIAlertAction *choose=[UIAlertAction actionWithTitle:label style:UIAlertActionStyleDefault handler:^(UIAlertAction *action){dispatch_after(dispatch_time(DISPATCH_TIME_NOW,400*NSEC_PER_MSEC),dispatch_get_main_queue(),^{if(vc.view.window&&!vc.presentedViewController)join59(vc,d,label);});}];
                choose.enabled=(b[26]&16)!=0;[menu addAction:choose];
            }
            [menu addAction:[UIAlertAction actionWithTitle:@"取消" style:UIAlertActionStyleCancel handler:nil]];[vc presentViewController:menu animated:YES completion:nil];
        });
    }});
}

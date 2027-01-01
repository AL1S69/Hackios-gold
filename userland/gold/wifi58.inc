/* In Preferences only. Never synthesize a switch state or replace Apple's network list. */
#import <UIKit/UIKit.h>
#include "gold_scan58.h"
static NSString *readWifi58(void){
    struct gold58_report v={0};size_t n=sizeof(v);
    if(sysctlbyname("kern.redwood.gold_wifi_scan",&v,&n,NULL,0)||n!=sizeof(v)||!valid58(&v)){
        note49("G58 Settings invalid report bytes=%u",(unsigned)n);return @"未收到有效的启动扫描报告。";
    }
    note49("G58 Settings stage=%u reason=%u bss=%u",v.stage,v.reason,v.total);
    NSArray *steps=@[@"未运行或已跳过",@"固件和内存检查",@"无线供电",@"MCU 启动",@"WMT 通信",@"PDMA 初始化",@"ROM 查询",@"固件下载",@"网卡能力查询",@"等待扫描完成",@"扫描完成"];
    NSMutableString *s=[NSMutableString stringWithFormat:@"本次开机 · 2.4 GHz 被动扫描\n%@（%u/%u）\n",steps[v.stage],v.stage,v.reason];
    if(v.stage==10){
        [s appendFormat:@"已扫 %u 个信道，发现 %u 个接入点\n",v.channels,v.total];
        for(unsigned i=0;i<14;i++)if(v.counts[i]){
            [s appendFormat:@"\n信道 %u：%u 个",i+1,v.counts[i]];
            if(v.strongest[i]>-127)[s appendFormat:@" · %d dBm",v.strongest[i]];
        }
    }else if(v.stage>=5){[s appendFormat:@"TX %x/%x · RX %x/%x\n事件 %x · 长度 %u",v.txcpu,v.txdma,v.rx0,v.rx1,v.event,v.rxlen];}
    [s appendString:@"\n\n启动扫描结束后无线已关闭。此报告不代表实时连接。"];
    return s;
}
static void showWifi58(UIViewController *vc,SEL cmd,id sender){
    if(vc.presentedViewController)return;
    UIAlertController *alert=[UIAlertController alertControllerWithTitle:@"Gold · Wi-Fi" message:readWifi58() preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"关闭" style:UIAlertActionStyleCancel handler:nil]];
    [vc presentViewController:alert animated:YES completion:nil];
}
static void (*appeared58)(UIViewController *,SEL,BOOL);
static void appear58(UIViewController *vc,SEL cmd,BOOL animated){
    appeared58(vc,cmd,animated);
    UINavigationItem *nav=vc.navigationItem;
    for(UIBarButtonItem *item in nav.rightBarButtonItems)if(item.action==@selector(goldReport58:))return;
    UIBarButtonItem *item=[[UIBarButtonItem alloc] initWithTitle:@"扫描报告" style:UIBarButtonItemStylePlain target:vc action:@selector(goldReport58:)];
    nav.rightBarButtonItems=[(nav.rightBarButtonItems ?: @[]) arrayByAddingObject:item];[item release];
    note49("G58 Settings WiFi panel visible");(void)readWifi58();
}
static void installWifi58(void){
    Class cls=objc_lookUpClass("APNetworksController");
    if(!cls||![cls isSubclassOfClass:[UIViewController class]])return;
    SEL sel=@selector(viewDidAppear:);Method m=class_getInstanceMethod(cls,sel);
    if(!m||method_getNumberOfArguments(m)!=3)return;
    static int once;if(__atomic_exchange_n(&once,1,__ATOMIC_ACQ_REL))return;
    if(!class_addMethod(cls,@selector(goldReport58:),(IMP)showWifi58,"v@:@"))return;
    appeared58=(void(*)(UIViewController *,SEL,BOOL))method_getImplementation(m);
    class_replaceMethod(cls,sel,(IMP)appear58,method_getTypeEncoding(m));
    note49("G58 Settings WiFi panel registered");
}

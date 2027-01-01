#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <dlfcn.h>
#import <sys/sysctl.h>
#import <unistd.h>
#import <string.h>
#import <stdio.h>
static void note49(const char *fmt,...){char b[200];va_list a;va_start(a,fmt);vsnprintf(b,sizeof b,fmt,a);va_end(a);sysctlbyname("kern.redwood.host_keep",NULL,NULL,b,strnlen(b,sizeof(b)-1));}
#include "wifi58.inc"
static NSUncaughtExceptionHandler *previous49;
static void exception49(NSException *e){
 note49("G49 Preferences exception=%s",e.name.UTF8String);
 unsigned i=0;for(NSNumber *n in e.callStackReturnAddresses){Dl_info info={0};uintptr_t pc=n.unsignedLongLongValue;
  if(dladdr((void*)pc,&info)&&info.dli_fname){const char *s=strrchr(info.dli_fname,'/');note49("G49 exception #%u %s+0x%llx",i,s?s+1:info.dli_fname,(unsigned long long)(pc-(uintptr_t)info.dli_fbase));}
  if(++i==14)break;
 }
 if(previous49)previous49(e);
}
static void monitor49(id obj,SEL cmd){note49("G49 AX skip paired AirPods monitor");}
static id devices49(id obj,SEL cmd){return @[];}
static BOOL pointer49(id obj,SEL cmd){return NO;}
#import <notify.h>
@interface NSObject (GoldPanel)
+ (id)preferenceSpecifierNamed:(NSString *)name target:(id)target set:(SEL)set get:(SEL)get detail:(Class)detail cell:(NSInteger)cell edit:(Class)edit;
+ (id)groupSpecifierWithName:(NSString *)name;
- (void)setButtonAction:(SEL)action;
@end
static void wallpaper50(id obj,SEL cmd,id spec){
 int rc=notify_post("com.gold.wallpaper.next");note49("G50 wallpaper requested rc=%d",rc);
}
static void iauth66(UIViewController *vc,SEL cmd,id spec){
 if(vc.presentedViewController)return;
 UIAlertController *a=[UIAlertController alertControllerWithTitle:@"iAuth · 兼容性" message:@"官网当前版本面向 iDroid 的 iOS 27.2.1，并未声明支持此 iOS 16.5 移植版。未安装账号插件。" preferredStyle:UIAlertControllerStyleAlert];
 [a addAction:[UIAlertAction actionWithTitle:@"打开项目官网" style:UIAlertActionStyleDefault handler:^(UIAlertAction *action){[[UIApplication sharedApplication] openURL:[NSURL URLWithString:@"https://iauth.cc/"] options:@{} completionHandler:nil];}]];
 [a addAction:[UIAlertAction actionWithTitle:@"关闭" style:UIAlertActionStyleCancel handler:nil]];
 [vc presentViewController:a animated:YES completion:nil];
}
static id specs49(id obj,SEL cmd){
 static char key;
 NSArray *cached=objc_getAssociatedObject(obj,&key);if(cached)return cached;
 Class ps=NSClassFromString(@"PSSpecifier");
 if(![ps respondsToSelector:@selector(preferenceSpecifierNamed:target:set:get:detail:cell:edit:)]){note49("G50 no PSSpecifier");return @[];}
 NSMutableArray *rows=[NSMutableArray array];
 NSArray *names=@[@"显示与文字大小",@"动态效果",@"触控",@"缩放",@"键盘",@"音频与视觉",@"字幕与隐藏式字幕",@"旁白"];
 NSArray *types=@[@"AXDisplayController",@"AXMotionController",@"HandController",@"ZoomController",@"AXKeyboardsController",@"AXAudioController",@"AXCaptioningController",@"VoiceOverController"];
 for(NSUInteger i=0;i<types.count;i++){
  Class cls=NSClassFromString(types[i]);if(!cls)continue;
  id spec=[ps preferenceSpecifierNamed:names[i] target:obj set:NULL get:NULL detail:cls cell:1 edit:Nil];if(spec)[rows addObject:spec];
 }
 id button=[ps preferenceSpecifierNamed:@"切换静态壁纸（本次启动）" target:obj set:NULL get:NULL detail:Nil cell:13 edit:Nil];
 if([button respondsToSelector:@selector(setButtonAction:)]){
  [button setButtonAction:@selector(goldNextWallpaper:)];[rows addObject:button];
 }
 id link=[ps preferenceSpecifierNamed:@"iAuth · 兼容性与官网" target:obj set:NULL get:NULL detail:Nil cell:13 edit:Nil];
 if([link respondsToSelector:@selector(setButtonAction:)]){[link setButtonAction:@selector(goldIAuthInfo:)];[rows addObject:link];}
 objc_setAssociatedObject(obj,&key,rows,OBJC_ASSOCIATION_RETAIN_NONATOMIC);
 note49("G50 AX compatibility rows=%lu",(unsigned long)rows.count);return rows;
}
static Method own49(Class cls,const char *name,char type){
 SEL sel=sel_registerName(name);Method m=class_getInstanceMethod(cls,sel);if(!m||method_getNumberOfArguments(m)!=2||m==class_getInstanceMethod(class_getSuperclass(cls),sel))return NULL;
 char ret[32]={0};method_getReturnType(m,ret,sizeof ret);return ret[0]==type?m:NULL;
}
static void install49(void){
 Class cls=objc_lookUpClass("AccessibilitySettingsController");if(!cls)return;
 static int once;if(__atomic_exchange_n(&once,1,__ATOMIC_ACQ_REL))return;
 Method a=own49(cls,"_monitorForPairedAirPods",'v'),b=own49(cls,"_airPodDevices",'@'),c=own49(cls,"_canShowPointerControlSettings",'B'),d=own49(cls,"specifiers",'@');
 if(a)method_setImplementation(a,(IMP)monitor49);
 if(b)method_setImplementation(b,(IMP)devices49);
 if(c)method_setImplementation(c,(IMP)pointer49);
 if(d){class_addMethod(cls,@selector(goldIAuthInfo:),(IMP)iauth66,"v@:@");class_addMethod(cls,@selector(goldNextWallpaper:),(IMP)wallpaper50,"v@:@");method_setImplementation(d,(IMP)specs49);}
 note49("G49 AX native panel monitor=%d devices=%d pointer=%d rows=%d",!!a,!!b,!!c,!!d);
}
__attribute__((constructor)) static void start49(void){
 if(strcmp(getprogname(),"Preferences"))return;
 @autoreleasepool {
  note49("G49 Preferences active pid=%d",getpid());
  previous49=NSGetUncaughtExceptionHandler();NSSetUncaughtExceptionHandler(exception49);
  [[NSNotificationCenter defaultCenter] addObserverForName:NSBundleDidLoadNotification object:nil queue:nil usingBlock:^(NSNotification *n){if([[[n object] bundleIdentifier] isEqualToString:@"com.apple.AccessibilitySettings"])install49();
   if([[[n object] bundleIdentifier] isEqualToString:@"com.apple.WiFiSettings"])installWifi58();}];
  install49();dispatch_async(dispatch_get_main_queue(),^{installWifi58();(void)readWifi58();});
 }
}

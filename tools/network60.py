"""Stage a small iOS network service set on the auxiliary volume only."""
import plistlib,sys
from pathlib import Path

NATIVE={'com.apple.trustd':'/usr/libexec/trustd','com.apple.wifid':'/usr/sbin/wifid', 'com.apple.configd':'/usr/libexec/configd',
        'com.apple.mDNSResponder':'/usr/sbin/mDNSResponder',
        'com.apple.mDNSResponderHelper':'/usr/sbin/mDNSResponderHelper'}

APPS66={
    'com.apple.FileCoordination':('/usr/sbin/filecoordinationd',['com.apple.FileCoordination','com.apple.FileCoordination.kernel.ipc']),
    'com.apple.FileProvider':('/System/Library/Frameworks/FileProvider.framework/Support/fileproviderd',['com.apple.FileProvider','com.apple.FileProvider.Domains','com.apple.FileProvider.ReadOnly']),
    'com.apple.assetsd':('/System/Library/Frameworks/AssetsLibrary.framework/Support/assetsd',['com.apple.assetsd']),
    'com.apple.quicklook.ThumbnailsAgent':('/System/Library/Frameworks/QuickLookThumbnailing.framework/Support/com.apple.quicklook.ThumbnailsAgent',['com.apple.quicklook.ThumbnailsAgent']),
    'com.apple.tccd':('/System/Library/PrivateFrameworks/TCC.framework/Support/tccd',['com.apple.tccd']),
    'com.apple.nsurlsessiond':('/usr/libexec/nsurlsessiond',['com.apple.nsurlsessiond']),
}
# Native 20F66 jobs, never wrappers under a platform label. No sign-in automation.
FRAME='/System/Library/Frameworks/'
PRIVATE='/System/Library/PrivateFrameworks/'
APPS67={
    'com.apple.accountsd':(FRAME+'Accounts.framework/accountsd',['com.apple.accountsd.accountmanager','com.apple.accountsd.oauthsigner','com.apple.accountsd.oopa']),
    'com.apple.appleaccountd':('/usr/libexec/appleaccountd',['com.apple.appleaccountd']),
    'com.apple.akd':(PRIVATE+'AuthKit.framework/akd',['com.apple.akd','com.apple.akd.default']),
    'com.apple.amsaccountsd':(PRIVATE+'AppleMediaServices.framework/amsaccountsd',['com.apple.xpc.amsaccountsd']),
    'com.apple.appstored':(PRIVATE+'AppStoreDaemon.framework/Support/appstored',['com.apple.appstored.xpc.request','com.apple.appstored.xpc.storequeue','com.apple.appstored.xpc.updates','com.apple.appstored.xpc.jobmanager']),
    'com.apple.appstorecomponentsd':(PRIVATE+'AppStoreComponents.framework/Support/appstorecomponentsd',['com.apple.appstorecomponentsd.xpc']),
    'com.apple.itunesstored':(PRIVATE+'iTunesStore.framework/Support/itunesstored',['com.apple.itunesstored.xpc']),
    'com.apple.storekitd':(FRAME+'StoreKit.framework/Support/storekitd',['com.apple.storekitd']),
    'com.apple.securityd':('/usr/libexec/securityd',['com.apple.securityd']),
    'com.apple.assetsd.nebulad':(PRIVATE+'CameraUI.framework/Support/nebulad',['com.apple.assetsd.nebulad']),
    'com.apple.photos.ImageConversionService':(PRIVATE+'MediaConversionService.framework/XPCServices/com.apple.photos.ImageConversionService.xpc/com.apple.photos.ImageConversionService',['com.apple.photos.ImageConversionService']),
    'com.apple.photos.VideoConversionService':(PRIVATE+'MediaConversionService.framework/XPCServices/com.apple.photos.VideoConversionService.xpc/com.apple.photos.VideoConversionService',['com.apple.photos.VideoConversionService']),
    'com.apple.photoanalysisd':(PRIVATE+'PhotoAnalysis.framework/Support/photoanalysisd',['com.apple.photoanalysisd','com.apple.photos.service']),
    'com.apple.corespotlightservice':(FRAME+'CoreSpotlight.framework/CoreSpotlightService',['com.apple.corespotlightservice']),
    'com.apple.spotlight.IndexAgent':(FRAME+'CoreSpotlight.framework/Support/com.apple.spotlight.IndexAgent',['com.apple.spotlight.IndexAgent']),
    'com.apple.bird':(PRIVATE+'CloudDocsDaemon.framework/bird',['com.apple.bird','com.apple.bird.token']),
    'com.apple.cloudd':(PRIVATE+'CloudKitDaemon.framework/Support/cloudd',['com.apple.cloudd']),
}
NATIVE.update({label:item[0] for label,item in {**APPS66,**APPS67}.items()})

def validate(job):
    label=job['Label'];args=job['ProgramArguments']
    expected=NATIVE.get(label)
    if expected and (job.get('Program',args[0])!=expected or args[0]!=expected):
        raise ValueError('wrong platform executable: '+label)
    if label=='com.redwood.ip60' and (args!=['/redwood/bin/goldnet','ip'] or 'Program' in job):
        raise ValueError('wrong IP coordinator')

def stage(root):
    jobs=root/'LaunchDaemons'
    active={}
    for f in jobs.glob('*.plist'):
        q=plistlib.loads(f.read_bytes())
        for port in q.get('MachServices',{}):active[port]=q['Label']
    def add(label,args,ports=(),**extra):
        if set(ports)&active.keys():raise ValueError('duplicate service '+label)
        q=dict(Label=label,ProgramArguments=args,RunAtLoad=True,KeepAlive=False,ThrottleInterval=60,StandardErrorPath='/dev/console')
        if ports:q['MachServices']={p:True for p in ports}
        q.update(extra)
        validate(q)
        with (jobs/(label+'.plist')).open('xb') as fp:plistlib.dump(q,fp,fmt=plistlib.FMT_BINARY)
        active.update({p:label for p in ports})
    add('com.apple.trustd',['/usr/libexec/trustd'],['com.apple.trustd'],RunAtLoad=False,UserName='_trustd')
    add('com.apple.configd',['/usr/libexec/configd','-d'],[
        'com.apple.SystemConfiguration.configd','com.apple.network.IPConfiguration',
        'com.apple.SystemConfiguration.DNSConfiguration','com.apple.SystemConfiguration.NetworkInformation',
        'com.apple.SystemConfiguration.IPMonitorControl','com.apple.SystemConfiguration.SCPreferencesObserver'])
    add('com.apple.mDNSResponderHelper',['/usr/sbin/mDNSResponderHelper'],['com.apple.mDNSResponder_Helper'],RunAtLoad=False)
    add('com.apple.mDNSResponder',['/usr/sbin/mDNSResponder'],['com.apple.dnssd.service','com.apple.mDNSResponder.control',
        'com.apple.mDNSResponder.dnsproxy','com.apple.mDNSResponder.log_utility'],
        UserName='_mdnsresponder',GroupName='_mdnsresponder',ProcessType='Interactive',
        Sockets={'Listeners':{'SockPathName':'/var/run/mDNSResponder','SockPathMode':0o666,'SockType':'stream','SockPassive':True}})
    # launchd requires the real platform executable, never a helper as argv[0].
    # The loader emits wlan only on a successful live handoff.
    add('com.apple.wifid',['/usr/sbin/wifid'],_LimitLoadToDeviceTree='wlan')
    add('com.redwood.ip60',['/redwood/bin/goldnet','ip'])
    for label,(binary,ports) in APPS66.items():
        add(label,[binary],ports,RunAtLoad=False,UserName='mobile')
    for label,(binary,ports) in APPS67.items():
        add(label,[binary],ports,RunAtLoad=False,UserName='_securityd' if label=='com.apple.securityd' else 'mobile')
    sk=root/'etc/var.skel';s=sk.read_text()
    for mode,user,path in [('755',0,'preferences/SystemConfiguration'),('700',0,'db/dhcpclient'),('700',0,'db/dhcpclient/leases'),('700',0,'root/Library/Caches/com.apple.wifid'),('700',0,'tmp/com.apple.wifi.manager'),('700',501,'mobile/Library/Caches/com.apple.wifi')]:
        dest='/private/var/'+path
        if '\t'+dest+'\n' not in s:
            assert '\t'+dest.rsplit('/',1)[0]+'\n' in s,dest
            s+=f'd\t{mode}\t{user}\t{user}\t{dest}\n'
    for path in ['Library/Accounts','Library/AuthKit','Library/AppleMediaServices','Library/Caches/com.apple.AppStore','Library/Caches/com.apple.appstored','Library/Application Support/CloudDocs','Library/Photos','Library/Caches/com.apple.mobileslideshow','Containers/Shared/AppGroup','Documents','Downloads','Library/FileProvider','Library/Application Support/FileProvider','Library/WebKit','Library/Caches/com.apple.nsurlsessiond','Library/TCC','Media/DCIM/100APPLE','Media/PhotoData/Thumbnails','Media/PhotoData/Metadata']:
        dest='/private/var/mobile/'+path
        if '\t'+dest+'\n' not in s:
            assert '\t'+dest.rsplit('/',1)[0]+'\n' in s,dest
            s+=f'd\t700\t501\t501\t{dest}\n'
    assert len(s)<16384
    sk.write_text(s)
if __name__=='__main__':stage(Path(sys.argv[1]))

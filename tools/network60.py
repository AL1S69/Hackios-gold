"""Stage a small iOS network service set on the auxiliary volume only."""
import plistlib,sys
from pathlib import Path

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
        with (jobs/(label+'.plist')).open('xb') as fp:plistlib.dump(q,fp,fmt=plistlib.FMT_BINARY)
        active.update({p:label for p in ports})
    add('com.apple.configd',['/usr/libexec/configd','-d'],[
        'com.apple.SystemConfiguration.configd','com.apple.network.IPConfiguration',
        'com.apple.SystemConfiguration.DNSConfiguration','com.apple.SystemConfiguration.NetworkInformation',
        'com.apple.SystemConfiguration.IPMonitorControl','com.apple.SystemConfiguration.SCPreferencesObserver'])
    add('com.apple.mDNSResponderHelper',['/usr/sbin/mDNSResponderHelper'],['com.apple.mDNSResponder_Helper'],RunAtLoad=False)
    add('com.apple.mDNSResponder',['/usr/sbin/mDNSResponder'],['com.apple.dnssd.service','com.apple.mDNSResponder.control'],
        Sockets={'Listeners':{'SockPathName':'/var/run/mDNSResponder','SockPathMode':0o666,'SockType':'stream'}})
    # Do not reserve com.apple.wifi.manager at boot. Wait for the radio and
    # exec the system daemon under this job only after the STA responds.
    add('com.apple.wifid',['/redwood/bin/goldnet','wifid'])
    add('com.redwood.ip60',['/redwood/bin/goldnet','ip'])
    sk=root/'etc/var.skel';s=sk.read_text()
    for mode,user,path in [('755',0,'preferences/SystemConfiguration'),('700',0,'db/dhcpclient'),('700',0,'db/dhcpclient/leases'),('700',0,'root/Library/Caches/com.apple.wifid'),('700',0,'tmp/com.apple.wifi.manager'),('700',501,'mobile/Library/Caches/com.apple.wifi')]:
        dest='/private/var/'+path
        if '\t'+dest+'\n' not in s:
            assert '\t'+dest.rsplit('/',1)[0]+'\n' in s,dest
            s+=f'd\t{mode}\t{user}\t{user}\t{dest}\n'
    assert len(s)<16384
    sk.write_text(s)
if __name__=='__main__':stage(Path(sys.argv[1]))

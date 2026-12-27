from pathlib import Path
import sys,difflib
W=Path(__file__).resolve().parent
def patch(n,mods):
 p=Path(n);old=s=(W/n).read_text()
 if p.exists():assert p.read_text()==s
 for a,b in mods:
  assert s.count(a)==1,a
  s=s.replace(a,b)
 p.write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
patch('gpu19.h',[('identified=sh==5 && (tiler&1) && (l2&1) && (as&1) && (js&3)==3 && mmu!=~0u && mmu;', '''identified=id==0x90930010 && sh==5 && tiler==1 && l2==1 && as==255 && js==7 && mmu==0x2830;
                    if(identified && g19_ready(way) && g18_rail_ok() && !(rd32(G16_CFG)&1)) {
                        out("\\nG23 handoff G57 to XNU; domains retained\\n");plog_flush();return 23;
                    }''')])
patch('mtkloader.c', [('GOLD19b-SDF SD->RAM','GOLD23-SDF SD->RAM'),('if (sampled && g17_probe("after SD")','int gold23_gpu=0;\n    if (sampled && g17_probe("after SD")'),('out(result ? "G19 restored; softpipe\\n" : "G19 skipped or unavailable; softpipe\\n");','gold23_gpu=(result==23);'),('memcpy(ba->commandLine, XNU_BOOT_ARGS, sizeof(XNU_BOOT_ARGS));',r'''memcpy(ba->commandLine, XNU_BOOT_ARGS, sizeof(XNU_BOOT_ARGS));
    if(gold23_gpu){
        for(unsigned k=0;k+8<sizeof(XNU_BOOT_ARGS);k++) {
            unsigned j=0;while(j<8 && ba->commandLine[k+j]==" mali=00"[j])j++;
            if(j==8){ba->commandLine[k+6]='2';ba->commandLine[k+7]='3';break;}
        }
    }'''),('GOLD19b elapsed s:', 'GOLD23 elapsed s:')])
patch('inject.c',[('\t\topengl_es();\n\t\twindow_server_fixes();',r'''        /* Defaults are software until the independent process has exited,
         * the kernel has seen both retired slots and the pixels match. */
        unsigned gate=0;
        if(strstr(arguments," mali=23 ")) {
            for(unsigned i=0;i<80;i++) {
                size_t len=sizeof(gate);
                if(sysctlbyname("kern.redwood.gold23_gate",&gate,&len,NULL,0)||len!=sizeof(gate)){gate=0;break;}
                if(gate)break;
                usleep(50000);
            }
        }
        if(gate==1) {
            unsetenv("LIBGL_ALWAYS_SOFTWARE");unsetenv("GALLIUM_DRIVER");setenv("OSMESA_SOFTWARE","0",1);
        } else {
            setenv("OSMESA_SOFTWARE","1",1);setenv("LIBGL_ALWAYS_SOFTWARE","1",1);setenv("GALLIUM_DRIVER","softpipe",1);
        }
        gold_note("G23 compositor gate=%u request=%s",gate,gate==1?"Panfrost":"softpipe");
        opengl_es();
        window_server_fixes();''')])
s=(W/'gl_test.c').read_text();s=s[:s.index('\tservice = IOServiceGetMatchingService(0, IOServiceMatching("RedwoodGPU"))',s.index('main(int argc'))]+'\treturn 0;\n}\n'
s=s.replace('context = OSMesaCreateContextAttribs(attributes, NULL);',r'''unsigned stage=0;
    for(unsigned i=0;i<50;i++) {
        size_t len=sizeof(stage);
        if(!sysctlbyname("kern.redwood.mali",&stage,&len,NULL,0) && stage==6)break;
        usleep(50000);
    }
    if(stage!=6)return 1;
    unsetenv("LIBGL_ALWAYS_SOFTWARE");unsetenv("GALLIUM_DRIVER");setenv("OSMESA_SOFTWARE","0",1);
    context = OSMesaCreateContextAttribs(attributes, NULL);''')
s=s.replace('read = now_ms();','unsigned gold_error=glGetError();\n\tread = now_ms();')
i=s.index('\t\tsysctlbyname("kern.redwood.mali_gl"');j=s.index('\n\t}',i)
s=s[:i]+r'''        char line[196];
        unsigned coverage=(unsigned)((uint64_t)coloured*100/(width*height));
        const uint8_t *bg=drawn+4*(2*width+2);
        const uint8_t *left=drawn+4*((height*22/100)*width+width*15/100);
        const uint8_t *right=drawn+4*((height*22/100)*width+width*85/100);
        const uint8_t *top=drawn+4*((height*80/100)*width+width/2);
        int pass=renderer && strstr(renderer,"G57") && !gold_error && !glGetError() && coverage>=24 && coverage<=28 &&
            bg[0]>=24 && bg[0]<=27 && bg[1]>=24 && bg[1]<=27 && bg[2]>=49 && bg[2]<=53 && bg[3]==255 &&
            m[0]>40 && m[1]>40 && m[2]>60 && m[3]==255 && left[0]>185 && right[1]>185 && top[2]>185;
        snprintf(line,sizeof(line),"G23 triangle renderer=%.72s coverage=%u center=%x GLerr=%x pass=%d",renderer?renderer:"?",coverage,middle,gold_error,pass);
        sysctlbyname("kern.redwood.host_keep",NULL,NULL,line,strlen(line));
        if(pass){
            said=1026;middle=0x47323350;
            sysctlbyname("kern.redwood.mali_gl_middle",NULL,NULL,&middle,sizeof(middle));
            sysctlbyname("kern.redwood.mali_gl",NULL,NULL,&said,sizeof(said));
        }'''+s[j:]
Path('gl_test.c').write_text(s)
p=Path('root/etc/rc.jobs');assert p.read_text()==(W/'rc.jobs').read_text();p.write_text('/redwood/bin/gl_test 0 128 128 &\n'+p.read_text())

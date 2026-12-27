from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
def save(n,s):
 old=(W/n).read_text();assert s!=old
 Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
s=(W/'gl_test.c').read_text();s=s.replace('context = OSMesaCreateContextAttribs(attributes, NULL);','setenv("PAN_MESA_DEBUG","linear,noafbc,nocrc",1);\n    context = OSMesaCreateContextAttribs(attributes, NULL);')
a='glClearColor(0.1f, 0.1f, 0.2f, 1.0f);';i=s.index('main(int argc');assert s[i:].count(a)==1
s=s[:i]+s[i:].replace(a,'''uint32_t clear[4]={0},probe[4]={0};char record[180];
    glClearColor(1.0f,0.0f,1.0f,1.0f);glClear(GL_COLOR_BUFFER_BIT);glFinish();
    glReadPixels(0,0,2,2,GL_RGBA,GL_UNSIGNED_BYTE,clear);
    unsigned clear_error=glGetError();
    snprintf(record,sizeof(record),"G24 linear clear=%x expected=ffff00ff err=%x",clear[0],clear_error);
    sysctlbyname("kern.redwood.host_keep",NULL,NULL,record,strlen(record));
    '''+a)
s=s.replace('unsigned gold_error=glGetError();','''unsigned gold_error=glGetError();
    glFinish();glReadPixels(width/2,height/2,2,2,GL_RGBA,GL_UNSIGNED_BYTE,probe);
    unsigned sample_error=glGetError();''')
i=s.index('        int pass=renderer');j=s.index('        sysctlbyname("kern.redwood.host_keep"',i)
s=s[:i]+'''        /* Reject uniform or stale buffers, not alternate edge coverage, Y flips or channel order. */
        unsigned red=0,green=0,blue=0,opaque=0;
        for(int k=0;k<width*height;k++){
            const uint8_t *q=drawn+4*k;
            if(q[3]<240)continue;
            opaque++;red+=q[0]>q[1]+30 && q[0]>q[2]+30;
            green+=q[1]>q[0]+30 && q[1]>q[2]+30;blue+=q[2]>q[0]+30 && q[2]>q[1]+30;
        }
        unsigned minimum=width*height/200;
        int pass=renderer && strstr(renderer,"G57") && !gold_error && !sample_error && coverage>=5 && coverage<=90 &&
            opaque>=(unsigned)(width*height*3/4) && red>minimum && green>minimum && blue>minimum && middle!=0;
        snprintf(line,sizeof(line),"G24 triangle %.48s coverage=%u center=%x small=%x bg=%x rgb=%u/%u/%u err=%x/%x pass=%d",renderer?renderer:"?",coverage,middle,probe[0],bg[0],red,green,blue,gold_error,sample_error,pass);
'''+s[j:];s=s.replace('said=1026;middle=0x47323350;','said=1000+coverage;')
s=s.replace('const uint8_t *left=drawn','const uint8_t *left=drawn');s=s[:s.index('        const uint8_t *left=drawn')]+s[s.index('        /* Reject uniform'):]
save('gl_test.c',s)
s=(W/'inject.c').read_text();s=s.replace('if(gate==1) {','if(gate==1) {\n            setenv("PAN_MESA_DEBUG","linear,noafbc,nocrc",1);').replace('G23 compositor gate=', 'G24 compositor gate=');assert 'linear,noafbc,nocrc' in s
save('inject.c',s)
s=(W/'mtkloader.c').read_text();assert Path('mtkloader.c').read_text()==s
save('mtkloader.c',s.replace('GOLD23','GOLD24'))

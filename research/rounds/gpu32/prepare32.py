from pathlib import Path
import sys,difflib
W=Path(__file__).resolve().parent
for f in ['pan_jm.c','gl_test.c','mtkloader.c','inject.c']:
 p=Path(f);old=s=p.read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if f=='pan_jm.c':
  sub('static unsigned gold_seq;', '''static unsigned gold_seq;
static unsigned gold32_mode(void) {
   const char *p=getenv("GOLD32_MODE");
   return p && p[0]>='0' && p[0]<='3' && !p[1] ? (unsigned)(p[0]-'0') : 0;
}''')
  sub('      tiler.fb_width = batch->key.width;', '''      /* A/B the upstream dispersed four-level hierarchy vs all supported levels. */
      if ((gold32_mode()&1) && max_levels==8 && MAX2(batch->key.width,batch->key.height)<=2048)
         tiler.hierarchy_mask=0xaa;
      tiler.fb_width = batch->key.width;''')
  sub('cfg.allow_forward_pixel_to_be_killed = !fs->info.writes_global;', '''cfg.allow_forward_pixel_to_be_killed = !fs->info.writes_global;
         if (gold32_mode()&2) {
            cfg.allow_forward_pixel_to_kill=false;
            cfg.allow_forward_pixel_to_be_killed=false;
         }''')
  sub('cfg.overdraw_alpha1 = panfrost_overdraw_alpha(ctx, 1);','''cfg.overdraw_alpha1 = panfrost_overdraw_alpha(ctx, 1);
         if(gold32_mode()&2)cfg.overdraw_alpha0=cfg.overdraw_alpha1=false;''')
  sub('gold_seq++<75','gold_seq++<110')
  sub('const uint32_t *j=tiler.cpu;g27_vertex=j;char l[192];','''const uint32_t *j=tiler.cpu;g27_vertex=j;char l[192];
      snprintf(l,sizeof(l),"G32 mode=%u instance=%x packet=%x heapmask=%x VSres=%x FAU=%x",gold32_mode(),j[12],j[34],g27_ctx?g27_ctx[2]:0,j[72],j[78]);gold_log(l);''')
 elif f=='mtkloader.c':s=s.replace('GOLD31','GOLD32')
 elif f=='inject.c':
  sub('if(gate==1) {','''unsigned g32=0;
        if(gate==1){size_t size32=sizeof(g32);if(sysctlbyname("kern.redwood.gold32_mode",&g32,&size32,NULL,0)||size32!=sizeof(g32)||g32>3)gate=2;}
        if(gate==1) {
            char mode32[2]={(char)('0'+g32),0};if(setenv("GOLD32_MODE",mode32,1))gate=2;
        }
        gold_note("G32 desktop mode=%u gate=%u",g32,gate);
        if(gate==1) {''')
 elif f=='gl_test.c':
  a=s.index('    glClearColor(0.1f',s.index('unsigned rgb_vbo='));b=s.index('\treturn 0;\n}',a)
  s=s[:a]+r'''    if(width!=128||height!=128)return 1;
    static uint8_t rgb[128*128*4];
    const char *renderer=(const char*)glGetString(GL_RENDERER);
    if(!renderer||!strstr(renderer,"G57")){note25("G32 no hardware screen");return 1;}
    glVertexAttribPointer(0,2,GL_FLOAT,0,20,NULL);glVertexAttribPointer(1,3,GL_FLOAT,0,20,(void*)(uintptr_t)8);
    glEnableVertexAttribArray(0);glEnableVertexAttribArray(1);
    for(unsigned mode=0;mode<4;mode++){
        char option[2]={(char)('0'+mode),0};if(setenv("GOLD32_MODE",option,1))break;
        int goodframes=0;uint32_t center=0,percent=0;
        for(unsigned frame=0;frame<2;frame++){
            glClearColor(frame?0.2f:0.1f,0.1f,frame?0.1f:0.2f,1.0f);
            glClear(GL_COLOR_BUFFER_BIT);glDrawArrays(GL_TRIANGLES,0,3);glFinish();
            memset(rgb,0x55,sizeof(rgb));glReadPixels(0,0,128,128,GL_RGBA,GL_UNSIGNED_BYTE,rgb);
            unsigned err=glGetError(),covered=0,red=0,green=0,blue=0;
            for(unsigned i=0;i<16384;i++){
                const uint8_t *q=rgb+4*i;if(q[3]!=255)continue;
                covered+=q[0]>60||q[1]>60||q[2]>60;
                red+=q[0]>q[1]+30&&q[0]>q[2]+30;green+=q[1]>q[0]+30&&q[1]>q[2]+30;blue+=q[2]>q[0]+30&&q[2]>q[1]+30;
            }
            percent=100*covered/16384;memcpy(&center,rgb+4*8256,4);
            int bg=rgb[3]==255 && rgb[1]>=24 && rgb[1]<=28 && (frame?rgb[0]>rgb[2]+20:rgb[2]>rgb[0]+20);
            int pass=!err&&bg&&percent>=20&&percent<=32&&red>100&&green>100&&blue>100&&center!=0;
            snprintf(record,sizeof(record),"G32 mode=%u frame=%u coverage=%u rgb=%u/%u/%u bg=%d center=%x err=%x pass=%d",mode,frame,percent,red,green,blue,bg,center,err,pass);note25(record);
            if(!pass)break;
            goodframes++;
        }
        if(goodframes==2){
            unsigned result=1000+percent;
            if(!sysctlbyname("kern.redwood.gold32_mode",NULL,NULL,&mode,sizeof(mode)) &&
               !sysctlbyname("kern.redwood.mali_gl_middle",NULL,NULL,&center,sizeof(center)) &&
               !sysctlbyname("kern.redwood.mali_gl",NULL,NULL,&result,sizeof(result))){note25("G32 RGB verified twice");return 0;}
            note25("G32 publish failed");return 1;
        }
    }
    setenv("GOLD32_MODE","0",1);compute27();probe31();glFinish();
    note25("G32 no valid RGB; software fallback");
'''+s[b:]
 assert s!=old;p.write_text(s);(W/(f+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY=None

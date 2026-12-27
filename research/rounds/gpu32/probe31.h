/* Observe coverage, fragment side effects and RGBA8 independently. */
extern void glGenQueries(int,unsigned *);
extern void glBeginQuery(unsigned,unsigned);
extern void glEndQuery(unsigned);
extern void glGetQueryObjectuiv(unsigned,unsigned,unsigned *);
extern void glGetIntegerv(unsigned,int *);
extern void glColorMask(unsigned char,unsigned char,unsigned char,unsigned char);
extern void glDrawBuffers(int,const unsigned *);
extern void glGetShaderInfoLog(unsigned,int,int *,char *);
extern void glGetProgramInfoLog(unsigned,int,int *,char *);
static void probe31(void){
    char msg[183];int maxssbo=0;
    const char *r=(const char*)glGetString(GL_RENDERER);
    if(!r||!strstr(r,"G57"))return;
    unsigned prev=glGetError();glGetIntegerv(0x90da,&maxssbo); /* MAX_FRAGMENT_SHADER_STORAGE_BLOCKS */
    unsigned caperr=glGetError();
    snprintf(msg,sizeof(msg),"G31 start fragSSBO=%d err=%x/%x",maxssbo,prev,caperr);note25(msg);
    glDisableVertexAttribArray(0);glDisableVertexAttribArray(1);glBindBuffer(ARRAY25,0);
    glViewport(0,0,128,128);glDisable(0x0b44);glDisable(0x0b71);glDisable(0x0b90);glDisable(SCISSOR25);glDisable(GL_BLEND);glDisable(0x8c89);
    glColorMask(1,1,1,1);unsigned draw=GL_COLOR_ATTACHMENT0;glDrawBuffers(1,&draw);
    const char *vs="#version 310 es\nvoid main(){int i=gl_VertexID;vec2 p=vec2(float(i&1),float((i>>1)&1));gl_Position=vec4(p*2.0-1.0,0.0,1.0);}";
    const char *plain="#version 310 es\nprecision highp float; layout(location=0) out vec4 c;void main(){c=vec4(0.,1.,0.,1.);}";
    const char *atomic="#version 310 es\nprecision highp float;precision highp int;layout(location=0) out vec4 c;layout(std430,binding=0) buffer Log {uint lo;uint hits;uint hi;};void main(){atomicAdd(hits,1u);c=vec4(0.,1.,0.,1.);}";
    for(unsigned mode=0;mode<3;mode++){
        int side=mode!=0,query=mode!=1;
        if(side && (maxssbo<1||caperr))continue;
        const char *fs=side?atomic:plain;int ok=0;
        unsigned p=glCreateProgram(),v=glCreateShader(GL_VERTEX_SHADER),f=glCreateShader(GL_FRAGMENT_SHADER);
        glShaderSource(v,1,&vs,NULL);glCompileShader(v);glShaderSource(f,1,&fs,NULL);glCompileShader(f);
        glAttachShader(p,v);glAttachShader(p,f);glLinkProgram(p);glGetProgramiv(p,GL_LINK_STATUS,&ok);
        if(!ok){char why[110]={0};glGetProgramInfoLog(p,109,NULL,why);snprintf(msg,sizeof(msg),"G31 link mode=%u %s",mode,why);note25(msg);continue;}
        glUseProgram(p);unsigned bo=0,q=0,available=0,result=99;uint32_t words[4]={0x47505531,0,0x47505532,0};int mapped=0;
        if(side){glGenBuffers(1,&bo);glBindBuffer(0x90d2,bo);glBufferData(0x90d2,sizeof(words),words,0x88e8);glBindBufferBase(0x90d2,0,bo);}
        glClearColor(1,0,0,1);glClear(GL_COLOR_BUFFER_BIT);
        if(query){glGenQueries(1,&q);glBeginQuery(0x8c2f,q);}
        glDrawArrays(GL_TRIANGLE_STRIP,0,4);
        if(query)glEndQuery(0x8c2f);
        if(side)glMemoryBarrier(0x2200);
        glFinish();unsigned drawerr=glGetError();
        if(query){for(unsigned i=0;i<30&&!available;i++){glGetQueryObjectuiv(q,0x8867,&available);if(!available)usleep(1000);}if(available)glGetQueryObjectuiv(q,0x8866,&result);}
        unsigned qerr=glGetError();
        if(side){void *a=glMapBufferRange(0x90d2,0,sizeof(words),1);if(a){memcpy(words,a,sizeof(words));mapped=glUnmapBuffer(0x90d2);}}
        static uint32_t pixels[128*128];memset(pixels,0x55,sizeof(pixels));glReadPixels(0,0,128,128,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
        unsigned green=0,red=0;for(unsigned i=0;i<16384;i++){green+=pixels[i]==0xff00ff00;red+=pixels[i]==0xff0000ff;}
        snprintf(msg,sizeof(msg),"G31 mode=%u query=%u avail=%u hits=%u map=%d guards=%d green=%u red=%u err=%x/%x/%x",mode,result,available,words[1],mapped,words[0]==0x47505531&&words[2]==0x47505532,green,red,drawerr,qerr,glGetError());note25(msg);
    }
}

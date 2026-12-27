extern void glGenBuffers(int,unsigned *);
extern void glBindBuffer(unsigned,unsigned);
extern void glBufferData(unsigned,intptr_t,const void *,unsigned);
extern void glScissor(int,int,int,int);
#define ARRAY25 0x8892
#define SCISSOR25 0x0c11
static void note25(const char *s){sysctlbyname("kern.redwood.host_keep",NULL,NULL,(void*)s,strlen(s));}
static void geometry25(int w,int h,const float *corners){
    if(w!=128||h!=128){note25("G25 unexpected dimensions");return;}
    static uint32_t pixels[128*128];char line[180];
    glEnable(SCISSOR25);
    for(unsigned i=0;i<4;i++){
        glScissor((i&1)*64,(i>>1)*64,64,64);
        glClearColor(i==0||i==3,i==1||i==3,i==2||i==3,1);glClear(GL_COLOR_BUFFER_BIT);
    }
    glDisable(SCISSOR25);glFinish();glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
    const uint32_t colors[]={0xff0000ff,0xff00ff00,0xffff0000,0xffffffff};unsigned match=0;
    for(unsigned k=0;k<16384;k++)match+=pixels[k]==colors[(k/8192)*2+(k%128)/64];
    snprintf(line,sizeof(line),"G25 scissor match=%u/16384 error=%x",match,glGetError());note25(line);
    unsigned fixed=glCreateProgram();int linked=0;
    glAttachShader(fixed,shader(GL_VERTEX_SHADER,"attribute vec2 p; void main(){ gl_Position=vec4(p,0.,1.); }"));
    glAttachShader(fixed,shader(GL_FRAGMENT_SHADER,"precision mediump float; void main(){ gl_FragColor=vec4(0.,1.,0.,1.); }"));
    glBindAttribLocation(fixed,0,"p");glLinkProgram(fixed);glGetProgramiv(fixed,GL_LINK_STATUS,&linked);
    if(!linked){note25("G25 fixed shader link failed");return;}
    const float full[]={-1,-1,3,-1,-1,3};unsigned vbo=0;
    glGenBuffers(1,&vbo);glUseProgram(fixed);glEnableVertexAttribArray(0);
    for(int i=0;i<3;i++){
        glClearColor(0,0,0,1);glClear(GL_COLOR_BUFFER_BIT);
        if(!i)glVertexAttribPointer(0,2,GL_FLOAT,0,20,corners);
        else {
            glBindBuffer(ARRAY25,vbo);glBufferData(ARRAY25,i==1?60:24,i==1?corners:full,0x88e4);
            glVertexAttribPointer(0,2,GL_FLOAT,0,i==1?20:8,NULL);
        }
        glDrawArrays(GL_TRIANGLES,0,3);glFinish();memset(pixels,0x55,sizeof(pixels));
        glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,pixels);unsigned green=0,black=0;
        for(unsigned k=0;k<16384;k++){green+=pixels[k]==0xff00ff00;black+=pixels[k]==0xff000000;}
        snprintf(line,sizeof(line),"G25 fixed %s green=%u black=%u mid=%x err=%x",i==0?"client":i==1?"VBO":"full",green,black,pixels[8256],glGetError());note25(line);
    }
    glBindBuffer(ARRAY25,0);glDisableVertexAttribArray(0);
}

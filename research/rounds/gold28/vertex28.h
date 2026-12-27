/* No attributes, client arrays or vertex buffers. Compare vertex feedback
 * (Mesa can implement this via compute) against actual raster output. */
extern void glTransformFeedbackVaryings(unsigned,int,const char *const *,unsigned);
extern void glBeginTransformFeedback(unsigned);
extern void glEndTransformFeedback(void);
static void probe28(void){
    unsigned p=glCreateProgram(),bo=0; int linked=0; char line[170];
    const char *name="captured";
    const char *vs="#version 300 es\nflat out highp uint captured; void main(){int i=gl_VertexID;vec2 a=i==0?vec2(-1.,-1.):(i==1?vec2(3.,-1.):vec2(-1.,3.));gl_Position=vec4(a,0.,1.);captured=uint(i)+17u;}";
    const char *fs="#version 300 es\nprecision highp float;out vec4 color;void main(){color=vec4(0.,1.,0.,1.);}";
    glAttachShader(p,shader(GL_VERTEX_SHADER,vs));glAttachShader(p,shader(GL_FRAGMENT_SHADER,fs));
    glTransformFeedbackVaryings(p,1,&name,0x8c8c);glLinkProgram(p);glGetProgramiv(p,GL_LINK_STATUS,&linked);
    if(!linked){note25("G28 link failed");return;}
    glUseProgram(p);glDisableVertexAttribArray(0);glDisableVertexAttribArray(1);glBindBuffer(ARRAY25,0);
    glViewport(0,0,128,128);glDisable(0x0b44);glDisable(0x0b71);glDisable(SCISSOR25);glDisable(GL_BLEND);
    static uint32_t px[128*128];unsigned green=0;
    glClearColor(0,0,0,1);glClear(GL_COLOR_BUFFER_BIT);glDrawArrays(GL_TRIANGLES,0,3);glFinish();
    glReadPixels(0,0,128,128,GL_RGBA,GL_UNSIGNED_BYTE,px);
    for(unsigned i=0;i<128*128;i++)green+=px[i]==0xff00ff00;
    snprintf(line,sizeof(line),"G28 vertexID green=%u/16384 mid=%x err=%x",green,px[8256],glGetError());note25(line);
    uint32_t data[4]={0,0,0,0x476f6c64};glGenBuffers(1,&bo);glBindBuffer(0x8c8e,bo);glBufferData(0x8c8e,sizeof(data),data,0x88e8);glBindBufferBase(0x8c8e,0,bo);
    glEnable(0x8c89);glBeginTransformFeedback(GL_TRIANGLES);glDrawArrays(GL_TRIANGLES,0,3);glEndTransformFeedback();glDisable(0x8c89);glFinish();
    void *mapped=glMapBufferRange(0x8c8e,0,sizeof(data),1);int ok=0;
    if(mapped){memcpy(data,mapped,sizeof(data));ok=glUnmapBuffer(0x8c8e);}
    unsigned err=glGetError();ok=ok&&!err&&data[0]==17&&data[1]==18&&data[2]==19&&data[3]==0x476f6c64;
    snprintf(line,sizeof(line),"G28 feedback=%u,%u,%u guard=%x err=%x pass=%d",data[0],data[1],data[2],data[3],err,ok);note25(line);
}

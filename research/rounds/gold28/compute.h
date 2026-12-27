/* ES 3.1 SSBO test, after geometry: independent of interpolation and tiling. */
extern void glBindBufferBase(unsigned,unsigned,unsigned);
extern void glDispatchCompute(unsigned,unsigned,unsigned);
extern void glMemoryBarrier(unsigned);
extern void *glMapBufferRange(unsigned,intptr_t,intptr_t,unsigned);
extern unsigned char glUnmapBuffer(unsigned);
static void compute27(void){
 const char *version=(const char *)glGetString(GL_VERSION),*renderer=(const char*)glGetString(GL_RENDERER);
 char msg[177];snprintf(msg,sizeof(msg),"G27 compute context %.64s %.58s",version?version:"?",renderer?renderer:"?");note25(msg);
 if(!version||(!strstr(version,"ES 3.1")&&!strstr(version,"ES 3.2"))||!renderer||!strstr(renderer,"G57")){note25("G27 compute unavailable");return;}
 const char *source="#version 310 es\nlayout(local_size_x=4) in; layout(std430,binding=0) buffer B {uint x[];}; void main(){uint i=gl_LocalInvocationID.x+1u;x[i]=2u*x[i]+1u;}";
 unsigned cs=glCreateShader(0x91b9),prog=glCreateProgram(),bo=0;int ok=0;
 glShaderSource(cs,1,&source,NULL);glCompileShader(cs);glGetShaderiv(cs,GL_COMPILE_STATUS,&ok);
 if(!ok){note25("G27 compute compile failed");return;}
 glAttachShader(prog,cs);glLinkProgram(prog);glGetProgramiv(prog,GL_LINK_STATUS,&ok);
 if(!ok){note25("G27 compute link failed");return;}
 uint32_t input[6]={0x12345678,1,2,3,4,0xabcdef01},result[6]={0};
 glUseProgram(prog);glGenBuffers(1,&bo);glBindBuffer(0x90d2,bo);glBufferData(0x90d2,sizeof(input),input,0x88e8);glBindBufferBase(0x90d2,0,bo);
 if(glGetError()){note25("G27 compute buffer failed");return;}
 glDispatchCompute(1,1,1);glMemoryBarrier(0x2200);glFinish();
 void *ptr=glMapBufferRange(0x90d2,0,sizeof(result),1);int valid=0;
 if(ptr){memcpy(result,ptr,sizeof(result));valid=glUnmapBuffer(0x90d2);}
 unsigned err=glGetError();ok=valid&&!err&&result[0]==input[0]&&result[5]==input[5];
 for(unsigned i=1;i<=4;i++)if(result[i]!=2*i+1)ok=0;
 snprintf(msg,sizeof(msg),"G27 compute %u,%u,%u,%u map=%d err=%x pass=%d",result[1],result[2],result[3],result[4],valid,err,ok);note25(msg);
}

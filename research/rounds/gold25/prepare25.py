from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
def save(n,s):
 old=(W/n).read_text();assert s!=old
 Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
s=(W/'gl_test.c').read_text();s=s.replace('int\nmain(int argc','extern void glDisableVertexAttribArray(unsigned);\n#include "geometry.h"\nint\nmain(int argc');s=s.replace('context = OSMesaCreateContextAttribs(attributes, NULL);','setenv("GOLD25_TRACE","1",1);\n    context = OSMesaCreateContextAttribs(attributes, NULL);')
a='glClearColor(0.1f, 0.1f, 0.2f, 1.0f);';i=s.index('main(int argc');assert s[i:].count(a)==1
s=s[:i]+s[i:].replace(a,'''geometry25(width,height,corners);
    glUseProgram(program);glViewport(0,0,width,height);
    unsigned rgb_vbo=0;glGenBuffers(1,&rgb_vbo);glBindBuffer(ARRAY25,rgb_vbo);
    glBufferData(ARRAY25,sizeof(corners),corners,0x88e4);
    '''+a)
s=s.replace('5 * sizeof(float), corners);','5 * sizeof(float), NULL);').replace('5 * sizeof(float), corners + 2);','5 * sizeof(float), (const void *)(uintptr_t)8);').replace('G24 triangle ','G25 triangle ').replace('G24 linear clear','G25 linear clear');assert 'geometry25(' in s and 'corners + 2' not in s
save('gl_test.c',s)
s=(W/'inject.c').read_text().replace('G24 compositor gate=','G25 compositor gate=');save('inject.c',s)
s=(W/'mtkloader.c').read_text();assert Path('mtkloader.c').read_text()==s
save('mtkloader.c',s.replace('GOLD24','GOLD25'))

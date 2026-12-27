from pathlib import Path
import difflib
W=Path(__file__).resolve().parent;p=Path('MiniIOMobileFramebuffer.cpp');s=p.read_text();old=(W/p.name).read_text();base=(W.parent/'gold35'/p.name).read_text()
def sub(a,b):
 global s
 assert s.count(a)==1,a;s=s.replace(a,b)
a='static inline uint32_t\nblend(';b='static int64_t' if False else 'static inline int64_t\nsample_at';s=s[:s.index(a)]+base[base.index(a):base.index(b)]+s[s.index(b):]
sub('mixed[c] = (a==b) ? a : blend(a, b, weight);','mixed[c] = blend(a, b, weight);')
sub('uint32_t b = from[c + (w != 0)];\n                out[i] = (a==b) ? a : blend(a,b,w);','out[i] = blend(a, from[c + (w != 0)], w);')
sub('static TUNABLE(uint32_t, gFilter,','static TUNABLE(uint32_t, gGoldDirty, "gold_dirty", 0);\nstatic TUNABLE(uint32_t, gFilter,')
sub('uint32_t g38Short, g38Long, g38Slow, g38Idle;', '''uint32_t g38Short, g38Long, g38Slow, g38Idle;
    uint32_t *shadow38;
    uint8_t changed38[1624];
    bool valid38, single38;
    unsigned reused38, tested38;''')
sub('fDiff = gDiff != 0;', '''fDiff = gDiff != 0;
    shadow38=NULL; valid38=false;single38=false;
    g38Short=g38Long=g38Slow=g38Idle=reused38=tested38=0;
    if(gGoldDirty==1 && fWidth==750 && fHeight==1624 && fPanelWidth==1080 && fPanelHeight==2400 && !fDiff && !gFlipOn){
        shadow38=IONew(uint32_t,750*1624);
        redwood_host_keep_add("G38 source shadow=%u",shadow38?1u:0u);
    }''')
sub('bool            filter, unscaled;', 'bool            filter, unscaled;\n    const uint8_t *changes;')
sub('if (weight == 0 || row + 1 >= (uint32_t) sh) {', '''if(job->changes && !job->changes[row] && (weight==0 || row+1>=(uint32_t)sh || !job->changes[row+1]))continue;
            if (weight == 0 || row + 1 >= (uint32_t) sh) {''')
sub('job.filter = filter;', '''job.filter = filter;
    job.changes=NULL;
    /* Xaga source-row skip, single buffer only. Snapshot before dispatch: the
     * presenter alone mutates it and every worker reads the same complete copy. */
    if(single38 && filter && sw==750 && sh==1624 && !sx && !sy && !dx && !dy && dw==750 && dh==1624 &&
       job.stride>=3000 && s->info.width==750 && s->info.height==1624 && cx0==0 && cx1==1080 && py0==0 && py1==2400){
        unsigned same=0;
        for(unsigned i=0;i<1624;i++){
            const uint8_t *row=job.pixels+(size_t)i*job.stride;
            uint32_t *save=shadow38+i*750;
            bool skip=valid38 && !memcmp(row,save,3000);
            changed38[i]=!skip;
            if(skip)same++;else memcpy(save,row,3000);
        }
        reused38+=same;tested38+=1624;
        job.changes=changed38;job.pixels=(const uint8_t*)shadow38;job.stride=3000;valid38=true;
    }else valid38=false;''')
sub('bool goldEmpty = true;', '''single38=shadow38 && !fFlip && surfaces[0] && swapWord(swap,SWAP_SURFACE(0)) && surfaces[0]->info.bytesPerElement==4 && surfaces[0]->info.planeCount==0;
    for(unsigned i=1;i<SWAP_LAYERS;i++)if(swapWord(swap,SWAP_SURFACE(i)))single38=false;
    if(!single38 || __atomic_load_n(&goldBlank,__ATOMIC_SEQ_CST) || !(fSwapsShown%90))valid38=false;
    bool goldEmpty = true;''')
sub('g38Short=g38Long=g38Slow=g38Idle=0;', '''if(tested38 && g34reports<100)redwood_host_keep_add("G38 unchanged rows=%u/%u",reused38,tested38);
        reused38=tested38=0;
        g38Short=g38Long=g38Slow=g38Idle=0;''')
p.write_text(s);(W/(p.name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))

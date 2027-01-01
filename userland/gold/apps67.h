/* No process arguments, file contents, account names or credential queries.
 * Only report lifecycle changes for this fixed list. Visibility is best-effort. */
#include <dlfcn.h>
#include <pthread.h>
#include <sys/event.h>
static void *watch67(void *unused){
    (void)unused;
    int (*list)(void*,int)=dlsym(RTLD_DEFAULT,"proc_listallpids");
    int (*name)(int,void*,uint32_t)=dlsym(RTLD_DEFAULT,"proc_name");
    static const char *const apps[]={"MobileSlideShow","Files","AppStore","assetsd","fileproviderd","accountsd","appstored","akd","amsaccountsd","storekitd","securityd","appleaccountd","nebulad","photoanalysisd","filecoordinationd","MobileSafari","Sileo","tccd","bird","cloudd","appstorecomponentsd"};
    enum {total=sizeof(apps)/sizeof(apps[0])};
    int old[total]={0},pids[512],queue=kqueue(),events=0;
    note("G67 monitor list=%d name=%d kq=%d",!!list,!!name,queue>=0);
    if(!list||!name){if(queue>=0)close(queue);return NULL;}
    for(unsigned tick=0;tick<800 && events<90;tick++){
        int current[total]={0},n=list(pids,sizeof(pids));
        if(n<=0||n>=512){if(!tick)note("G67 monitor unavailable n=%d errno=%d",n,errno);sleep(2);continue;}
        for(int i=0;i<n;i++){
            char buf[80]={0};if(pids[i]<=0||name(pids[i],buf,sizeof buf)<=0)continue;
            for(int j=0;j<total;j++)if(!strcmp(buf,apps[j])){current[j]=pids[i];break;}
        }
        for(int j=0;j<total;j++)if(old[j]!=current[j]){
            int rc=0;
            if(queue>=0&&current[j]){
                struct kevent change;EV_SET(&change,current[j],EVFILT_PROC,EV_ADD|EV_ONESHOT,NOTE_EXIT,0,(void*)(uintptr_t)(j+1));
                if(kevent(queue,&change,1,NULL,0,NULL)<0)rc=errno;
            }
            note("G67 process %s old=%d now=%d watch=%d",apps[j],old[j],current[j],rc);events++;old[j]=current[j];
        }
        if(queue>=0){
            struct kevent ev[8];struct timespec ts={1,0};int got=kevent(queue,NULL,0,ev,8,&ts);
            if(got<0){close(queue);queue=-1;sleep(1);continue;}
            for(int i=0;i<got;i++){
                unsigned k=(unsigned)(uintptr_t)ev[i].udata;
                if(k&&k<=total&&(ev[i].fflags&NOTE_EXIT)){note("G67 exit %s pid=%u",apps[k-1],(unsigned)ev[i].ident);events++;}
            }
        }else sleep(1);
    }
    if(queue>=0)close(queue);return NULL;
}

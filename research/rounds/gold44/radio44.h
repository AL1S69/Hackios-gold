/* Inspect only matching OS daemons. A launch is not proof of a functioning controller. */
extern int proc_listpids(uint32_t,uint32_t,void*,int);
extern int proc_name(int,void*,uint32_t);
static void radio44(int elapsed){
  int pids[768]={0},seen=0;char buf[80];int ids[4]={0};
  const char *const names[]={"configd","wifid","bluetoothd","mediaserverd"};
  int bytes=proc_listpids(1,0,pids,sizeof(pids));
  if(bytes>0 && (unsigned)bytes<=sizeof(pids))for(int i=0;i<bytes/(int)sizeof(int);i++){
    if(pids[i]<1)continue;
    memset(buf,0,sizeof(buf));if(proc_name(pids[i],buf,sizeof(buf)-1)<=0)continue;
    seen++;for(int j=0;j<4;j++)if(!strcmp(buf,names[j]))ids[j]=pids[i];
  }
  note("G44 jobs +%d visible=%d configd=%d wifid=%d bluetoothd=%d media=%d",elapsed,seen,ids[0],ids[1],ids[2],ids[3]);
}

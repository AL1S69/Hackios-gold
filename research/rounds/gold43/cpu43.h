#include <mach/processor_info.h>
#include <mach/host_info.h>
/* Sample Mach counters, not a boot-argument or a count of device-tree nodes. */
static void cpu43(mach_port_t h,int t){
 static uint32_t prev[8][CPU_STATE_MAX];static unsigned nprev;
 natural_t count=0; processor_info_array_t data=NULL;mach_msg_type_number_t words=0;
 int online=val("hw.activecpu"),total=val("hw.ncpu"),physical=val("hw.physicalcpu");
 kern_return_t rc=host_processor_info(h,PROCESSOR_CPU_LOAD_INFO,&count,&data,&words);
 int pct[8]={-1,-1,-1,-1,-1,-1,-1,-1};unsigned mask=0;
 if(rc==KERN_SUCCESS && data && count && count<=8 && words>=count*PROCESSOR_CPU_LOAD_INFO_COUNT){
  processor_cpu_load_info_t v=(processor_cpu_load_info_t)data;
  for(unsigned i=0;i<count;i++){
   uint64_t sum=0,idle=0;
   for(unsigned j=0;j<CPU_STATE_MAX;j++){
    uint32_t cur=(uint32_t)v[i].cpu_ticks[j];uint32_t dt=cur-prev[i][j];prev[i][j]=cur;
    sum+=dt;if(j==CPU_STATE_IDLE)idle=dt;
   }
   if(sum && nprev==count){pct[i]=(int)(((sum-idle)*100+sum/2)/sum);mask|=1u<<i;}
  }
  nprev=count;
 }else nprev=0;
 if(data && words)vm_deallocate(mach_task_self(),(vm_address_t)data,(vm_size_t)words*sizeof(integer_t));
 note("G43 CPU +%d active=%d ncpu=%d physical=%d mach=%u rc=%d ticks=%x busy_pct=%d,%d,%d,%d,%d,%d,%d,%d",t,online,total,physical,count,rc,mask,pct[0],pct[1],pct[2],pct[3],pct[4],pct[5],pct[6],pct[7]);
}

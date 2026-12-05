/* Appended to a copy of the tree's adapter test host. The fixture clock
 * is virtual; timing uses direct syscalls. */
#include <sys/syscall.h>
#include <unistd.h>
static uint64_t real_ns(clockid_t which) {
  struct timespec ts;assert(syscall(SYS_clock_gettime,which,&ts)==0);
  return (uint64_t)ts.tv_sec*1000000000ULL+ts.tv_nsec;
}
static void bench_boot(unsigned n,unsigned k,unsigned flag) {
  char cap[16];snprintf(cap,sizeof cap,"%u",k);
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE",flag?"1":"0",1);
  setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN","1",1);
  vclock_ns=9000000000ULL;boot("32",cap,"0");
  memset(cleanup_count,0,sizeof cleanup_count);
  carrier=EBAR_DL_CARRIER_SAMECELL_FALLBACK;sc_rc=0;
  for(unsigned i=0;i<n;i++){ue_add(i,11+i);source_du[i]=77+i;}
}
static void prepare_case(unsigned n,unsigned flag,unsigned kind) {
  bench_boot(n,kind==4?n-1:n,flag);uint64_t t=vclock_ns;
  for(unsigned i=0;i<n;i++) {
    uint64_t d=(i==0||kind==1)?400:(kind==4?1600:1500);
    arm(i,t+d*XMS,1);source_pending(i);
    assert(rec(i) && rec(i)->phase==DL_ARMED);
  }
  assert(cell.count==n);vclock_ns=t+400*XMS;nr_ebar_dl_timer(7);
  for(unsigned i=0;i<(kind==1?n:1);i++) {
    assert(rec(i)->phase==DL_RUNNING);
    if(kind!=3)key_complete(i);
  }
  U(0)->ebar_samecell.operation=99;U(0)->ebar_samecell.phase=kind==3?1:4;
  vclock_ns=t+((kind==2||kind==3)?600:1201)*XMS;log_reset();
}
static void invoke_case(unsigned kind) {
  if(kind==2||kind==3) {
    f1ap_ue_context_mod_fail_t f={.result=kind==3?EBAR_MOD_LOCAL_REJECT:EBAR_MOD_REMOTE_FAILURE};
    f.ebar_exchange.operation=99;f.ebar_exchange.step=kind==3?1:3;
    nr_ebar_dl_modification_failed(U(0),&f);
  } else assert(nr_ebar_dl_timer(7));
}
static void validate_case(unsigned n,unsigned flag,unsigned kind) {
  unsigned failed=kind==1?n:1;
  assert(rec(0)->phase==DL_FAILED);
  assert(rec(0)->resource_held==(kind!=3));
  assert(!rec(0)->resource_released);
  assert(rec(0)->security_confirmed==(kind!=3));
  assert(cell.broken==(!flag||kind==4));
  assert(log_count("event=OBLIGATION_FAILED ")==failed);
  for(unsigned i=0;i<failed;i++)assert(cleanup_count[i]==1);
  for(unsigned i=failed;i<n;i++){assert(rec(i)->phase==DL_ARMED);assert(cleanup_count[i]==0);}
  invoke_case(kind);
  assert(log_count("event=OBLIGATION_FAILED ")==failed);
  for(unsigned i=0;i<failed;i++)assert(cleanup_count[i]==1);
}
static void snapshot(FILE *f,const char *scenario,unsigned step,const char *action) {
  unsigned failed=0,armed=0,held=0,confirmed=0,notified=0,cleaned=0;
  for(size_t i=0;i<cell.count;i++){failed+=cell.records[i].phase==DL_FAILED;armed+=cell.records[i].phase==DL_ARMED;held+=cell.records[i].resource_held;confirmed+=cell.records[i].security_confirmed;notified+=binds[i].terminal_reported;}
  for(unsigned i=0;i<NUE;i++)cleaned+=cleanup_count[i];
  fprintf(f,"%s,%u,%s,%zu,%u,%u,%u,%u,%u,%u,%u,%zu,%zu,%u\n",scenario,step,action,cell.count,failed,armed,held,confirmed,notified,cleaned,cell.broken,f1_identity_count,f1_identity_reserved,ebar_dl_inflight(&cell,vclock_ns));
}
static void retained_records(FILE *f) {
  bench_boot(34,2,1);
  for(unsigned i=0;i<32;i++) {
    uint64_t t=vclock_ns;arm(i,t+400*XMS,1);assert(rec(i)->phase==DL_ARMED);source_pending(i);
    vclock_ns=t+400*XMS;nr_ebar_dl_timer(7);key_complete(i);
    U(i)->ebar_samecell.operation=100+i;U(i)->ebar_samecell.phase=4;
    f1ap_ue_context_mod_fail_t fail={.result=EBAR_MOD_REMOTE_FAILURE};fail.ebar_exchange.operation=100+i;fail.ebar_exchange.step=3;
    nr_ebar_dl_modification_failed(U(i),&fail);assert(!cell.broken && rec(i)->resource_held);
    sc_release(i);assert(rec(i)->phase==DL_FAILED && rec(i)->resource_released);
    advance(1500*XMS);collect_completed(vclock_ns);
    assert(cell.count==i+1);snapshot(f,"failed_records",i+1,"matched_late_retirement");
  }
  log_reset();ps_ready(32);cmd(0,U(32)->rrc_ue_id,0,0,0,0);
  assert(cell.count==32 && !for_ue(U(32)));assert(log_has("PREPARE_REJECTED"));
  snapshot(f,"failed_records",33,"new_key_prepare_refused");
  unsigned before=ho_started_count;nr_HO_F1_trigger_target(&g_rrc,U(32)->rrc_ue_id,300);
  assert(ho_started_count==before+1 && ord_live()==1);
  ho_complete(32,5,source_du[32]);receive_wire(U(32)->rrc_ue_id,5,source_du[32]);
  assert(!ord_live() && !cell.broken && cell.count==32);
  snapshot(f,"failed_records",34,"unrelated_ordinary_completes");
  assert(!nr_ebar_dl_ho_allowed(U(0)) && !nr_ebar_dl_nh_allowed(U(0)));
}
static void unresolved_holders(FILE *f) {
  bench_boot(5,3,1);
  for(unsigned i=0;i<3;i++) {
    uint64_t t=vclock_ns;arm(i,t+400*XMS,1);assert(rec(i)->phase==DL_ARMED);source_pending(i);
    vclock_ns=t+400*XMS;nr_ebar_dl_timer(7);key_complete(i);
    U(i)->ebar_samecell.operation=100+i;U(i)->ebar_samecell.phase=4;
    f1ap_ue_context_mod_fail_t fail={.result=EBAR_MOD_REMOTE_FAILURE};fail.ebar_exchange.operation=100+i;fail.ebar_exchange.step=3;
    nr_ebar_dl_modification_failed(U(i),&fail);advance(1000*XMS);nr_ebar_dl_timer(7);
    assert(!cell.broken && rec(i)->resource_held);snapshot(f,"unknown_holders",i+1,"failure_without_retirement");
  }
  uint64_t due=vclock_ns+400*XMS;arm(3,due,1);assert(rec(3)->phase==DL_UNARMED && !cell.broken);
  snapshot(f,"unknown_holders",4,"new_install_refused");
  sc_release(0);assert(rec(0)->resource_released && rec(0)->phase==DL_FAILED);
  cmd(1,U(3)->rrc_ue_id,for_ue(U(3))->id.operation,due,1,cell.version);
  assert(rec(3)->phase==DL_ARMED && !cell.broken);
  snapshot(f,"unknown_holders",5,"matching_release_allows_other_install");
  assert(!nr_ebar_dl_ho_allowed(U(0)));
}
int main(int argc,char **argv) {
  assert(argc==3);unsigned samples=(unsigned)strtoul(argv[2],NULL,10);verbose=false;
  if(!strcmp(argv[1],"accumulation")) {
    puts("scenario,step,action,records,failed,armed,held,confirmed,notified,cleanup_calls,broken,active_identity,reserved_identity,inflight");
    retained_records(stdout);unresolved_holders(stdout);return 0;
  }
  const char *names[]={"single_timeout","all_timeout","remote_retirement_failure","known_unsent","future_unsafe"};
  const unsigned sizes[]={1,8,16,32};
  puts("path,n,flag,sample,wall_ns,thread_cpu_ns,failed,held,broken,log_bytes");
  for(unsigned s=0;s<4;s++)for(unsigned kind=0;kind<5;kind++)for(unsigned flag=0;flag<2;flag++) {
    unsigned n=sizes[s];if(kind==4 && n==1)continue;
    for(int sample=-100;sample<(int)samples;sample++) {
      prepare_case(n,flag,kind);
      uint64_t c0=real_ns(CLOCK_THREAD_CPUTIME_ID),w0=real_ns(CLOCK_MONOTONIC_RAW);
      invoke_case(kind);
      uint64_t w1=real_ns(CLOCK_MONOTONIC_RAW),c1=real_ns(CLOCK_THREAD_CPUTIME_ID);
      size_t bytes=loglen;unsigned held=rec(0)->resource_held,broken=cell.broken;
      validate_case(n,flag,kind);
      if(sample>=0)printf("%s,%u,%u,%d,%llu,%llu,%u,%u,%u,%zu\n",names[kind],n,flag,sample,(unsigned long long)(w1-w0),(unsigned long long)(c1-c0),kind==1?n:1,held,broken,bytes);
    }
  }
  return 0;
}

/* Release evidence and reopening of a capacity stop (portable group). */

#define main prior_adapter_main
#include "tests/adapter/test_nr_ebar_deadline_oai.c"
#undef main
static void init(const char *k,const char *c){
 vclock_ns=900*XMS;setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE","1",1);setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN","1",1);
 boot(c,k,"0");carrier=EBAR_DL_CARRIER_SAMECELL_FALLBACK;sc_rc=0;
}
static void key(int i){U(i)->test_path_switch.phase=NR_TEST_PATH_SWITCH_ACTIVATED;nr_ebar_dl_sent(U(i)->rrc_ue_id,2,9,true);nr_ebar_dl_complete(U(i),2,9);}
static void sc_end(int i){U(i)->ebar_samecell.phase=4;nr_ebar_dl_samecell_retired(U(i));U(i)->ebar_samecell.phase=0;}
static void contracts(void){
 init("1","2");ue_add(0,11);ue_add(1,22);source_du[1]=78;uint64_t o=vclock_ns;
 arm(0,o+2000*XMS,3);arm(1,o+900*XMS,1);
 CHECK(cell.records[0].phase==DL_ARMED&&cell.records[1].phase==DL_ARMED,"two independent accepted tasks");
 advance(400*XMS);nr_HO_F1_trigger_target(&g_rrc,11,300);
 CHECK(!ho_started_count&&cell.records[0].phase==DL_ARMED&&cell.records[0].due==o+2000*XMS,"reject replacement against other future reservation; retain fallback");
 advance(500*XMS);nr_ebar_dl_timer(7);advance(200*XMS);key(1);advance(20*XMS);sc_end(1);
 CHECK(cell.records[1].phase==DL_DONE&&!cell.broken,"other task confirms and retires");
 advance(o+2000*XMS-vclock_ns);nr_ebar_dl_timer(7);advance(200*XMS);key(0);advance(20*XMS);sc_end(0);
 CHECK(cell.records[0].phase==DL_DONE&&!cell.broken&&sc_calls==2,"original fallback remains executable");

 init("1","2");ue_add(0,11);ue_add(1,22);source_du[1]=78;o=vclock_ns;arm(0,o+2000*XMS,3);arm(1,o+900*XMS,1);
 advance(900*XMS);nr_ebar_dl_timer(7);advance(200*XMS);key(1);advance(601*XMS);nr_ebar_dl_timer(7);
 CHECK(cell.records[1].phase==DL_FAILED&&cell.records[1].resource_held&&cell.records[1].security_confirmed,"late owner retains key fact and responsibility");
 CHECK(cell.broken,"unknown tail plus future reservation is infeasible at K1");
 advance(399*XMS);nr_ebar_dl_timer(7);CHECK(cell.records[0].phase!=DL_RUNNING,"other task cannot authorize over unknown tail");
 sc_end(1);CHECK(!cell.records[1].resource_held&&cell.broken,"real late retirement discharges own holding without silent reopening");

 init("2","2");ue_add(0,11);o=vclock_ns;arm(0,o+1700*XMS,3);advance(400*XMS);
 candidate_present=false;nr_HO_F1_trigger_target(&g_rrc,11,300);
 CHECK(cell.records[0].phase==DL_ARMED&&!cell.records[0].authorized_set,"precommit unqualified route leaves fallback");

 init("2","2");ue_add(0,11);o=vclock_ns;arm(0,o+1700*XMS,3);advance(400*XMS);nr_HO_F1_trigger_target(&g_rrc,11,300);
 CHECK(cell.records[0].phase==DL_RUNNING&&cell.records[0].opportunity&&f1_identity_count==1,"real common entry commits one F1 consumer");
 advance(801*XMS);nr_ebar_dl_timer(7);
 CHECK(vclock_ns<cell.records[0].task.endpoint_deadline&&cell.records[0].phase==DL_FAILED&&cell.records[0].resource_held,"unconfirmed consumed procedure fails before endpoint with owner retained");
 advance(o+1700*XMS-vclock_ns);nr_ebar_dl_timer(7);
 CHECK(!sc_calls&&ho_started_count==1&&!cell.records[0].security_confirmed,"no second activation or unsafe restoration after submitted consumer failure");
 ho_complete(0,5,77);receive_wire(11,5,77);
 CHECK(!cell.records[0].resource_held&&cell.records[0].phase==DL_FAILED,"attributed release cannot convert failed key to success");
 printf("CONTRACT_CHECKS checks=%u failures=%u\n",checks,fails);
}
static void phase_case(const char *mode,int req,int k,int c,int order){
 char ks[16],cs[16];sprintf(ks,"%d",k);sprintf(cs,"%d",c);init(ks,cs);ue_add(0,11);uint64_t o=vclock_ns;
 uint32_t bits=!strcmp(mode,"WC")?3:!strcmp(mode,"MR")?5:1;
 arm(0,o+(!strcmp(mode,"ED")?40:1700)*XMS,bits);binding *b=for_ue(U(0));ebar_dl_id id=b->id;
 int moves_seen=0,sc_seen=0,move_start=-1,sc_start=-1,q=-1,target=-1,move_total=0,sc_total=0,refusals=0;
 bool move_key=false,move_confirm=false,sc_confirm=false;
 int32_t old_assoc=5;uint32_t old_du=77;
 for(int t=0;t<=3400;t++){
  vclock_ns=o+t*XMS;
  if(move_start>=0&&t==move_start+200){
   if(move_key){key(0);q=t;move_confirm=true;}
   if(target<0)target=t;
   ho_complete(0,old_assoc,old_du);serving_cell=&cell_c;current_assoc=7;source_du[0]=91;
  }
  if(move_start>=0&&t==move_start+220){receive_wire(11,old_assoc,old_du);move_start=-1;}
  if(sc_start>=0&&t==sc_start+200){key(0);q=t;sc_confirm=true;}
  if(sc_start>=0&&t==sc_start+220){sc_end(0);sc_start=-1;}
  if(order==0)nr_ebar_dl_timer(7);
  if(req>=0&&t>=req&&(t-req)%100==0&&target<0){int before=ho_started_count;nr_HO_F1_trigger_target(&g_rrc,11,300);if(ho_started_count==before)refusals++;}
  if(order==1)nr_ebar_dl_timer(7);
  if(ho_started_count>moves_seen){moves_seen=ho_started_count;move_total++;move_start=t;old_assoc=current_assoc;old_du=source_du[0];move_key=cell.records[0].phase==DL_RUNNING&&cell.records[0].opportunity;move_confirm=false;}
  if(sc_calls>sc_seen){sc_seen=sc_calls;sc_total++;sc_start=t;sc_confirm=false;}
 }
 const ebar_dl_record *r=ebar_dl_query(&cell,id);
 CHECK(r&&r->security_confirmed&&q<=3100,"phase study original key service");
 CHECK(req<0||target>=0,"phase study retained target service");
 CHECK(move_total==(req<0?0:1)&&sc_total<=1,"no duplicate physical procedure");
 CHECK(!r->resource_held&&!f1_identity_count,"all matched releases consumed");
 printf("PHASE,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",mode,req,k,c,order,q,target,move_total,sc_total,refusals,(int)r->phase);
}

static uint64_t stopped_pair(bool enabled){
 setenv("OAI_EBAR_DL_RESUME_AFTER_RELEASE",enabled?"1":"0",1);
 init("1","2");ue_add(0,11);ue_add(1,22);source_du[1]=78;
 uint64_t o=vclock_ns;arm(0,o+2000*XMS,3);arm(1,o+900*XMS,1);
 advance(900*XMS);nr_ebar_dl_timer(7);advance(200*XMS);key(1);
 advance(601*XMS);nr_ebar_dl_timer(7);
 CHECK(cell.broken&&cell.capacity_stop_only&&cell.records[0].phase==DL_ARMED,"capacity-specific stop leaves unexpired other task ARMED");
 CHECK(cell.records[1].phase==DL_FAILED&&cell.records[1].resource_held&&binds[1].terminal_reported,"original failure notified and owner retained");
 return o;
}
static void recovery_cases(void){
 uint64_t o=stopped_pair(false);advance(149*XMS);sc_end(1);
 CHECK(cell.broken&&!cell.resume_count,"OFF retains original sticky stop");
 o=stopped_pair(true);uint64_t stale=cell.version;
 advance(149*XMS);uint64_t nonce=U(1)->test_path_switch.nonce;U(1)->test_path_switch.nonce++;
 U(1)->ebar_samecell.phase=4;nr_ebar_dl_samecell_retired(U(1));
 CHECK(cell.broken&&cell.records[1].resource_held&&!cell.resume_count,"wrong owner cannot reopen");
 U(1)->test_path_switch.nonce=nonce;sc_end(1);
 CHECK(!cell.broken&&cell.resume_count==1&&cell.version>stale,"real matching release revalidates and changes plan version");
 CHECK(cell.records[1].phase==DL_FAILED&&!cell.records[1].resource_held&&cell.records[1].security_confirmed&&binds[1].terminal_reported,"reopening preserves failure, confirmed key and terminal notification");
 CHECK(cell.records[0].phase==DL_ARMED&&cell.records[0].due==o+2000*XMS,"A original plan not recreated");
 ebar_dl_entry entry={cell.records[0].task.id.operation,cell.records[0].due};
 CHECK(ebar_dl_install(&cell,stale,&entry,1,vclock_ns)==DL_BAD_VERSION,"stale external plan cannot cross reopening");
 sc_end(1);CHECK(cell.resume_count==1,"duplicate release cannot retrigger reopening");
 advance(o+2000*XMS-vclock_ns);nr_ebar_dl_timer(7);advance(200*XMS);key(0);advance(20*XMS);sc_end(0);
 CHECK(cell.records[0].phase==DL_DONE&&cell.records[1].phase==DL_FAILED&&sc_calls==2,"healthy task completes once; failed task never rearmed");

 o=stopped_pair(true);advance(400*XMS);nr_ebar_dl_timer(7);
 CHECK(cell.broken&&cell.records[0].phase==DL_FAILED&&!cell.resume_count,"time alone cannot resume; expired A fails");
 sc_end(1);CHECK(!cell.broken&&cell.records[0].phase==DL_FAILED&&cell.records[1].phase==DL_FAILED,"late release cannot revive expired obligation");
 nr_ebar_dl_timer(7);CHECK(sc_calls==1,"no dispatch of expired task after reopening");

 o=stopped_pair(true);(void)ebar_dl_watchdog(&cell,vclock_ns-1);advance(149*XMS);sc_end(1);
 CHECK(cell.broken&&!cell.capacity_stop_only&&!cell.resume_count,"clock regression overrides recoverable stop");
 o=stopped_pair(true);cell.version=UINT64_MAX;advance(149*XMS);sc_end(1);
 CHECK(cell.broken&&!cell.capacity_stop_only&&!cell.resume_count,"exhausted version cannot reopen");

 o=stopped_pair(true);advance(149*XMS);sc_end(1);
 U(0)->ciphering_algorithm++;
 advance(o+2000*XMS-vclock_ns);nr_ebar_dl_timer(7);
 CHECK(cell.records[0].phase==DL_FAILED&&sc_calls==1,"post-reopening security qualification still enforced");

 setenv("OAI_EBAR_DL_RESUME_AFTER_RELEASE","1",1);init("2","2");
 ue_add(0,11);ue_add(1,22);ue_add(2,33);source_du[1]=78;source_du[2]=79;o=vclock_ns;
 arm(0,o+2000*XMS,3);arm(1,o+900*XMS,1);arm(2,o+900*XMS,1);
 advance(900*XMS);nr_ebar_dl_timer(7);advance(200*XMS);key(1);key(2);advance(601*XMS);nr_ebar_dl_timer(7);
 CHECK(cell.broken&&cell.records[1].resource_held&&cell.records[2].resource_held,"two unknown owners plus a future claim exceed K2");
 advance(149*XMS);sc_end(1);
 CHECK(!cell.broken&&cell.records[2].resource_held&&cell.records[2].holding_quarantined,"one real release permits full-set continuation while other unknown remains charged");
 advance(o+2000*XMS-vclock_ns);nr_ebar_dl_timer(7);
 CHECK(cell.records[0].phase==DL_RUNNING&&cell.records[2].resource_held,"A authorized only alongside retained unknown within K2");

 init("2","2");for(int i=0;i<4;i++){ue_add(i,11+i);source_du[i]=77+i;}o=vclock_ns;
 arm(0,o+2000*XMS,3);arm(1,o+2000*XMS,1);arm(2,o+900*XMS,1);arm(3,o+400*XMS,1);
 advance(400*XMS);nr_ebar_dl_timer(7);advance(200*XMS);key(3);advance(300*XMS);nr_ebar_dl_timer(7);advance(200*XMS);key(2);
 advance(601*XMS);nr_ebar_dl_timer(7);
 CHECK(cell.broken&&cell.records[2].resource_held&&cell.records[3].resource_held,"two unknown tails conflict with two future tasks");
 advance(149*XMS);sc_end(3);
 CHECK(cell.broken&&!cell.resume_count&&cell.records[2].resource_held,"partial real retirement cannot reopen still-infeasible whole family");
 advance(50*XMS);sc_end(2);
 CHECK(!cell.broken&&cell.resume_count==1&&cell.records[0].phase==DL_ARMED&&cell.records[1].phase==DL_ARMED,"last blocking release restores two unchanged future plans");

 init("1","2");ue_add(0,11);ue_add(1,22);o=vclock_ns;arm(0,o+2000*XMS,3);
 ebar_dl_id oid={cell.session,EBAR_ORD_CTX_TAG|22u,77,1};
 CHECK(ebar_dl_ordinary_book(&cell,oid,o,800*XMS,NULL)==DL_OK,"ordinary procedure admitted before future plan");
 advance(801*XMS);nr_ebar_dl_timer(7);CHECK(cell.broken&&cell.capacity_stop_only,"ordinary unknown tail closes permits");
 advance(100*XMS);(void)ebar_dl_ordinary_release(&cell,oid,vclock_ns);
 CHECK(!cell.broken&&cell.resume_count==1&&cell.ords[0].late,"real ordinary release can restore feasible remaining family");
 printf("RECOVERY checks=%u failures=%u\n",checks,fails);
}
int main(void){
 verbose=true;recovery_cases();verbose=false;
 const char *m[]={"ED","WD","MR","WC"};int times[]={-1,400,850,900,1699,1700,1701,1800,2100};int cs[]={1,2,32};
 for(int k=1;k<=3;k++)for(int ci=0;ci<3;ci++)for(int j=0;j<9;j++)for(int i=0;i<4;i++)for(int order=0;order<(times[j]==1700?2:1);order++)phase_case(m[i],times[j],k,cs[ci],order);
 printf("ALL checks=%u failures=%u\n",checks,fails);return fails?1:0;
}

/* Directed cases of the account rules and the phase table (portable group). */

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
 /* the protected reservation itself, with re-planning off (with it on, UE 22's reservation is
  * re-planned to o+1200 ms and the ride is admitted) */
 setenv("OAI_EBAR_T_NO_MAKE_ROOM","1",1);
 init("1","2");ue_add(0,11);ue_add(1,22);source_du[1]=78;uint64_t o=vclock_ns;
 unsetenv("OAI_EBAR_T_NO_MAKE_ROOM");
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
int main(void){
 verbose=true;contracts();verbose=false;
 const char *m[]={"ED","WD","MR","WC"};int times[]={-1,400,850,900,1699,1700,1701,1800,2100};int cs[]={1,2,32};
 for(int k=1;k<=3;k++)for(int ci=0;ci<3;ci++)for(int j=0;j<9;j++)for(int i=0;i<4;i++)for(int order=0;order<(times[j]==1700?2:1);order++)phase_case(m[i],times[j],k,cs[ci],order);
 printf("ALL checks=%u failures=%u\n",checks,fails);return fails?1:0;
}

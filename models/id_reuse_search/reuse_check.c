/* reuse_check.c: explicit-state model of the reuse of the CU UE identifier at the CU's receive path.
 *
 * Question: with only the information the CU's real receive path can see, which cross-lifecycle
 * release-attribution statements does a bounded model support?
 *
 * Scope: one gNB-CU, one gNB-DU, two UE lifecycles (a lifecycle = one CU UE object + one DU context),
 * CU UE numbers {1,2} given lowest-free, DU UE ids {7,8}, association failure and re-establishment.
 *
 * CU receive path as read in the source (functions and files in the comments below; "oai.c" =
 * nr_ebar_deadline_oai.c, "lifecycle.c" = nr_ebar_f1_lifecycle.c, "claims.c" = nr_ebar_r_claims.c):
 *   - A Release Complete carries (gNB-CU UE F1AP id, gNB-DU UE F1AP id) and arrives on an association.  The
 *     F1AP task looks the tuple up in the registry (ebar_f1_capture_complete -> wire_find, lifecycle.c);
 *     "tracked but not accepted" is dropped there (f1ap_cu_ue_context_management.c).
 *   - The RRC task then certifies a claim instance by (number, association number, epoch of that association
 *     read at RRC time, DU UE id) with release_sent set (ebar_r_claims_crel, claims.c; oai.c).  No
 *     cookie takes part.  A tracked message is routed by the cookie the F1AP task attached (oai.c).
 *   - The handler ends with a lookup by number and removes that UE object when an_release is set
 *     (rrc_gNB.c).
 *   - Release Request: the release-request check (switch RR1) accepts it only for (association number,
 *     DU UE id) the UE object holds; no epoch.
 *   - SCTP association indication opens a new epoch on the F1AP task (f1ap_cu_task.c); F1 Setup opens a
 *     second one on the RRC task, sweeps stale registry entries and, if an older claim instance of that DU
 *     exists, sends a full Reset and closes the admission gate (oai.c); the acknowledgement settles
 *     only on (association, current epoch, transaction) (claims.c).
 *   - Outbound release commands pass two checks: queue stage on the RRC task (mac_rrc_dl_f1ap.c) and
 *     transmit stage on the F1AP task (f1ap_cu_ue_context_management.c).
 * DU as read in the source (mac_rrc_dl_handler.c, gNB_scheduler_primitives.c):
 *   - Release Command: context looked up by DU UE id only; unknown id -> a Release Complete that echoes the
 *     command's ids; known id without RRC container -> removed now; with container -> removed later by a timer.
 *     The Release Complete after a removal carries the CU UE id the DU stored for that DU UE id and is not
 *     sent at all if none is stored (nr_mac_trigger_release_complete_rc).
 *   - The stored CU UE id is written by the first DL RRC Message Transfer for that DU UE id.
 *   - F1 Setup Response and Reset clear every connected UE context without any Release Complete.
 *
 * Fields named "ghost" record the true origin of an event.  They are read only by the check code (ev(...))
 * and by the trace printer, never by a CU or DU decision.  obj_t.g / live_t.g / claim_t.g are not ghost: they
 * stand for the CU's own per-object nonce and record ids (ue->ebar_deadline_context, same_lifecycle()).
 *
 * Search: breadth-first over all interleavings; every distinct state is stored and compared in full.
 * The numbers printed count distinct states and distinct transitions, not paths.  A transition that would overflow
 * a bounded queue is counted (overflow_hits) and not taken; overflow_hits = 0 means no truncation.
 *
 * build: gcc -O2 -o reuse_check reuse_check.c     run: ./reuse_check NAME=VALUE ...   (see cfg[] below)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define NG 2      /* UE lifecycles */
#define NNUM 2    /* CU UE numbers 1..2, lowest free first */
#define NDU 2     /* DU UE ids: index 0,1 printed as 7,8 */
#define NAS 3     /* association numbers 1..3 */
#define DQ 9      /* DU->CU in flight            (capacities are above the largest occupancy any reported run */
#define CQ 10     /* CU->DU in flight             reaches; a transition that would overflow is counted) */
#define RQ 11     /* CU RRC task queue: F1 messages after the F1AP stage */
#define TQ 11     /* CU RRC task -> F1AP task: outbound messages waiting for the transmit stage */
#define NLIVE 2
#define NCLAIM 2
#define DUID 1    /* the one gNB-DU id */

/* ------------------------------------------------------------------ configuration (not part of the state) */
static int ORD=1;       /* 1: DU<->CU delivery in order (OAI sends every F1AP PDU on SCTP stream 0); 0: any order */
static int DUREUSE=1;   /* 1: the DU may give a released DU UE id to a new context; 0: an id is never used twice */
static int AR=0;        /* association number after re-establishment: 0 fresh, 1 same number, 2 either */
static int MAXFAIL=1;   /* association failures allowed */
static int OTHERPATH=1; /* a UE object may be removed through a path that involves no message of this DU */
static int RR1=1;       /* release-request check in the Release Request handler (0 = handler without it) */
static int AUTOGEN=0;   /* Release Request for an unknown number: does the auto-generated release command (rrc_gNB.c)
                           leave the CU?  0 = no: it is handed to nr_pdcp_data_req_srb, which finds no SRB for a UE
                           that no longer exists and returns before the deliver callback (nr_pdcp_oai_api.c) */
static int BEGIN_AFTER_REL=1; /* a tracked procedure may still start on a UE whose release the AMF has commanded
                                 (no rule excluding it was found in the source; 0 = assume it cannot) */
static int TXHOP=1;     /* 1: outbound messages pass the F1AP-task transmit stage as a separate step; 0: one step */
static int NGAPNUM=1;   /* 1: the AMF release command is applied to whatever UE object holds the number
                           (rrc_gNB_NGAP.c: lookup by gNB_ue_ngap_id); 0: only to the object it was issued for */
static int DEFER=1;     /* 1: a release command with an RRC container removes the DU context later (timer) */
static int RC1=1;       /* Release Complete check: the final clean-up of the Release Complete handler is applied
                           only when the message names the (association number, DU UE id) the UE object holds
                           (0 = handler without it) */
static int MAXSTATES=60000000; /* memory guard: the search stops and reports INCOMPLETE above this many stored states */
/* negative controls: each one disables one rule */
static int MUT_CREL_NODU=0;       /* C-REL ignores the DU UE id */
static int MUT_CREL_HOLDER=0;     /* C-REL refused when the number now belongs to another UE object */
static int MUT_SETTLE_AT_SETUP=0; /* older-epoch claims certified when F1 Setup is processed */
static int MUT_ACK_ANY=0;         /* Reset ACK accepted without (association, epoch, transaction) match */
static struct { const char *n; int *v; } cfg[]={
  {"ORD",&ORD},{"DUREUSE",&DUREUSE},{"AR",&AR},{"MAXFAIL",&MAXFAIL},{"OTHERPATH",&OTHERPATH},{"RR1",&RR1},
  {"AUTOGEN",&AUTOGEN},{"BEGIN_AFTER_REL",&BEGIN_AFTER_REL},{"TXHOP",&TXHOP},{"NGAPNUM",&NGAPNUM},{"DEFER",&DEFER},{"RC1",&RC1},{"MAXSTATES",&MAXSTATES},
  {"MUT_CREL_NODU",&MUT_CREL_NODU},{"MUT_CREL_HOLDER",&MUT_CREL_HOLDER},
  {"MUT_SETTLE_AT_SETUP",&MUT_SETTLE_AT_SETUP},{"MUT_ACK_ANY",&MUT_ACK_ANY}};

/* ------------------------------------------------------------------ messages */
enum { M_NONE=0, M_INIT, M_RC, M_RELREQ, M_SETUP, M_RACK,     /* DU -> CU */
       M_CMD, M_RESET, M_SETUPRESP, M_DLRRC,                   /* CU -> DU */
       R_LOST };                                               /* F1AP task -> RRC task */
typedef struct {
  uint8_t t;
  uint8_t cu,du;    /* wire: gNB-CU UE F1AP id (number), gNB-DU UE F1AP id (index) */
  uint8_t x;        /* wire: transaction id (Reset, ResetAck).  CU-local: cookie (command before transmit; Release
                       Complete after capture) */
  uint8_t assoc;    /* CU-local: association number (received on / to be sent on) */
  uint8_t flags;    /* bit0 CU-local: tracked (Release Complete after capture); bit1 wire: RRC container present (command) */
  uint8_t g;        /* ghost: lifecycle the message is about (command: issued for; request: DU context's) */
  uint8_t serial;   /* ghost: DU context serial (InitialUL: created; ReleaseComplete: removed, 0 = echo;
                              ReleaseRequest: asking context; ResetAck: last serial created before the Reset) */
  uint8_t inc;      /* ghost: association incarnation the message was sent on */
  uint8_t mask;     /* queue order: which non-timer events were already possible when this item entered the RRC
                       queue (int_mask).  Only such an event may be handled before this item. */
} msg_t;
/* queues store messages packed in 32 bits (29 used) */
static uint32_t pk(msg_t m){
  if(m.t>15||m.cu>3||m.du>1||m.x>7||m.assoc>3||m.flags>3||m.g>3||m.serial>7||m.inc>3){fprintf(stderr,"pack range\n");exit(3);}
  return (uint32_t)m.t|(uint32_t)m.cu<<4|(uint32_t)m.du<<6|(uint32_t)m.x<<7|(uint32_t)m.assoc<<10|(uint32_t)m.flags<<12
        |(uint32_t)m.g<<14|(uint32_t)m.serial<<16|(uint32_t)m.inc<<19|(uint32_t)m.mask<<21; }
static msg_t up(uint32_t u){ msg_t m; m.t=u&15;m.cu=(u>>4)&3;m.du=(u>>6)&1;m.x=(u>>7)&7;m.assoc=(u>>10)&3;m.flags=(u>>12)&3;
  m.g=(u>>14)&3;m.serial=(u>>16)&7;m.inc=(u>>19)&3;m.mask=(u>>21)&255; return m; }

/* ------------------------------------------------------------------ state */
typedef struct { uint8_t present,g,serial,relreq,relpend,relg; } ctx_t;   /* DU context; g, serial, relg are ghost */
typedef struct { uint8_t used,live,epoch,du_id; } as_t;               /* CU registry: association record */
typedef struct { uint8_t exists,g,f1_assoc,f1_du,an_release; } obj_t; /* CU UE object; g = its per-object nonce */
typedef struct { uint8_t known,num,assoc,du,epoch,inc; } bind_t;      /* adapter binding; inc is ghost */
typedef struct { uint8_t cookie,ue,assoc,du,epoch,du_id,queued,transmitted,received,g,serial,inc; } live_t; /* serial,inc ghost */
typedef struct { uint8_t used,g,ue,has_inst,assoc,epoch,du_id,cu_ue,du,release_sent,certified,kind,settled,serial,inc; } claim_t; /* serial,inc ghost */
typedef struct { uint8_t used,assoc,epoch,txn,acked,du_id; } recov_t;
#define L_ATT 1     /* DU context created */
#define L_OBJ 2     /* CU object created */
#define L_BEG 4     /* begin attempted */
#define L_TRK 8     /* begin succeeded: a live registry entry was created */
#define L_RET 16    /* retired (claim opened) */
#define L_CORE 32   /* a core release request is outstanding (an AMF release command may arrive) */
#define L_GONE 64   /* CU object removed */
#define L_LEFT 128  /* removed through the other path */
#define X_REL 1     /* lx: the lifecycle's own registry entry was consumed (its booking is released) */
#define X_AMF 2     /* lx: the AMF has issued its one release command for this UE (further requests produce none) */
typedef struct {
  uint32_t d2c[DQ],c2d[CQ],rq[RQ],tq[TQ];
  uint8_t nd2c,nc2d,nrq,ntq;
  uint8_t inc,up,du_setup,nfail,cur_no,next_no;        /* environment: incarnation, SCTP up, DU served, ... */
  ctx_t ctx[NDU]; uint8_t f1cu[NDU];                   /* f1cu: the DU's F1 UE data, CU UE id stored for a DU UE id (0 none) */
  uint8_t du_ever,next_serial;
  uint8_t lc[NG+1],lx[NG+1],gs[NG+1];                  /* lifecycle progress; gs = ghost: DU context serial of lifecycle */
  as_t as[NAS+1]; uint8_t next_epoch,next_cookie,next_txn;
  obj_t obj[NNUM+1]; bind_t bind[NG+1];
  live_t live[NLIVE]; claim_t cl[NCLAIM]; recov_t rec;
} S;

/* ------------------------------------------------------------------ events: violations and premises */
enum {
  V_PA_SAFE_CREL, V_PA_ATTR_SUBJ, V_PA_REG_SAFE, V_PA_REG_ATTR, V_PA_ACK_SAFE, V_PA_ACK_SCOPE, V_PA_SETUP_SAFE,
  V_PB_RC, V_PB_RELREQ, V_PB_DU, V_PB_NGAP, V_PC_RRC, V_PC_F1AP,
  NVIOL,
  Q_TWO_CLAIMS_NUM=NVIOL, Q_TWO_CLAIMS_TUPLE, Q_RC_OLD_NEW_HOLDS, Q_RELREQ_OLD_NEW_HOLDS, Q_RELREQ_IGNORED,
  Q_CREL_CERT, Q_CREL_CERT_NEW_HOLDS, Q_LEGIT_RC, Q_LEGIT_RC_NEW_HOLDS, Q_LEGIT_STALE_STAGE, Q_REG_CONSUME,
  Q_ACK_CERT, Q_ACK_IGNORED, Q_INIT_DEFERRED, Q_CMD_DROPPED_TRACKED, Q_CMD_DROPPED_TX, Q_RC_DROPPED_F1AP, Q_ECHO_CERT,
  Q_CLAIM_NO_INSTANCE, O_DU_REMOVED_NO_RC, O_STRANDED_TERMINAL, O_OBJ_STUCK_TERMINAL, O_CERT_OTHER_CMD, O_OBJ_REMOVED_OTHER_CMD,
  Q_RC1_NOT_APPLIED, O_RC1_OWN_NOT_APPLIED, O_RC1_DETACHED_FOREIGN,
  NEV
};
static const char *EN[NEV]={
  "P-a  C-REL certified a claim whose DU context instance is still present",
  "P-a  C-REL certified a claim on the removal of a DIFFERENT context instance",
  "P-a  registry consumed a booking whose DU context instance is still present",
  "P-a  registry consumed a booking on the removal of a DIFFERENT context instance",
  "P-a  Reset-ACK certified a claim whose DU context instance is still present",
  "P-a  Reset-ACK certified a claim whose context was created after that Reset was processed",
  "P-a  (mutant) F1 Setup certified a claim whose DU context instance is still present",
  "P-b  Release Complete that neither answers a command for lifecycle Y nor removed Y's context completed the removal of Y's UE object",
  "P-b  Release Request about lifecycle X was accepted for the UE object of lifecycle Y",
  "P-b(DU side)  Release Command issued for lifecycle X removed the DU context of lifecycle Y",
  "P-b(NGAP)  AMF release command issued for lifecycle X was applied, by number, to the UE object of lifecycle Y",
  "P-c  legitimate Release Complete processed by RRC, its own claim not certified",
  "P-c  legitimate Release Complete dropped at the F1AP stage (tracked, not accepted)",
  "premise  two uncertified claims carry the same CU UE number",
  "premise  two uncertified claims carry the identical (number, association, epoch, DU UE id)",
  "premise  Release Complete about lifecycle X processed while the number is held by lifecycle Y",
  "premise  Release Request about lifecycle X processed while the number is held by lifecycle Y",
  "premise  Release Request ignored by the release-request check",
  "premise  a claim certified by C-REL",
  "premise  claim of lifecycle X certified by C-REL while the number is held by lifecycle Y",
  "premise  legitimate Release Complete (real removal of the claim's own instance, same incarnation) processed",
  "premise  legitimate Release Complete processed while the number is held by another lifecycle",
  "observation  real removal of the claim's instance, but the association was re-established before RRC processing",
  "premise  registry consumed a tracked Release Complete",
  "premise  Reset-ACK certified at least one claim",
  "premise  Reset-ACK ignored (no matching recovery)",
  "premise  initial access deferred by the reset gate",
  "observation  cookie-less release command dropped at the queue stage: tuple tracked by the registry",
  "observation  release command dropped at the transmit stage (registry changed after the queue stage)",
  "observation  Release Complete dropped at F1AP (tracked, not accepted)",
  "observation  a claim certified by C-REL on an echo (DU had no such context)",
  "observation  claim opened without any instance (never certifiable)",
  "observation  DU removed a context on a release command without sending a Release Complete (no CU UE id stored)",
  "observation  terminal state: uncertified claim although its DU context instance is gone",
  "observation  terminal state: UE object waits for a Release Complete with an_release set",
  "observation  a claim or booking settled on the removal of its OWN instance, caused by a command issued for another lifecycle",
  "observation  a UE object removed on the removal of its OWN context, caused by a command issued for another lifecycle",
  "RC check  Release Complete not applied to the holder of the number: it names a DU UE id the holder does not hold",
  "RC check  Release Complete that removed the holder's OWN context was not applied (its F1 identity no longer matches)",
  "RC check  Release Complete of another lifecycle finished a DETACHED holder (association lost, release commanded)",
};
static uint64_t ecnt[NEV]; static uint32_t efirst[NEV]; static uint8_t eact[NEV][3]; static uint8_t ehas[NEV];

/* ------------------------------------------------------------------ search storage */
static S *st; static uint32_t *par; static uint8_t (*pact)[3]; static uint32_t *dep;
static size_t nst, cap; static uint32_t *ht; static size_t htcap;
static uint64_t ntrans, ovf_hits, nterm; static uint32_t maxdep;
static uint32_t cur; static uint8_t cact[3]; static int ovf;
static int pend[64], npend; static int mq[4];   /* mq: largest queue occupancy seen (d2c, c2d, rrc, tx) */
static void ev(int k){ for(int i=0;i<npend;i++)if(pend[i]==k)return; if(npend<64) pend[npend++]=k; }  /* once per transition */

static uint64_t hS(const S*s){ const uint8_t*p=(const uint8_t*)s; uint64_t h=1469598103934665603ULL;
  for(size_t i=0;i<sizeof(S);i++){h^=p[i];h*=1099511628211ULL;} return h; }
static void ht_put(uint32_t idx){ size_t m=htcap-1,i=hS(&st[idx])&m; while(ht[i]!=UINT32_MAX)i=(i+1)&m; ht[i]=idx; }
static void grow(void){
  if(nst>=cap){ cap=cap?cap*2:1u<<16; st=realloc(st,cap*sizeof(S)); par=realloc(par,cap*4); pact=realloc(pact,cap*3);
    dep=realloc(dep,cap*4); if(!st||!par||!pact||!dep){fprintf(stderr,"out of memory at %zu states\n",nst);exit(2);} }
  if(nst*2>=htcap){ htcap=htcap?htcap*2:1u<<18; free(ht); ht=malloc(htcap*4); if(!ht){fprintf(stderr,"out of memory (hash)\n");exit(2);}
    memset(ht,0xff,htcap*4); for(uint32_t i=0;i<nst;i++)ht_put(i); }
}
static void begin_tr(uint32_t idx,int a,int a1,int a2){ cur=idx; cact[0]=(uint8_t)a;cact[1]=(uint8_t)a1;cact[2]=(uint8_t)a2; ovf=0; npend=0; }
static int end_tr(const S*n){
  if(ovf){ ovf_hits++; return 1; }
  for(int i=0;i<npend;i++){ int k=pend[i]; ecnt[k]++; if(!ehas[k]){ehas[k]=1;efirst[k]=cur;memcpy(eact[k],cact,3);} }
  ntrans++;
  size_t m=htcap-1,i=hS(n)&m;
  while(ht[i]!=UINT32_MAX){ if(!memcmp(&st[ht[i]],n,sizeof(S)))return 1; i=(i+1)&m; }
  if(n->nd2c>mq[0])mq[0]=n->nd2c; if(n->nc2d>mq[1])mq[1]=n->nc2d; if(n->nrq>mq[2])mq[2]=n->nrq; if(n->ntq>mq[3])mq[3]=n->ntq;
  grow(); memcpy(&st[nst],n,sizeof(S)); par[nst]=cur; memcpy(pact[nst],cact,3); dep[nst]=dep[cur]+1; if(dep[nst]>maxdep)maxdep=dep[nst];
  nst++; ht_put((uint32_t)nst-1); return 1;
}

/* ------------------------------------------------------------------ helpers */
static void q_push(uint32_t*q,uint8_t*n,int c,msg_t m){ if(*n>=c){ovf=1;return;} q[(*n)++]=pk(m); }
static msg_t q_take(uint32_t*q,uint8_t*n,int i){ msg_t m=up(q[i]); for(int k=i;k<*n-1;k++)q[k]=q[k+1]; q[*n-1]=0; (*n)--; return m; }
/* CU registry, nr_ebar_f1_lifecycle.c */
static int epoch_now(const S*s,int a){ return (a>=1&&a<=NAS&&s->as[a].used&&s->as[a].live)?s->as[a].epoch:0; }
static int assoc_du(const S*s,int a){ return (a>=1&&a<=NAS&&s->as[a].used&&s->as[a].live)?s->as[a].du_id:0; }
static int wire_find(const S*s,int u,int a,int d){ for(int i=0;i<NLIVE;i++)
  if(s->live[i].cookie&&s->live[i].ue==u&&s->live[i].assoc==a&&s->live[i].du==d)return i; return -1; }
static int cookie_find(const S*s,int c){ if(!c)return -1; for(int i=0;i<NLIVE;i++)if(s->live[i].cookie==c)return i; return -1; }
static int associated(const S*s,int i){ int a=s->live[i].assoc;
  return a>=1&&a<=NAS&&s->as[a].used&&s->as[a].live&&s->as[a].epoch==s->live[i].epoch; }
static void assoc_collect(S*s){ for(int a=1;a<=NAS;a++){ if(!s->as[a].used||s->as[a].live)continue; int r=0;
  for(int j=0;j<NLIVE;j++)if(s->live[j].cookie&&s->live[j].assoc==a)r=1; if(!r)memset(&s->as[a],0,sizeof(as_t)); } }
static void free_live(S*s,int i){ memset(&s->live[i],0,sizeof(live_t)); assoc_collect(s); }
static void as_open(S*s,int a,int du_id){ assoc_collect(s); s->as[a]=(as_t){1,1,++s->next_epoch,(uint8_t)du_id}; }
static void as_close(S*s,int a){ if(s->as[a].used)s->as[a].live=0; assoc_collect(s); }
static int du_holds(const S*s,int serial){ if(!serial)return 0; for(int d=0;d<NDU;d++)
  if(s->ctx[d].present&&s->ctx[d].serial==serial)return 1; return 0; }                                           /* ghost */
static int gate_closed(const S*s,int du_id){ return du_id&&s->rec.used&&!s->rec.acked&&s->rec.du_id==du_id; }    /* claims.c */
static void remove_obj(S*s,int n){ int g=s->obj[n].g; memset(&s->obj[n],0,sizeof(obj_t)); s->lc[g]|=L_GONE; }

/* ------------------------------------------------------------------ CU: outbound path (two stages) */
/* F1AP task, transmit stage.  Release command: ebar_f1_transmit_command (lifecycle.c) checks again.
 * A message leaves on association number a; it reaches the DU only if that number is the established one. */
static void f1_transmit(S*s,msg_t m){
  int a=m.assoc;
  if(m.t==M_CMD){
    if(!m.x){ if(wire_find(s,m.cu,a,m.du)>=0){ ev(Q_CMD_DROPPED_TX); return; } }
    else{ int p=cookie_find(s,m.x);
      if(p<0||s->live[p].ue!=m.cu||s->live[p].assoc!=a||s->live[p].du!=m.du||!associated(s,p)||s->live[p].received){ ev(Q_CMD_DROPPED_TX); return; }
      if(!s->live[p].queued||s->live[p].transmitted){ ev(Q_CMD_DROPPED_TX); return; }
      s->live[p].transmitted=1; }
  }
  if(a==s->cur_no&&s->up){ m.inc=s->inc; m.assoc=0; if(m.t==M_CMD)m.x=0; q_push(s->c2d,&s->nc2d,CQ,m); }
}
static void out(S*s,msg_t m){ if(TXHOP) q_push(s->tq,&s->ntq,TQ,m); else f1_transmit(s,m); }
/* RRC task, queue stage: ebar_f1_queue_command (mac_rrc_dl_f1ap.c; lifecycle.c) */
static int rrc_queue_cmd(S*s,int cookie,int cu,int a,int du,int container,int for_g){
  if(!a) return 0;
  if(!cookie){ if(wire_find(s,cu,a,du)>=0){ ev(Q_CMD_DROPPED_TRACKED); return 0; } }
  else{ int p=cookie_find(s,cookie);
    if(p<0||s->live[p].ue!=cu||s->live[p].assoc!=a||s->live[p].du!=du||!associated(s,p)||s->live[p].received) return 0;
    if(s->live[p].queued) return 0;
    s->live[p].queued=1; }
  out(s,(msg_t){.t=M_CMD,.cu=(uint8_t)cu,.du=(uint8_t)du,.x=(uint8_t)cookie,.assoc=(uint8_t)a,.flags=(uint8_t)(container?2:0),.g=(uint8_t)for_g});
  return 1;
}

/* ------------------------------------------------------------------ non-F1 events and queue order */
/* E_BEGIN  a tracked procedure starts for the UE (nr_ebar_dl_f1_begin);
 * E_RETIRE the periodic adapter timer (5 ms, oai.c) reports a failed record or a timed-out ordinary booking;
 * E_AMF    the NGAP UE Context Release Command that follows a core release request;
 * E_LEAVE  the UE object is removed through a path that involves no message of this DU.
 * Queue order.  The RRC task handles one FIFO queue (intertask_interface.cpp).  A timer becomes a queued
 * message only when the queue is empty (itti_receive_msg), so E_RETIRE runs only on an empty queue.
 * The other three arrive as messages: may_run() admits one ahead of the queue head only if it was already
 * possible when the head entered the queue, i.e. it can have arrived first. */
enum { E_BEGIN=0, E_RETIRE, E_AMF, E_LEAVE };
static int own_entry(const S*s,int g){ int n=s->bind[g].num; for(int i=0;i<NLIVE;i++)
  if(s->live[i].cookie&&s->live[i].ue==n&&s->live[i].g==g)return i; return -1; }
static int obj_of(const S*s,int g){ if(!s->bind[g].known)return 0; int n=s->bind[g].num;
  return (s->obj[n].exists&&s->obj[n].g==g)?n:0; }
static int int_enabled(const S*s,int g,int e){ int o=obj_of(s,g);
  switch(e){
    case E_BEGIN:  return o&&!(s->lc[g]&L_BEG)&&!(s->lc[g]&L_RET)&&(BEGIN_AFTER_REL||!s->obj[o].an_release);
    /* a record is reported while its UE object exists (an obligation whose context was torn down opens no claim:
     * source_release_state SUPPRESSED, oai.c), or, for an ordinary booking (kept across context removal,
     * oai.c), while the booking is not released */
    case E_RETIRE: return s->bind[g].known&&!(s->lc[g]&L_RET)&&(o||((s->lc[g]&L_TRK)&&!(s->lx[g]&X_REL)));
    /* one release command per UE: the AMF releases a UE's NGAP association once */
    case E_AMF:    return (s->lc[g]&L_CORE)&&!(s->lx[g]&X_AMF)&&s->bind[g].known&&(NGAPNUM||o);
    case E_LEAVE:  return OTHERPATH&&o&&!(s->lc[g]&L_LEFT);
  } return 0; }
static uint8_t int_mask(const S*s){ uint8_t m=0; for(int g=1;g<=NG;g++)for(int e=E_BEGIN;e<=E_LEAVE;e++)
  if(e!=E_RETIRE&&int_enabled(s,g,e)) m|=(uint8_t)(1<<((g-1)*4+e)); return m; }
static int may_run(const S*s,int g,int e){
  if(!int_enabled(s,g,e)) return 0;
  if(!s->nrq) return 1;
  if(e==E_RETIRE) return 0;
  return (up(s->rq[0]).mask>>((g-1)*4+e))&1; }
static void ran(S*s,int g,int e){ for(int i=0;i<s->nrq;i++){ msg_t m=up(s->rq[i]); m.mask&=(uint8_t)~(1<<((g-1)*4+e)); s->rq[i]=pk(m); } }

/* ------------------------------------------------------------------ ghost checks */
/* "Legitimate" is defined from ground truth only: the DU really removed the claim's own context instance,
 * the wire identifiers are the instance's, the release-sent flag is set, and the association incarnation in
 * which the instance was recorded is still the current one at the stage that looks at the message. */
static int legit_for(const S*s,int i,const msg_t*m){ const claim_t*c=&s->cl[i];
  return c->used&&c->has_inst&&!c->certified&&c->release_sent&&m->serial&&m->serial==c->serial
       &&m->cu==c->cu_ue&&m->du==c->du&&c->inc&&m->inc==c->inc&&s->inc==c->inc&&s->up; }
static int real_but_stale(const S*s,int i,const msg_t*m){ const claim_t*c=&s->cl[i];
  return c->used&&c->has_inst&&!c->certified&&c->release_sent&&m->serial&&m->serial==c->serial
       &&m->cu==c->cu_ue&&m->du==c->du&&c->inc&&m->inc==c->inc&&s->inc!=c->inc; }
static void check_cert_crel(const S*s,int ci,const msg_t*m){ const claim_t*c=&s->cl[ci];
  if(du_holds(s,c->serial)) ev(V_PA_SAFE_CREL);
  if(m->serial&&m->serial!=c->serial) ev(V_PA_ATTR_SUBJ);
  if(m->serial==c->serial&&m->g!=c->g) ev(O_CERT_OTHER_CMD);
  if(!m->serial) ev(Q_ECHO_CERT);
}
static void premise_claims(const S*s){
  for(int i=0;i<NCLAIM;i++)for(int j=i+1;j<NCLAIM;j++){ const claim_t*a=&s->cl[i],*b=&s->cl[j];
    if(!a->used||!b->used||a->certified||b->certified)continue;
    if(a->ue==b->ue) ev(Q_TWO_CLAIMS_NUM);
    if(a->has_inst&&b->has_inst&&a->cu_ue==b->cu_ue&&a->assoc==b->assoc&&a->epoch==b->epoch&&a->du==b->du) ev(Q_TWO_CLAIMS_TUPLE);
  }
}

/* ------------------------------------------------------------------ CU: claim table (nr_ebar_r_claims.c) */
static int crel(S*s,int cu,int a,int ep,int du){
  for(int i=0;i<NCLAIM;i++){ claim_t*c=&s->cl[i]; if(!c->used||c->ue!=cu)continue;
    if(MUT_CREL_HOLDER&&s->obj[cu].exists&&s->obj[cu].g!=c->g)continue;
    if(c->has_inst&&c->assoc==a&&c->epoch==ep&&(MUT_CREL_NODU||c->du==du)&&c->cu_ue==cu&&c->release_sent&&!c->certified){
      c->certified=1;c->kind=1;return i; } }
  return -1;
}
static int has_older(const S*s,int du_id,int ep){ if(!du_id)return 0; for(int i=0;i<NCLAIM;i++){ const claim_t*c=&s->cl[i];
  if(c->used&&c->has_inst&&c->du_id==du_id&&c->epoch<ep&&!c->certified)return 1; } return 0; }

/* ------------------------------------------------------------------ CU: RRC-stage handlers */
static void h_init(S*s,const msg_t*m){                           /* rrc_gNB_process_initial_ul_rrc_message, rrc_gNB.c */
  int a=m->assoc, did=assoc_du(s,a);
  if(!did) return;                                               /* no DU set up on that association */
  if(gate_closed(s,did)){ ev(Q_INIT_DEFERRED); return; }
  int n=0; for(int k=1;k<=NNUM;k++)if(!s->obj[k].exists){n=k;break;}   /* lowest free number */
  if(!n) return;
  s->obj[n]=(obj_t){1,m->g,(uint8_t)a,m->du,0};                  /* a new UE object: its own nonce */
  s->bind[m->g]=(bind_t){1,(uint8_t)n,(uint8_t)a,m->du,(uint8_t)epoch_now(s,a),(uint8_t)(a==s->cur_no?s->inc:0)};
  s->lc[m->g]|=L_OBJ;
  out(s,(msg_t){.t=M_DLRRC,.cu=(uint8_t)n,.du=m->du,.assoc=(uint8_t)a,.g=m->g});   /* RRCSetup in a DL RRC Message Transfer */
}
static void h_rc(S*s,const msg_t*m){            /* rrc_CU_process_ue_context_release_complete, rrc_gNB.c */
  int cu=m->cu,a=m->assoc,du=m->du, ep=epoch_now(s,a);           /* epoch read at RRC time, oai.c */
  int holder=(cu>=1&&cu<=NNUM&&s->obj[cu].exists)?s->obj[cu].g:0;
  int legit=-1; for(int i=0;i<NCLAIM;i++){ if(legit_for(s,i,m))legit=i; if(real_but_stale(s,i,m))ev(Q_LEGIT_STALE_STAGE); }
  int legit_g=legit>=0?s->cl[legit].g:0;
  premise_claims(s);
  if(holder&&holder!=m->g) ev(Q_RC_OLD_NEW_HOLDS);
  /* nr_ebar_dl_release_complete_captured, oai.c: claim-level C-REL first, on every Release Complete */
  int ci=(cu>=1&&cu<=NNUM)?crel(s,cu,a,ep,du):-1;
  if(ci>=0){ check_cert_crel(s,ci,m); s->cl[ci].settled=1; ev(Q_CREL_CERT);
    if(holder&&holder!=s->cl[ci].g) ev(Q_CREL_CERT_NEW_HOLDS); }
  if(legit>=0){ ev(Q_LEGIT_RC); if(holder&&holder!=legit_g)ev(Q_LEGIT_RC_NEW_HOLDS);
    if(!s->cl[legit].certified) ev(V_PC_RRC); }
  if(m->flags&1){                                                /* tracked: route by the saved cookie, oai.c */
    int p=cookie_find(s,m->x);
    if(p<0||s->live[p].ue!=cu||s->live[p].assoc!=a||s->live[p].du!=du||!s->live[p].received) return;  /* stale cookie: handler stops */
    if(du_holds(s,s->live[p].serial)) ev(V_PA_REG_SAFE);
    if(m->serial&&m->serial!=s->live[p].serial) ev(V_PA_REG_ATTR);
    if(m->serial==s->live[p].serial&&m->g!=s->live[p].g) ev(O_CERT_OTHER_CMD);
    ev(Q_REG_CONSUME); s->lx[s->live[p].g]|=X_REL; free_live(s,p);
  }
  /* back in the RRC handler: UE context looked up by number, rrc_gNB.c; removed if an_release */
  if(cu>=1&&cu<=NNUM&&s->obj[cu].exists&&s->obj[cu].an_release){
    int og=s->obj[cu].g;
    /* Release Complete check: applied if the message names the holder's current F1 identity (the model has no handover), or if
     * the holder is detached (association lost: the core's command removes such a UE without F1 evidence) */
    if(RC1&&s->obj[cu].f1_assoc!=0&&!(s->obj[cu].f1_assoc==a&&s->obj[cu].f1_du==du)){
      ev(Q_RC1_NOT_APPLIED); if(m->serial&&m->serial==s->gs[og]) ev(O_RC1_OWN_NOT_APPLIED);
      return; }
    if(RC1&&s->obj[cu].f1_assoc==0&&og!=m->g&&!(m->serial&&m->serial==s->gs[og])){ ev(O_RC1_DETACHED_FOREIGN); remove_obj(s,cu); return; }
    if(og!=m->g){ if(m->serial&&m->serial==s->gs[og]) ev(O_OBJ_REMOVED_OTHER_CMD); else ev(V_PB_RC); }
    remove_obj(s,cu);
  }
}
static void h_relreq(S*s,const msg_t*m){        /* rrc_CU_process_ue_context_release_request, rrc_gNB.c + the release-request check */
  int cu=m->cu,a=m->assoc,du=m->du;
  if(!(cu>=1&&cu<=NNUM)||!s->obj[cu].exists){ if(AUTOGEN)rrc_queue_cmd(s,0,cu,a,du,1,m->g); return; }
  obj_t*o=&s->obj[cu];
  if(o->g!=m->g) ev(Q_RELREQ_OLD_NEW_HOLDS);
  if(RR1){ if(!(o->f1_assoc==a&&o->f1_du==du)){ ev(Q_RELREQ_IGNORED); return; } }   /* is_current: assoc number + DU UE id */
  else   { if(o->f1_assoc!=a) return; }                                             /* without the check: association only */
  if(o->g!=m->g) ev(V_PB_RELREQ);
  s->lc[o->g]|=L_CORE;                                           /* forwarded to the AMF */
}
static void h_setup(S*s,const msg_t*m){         /* F1 Setup Request (rrc_gNB_du.c); nr_ebar_r_du_resetup, oai.c */
  int a=m->assoc;
  out(s,(msg_t){.t=M_SETUPRESP,.assoc=(uint8_t)a});              /* Setup Response first (rrc_gNB_du.c) */
  as_open(s,a,DUID);                                             /* second epoch of this incarnation, DU id recorded */
  int ne=s->as[a].epoch;
  for(int i=0;i<NLIVE;i++) if(s->live[i].cookie&&s->live[i].du_id==DUID&&s->live[i].epoch<ne) free_live(s,i);  /* sweep, settles nothing */
  if(MUT_SETTLE_AT_SETUP){
    for(int i=0;i<NCLAIM;i++){ claim_t*c=&s->cl[i];
      if(c->used&&c->has_inst&&c->du_id==DUID&&c->epoch<ne&&!c->certified){ c->certified=1;c->kind=3;c->settled=1;
        if(du_holds(s,c->serial)) ev(V_PA_SETUP_SAFE); } }
  }
  if(has_older(s,DUID,ne)){                                      /* full Reset on the new association, gate closed */
    int txn=++s->next_txn;
    out(s,(msg_t){.t=M_RESET,.x=(uint8_t)txn,.assoc=(uint8_t)a});
    s->rec=(recov_t){1,(uint8_t)a,(uint8_t)ne,(uint8_t)txn,0,DUID};   /* a newer reset replaces it, claims.c */
  }
}
static void h_rack(S*s,const msg_t*m){          /* nr_ebar_r_reset_ack, oai.c; ebar_r_reset_ack, claims.c */
  int a=m->assoc, ep=epoch_now(s,a); recov_t*r=&s->rec;
  int ok=r->used&&!r->acked&&(MUT_ACK_ANY||(r->assoc==a&&r->epoch==ep&&r->txn==m->x));
  if(!ok){ ev(Q_ACK_IGNORED); return; }
  r->acked=1; int n=0;
  for(int i=0;i<NCLAIM;i++){ claim_t*c=&s->cl[i];                /* ebar_r_claims_cepoch, claims.c */
    if(c->used&&c->has_inst&&c->du_id==r->du_id&&c->epoch<r->epoch&&!c->certified){
      c->certified=1;c->kind=2;c->settled=1;n++;
      if(du_holds(s,c->serial)) ev(V_PA_ACK_SAFE);
      if(c->serial>m->serial) ev(V_PA_ACK_SCOPE); } }
  if(n) ev(Q_ACK_CERT);
}
static void h_lost(S*s,const msg_t*m){          /* rrc_CU_process_f1_lost_connection -> invalidate_du_connections */
  for(int n=1;n<=NNUM;n++) if(s->obj[n].exists&&s->obj[n].f1_assoc==m->assoc){ s->obj[n].f1_assoc=0; s->lc[s->obj[n].g]|=L_CORE; }
}
/* ------------------------------------------------------------------ CU: F1AP stage (reception) */
static void f1ap_stage(S*s,msg_t m){
  m.assoc=s->cur_no;
  if(m.t==M_RC){                                                 /* f1ap_cu_ue_context_management.c */
    int p=wire_find(s,m.cu,m.assoc,m.du), tracked=p>=0, accepted=0;
    if(tracked&&associated(s,p)&&s->live[p].transmitted&&!s->live[p].received){ accepted=1; s->live[p].received=1; }
    if(tracked&&!accepted){ ev(Q_RC_DROPPED_F1AP);               /* dropped, RRC never sees it */
      for(int i=0;i<NCLAIM;i++) if(legit_for(s,i,&m)) ev(V_PC_F1AP);
      return; }
    m.flags=(uint8_t)tracked; m.x=tracked?s->live[p].cookie:0;
  }
  m.mask=int_mask(s);
  q_push(s->rq,&s->nrq,RQ,m);
}
/* ------------------------------------------------------------------ CU: non-F1 steps on the RRC task */
static void do_begin(S*s,int g){                /* nr_ebar_dl_f1_begin -> ebar_f1_begin, oai.c, lifecycle.c */
  int n=s->bind[g].num; obj_t*o=&s->obj[n]; s->lc[g]|=L_BEG;
  int a=o->f1_assoc; if(!a) return;
  if(gate_closed(s,assoc_du(s,a))) return;                       /* oai.c */
  if(!(s->as[a].used&&s->as[a].live)) return;
  if(wire_find(s,n,a,o->f1_du)>=0) return;                       /* one live entry per (number, association, DU UE id) */
  for(int i=0;i<NLIVE;i++) if(!s->live[i].cookie){
    s->live[i]=(live_t){.cookie=++s->next_cookie,.ue=(uint8_t)n,.assoc=(uint8_t)a,.du=o->f1_du,.epoch=s->as[a].epoch,
                        .du_id=s->as[a].du_id,.g=(uint8_t)g,.serial=s->gs[g],.inc=(uint8_t)(a==s->cur_no?s->inc:0)};
    s->lc[g]|=L_TRK; return; }
}
static void do_retire(S*s,int g,int retret){    /* dl_terminal_report oai.c / ordinary timeout oai.c */
  bind_t*b=&s->bind[g]; int n=b->num; s->lc[g]|=L_RET;
  int ci=-1; for(int i=0;i<NCLAIM;i++) if(!s->cl[i].used){ci=i;break;}
  if(ci<0) return;
  claim_t*c=&s->cl[ci]; *c=(claim_t){.used=1,.g=(uint8_t)g,.ue=(uint8_t)n};
  int e=-1; for(int i=0;i<NLIVE;i++) if(s->live[i].cookie&&s->live[i].ue==n&&s->live[i].g==g) e=i;   /* snapshot, same_lifecycle */
  if(e>=0){ c->has_inst=1;c->assoc=s->live[e].assoc;c->epoch=s->live[e].epoch;c->du_id=s->live[e].du_id;
            c->cu_ue=(uint8_t)n;c->du=s->live[e].du;c->serial=s->gs[g];c->inc=s->live[e].inc; }
  else if(!(s->lc[g]&L_TRK)){                                    /* binding's stored qualification, oai.c */
            c->has_inst=1;c->assoc=b->assoc;c->epoch=b->epoch;c->du_id=(uint8_t)assoc_du(s,b->assoc);
            c->cu_ue=(uint8_t)n;c->du=b->du;c->serial=s->gs[g];c->inc=b->inc; }
  else ev(Q_CLAIM_NO_INSTANCE);                                  /* entry gone, reservation spent, no source set */
  if(c->has_inst){
    for(int j=0;j<NCLAIM;j++){ claim_t*o=&s->cl[j];              /* ebar_r_claims_release_sent: by number, association, DU UE id */
      if(o->used&&o->ue==n&&o->has_inst&&o->assoc==c->assoc&&o->du==c->du) o->release_sent=1; }
    if(retret&&e>=0) rrc_queue_cmd(s,s->live[e].cookie,n,c->assoc,c->du,0,g);   /* cookie-bearing, on the booking's own entry */
    else             rrc_queue_cmd(s,0,n,c->assoc,c->du,0,g);                   /* cookie-less (nr_ebar_r_send_du_release) */
  }
  if(s->obj[n].exists&&s->obj[n].g==g) s->lc[g]|=L_CORE;         /* core release only for the record's own UE object */
  premise_claims(s);
}
static void do_amf(S*s,int g){                  /* rrc_gNB_process_NGAP_UE_CONTEXT_RELEASE_COMMAND: lookup by number */
  int n=s->bind[g].num; s->lc[g]&=(uint8_t)~L_CORE; s->lx[g]|=X_AMF;
  if(!s->obj[n].exists) return;                 /* unknown UE: answered, nothing else */
  obj_t*o=&s->obj[n];
  if(o->g!=g) ev(V_PB_NGAP);
  o->an_release=1;
  if(o->f1_assoc) rrc_queue_cmd(s,0,n,o->f1_assoc,o->f1_du,1,o->g);   /* rrc_gNB_generate_RRCRelease: no cookie, RRC container */
  else remove_obj(s,n);                                              /* DU offline: removed without F1 evidence */
}
/* ------------------------------------------------------------------ DU */
/* physical removal, then nr_mac_trigger_release_complete_rc: the Release Complete carries the stored CU UE id */
static void du_release_ctx(S*s,int d,int for_g){
  ctx_t c=s->ctx[d]; memset(&s->ctx[d],0,sizeof(ctx_t));
  if(c.g!=for_g) ev(V_PB_DU);
  if(s->f1cu[d]){ if(s->up) q_push(s->d2c,&s->nd2c,DQ,(msg_t){.t=M_RC,.cu=s->f1cu[d],.du=(uint8_t)d,.g=(uint8_t)for_g,.serial=c.serial,.inc=s->inc});
                  s->f1cu[d]=0; }
  else ev(O_DU_REMOVED_NO_RC);
}
static void du_clear_all(S*s){                   /* du_clear_all_ue_states_cause: connected UEs, F1 data, no Release Complete */
  for(int d=0;d<NDU;d++) if(s->ctx[d].present){ memset(&s->ctx[d],0,sizeof(ctx_t)); s->f1cu[d]=0; }
}
static void du_proc(S*s,const msg_t*m){
  switch(m->t){
    case M_CMD:{                                 /* ue_context_release_command: lookup by DU UE id only */
      ctx_t*c=&s->ctx[m->du];
      if(!c->present) q_push(s->d2c,&s->nd2c,DQ,(msg_t){.t=M_RC,.cu=m->cu,.du=m->du,.g=m->g,.inc=s->inc});   /* echo of the command's ids */
      else if((m->flags&2)&&DEFER){ c->relpend=1; c->relg=m->g; }   /* RRC Release forwarded, removal by timer */
      else du_release_ctx(s,m->du,m->g);
    } break;
    case M_RESET:{                               /* f1_reset_cu_initiated: clear, then acknowledge */
      uint8_t marker=s->next_serial; du_clear_all(s);
      q_push(s->d2c,&s->nd2c,DQ,(msg_t){.t=M_RACK,.x=m->x,.serial=marker,.inc=s->inc});
    } break;
    case M_SETUPRESP: du_clear_all(s); s->du_setup=1; break;     /* f1_setup_response: "f1_setup_reinit" */
    case M_DLRRC: if(!s->f1cu[m->du]) s->f1cu[m->du]=m->cu; break;   /* dl_rrc_message_transfer: store the CU UE id if none */
  }
}

/* ------------------------------------------------------------------ transitions */
enum { A_ATTACH=1, A_DU_PROC, A_DU_RELREQ, A_DU_TIMER, A_DELIVER, A_F1TX, A_RRC, A_BEGIN, A_RETIRE, A_AMF, A_LEAVE, A_FAIL, A_RECONN, A_NONE };
static void expand(uint32_t idx){
  S s; memcpy(&s,&st[idx],sizeof s); int any=0;
#define TRY(A,A1,A2,...) do{ S n; memcpy(&n,&s,sizeof n); begin_tr(idx,A,A1,A2); __VA_ARGS__; any|=end_tr(&n); }while(0)
  for(int g=1;g<=NG;g++){
    if(!(s.lc[g]&L_ATT)&&s.up&&s.du_setup&&(g==1||(s.lc[1]&L_ATT)))
      for(int d=0;d<NDU;d++) if(!s.ctx[d].present&&(DUREUSE||!((s.du_ever>>d)&1)))
        TRY(A_ATTACH,g,d,{ n.ctx[d]=(ctx_t){.present=1,.g=(uint8_t)g,.serial=++n.next_serial}; n.gs[g]=n.next_serial; n.du_ever|=(uint8_t)(1<<d);
          n.lc[g]|=L_ATT; q_push(n.d2c,&n.nd2c,DQ,(msg_t){.t=M_INIT,.du=(uint8_t)d,.g=(uint8_t)g,.serial=n.next_serial,.inc=n.inc}); });
    for(int e=E_BEGIN;e<=E_LEAVE;e++) if(may_run(&s,g,e)){
      if(e==E_BEGIN)  TRY(A_BEGIN,g,0,{ ran(&n,g,e); do_begin(&n,g); });
      if(e==E_RETIRE){ TRY(A_RETIRE,g,0,{ do_retire(&n,g,0); });
                       if(own_entry(&s,g)>=0) TRY(A_RETIRE,g,1,{ do_retire(&n,g,1); }); }
      if(e==E_AMF)    TRY(A_AMF,g,0,{ ran(&n,g,e); do_amf(&n,g); });
      if(e==E_LEAVE)  TRY(A_LEAVE,g,0,{ ran(&n,g,e); remove_obj(&n,obj_of(&n,g)); n.lc[g]|=L_LEFT; });
    }
  }
  for(int d=0;d<NDU;d++) if(s.ctx[d].present&&s.ctx[d].relpend)       /* DU release timer: removal after a forwarded RRC Release */
    TRY(A_DU_TIMER,d,0,{ du_release_ctx(&n,d,n.ctx[d].relg); });
  if(s.up){
    for(int i=0;i<s.nc2d;i++){ if(ORD&&i)break; TRY(A_DU_PROC,i,0,{ msg_t m=q_take(n.c2d,&n.nc2d,i); du_proc(&n,&m); }); }
    for(int d=0;d<NDU;d++) if(s.ctx[d].present&&s.f1cu[d]&&!s.ctx[d].relreq&&s.du_setup)   /* nr_mac_request_release_ue: needs a stored CU UE id */
      TRY(A_DU_RELREQ,d,0,{ n.ctx[d].relreq=1; q_push(n.d2c,&n.nd2c,DQ,(msg_t){.t=M_RELREQ,.cu=n.f1cu[d],.du=(uint8_t)d,
            .g=n.ctx[d].g,.serial=n.ctx[d].serial,.inc=n.inc}); });
    for(int i=0;i<s.nd2c;i++){ if(ORD&&i)break; TRY(A_DELIVER,i,0,{ msg_t m=q_take(n.d2c,&n.nd2c,i); f1ap_stage(&n,m); }); }
    if(s.nfail<MAXFAIL) TRY(A_FAIL,0,0,{ n.up=0;n.du_setup=0; memset(n.d2c,0,sizeof(n.d2c));n.nd2c=0; memset(n.c2d,0,sizeof(n.c2d));n.nc2d=0;
          as_close(&n,n.cur_no); q_push(n.rq,&n.nrq,RQ,(msg_t){.t=R_LOST,.assoc=n.cur_no,.mask=int_mask(&n)}); n.nfail++; });
  } else {
    for(int same=0;same<=1;same++){
      if(same&&AR==0)continue; if(!same&&AR==1)continue; if(!same&&s.next_no>NAS)continue;
      TRY(A_RECONN,same,0,{ n.inc++; if(!same)n.cur_no=n.next_no++; as_open(&n,n.cur_no,0); n.up=1;
            q_push(n.d2c,&n.nd2c,DQ,(msg_t){.t=M_SETUP,.inc=n.inc}); });
    }
  }
  if(s.ntq) TRY(A_F1TX,0,0,{ msg_t m=q_take(n.tq,&n.ntq,0); f1_transmit(&n,m); });   /* F1AP task: transmit stage */
  if(s.nrq) TRY(A_RRC,0,0,{ msg_t m=q_take(n.rq,&n.nrq,0);
      switch(m.t){ case M_INIT:h_init(&n,&m);break; case M_RC:h_rc(&n,&m);break; case M_RELREQ:h_relreq(&n,&m);break;
                   case M_SETUP:h_setup(&n,&m);break; case M_RACK:h_rack(&n,&m);break; case R_LOST:h_lost(&n,&m);break; } });
  if(!any){ nterm++; begin_tr(idx,A_NONE,0,0);
    for(int i=0;i<NCLAIM;i++){ const claim_t*c=&s.cl[i]; if(c->used&&!c->certified&&c->has_inst&&!du_holds(&s,c->serial)) ev(O_STRANDED_TERMINAL); }
    for(int k=1;k<=NNUM;k++) if(s.obj[k].exists&&s.obj[k].an_release) ev(O_OBJ_STUCK_TERMINAL);
    for(int i=0;i<npend;i++){ int k=pend[i]; ecnt[k]++; if(!ehas[k]){ehas[k]=1;efirst[k]=idx;memcpy(eact[k],cact,3);} } }
}

/* ------------------------------------------------------------------ trace printing */
static void pmsg(const msg_t*m){
  switch(m->t){
    case M_INIT:   printf("InitialUL(du_ue=%d) [lifecycle %d, context #%d]",7+m->du,m->g,m->serial);break;
    case M_RC:     printf("ReleaseComplete(cu_ue=%d,du_ue=%d) [answers the command issued for lifecycle %d; %s]",m->cu,7+m->du,m->g,
                          m->serial?"real removal":"echo, no context");
                   if(m->serial)printf(" [removed context #%d]",m->serial); break;
    case M_RELREQ: printf("ReleaseRequest(cu_ue=%d,du_ue=%d) [DU context #%d of lifecycle %d]",m->cu,7+m->du,m->serial,m->g);break;
    case M_SETUP:  printf("F1SetupRequest [incarnation %d]",m->inc);break;
    case M_RACK:   printf("ResetAck(txn=%d)",m->x);break;
    case M_CMD:    printf("ReleaseCommand(cu_ue=%d,du_ue=%d%s) [issued for lifecycle %d]",m->cu,7+m->du,(m->flags&2)?",RRC container":"",m->g);break;
    case M_RESET:  printf("Reset(txn=%d)",m->x);break;
    case M_SETUPRESP: printf("F1SetupResponse");break;
    case M_DLRRC:  printf("DLRRCMessageTransfer(cu_ue=%d,du_ue=%d)",m->cu,7+m->du);break;
    case R_LOST:   printf("LostConnection(assoc=%d)",m->assoc);break;
    default: printf("?");
  }
}
static void pstep(const S*p,const uint8_t a[3]){
  switch(a[0]){
    case A_ATTACH: printf("DU   : a UE attaches (lifecycle %d), DU UE id %d",a[1],7+a[2]);break;
    case A_DU_PROC:{ msg_t m=up(p->c2d[a[1]]); printf("DU   : processes "); pmsg(&m);
      if(m.t==M_CMD){ const ctx_t*c=&p->ctx[m.du];
        if(!c->present)printf(" -> unknown id, echoes");
        else if((m.flags&2)&&DEFER)printf(" -> forwards RRC Release to its context #%d (lifecycle %d), removal pending",c->serial,c->g);
        else printf(" -> removes its context #%d (lifecycle %d)%s",c->serial,c->g,p->f1cu[m.du]?"":"; no CU UE id stored, no Release Complete"); }
      else if(m.t==M_RESET) printf(" -> clears every UE context, acknowledges");
      else if(m.t==M_SETUPRESP) printf(" -> clears every UE context (no Release Complete), cell active");
      else if(m.t==M_DLRRC) printf(p->f1cu[m.du]?" -> a CU UE id is already stored for that DU UE id, kept":" -> stores the CU UE id for that DU UE id"); }break;
    case A_DU_RELREQ:{ const ctx_t*c=&p->ctx[a[1]]; printf("DU   : sends ReleaseRequest(cu_ue=%d,du_ue=%d) for its context #%d (lifecycle %d)",p->f1cu[a[1]],7+a[1],c->serial,c->g);}break;
    case A_DU_TIMER:{ const ctx_t*c=&p->ctx[a[1]]; printf("DU   : release timer: removes its context #%d (lifecycle %d), du_ue=%d%s",c->serial,c->g,7+a[1],p->f1cu[a[1]]?"":"; no CU UE id stored, no Release Complete");}break;
    case A_DELIVER:{ msg_t m=up(p->d2c[a[1]]); printf("F1AP : CU receives on association number %d: ",p->cur_no); pmsg(&m);}break;
    case A_F1TX:{ msg_t m=up(p->tq[0]); printf("F1AP : CU transmit stage, association number %d: ",m.assoc); pmsg(&m);
                  if(m.t==M_CMD&&m.x)printf(" [cookie %d]",m.x); if(!(m.assoc==p->cur_no&&p->up))printf(" -> that association is not established, lost"); }break;
    case A_RRC:{ msg_t m=up(p->rq[0]); printf("RRC  : CU processes "); pmsg(&m);
                 if(m.t==M_RC)printf(" [assoc=%d tracked=%d]",m.assoc,m.flags&1); }break;
    case A_BEGIN:    printf("RRC  : a tracked procedure starts for lifecycle %d (registry entry on its tuple, if admitted)",a[1]);break;
    case A_RETIRE:   printf("RRC  : the timer retires lifecycle %d: claim opened, %s release command queued",a[1],a[2]?"cookie-bearing":"cookie-less");break;
    case A_AMF:      printf("RRC  : AMF release command issued for lifecycle %d (applied to the holder of its number; F1 release command with RRC container, or removal if the DU is offline)",a[1]);break;
    case A_LEAVE:    printf("RRC  : the UE object of lifecycle %d is removed through another path (no message of this DU)",a[1]);break;
    case A_FAIL:     printf("ENV  : association fails (messages in flight are lost)");break;
    case A_RECONN:   printf("ENV  : association re-established, %s association number; DU sends F1SetupRequest",a[1]?"same":"fresh");break;
    case A_NONE:     printf("(terminal state)");break;
  }
  printf("\n");
}
static void pstate(const S*s){
  printf("        state: incarnation %d %s, association number %d (epoch %d); DU contexts:",s->inc,s->up?"up":"down",s->cur_no,epoch_now(s,s->cur_no));
  for(int d=0;d<NDU;d++) if(s->ctx[d].present) printf(" [du_ue=%d #%d lifecycle %d stored cu_ue=%d%s]",7+d,s->ctx[d].serial,s->ctx[d].g,s->f1cu[d],s->ctx[d].relpend?" removal pending":"");
  printf("; CU objects:");
  for(int n=1;n<=NNUM;n++) if(s->obj[n].exists) printf(" [number %d lifecycle %d assoc=%d du_ue=%d an_release=%d]",n,s->obj[n].g,s->obj[n].f1_assoc,7+s->obj[n].f1_du,s->obj[n].an_release);
  printf("; registry:");
  for(int i=0;i<NLIVE;i++) if(s->live[i].cookie) printf(" [cookie %d (%d,%d,%d) epoch %d lifecycle %d q=%d tx=%d rx=%d]",s->live[i].cookie,s->live[i].ue,s->live[i].assoc,7+s->live[i].du,s->live[i].epoch,s->live[i].g,s->live[i].queued,s->live[i].transmitted,s->live[i].received);
  printf("; claims:");
  for(int i=0;i<NCLAIM;i++) if(s->cl[i].used){ const claim_t*c=&s->cl[i];
    if(c->has_inst) printf(" [lifecycle %d: (%d,%d,epoch %d,%d) du_id=%d sent=%d certified=%d context #%d]",c->g,c->cu_ue,c->assoc,c->epoch,7+c->du,c->du_id,c->release_sent,c->certified,c->serial);
    else printf(" [lifecycle %d: no instance]",c->g); }
  printf("\n");
}
static void ptrace(int k){
  static uint32_t path[4096]; int n=0; uint32_t i=efirst[k];
  while(i!=0&&n<4096){ path[n++]=i; i=par[i]; }
  int step=1;
  for(int j=n-1;j>=0;j--){ printf("      %2d. ",step++); pstep(&st[par[path[j]]],pact[path[j]]); }
  if(eact[k][0]!=A_NONE){ printf("      %2d. ",step); pstep(&st[efirst[k]],eact[k]); printf("        ^ the event fires on this step, taken from:\n"); }
  pstate(&st[efirst[k]]);
}

int main(int argc,char**argv){
  int traces=1, qtraces=0;
  for(int i=1;i<argc;i++){ char*eq=strchr(argv[i],'='); if(!eq)continue; *eq=0; int v=atoi(eq+1); int ok=0;
    if(!strcmp(argv[i],"TRACES")){traces=v;ok=1;} if(!strcmp(argv[i],"QTRACES")){qtraces=v;ok=1;}
    for(size_t k=0;k<sizeof(cfg)/sizeof(cfg[0]);k++) if(!strcmp(argv[i],cfg[k].n)){*cfg[k].v=v;ok=1;}
    if(!ok){fprintf(stderr,"unknown parameter %s\n",argv[i]);return 2;} }
  printf("config:"); for(size_t k=0;k<sizeof(cfg)/sizeof(cfg[0]);k++) printf(" %s=%d",cfg[k].n,*cfg[k].v); printf("\n");
  printf("bounds: lifecycles=%d numbers=%d du_ue_ids=%d assoc_numbers=%d queues(d2c,c2d,rrc,tx)=%d,%d,%d,%d state_bytes=%zu\n",NG,NNUM,NDU,NAS,DQ,CQ,RQ,TQ,sizeof(S));
  grow();
  S s0; memset(&s0,0,sizeof s0); s0.inc=1;s0.up=1;s0.du_setup=1;s0.cur_no=1;s0.next_no=2; s0.as[1]=(as_t){1,1,2,DUID}; s0.next_epoch=2;
  memcpy(&st[0],&s0,sizeof(S)); par[0]=0; dep[0]=0; nst=1; ht_put(0);
  uint32_t done=0; int incomplete=0;
  for(;done<nst;done++){ if(nst>(size_t)MAXSTATES){incomplete=1;break;} expand(done); }
  if(incomplete) printf("search: INCOMPLETE -- stopped at the state cap MAXSTATES=%d with %zu states stored and %u expanded; "
                        "the counts below cover the explored part only and absence of an event proves nothing\n",MAXSTATES,nst,done);
  printf("search: distinct_states=%zu distinct_transitions=%llu max_depth=%u terminal_states=%llu overflow_hits=%llu (%s)\n",
         nst,(unsigned long long)ntrans,maxdep,(unsigned long long)nterm,(unsigned long long)ovf_hits,
         incomplete?"INCOMPLETE":ovf_hits?"TRUNCATED":"no truncation");
  printf("queues: largest occupancy seen d2c=%d c2d=%d rrc=%d tx=%d (capacities %d,%d,%d,%d)\n",mq[0],mq[1],mq[2],mq[3],DQ,CQ,RQ,TQ);
  uint64_t pa=0,pb=0,pbdu=0,pbn=0,pc=0;
  for(int k=0;k<NVIOL;k++){ if(k<=V_PA_SETUP_SAFE)pa+=ecnt[k]; else if(k==V_PB_RC||k==V_PB_RELREQ)pb+=ecnt[k]; else if(k==V_PB_DU)pbdu+=ecnt[k];
    else if(k==V_PB_NGAP)pbn+=ecnt[k]; else pc+=ecnt[k]; }
#define VS(x) ((x)?"VIOLATED":"no violation"),(unsigned long long)(x)
  printf("result: P-a %s (%llu)  P-b[F1, CU object] %s (%llu)  P-b[DU context] %s (%llu)  P-b[NGAP] %s (%llu)  P-c %s (%llu)   [counts = distinct transitions]\n",
         VS(pa),VS(pb),VS(pbdu),VS(pbn),VS(pc));
  printf("events (count of distinct transitions on which each fires; terminal observations count states):\n");
  for(int k=0;k<NEV;k++) printf("  %-10s %10llu  %s\n",k<NVIOL?(ecnt[k]?"VIOLATION":"ok"):(ecnt[k]?"reached":"unreached"),(unsigned long long)ecnt[k],EN[k]);
  if(traces) for(int k=0;k<NVIOL;k++) if(ecnt[k]){ printf("  shortest trace to: %s\n",EN[k]); ptrace(k); }
  if(qtraces) for(int k=NVIOL;k<NEV;k++) if(ecnt[k]&&((qtraces>>1)||k==Q_TWO_CLAIMS_NUM||k==Q_TWO_CLAIMS_TUPLE||k==Q_LEGIT_RC_NEW_HOLDS
       ||k==Q_CREL_CERT_NEW_HOLDS||k==Q_RELREQ_IGNORED||k==Q_ACK_CERT||k==Q_ACK_IGNORED||k==Q_RC_OLD_NEW_HOLDS||k==Q_LEGIT_STALE_STAGE
       ||k==O_STRANDED_TERMINAL||k==O_DU_REMOVED_NO_RC||k==Q_CMD_DROPPED_TX)){
    printf("  first witness of: %s\n",EN[k]); ptrace(k); }
  return 0;
}

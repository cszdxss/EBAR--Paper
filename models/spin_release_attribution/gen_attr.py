#!/usr/bin/env python3
"""Write the Promela model of the Release Complete attribution for one configuration to stdout.

usage: python3 gen_attr.py [KEY=VALUE ...]     (integer keys, defaults in DEFAULTS)

  NU     number of UEs (1 or 2); each UE has a constant CU UE id = its index
  MAXF    total budget shared by untracked releases, repeats, cancels and closes
  QCAP    capacity of each SCTP direction queue, ICAP capacity of each ITTI queue
  MAXG    total number of DU context instances that may be created
  NHO     handover dispatches (budget, all UEs together)
  NUNT    untracked release commands (budget)
  NREP    repeated release commands (budget)
  NCAN    handover cancellations after target setup (budget)
  NCLOSE  association close events (budget; each may be followed by a re-open)
  TR      transport: 1 = T1 one ordered stream per association,
                     2 = T2a one stream per UE (stream = CU UE id),
                     3 = T2b one stream per UE context instance (chosen at setup),
                     4 = T3 no order at all inside an association direction
  DUL     DU lookup of a Release Command: 0 = by DU UE id only (OAI MAC),
                                          1 = by the (CU UE id, DU UE id) pair
  UNK     1 = DU answers a Release Command with unknown ids by a Release
              Complete echoing the ids (OAI MAC), 0 = DU stays silent
  DUDELAY 1 = DU may defer the release (RRC Release forwarded, context kept
              until a later DU step), 0 = DU releases on reception
  HOREL   1 = the CU RRC may dispatch a handover from a context for which it
              already queued an untracked release command
  CHK     property checked: 1 P1 (same instance), 2 P1w (instance released),
          3 P2 (settled at most once), 4 P3 (no false refusal without loss);
          witnesses (expected to be violated = reachable): 5 W1 correct settlement
          after a second dispatch, 6 W2 foreign Release Complete refused,
          7 W3 correct settlement on a reused (CU id, assoc, DU id) tuple
  Ablations (1 = check removed):
  A_NOTX   capture does not require `transmitted`
  A_NOEP   no epoch comparison anywhere (capture and transmit)
  A_NOEPC  no epoch comparison at capture only
  A_NOEPT  no epoch comparison at transmit only
  A_NODU   DU UE id not compared (capture wire_find and RRC consume check)
  A_NOONCE entry not single-use (capture ignores `received`, consume keeps entry)
  A_NOEXCL begin does not refuse when an entry for the tuple exists

Ghost fields (Msg.g, Msg.ans, Ent.g, rel[], setok[], lossy) are read only by assertions.
"""
import sys

DEFAULTS = dict(MAXF=2, QCAP=3, ICAP=3, NU=1, MAXG=4, NHO=3, NUNT=1, NREP=1, NCAN=1, NCLOSE=1, TR=1,
                DUL=0, UNK=1, DUDELAY=0, HOREL=0, CHK=1,
                A_NOTX=0, A_NOEP=0, A_NOEPC=0, A_NOEPT=0, A_NODU=0,
                A_NOONCE=0, A_NOEXCL=0)


def gen(cfg):
    c = dict(DEFAULTS)
    c.update(cfg)
    NU, MAXG, TR = c['NU'], c['MAXG'], c['TR']
    NCK = c['NHO'] + 2
    ep_cap = 0 if (c['A_NOEP'] or c['A_NOEPC']) else 1
    ep_tx = 0 if (c['A_NOEP'] or c['A_NOEPT']) else 1
    o = []
    w = o.append
    w('/* written by gen_attr.py: %s */' % ' '.join('%s=%d' % kv for kv in sorted(c.items())))
    w('#define NE 3')
    w('#define QC %d' % c['QCAP'])
    w('#define IQ %d' % c['ICAP'])
    w('#define MAXF %d' % c['MAXF'])
    w('#define NONE 255')
    w('#define SREQ 1\n#define RCMD 2\n#define SRSP 3\n#define SFAIL 4\n#define RCPL 5')
    w('#define SS 1\n#define ACT 2\n#define REL 3\n#define GONE 4')
    w('#define DROP 0\n#define TRK 1\n#define UNTR 2')
    w('typedef Msg { byte t; byte u; byte id; byte g; byte s; byte ans }')
    w('typedef Q { Msg m[QC]; byte n }')
    w('Q dl[2]; Q ul[2];  /* dl: CU->DU d, ul: DU d->CU (SCTP association d) */')
    w('typedef It { byte t; byte u; byte d; byte id; byte g; byte ck; byte s }')
    w('It iq[IQ]; byte iqn;  /* ITTI RRC -> TASK_CU_F1 (FIFO) */')
    w('typedef Rt { byte t; byte u; byte d; byte id; byte g; byte ans; bool tr; byte ck }')
    w('Rt rq[IQ]; byte rqn;  /* ITTI TASK_CU_F1 -> RRC (FIFO) */')
    w('typedef Ent { byte ck; byte ep; byte u; byte a; byte id; bool q; bool tx; bool rx; byte g }')
    w('Ent E[NE];  /* registry lives[]; g is ghost */')
    w('byte nck; byte aep[2]; bool alive[2]; byte nep;')
    w('byte c_u[%d]; byte c_d[%d]; byte c_id[%d]; byte c_st[%d]; byte c_s[%d]; byte c_ck[%d];'
      % ((MAXG + 1,) * 6))
    w('byte cur[%d]; byte ho_ph[%d]; byte ho_src[%d]; byte ho_tgt[%d]; byte ho_ck[%d];' % ((NU,) * 5))
    w('byte ng; byte nho; byte nunt; byte nrep; byte ncan; byte nclose; byte nf;')
    w('byte ctx[4]; byte dcu[4]; byte pend[4];  /* DU d slot d*2+id: instance, CU UE id, pending answer+1 */')
    w('bool rel[%d]; bool lossy; bool setok[%d]; byte nset[%d];' % (MAXG + 1, NCK, NCK))
    w('byte nrefuse;  /* begin refusals (witness only) */')
    w('byte i, j, k, p, x, v, idx, res, gs, gt, dd;')
    w('byte ok, acc, trk;')
    w('byte tt, tu, tid, tg, ts, tans, td, tck, ttr;')
    w('')
    # ---------------- registry (nr_ebar_f1_lifecycle.c) ----------------
    w('inline wire_find(U,A,D,R) { R=NE; i=0;')
    w('  do :: i<NE -> if :: R==NE && E[i].ck!=0 && E[i].u==U && E[i].a==A && E[i].id==D -> R=i :: else fi; i++')
    w('     :: else -> break od; i=0 }')
    nodu = '1' if c['A_NODU'] else '0'
    w('inline wire_find_cap(U,A,D,R) { R=NE; i=0;')
    w('  do :: i<NE -> if :: R==NE && E[i].ck!=0 && E[i].u==U && E[i].a==A && (%s || E[i].id==D) -> R=i :: else fi; i++' % nodu)
    w('     :: else -> break od; i=0 }')
    w('inline cookie_find(C,R) { R=NE; i=0;')
    w('  if :: C!=0 -> do :: i<NE -> if :: R==NE && E[i].ck==C -> R=i :: else fi; i++ :: else -> break od')
    w('     :: else fi; i=0 }')
    w('inline free_slot(R) { R=NE; i=0;')
    w('  do :: i<NE -> if :: R==NE && E[i].ck==0 -> R=i :: else fi; i++ :: else -> break od; i=0 }')
    w('inline clear_ent(P) { E[P].ck=0; E[P].ep=0; E[P].u=0; E[P].a=0; E[P].id=0; E[P].q=0; E[P].tx=0; E[P].rx=0; E[P].g=0 }')
    w('inline begin(U,A,D,G,CK) { CK=0;')
    w('  if :: alive[A] -> wire_find(U,A,D,p);')
    w('        if :: (%d || p==NE) -> free_slot(p);' % c['A_NOEXCL'])
    w('              if :: p<NE -> nck++; CK=nck; E[p].ck=CK; E[p].ep=aep[A]; E[p].u=U; E[p].a=A; E[p].id=D;')
    w('                    E[p].q=0; E[p].tx=0; E[p].rx=0; E[p].g=G :: else fi')
    w('           :: else fi')
    w('     :: else fi; p=0 }')
    w('inline command(C,U,A,D,TX,V) {')
    w('  if :: C==0 -> wire_find(U,A,D,p); V=(p<NE -> DROP : UNTR)')
    w('     :: else -> cookie_find(C,p);')
    w('        if :: p==NE -> V=DROP')
    w('           :: else ->')
    w('              if :: (E[p].u!=U || E[p].a!=A || E[p].id!=D || E[p].rx ||')
    w('                     !(alive[E[p].a] && (%d==0 || aep[E[p].a]==E[p].ep))) -> V=DROP' % ep_tx)
    w('                 :: else ->')
    w('                    if :: TX -> if :: (!E[p].q || E[p].tx) -> V=DROP :: else -> E[p].tx=1; V=TRK fi')
    w('                       :: else -> if :: E[p].q -> V=DROP :: else -> E[p].q=1; V=TRK fi fi')
    w('              fi')
    w('        fi')
    w('  fi; p=0 }')
    w('inline cancel_undispatched(C) { cookie_find(C,p);')
    w('  if :: p<NE && !E[p].q && !E[p].tx && !E[p].rx -> clear_ent(p) :: else fi; p=0 }')
    # ---------------- queues ----------------
    w('inline qpush(QX,T,U,ID,G,S,ANS) { assert(QX.n<QC); QX.m[QX.n].t=T; QX.m[QX.n].u=U; QX.m[QX.n].id=ID;')
    w('  QX.m[QX.n].g=G; QX.m[QX.n].s=S; QX.m[QX.n].ans=ANS; QX.n++ }')
    w('inline qtake(QX,IDX) { tt=QX.m[IDX].t; tu=QX.m[IDX].u; tid=QX.m[IDX].id; tg=QX.m[IDX].g; ts=QX.m[IDX].s; tans=QX.m[IDX].ans;')
    w('  j=IDX; do :: j+1<QX.n -> QX.m[j].t=QX.m[j+1].t; QX.m[j].u=QX.m[j+1].u; QX.m[j].id=QX.m[j+1].id;')
    w('    QX.m[j].g=QX.m[j+1].g; QX.m[j].s=QX.m[j+1].s; QX.m[j].ans=QX.m[j+1].ans; j++ :: else -> break od;')
    w('  QX.n--; QX.m[QX.n].t=0; QX.m[QX.n].u=0; QX.m[QX.n].id=0; QX.m[QX.n].g=0; QX.m[QX.n].s=0; QX.m[QX.n].ans=0; j=0 }')
    w('inline qflush(QX) { j=0; do :: j<QC -> QX.m[j].t=0; QX.m[j].u=0; QX.m[j].id=0; QX.m[j].g=0; QX.m[j].s=0; QX.m[j].ans=0; j++ :: else -> break od; QX.n=0; j=0 }')
    if TR == 1:
        w('inline pick(QX,IDX) { IDX=0 }')
    elif TR in (2, 3):
        w('inline pick(QX,IDX) { IDX=NONE; j=0;')
        w('  do :: j<QX.n -> ok=1; k=0;')
        w('        do :: k<j -> if :: QX.m[k].s==QX.m[j].s -> ok=0 :: else fi; k++ :: else -> break od;')
        w('        if :: ok && IDX==NONE -> if :: IDX=j :: skip fi :: else fi; j++')
        w('     :: else -> break od;')
        w('  if :: IDX==NONE -> IDX=0 :: else fi; j=0; k=0; ok=0 }')
    else:
        w('inline pick(QX,IDX) { IDX=0; do :: IDX+1<QX.n -> IDX++ :: break od }')
    w('inline ipush(T,U,D,ID,G,CK,S) { assert(iqn<IQ); iq[iqn].t=T; iq[iqn].u=U; iq[iqn].d=D; iq[iqn].id=ID;')
    w('  iq[iqn].g=G; iq[iqn].ck=CK; iq[iqn].s=S; iqn++ }')
    w('inline ipop() { tt=iq[0].t; tu=iq[0].u; td=iq[0].d; tid=iq[0].id; tg=iq[0].g; tck=iq[0].ck; ts=iq[0].s;')
    w('  j=0; do :: j+1<iqn -> iq[j].t=iq[j+1].t; iq[j].u=iq[j+1].u; iq[j].d=iq[j+1].d; iq[j].id=iq[j+1].id;')
    w('    iq[j].g=iq[j+1].g; iq[j].ck=iq[j+1].ck; iq[j].s=iq[j+1].s; j++ :: else -> break od;')
    w('  iqn--; iq[iqn].t=0; iq[iqn].u=0; iq[iqn].d=0; iq[iqn].id=0; iq[iqn].g=0; iq[iqn].ck=0; iq[iqn].s=0; j=0 }')
    w('inline rpush(T,U,D,ID,G,ANS,TR_,CK) { assert(rqn<IQ); rq[rqn].t=T; rq[rqn].u=U; rq[rqn].d=D; rq[rqn].id=ID;')
    w('  rq[rqn].g=G; rq[rqn].ans=ANS; rq[rqn].tr=TR_; rq[rqn].ck=CK; rqn++ }')
    w('inline rpop() { tt=rq[0].t; tu=rq[0].u; td=rq[0].d; tid=rq[0].id; tg=rq[0].g; tans=rq[0].ans; ttr=rq[0].tr; tck=rq[0].ck;')
    w('  j=0; do :: j+1<rqn -> rq[j].t=rq[j+1].t; rq[j].u=rq[j+1].u; rq[j].d=rq[j+1].d; rq[j].id=rq[j+1].id;')
    w('    rq[j].g=rq[j+1].g; rq[j].ans=rq[j+1].ans; rq[j].tr=rq[j+1].tr; rq[j].ck=rq[j+1].ck; j++ :: else -> break od;')
    w('  rqn--; rq[rqn].t=0; rq[rqn].u=0; rq[rqn].d=0; rq[rqn].id=0; rq[rqn].g=0; rq[rqn].ans=0; rq[rqn].tr=0; rq[rqn].ck=0; j=0 }')
    w('')
    # stream choice for a new instance
    if TR == 1 or TR == 4:
        stream = lambda u: 'c_s[gt]=0'
    elif TR == 2:
        stream = lambda u: 'c_s[gt]=%d' % u
    else:
        stream = lambda u: 'if :: c_s[gt]=0 :: c_s[gt]=1 fi'
    w('init {')
    w('  alive[0]=1; alive[1]=1; aep[0]=1; aep[1]=2; nep=2;')
    w('end_loop:')
    w('  do')
    for u in range(NU):
        # ---- CU RRC: initial attach / re-attach of UE u at a DU ----
        for d in range(2):
            w('  :: atomic { (cur[%d]==0 && ho_ph[%d]==0 && ng<%d && alive[%d] && iqn<IQ) ->' % (u, u, MAXG, d))
            w('       ng++; gt=ng; c_u[gt]=%d; c_d[gt]=%d; c_id[gt]=NONE; c_st[gt]=SS; %s;' % (u, d, stream(u)))
            w('       ipush(SREQ,%d,%d,NONE,gt,0,c_s[gt]); cur[%d]=gt;' % (u, d, u))
            w('       printf("STEP rrc attach ue=%d du=%d inst=%%d\\n", gt); gt=0 }' % (u, d))
        # ---- CU RRC: handover dispatch (rrc_gNB_mobility.c:621-628) ----
        src_ok = '(c_st[cur[%d]]==ACT || c_st[cur[%d]]==REL)' % (u, u) if c['HOREL'] else 'c_st[cur[%d]]==ACT' % u
        w('  :: atomic { (ho_ph[%d]==0 && nho<%d && cur[%d]!=0 && %s && c_id[cur[%d]]!=NONE' % (u, c['NHO'], u, src_ok, u))
        w('              && alive[1-c_d[cur[%d]]] && ng<%d && iqn<IQ) ->' % (u, MAXG))
        w('       nho++; gs=cur[%d]; dd=c_d[gs]; begin(%d,dd,c_id[gs],gs,x);' % (u, u))
        w('       if :: x==0 -> nrefuse++; printf("STEP rrc dispatch ue=%d src_inst=%%d REFUSED (busy/assoc)\\n", gs)' % u)
        w('          :: else -> wire_find(%d,dd,c_id[gs],p); ho_ck[%d]=E[p].ck; p=0;  /* nr_ebar_dl_f1_cookie: lookup by tuple */' % (u, u))
        w('             ng++; gt=ng; c_u[gt]=%d; c_d[gt]=1-dd; c_id[gt]=NONE; c_st[gt]=SS; %s;' % (u, stream(u)))
        w('             ipush(SREQ,%d,1-dd,NONE,gt,0,c_s[gt]); ho_src[%d]=gs; ho_tgt[%d]=gt; ho_ph[%d]=1;' % (u, u, u, u))
        w('             printf("STEP rrc dispatch ue=%d src_inst=%%d du=%%d duid=%%d begin_cookie=%%d used_cookie=%%d tgt_inst=%%d\\n", gs, dd, c_id[gs], x, ho_ck[%d], gt)' % (u, u))
        w('       fi; x=0; gs=0; gt=0; dd=0 }')
        # ---- CU RRC: handover complete -> tracked release command (rrc_gNB_mobility.c:524-541) ----
        w('  :: atomic { (ho_ph[%d]==2 && iqn<IQ) ->' % u)
        w('       gs=ho_src[%d]; command(ho_ck[%d],%d,c_d[gs],c_id[gs],0,v);' % (u, u, u))
        w('       if :: v!=DROP -> ipush(RCMD,%d,c_d[gs],c_id[gs],gs,ho_ck[%d],c_s[gs]) :: else fi;' % (u, u))
        w('       printf("STEP rrc ho_complete ue=%d release src_inst=%%d cookie=%%d queue_verdict=%%d\\n", gs, ho_ck[%d], v);' % (u, u))
        w('       c_st[gs]=REL; c_ck[gs]=ho_ck[%d]; cur[%d]=ho_tgt[%d]; ho_ph[%d]=0; ho_src[%d]=0; ho_tgt[%d]=0; ho_ck[%d]=0; gs=0; v=0 }' % ((u,) * 7))
        # ---- CU RRC: handover cancel after target setup ----
        w('  :: atomic { (ho_ph[%d]==2 && ncan<%d && nf<MAXF && iqn<IQ) ->' % (u, c['NCAN']))
        w('       ncan++; nf++; gt=ho_tgt[%d]; cancel_undispatched(ho_ck[%d]); command(0,%d,c_d[gt],c_id[gt],0,v);' % (u, u, u))
        w('       if :: v==UNTR -> ipush(RCMD,%d,c_d[gt],c_id[gt],gt,0,c_s[gt]) :: else fi;' % u)
        w('       printf("STEP rrc ho_cancel ue=%d cookie=%%d untracked release tgt_inst=%%d verdict=%%d\\n", ho_ck[%d], gt, v);' % (u, u))
        w('       c_st[gt]=REL; c_ck[gt]=0; ho_ph[%d]=0; ho_src[%d]=0; ho_tgt[%d]=0; ho_ck[%d]=0; gt=0; v=0 }' % ((u,) * 4))
        for g in range(1, MAXG + 1):
            # ---- CU RRC: untracked release command (UE release paths) ----
            w('  :: atomic { (c_u[%d]==%d && c_st[%d]==ACT && c_id[%d]!=NONE && !(ho_ph[%d]!=0 && ho_tgt[%d]==%d) && nunt<%d && nf<MAXF && iqn<IQ) ->'
              % (g, u, g, g, u, u, g, c['NUNT']))
            w('       nunt++; nf++; command(0,%d,c_d[%d],c_id[%d],0,v);' % (u, g, g))
            w('       printf("STEP rrc untracked_release ue=%d inst=%d duid=%%d verdict=%%d\\n", c_id[%d], v);' % (u, g, g))
            w('       if :: v==UNTR -> ipush(RCMD,%d,c_d[%d],c_id[%d],%d,0,c_s[%d]); c_st[%d]=REL; c_ck[%d]=0;' % (u, g, g, g, g, g, g))
            if c['HOREL']:
                w('             skip  /* HOREL: RRC keeps using the context */')
            else:
                w('             if :: cur[%d]==%d && ho_ph[%d]==0 -> cur[%d]=0 :: else fi' % (u, g, u, u))
            w('          :: else fi; v=0 }')
            # ---- CU RRC: repeated release command ----
            w('  :: atomic { (c_u[%d]==%d && c_st[%d]==REL && c_id[%d]!=NONE && nrep<%d && nf<MAXF && iqn<IQ) ->' % (g, u, g, g, c['NREP']))
            w('       nrep++; nf++; command(c_ck[%d],%d,c_d[%d],c_id[%d],0,v);' % (g, u, g, g))
            w('       if :: v!=DROP -> ipush(RCMD,%d,c_d[%d],c_id[%d],%d,c_ck[%d],c_s[%d]) :: else fi;' % (u, g, g, g, g, g))
            w('       printf("STEP rrc repeat_release ue=%d inst=%d cookie=%%d verdict=%%d\\n", c_ck[%d], v); v=0 }' % (u, g, g))
    # ---- CU F1 task: transmit head of ITTI queue (CU_send_UE_CONTEXT_RELEASE_COMMAND) ----
    w('  :: atomic { (iqn>0 && dl[iq[0].d].n<QC) -> ipop();')
    w('       if :: tt==SREQ -> if :: alive[td] -> qpush(dl[td],SREQ,tu,NONE,tg,ts,0) :: else fi;')
    w('             printf("STEP f1 send SetupReq ue=%d du=%d inst=%d alive=%d\\n", tu, td, tg, alive[td])')
    w('          :: tt==RCMD -> command(tck,tu,td,tid,1,v);')
    w('             if :: v!=DROP && alive[td] -> qpush(dl[td],RCMD,tu,tid,tg,ts,tck) :: else fi;')
    w('             printf("STEP f1 send RelCmd ue=%d du=%d duid=%d cookie=%d (meant inst=%d) verdict=%d alive=%d\\n", tu, td, tid, tck, tg, v, alive[td])')
    w('       fi; tt=0; tu=0; td=0; tid=0; tg=0; tck=0; ts=0; v=0 }')
    for d in range(2):
        # ---- DU d: process one CU->DU message ----
        w('  :: atomic { dl[%d].n>0 && ul[%d].n<QC -> pick(dl[%d],idx); qtake(dl[%d],idx);' % (d, d, d, d))
        w('       if :: tt==SREQ ->')
        w('             if :: ctx[%d]==0 -> x=0 :: ctx[%d]==0 -> x=1 :: (ctx[%d]!=0 && ctx[%d]!=0) -> x=NONE fi;' % (d * 2, d * 2 + 1, d * 2, d * 2 + 1))
        w('             if :: x!=NONE -> ctx[%d+x]=tg; dcu[%d+x]=tu; qpush(ul[%d],SRSP,tu,x,tg,ts,0);' % (d * 2, d * 2, d))
        w('                   printf("STEP du%d setup inst=%%d duid=%%d\\n", tg, x)' % d)
        w('                :: else -> qpush(ul[%d],SFAIL,tu,NONE,tg,ts,0); printf("STEP du%d setup_fail inst=%%d\\n", tg) fi' % (d, d))
        w('          :: tt==RCMD ->')
        lookup = 'ctx[%d+tid]!=0' % (d * 2) if c['DUL'] == 0 else '(ctx[%d+tid]!=0 && dcu[%d+tid]==tu)' % (d * 2, d * 2)
        w('             if :: %s -> x=ctx[%d+tid];' % (lookup, d * 2))
        if c['DUDELAY']:
            w('                   if :: pend[%d+tid]==0 -> pend[%d+tid]=tans+1; printf("STEP du%d defer_release inst=%%d duid=%%d (cmd cookie=%%d)\\n", x, tid, tans)' % (d * 2, d * 2, d))
            w('                      :: pend[%d+tid]==0 -> rel[x]=1; ctx[%d+tid]=0; dcu[%d+tid]=0; qpush(ul[%d],RCPL,tu,tid,x,ts,tans);' % (d * 2, d * 2, d * 2, d))
            w('                         printf("STEP du%d release inst=%%d duid=%%d -> RelCompl(ue=%%d,duid=%%d) answers cookie=%%d\\n", x, tid, tu, tid, tans)' % d)
            w('                      :: pend[%d+tid]!=0 -> rel[x]=1; ctx[%d+tid]=0; dcu[%d+tid]=0; pend[%d+tid]=0; qpush(ul[%d],RCPL,tu,tid,x,ts,tans);' % (d * 2, d * 2, d * 2, d * 2, d))
            w('                         printf("STEP du%d release(pending) inst=%%d duid=%%d -> RelCompl(ue=%%d,duid=%%d) answers cookie=%%d\\n", x, tid, tu, tid, tans)' % d)
            w('                   fi')
        else:
            w('                   rel[x]=1; ctx[%d+tid]=0; dcu[%d+tid]=0; qpush(ul[%d],RCPL,tu,tid,x,ts,tans);' % (d * 2, d * 2, d))
            w('                   printf("STEP du%d release inst=%%d duid=%%d -> RelCompl(ue=%%d,duid=%%d) answers cookie=%%d\\n", x, tid, tu, tid, tans)' % d)
        w('                :: else ->')
        if c['UNK']:
            w('                   qpush(ul[%d],RCPL,tu,tid,0,ts,tans); printf("STEP du%d unknown ids (ue=%%d,duid=%%d) -> RelCompl echo, releases nothing, answers cookie=%%d\\n", tu, tid, tans)' % (d, d))
        else:
            w('                   printf("STEP du%d unknown ids (ue=%%d,duid=%%d) -> silent\\n", tu, tid)' % d)
        w('             fi')
        w('       fi; idx=0; x=0; tt=0; tu=0; tid=0; tg=0; ts=0; tans=0 }')
        if c['DUDELAY']:
            for sl in range(2):
                w('  :: atomic { pend[%d]!=0 && ul[%d].n<QC -> x=ctx[%d]; rel[x]=1; qpush(ul[%d],RCPL,dcu[%d],%d,x,c_s[x],pend[%d]-1);'
                  % (d * 2 + sl, d, d * 2 + sl, d, d * 2 + sl, sl, d * 2 + sl))
                w('       printf("STEP du%d deferred release inst=%%d duid=%d -> RelCompl answers cookie=%%d\\n", x, pend[%d]-1);' % (d, sl, d * 2 + sl))
                w('       ctx[%d]=0; dcu[%d]=0; pend[%d]=0; x=0 }' % ((d * 2 + sl,) * 3))
        # ---- CU F1 task: receive one DU->CU message (CU_handle_UE_CONTEXT_RELEASE_COMPLETE) ----
        w('  :: atomic { ul[%d].n>0 && rqn<IQ -> pick(ul[%d],idx); qtake(ul[%d],idx);' % (d, d, d))
        w('       if :: tt==SRSP || tt==SFAIL -> rpush(tt,tu,%d,tid,tg,0,0,0)' % d)
        w('          :: tt==RCPL ->')
        w('             wire_find_cap(tu,%d,tid,p); trk=(p<NE); acc=0; x=0;' % d)
        w('             if :: p<NE -> x=E[p].ck;')
        w('                   if :: ((%d==0 || (alive[E[p].a] && aep[E[p].a]==E[p].ep)) && alive[E[p].a]) && (%d || E[p].tx) && (%d || !E[p].rx) -> acc=1; E[p].rx=1'
          % (ep_cap, c['A_NOTX'], c['A_NOONCE']))
        w('                      :: else fi')
        w('                :: else fi;')
        w('             printf("STEP f1 recv RelCompl(ue=%%d,duid=%%d) from du%d [ghost: released inst=%%d, answers cookie=%%d] tracked=%%d accepted=%%d entry_cookie=%%d entry_inst=%%d\\n", tu, tid, tg, tans, trk, acc, x, (p<NE -> E[p].g : 0));' % d)
        if c['CHK'] == 1:
            w('             if :: acc -> assert(tg == E[p].g)  /* P1 */ :: else fi;')
        if c['CHK'] == 2:
            w('             if :: acc -> assert(rel[E[p].g])  /* P1w */ :: else fi;')
        w('             if :: acc && tg==E[p].g -> setok[E[p].ck]=1 :: else fi;')
        if c['CHK'] == 6:
            w('             if :: (trk && !acc && tg!=E[p].g) -> assert(0)  /* W2 witness: a foreign RelCompl is refused */ :: else fi;')
        if c['CHK'] == 4:
            w('             if :: (tans!=0 && !lossy) -> assert((acc && x==tans) || setok[tans])  /* P3 */ :: else fi;')
        w('             if :: (trk && !acc) -> skip  /* dropped by the F1 task */')
        w('                :: else -> rpush(RCPL,tu,%d,tid,tg,tans,trk,x) fi' % d)
        w('       fi; p=0; idx=0; x=0; acc=0; trk=0; tt=0; tu=0; tid=0; tg=0; ts=0; tans=0 }')
        # ---- association close / re-open (f1ap_cu_task.c) ----
        w('  :: atomic { alive[%d] && nclose<%d && nf<MAXF -> nclose++; nf++; lossy=1; qflush(dl[%d]); qflush(ul[%d]);' % (d, c['NCLOSE'], d, d))
        w('       i=0; do :: i<2 -> if :: ctx[%d+i]!=0 -> rel[ctx[%d+i]]=1; ctx[%d+i]=0; dcu[%d+i]=0; pend[%d+i]=0 :: else fi; i++ :: else -> break od; i=0;' % ((d * 2,) * 5))
        w('       alive[%d]=0;  /* ebar_f1_association_close */' % d)
        w('       k=1; do :: k<=%d -> if :: c_d[k]==%d && c_st[k]!=0 && c_st[k]!=GONE -> c_st[k]=GONE :: else fi; k++ :: else -> break od; k=0;' % (MAXG, d))
        for u in range(NU):
            w('       if :: cur[%d]!=0 && c_d[cur[%d]]==%d && ho_ph[%d]==0 -> cur[%d]=0 :: else fi;' % (u, u, d, u, u))
            w('       if :: ho_ph[%d]!=0 && (c_d[ho_src[%d]]==%d || c_d[ho_tgt[%d]]==%d) ->' % (u, u, d, u, d))
            w('             if :: cancel_undispatched(ho_ck[%d]) :: skip fi;' % u)
            w('             if :: c_d[ho_src[%d]]==%d -> cur[%d]=0 :: else -> cur[%d]=ho_src[%d] fi;' % (u, d, u, u, u))
            w('             ho_ph[%d]=0; ho_src[%d]=0; ho_tgt[%d]=0; ho_ck[%d]=0' % ((u,) * 4))
            w('          :: else fi;')
        w('       printf("STEP close association du%d (in-flight lost, DU contexts released)\\n") }' % d)
        w('  :: atomic { !alive[%d] -> nep++; aep[%d]=nep; alive[%d]=1; printf("STEP reopen association du%d epoch=%%d\\n", nep) }' % (d, d, d, d))
    # ---- CU RRC: process head of F1->RRC queue ----
    w('  :: atomic { rqn>0 -> rpop();')
    w('       if :: tt==SRSP -> if :: c_st[tg]==SS -> c_st[tg]=ACT; c_id[tg]=tid :: else fi;')
    for u in range(NU):
        w('             if :: tu==%d && ho_ph[%d]==1 && ho_tgt[%d]==tg && c_st[tg]==ACT -> ho_ph[%d]=2 :: else fi;' % (u, u, u, u))
    w('             printf("STEP rrc SetupResp inst=%d duid=%d\\n", tg, tid)')
    w('          :: tt==SFAIL -> if :: c_st[tg]==SS -> c_st[tg]=GONE :: else fi;')
    for u in range(NU):
        w('             if :: tu==%d && cur[%d]==tg -> cur[%d]=0 :: else fi;' % (u, u, u))
        w('             if :: tu==%d && ho_ph[%d]!=0 && ho_tgt[%d]==tg -> cancel_undispatched(ho_ck[%d]); ho_ph[%d]=0; ho_src[%d]=0; ho_tgt[%d]=0; ho_ck[%d]=0 :: else fi;' % ((u,) * 8))
    w('             printf("STEP rrc SetupFail inst=%d\\n", tg)')
    w('          :: tt==RCPL ->')
    w('             if :: !ttr -> printf("STEP rrc untracked RelCompl(ue=%d,duid=%d) processed normally\\n", tu, tid);')
    w('                   k=1; do :: k<=%d -> if :: c_u[k]==tu && c_d[k]==td && c_id[k]==tid && c_st[k]==REL -> c_st[k]=GONE; break :: else fi; k++ :: else -> break od; k=0' % MAXG)
    w('                :: else -> /* nr_ebar_dl_release_complete_captured */')
    w('                   cookie_find(tck,p);')
    w('                   if :: p<NE && E[p].u==tu && E[p].a==td && (%s || E[p].id==tid) && E[p].rx ->' % nodu)
    w('                         nset[tck]++;')
    if c['CHK'] == 3:
        w('                         assert(nset[tck]<=1);  /* P2 */')
    if c['CHK'] == 7:
        w('                         k=1; do :: k<E[p].g -> if :: (tg==E[p].g && c_u[k]==E[p].u && c_d[k]==E[p].a && c_id[k]==E[p].id) -> assert(0)  /* W3 witness: correct settlement on a reused (CU id, assoc, DU id) tuple */ :: else fi; k++ :: else -> break od; k=0;')
    if c['CHK'] == 5:
        w('                         assert(tg!=E[p].g || nho<2);  /* W1 witness: a correct settlement after a second dispatch */')
    w('                         printf("STEP rrc SETTLE cookie=%d entry_inst=%d by RelCompl[ghost inst=%d]\\n", tck, E[p].g, tg);')
    w('                         if :: c_st[E[p].g]==REL -> c_st[E[p].g]=GONE :: else fi;')
    w('                         if :: %d -> skip :: else -> clear_ent(p) fi' % c['A_NOONCE'])
    w('                      :: else -> printf("STEP rrc stale_cookie ignored cookie=%d\\n", tck)')
    if c['CHK'] == 4:
        w('                         ; assert(lossy || tans==0 || setok[tans])  /* P3 at RRC */')
    w('                   fi; p=0')
    w('             fi')
    w('       fi; tt=0; tu=0; td=0; tid=0; tg=0; tans=0; ttr=0; tck=0 }')
    w('  od')
    w('}')
    return '\n'.join(o) + '\n'


if __name__ == '__main__':
    cfg = {}
    for a in sys.argv[1:]:
        kk, vv = a.split('=')
        cfg[kk] = int(vv)
    sys.stdout.write(gen(cfg))

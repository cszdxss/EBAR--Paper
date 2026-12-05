/* written by gen_attr.py: A_NODU=0 A_NOEP=0 A_NOEPC=0 A_NOEPT=0 A_NOEXCL=0 A_NOONCE=0 A_NOTX=0 CHK=1 DUDELAY=0 DUL=0 HOREL=0 ICAP=3 MAXF=2 MAXG=4 NCAN=1 NCLOSE=1 NHO=3 NREP=0 NU=1 NUNT=1 QCAP=3 TR=3 UNK=1 */
#define NE 3
#define QC 3
#define IQ 3
#define MAXF 2
#define NONE 255
#define SREQ 1
#define RCMD 2
#define SRSP 3
#define SFAIL 4
#define RCPL 5
#define SS 1
#define ACT 2
#define REL 3
#define GONE 4
#define DROP 0
#define TRK 1
#define UNTR 2
typedef Msg { byte t; byte u; byte id; byte g; byte s; byte ans }
typedef Q { Msg m[QC]; byte n }
Q dl[2]; Q ul[2];  /* dl: CU->DU d, ul: DU d->CU (SCTP association d) */
typedef It { byte t; byte u; byte d; byte id; byte g; byte ck; byte s }
It iq[IQ]; byte iqn;  /* ITTI RRC -> TASK_CU_F1 (FIFO) */
typedef Rt { byte t; byte u; byte d; byte id; byte g; byte ans; bool tr; byte ck }
Rt rq[IQ]; byte rqn;  /* ITTI TASK_CU_F1 -> RRC (FIFO) */
typedef Ent { byte ck; byte ep; byte u; byte a; byte id; bool q; bool tx; bool rx; byte g }
Ent E[NE];  /* registry lives[]; g is ghost */
byte nck; byte aep[2]; bool alive[2]; byte nep;
byte c_u[5]; byte c_d[5]; byte c_id[5]; byte c_st[5]; byte c_s[5]; byte c_ck[5];
byte cur[1]; byte ho_ph[1]; byte ho_src[1]; byte ho_tgt[1]; byte ho_ck[1];
byte ng; byte nho; byte nunt; byte nrep; byte ncan; byte nclose; byte nf;
byte ctx[4]; byte dcu[4]; byte pend[4];  /* DU d slot d*2+id: instance, CU UE id, pending answer+1 */
bool rel[5]; bool lossy; bool setok[5]; byte nset[5];
byte nrefuse;  /* begin refusals (witness only) */
byte i, j, k, p, x, v, idx, res, gs, gt, dd;
byte ok, acc, trk;
byte tt, tu, tid, tg, ts, tans, td, tck, ttr;

inline wire_find(U,A,D,R) { R=NE; i=0;
  do :: i<NE -> if :: R==NE && E[i].ck!=0 && E[i].u==U && E[i].a==A && E[i].id==D -> R=i :: else fi; i++
     :: else -> break od; i=0 }
inline wire_find_cap(U,A,D,R) { R=NE; i=0;
  do :: i<NE -> if :: R==NE && E[i].ck!=0 && E[i].u==U && E[i].a==A && (0 || E[i].id==D) -> R=i :: else fi; i++
     :: else -> break od; i=0 }
inline cookie_find(C,R) { R=NE; i=0;
  if :: C!=0 -> do :: i<NE -> if :: R==NE && E[i].ck==C -> R=i :: else fi; i++ :: else -> break od
     :: else fi; i=0 }
inline free_slot(R) { R=NE; i=0;
  do :: i<NE -> if :: R==NE && E[i].ck==0 -> R=i :: else fi; i++ :: else -> break od; i=0 }
inline clear_ent(P) { E[P].ck=0; E[P].ep=0; E[P].u=0; E[P].a=0; E[P].id=0; E[P].q=0; E[P].tx=0; E[P].rx=0; E[P].g=0 }
inline begin(U,A,D,G,CK) { CK=0;
  if :: alive[A] -> wire_find(U,A,D,p);
        if :: (0 || p==NE) -> free_slot(p);
              if :: p<NE -> nck++; CK=nck; E[p].ck=CK; E[p].ep=aep[A]; E[p].u=U; E[p].a=A; E[p].id=D;
                    E[p].q=0; E[p].tx=0; E[p].rx=0; E[p].g=G :: else fi
           :: else fi
     :: else fi; p=0 }
inline command(C,U,A,D,TX,V) {
  if :: C==0 -> wire_find(U,A,D,p); V=(p<NE -> DROP : UNTR)
     :: else -> cookie_find(C,p);
        if :: p==NE -> V=DROP
           :: else ->
              if :: (E[p].u!=U || E[p].a!=A || E[p].id!=D || E[p].rx ||
                     !(alive[E[p].a] && (1==0 || aep[E[p].a]==E[p].ep))) -> V=DROP
                 :: else ->
                    if :: TX -> if :: (!E[p].q || E[p].tx) -> V=DROP :: else -> E[p].tx=1; V=TRK fi
                       :: else -> if :: E[p].q -> V=DROP :: else -> E[p].q=1; V=TRK fi fi
              fi
        fi
  fi; p=0 }
inline cancel_undispatched(C) { cookie_find(C,p);
  if :: p<NE && !E[p].q && !E[p].tx && !E[p].rx -> clear_ent(p) :: else fi; p=0 }
inline qpush(QX,T,U,ID,G,S,ANS) { assert(QX.n<QC); QX.m[QX.n].t=T; QX.m[QX.n].u=U; QX.m[QX.n].id=ID;
  QX.m[QX.n].g=G; QX.m[QX.n].s=S; QX.m[QX.n].ans=ANS; QX.n++ }
inline qtake(QX,IDX) { tt=QX.m[IDX].t; tu=QX.m[IDX].u; tid=QX.m[IDX].id; tg=QX.m[IDX].g; ts=QX.m[IDX].s; tans=QX.m[IDX].ans;
  j=IDX; do :: j+1<QX.n -> QX.m[j].t=QX.m[j+1].t; QX.m[j].u=QX.m[j+1].u; QX.m[j].id=QX.m[j+1].id;
    QX.m[j].g=QX.m[j+1].g; QX.m[j].s=QX.m[j+1].s; QX.m[j].ans=QX.m[j+1].ans; j++ :: else -> break od;
  QX.n--; QX.m[QX.n].t=0; QX.m[QX.n].u=0; QX.m[QX.n].id=0; QX.m[QX.n].g=0; QX.m[QX.n].s=0; QX.m[QX.n].ans=0; j=0 }
inline qflush(QX) { j=0; do :: j<QC -> QX.m[j].t=0; QX.m[j].u=0; QX.m[j].id=0; QX.m[j].g=0; QX.m[j].s=0; QX.m[j].ans=0; j++ :: else -> break od; QX.n=0; j=0 }
inline pick(QX,IDX) { IDX=NONE; j=0;
  do :: j<QX.n -> ok=1; k=0;
        do :: k<j -> if :: QX.m[k].s==QX.m[j].s -> ok=0 :: else fi; k++ :: else -> break od;
        if :: ok && IDX==NONE -> if :: IDX=j :: skip fi :: else fi; j++
     :: else -> break od;
  if :: IDX==NONE -> IDX=0 :: else fi; j=0; k=0; ok=0 }
inline ipush(T,U,D,ID,G,CK,S) { assert(iqn<IQ); iq[iqn].t=T; iq[iqn].u=U; iq[iqn].d=D; iq[iqn].id=ID;
  iq[iqn].g=G; iq[iqn].ck=CK; iq[iqn].s=S; iqn++ }
inline ipop() { tt=iq[0].t; tu=iq[0].u; td=iq[0].d; tid=iq[0].id; tg=iq[0].g; tck=iq[0].ck; ts=iq[0].s;
  j=0; do :: j+1<iqn -> iq[j].t=iq[j+1].t; iq[j].u=iq[j+1].u; iq[j].d=iq[j+1].d; iq[j].id=iq[j+1].id;
    iq[j].g=iq[j+1].g; iq[j].ck=iq[j+1].ck; iq[j].s=iq[j+1].s; j++ :: else -> break od;
  iqn--; iq[iqn].t=0; iq[iqn].u=0; iq[iqn].d=0; iq[iqn].id=0; iq[iqn].g=0; iq[iqn].ck=0; iq[iqn].s=0; j=0 }
inline rpush(T,U,D,ID,G,ANS,TR_,CK) { assert(rqn<IQ); rq[rqn].t=T; rq[rqn].u=U; rq[rqn].d=D; rq[rqn].id=ID;
  rq[rqn].g=G; rq[rqn].ans=ANS; rq[rqn].tr=TR_; rq[rqn].ck=CK; rqn++ }
inline rpop() { tt=rq[0].t; tu=rq[0].u; td=rq[0].d; tid=rq[0].id; tg=rq[0].g; tans=rq[0].ans; ttr=rq[0].tr; tck=rq[0].ck;
  j=0; do :: j+1<rqn -> rq[j].t=rq[j+1].t; rq[j].u=rq[j+1].u; rq[j].d=rq[j+1].d; rq[j].id=rq[j+1].id;
    rq[j].g=rq[j+1].g; rq[j].ans=rq[j+1].ans; rq[j].tr=rq[j+1].tr; rq[j].ck=rq[j+1].ck; j++ :: else -> break od;
  rqn--; rq[rqn].t=0; rq[rqn].u=0; rq[rqn].d=0; rq[rqn].id=0; rq[rqn].g=0; rq[rqn].ans=0; rq[rqn].tr=0; rq[rqn].ck=0; j=0 }

init {
  alive[0]=1; alive[1]=1; aep[0]=1; aep[1]=2; nep=2;
end_loop:
  do
  :: atomic { (cur[0]==0 && ho_ph[0]==0 && ng<4 && alive[0] && iqn<IQ) ->
       ng++; gt=ng; c_u[gt]=0; c_d[gt]=0; c_id[gt]=NONE; c_st[gt]=SS; if :: c_s[gt]=0 :: c_s[gt]=1 fi;
       ipush(SREQ,0,0,NONE,gt,0,c_s[gt]); cur[0]=gt;
       printf("STEP rrc attach ue=0 du=0 inst=%d\n", gt); gt=0 }
  :: atomic { (cur[0]==0 && ho_ph[0]==0 && ng<4 && alive[1] && iqn<IQ) ->
       ng++; gt=ng; c_u[gt]=0; c_d[gt]=1; c_id[gt]=NONE; c_st[gt]=SS; if :: c_s[gt]=0 :: c_s[gt]=1 fi;
       ipush(SREQ,0,1,NONE,gt,0,c_s[gt]); cur[0]=gt;
       printf("STEP rrc attach ue=0 du=1 inst=%d\n", gt); gt=0 }
  :: atomic { (ho_ph[0]==0 && nho<3 && cur[0]!=0 && c_st[cur[0]]==ACT && c_id[cur[0]]!=NONE
              && alive[1-c_d[cur[0]]] && ng<4 && iqn<IQ) ->
       nho++; gs=cur[0]; dd=c_d[gs]; begin(0,dd,c_id[gs],gs,x);
       if :: x==0 -> nrefuse++; printf("STEP rrc dispatch ue=0 src_inst=%d REFUSED (busy/assoc)\n", gs)
          :: else -> wire_find(0,dd,c_id[gs],p); ho_ck[0]=E[p].ck; p=0;  /* nr_ebar_dl_f1_cookie: lookup by tuple */
             ng++; gt=ng; c_u[gt]=0; c_d[gt]=1-dd; c_id[gt]=NONE; c_st[gt]=SS; if :: c_s[gt]=0 :: c_s[gt]=1 fi;
             ipush(SREQ,0,1-dd,NONE,gt,0,c_s[gt]); ho_src[0]=gs; ho_tgt[0]=gt; ho_ph[0]=1;
             printf("STEP rrc dispatch ue=0 src_inst=%d du=%d duid=%d begin_cookie=%d used_cookie=%d tgt_inst=%d\n", gs, dd, c_id[gs], x, ho_ck[0], gt)
       fi; x=0; gs=0; gt=0; dd=0 }
  :: atomic { (ho_ph[0]==2 && iqn<IQ) ->
       gs=ho_src[0]; command(ho_ck[0],0,c_d[gs],c_id[gs],0,v);
       if :: v!=DROP -> ipush(RCMD,0,c_d[gs],c_id[gs],gs,ho_ck[0],c_s[gs]) :: else fi;
       printf("STEP rrc ho_complete ue=0 release src_inst=%d cookie=%d queue_verdict=%d\n", gs, ho_ck[0], v);
       c_st[gs]=REL; c_ck[gs]=ho_ck[0]; cur[0]=ho_tgt[0]; ho_ph[0]=0; ho_src[0]=0; ho_tgt[0]=0; ho_ck[0]=0; gs=0; v=0 }
  :: atomic { (ho_ph[0]==2 && ncan<1 && nf<MAXF && iqn<IQ) ->
       ncan++; nf++; gt=ho_tgt[0]; cancel_undispatched(ho_ck[0]); command(0,0,c_d[gt],c_id[gt],0,v);
       if :: v==UNTR -> ipush(RCMD,0,c_d[gt],c_id[gt],gt,0,c_s[gt]) :: else fi;
       printf("STEP rrc ho_cancel ue=0 cookie=%d untracked release tgt_inst=%d verdict=%d\n", ho_ck[0], gt, v);
       c_st[gt]=REL; c_ck[gt]=0; ho_ph[0]=0; ho_src[0]=0; ho_tgt[0]=0; ho_ck[0]=0; gt=0; v=0 }
  :: atomic { (c_u[1]==0 && c_st[1]==ACT && c_id[1]!=NONE && !(ho_ph[0]!=0 && ho_tgt[0]==1) && nunt<1 && nf<MAXF && iqn<IQ) ->
       nunt++; nf++; command(0,0,c_d[1],c_id[1],0,v);
       printf("STEP rrc untracked_release ue=0 inst=1 duid=%d verdict=%d\n", c_id[1], v);
       if :: v==UNTR -> ipush(RCMD,0,c_d[1],c_id[1],1,0,c_s[1]); c_st[1]=REL; c_ck[1]=0;
             if :: cur[0]==1 && ho_ph[0]==0 -> cur[0]=0 :: else fi
          :: else fi; v=0 }
  :: atomic { (c_u[1]==0 && c_st[1]==REL && c_id[1]!=NONE && nrep<0 && nf<MAXF && iqn<IQ) ->
       nrep++; nf++; command(c_ck[1],0,c_d[1],c_id[1],0,v);
       if :: v!=DROP -> ipush(RCMD,0,c_d[1],c_id[1],1,c_ck[1],c_s[1]) :: else fi;
       printf("STEP rrc repeat_release ue=0 inst=1 cookie=%d verdict=%d\n", c_ck[1], v); v=0 }
  :: atomic { (c_u[2]==0 && c_st[2]==ACT && c_id[2]!=NONE && !(ho_ph[0]!=0 && ho_tgt[0]==2) && nunt<1 && nf<MAXF && iqn<IQ) ->
       nunt++; nf++; command(0,0,c_d[2],c_id[2],0,v);
       printf("STEP rrc untracked_release ue=0 inst=2 duid=%d verdict=%d\n", c_id[2], v);
       if :: v==UNTR -> ipush(RCMD,0,c_d[2],c_id[2],2,0,c_s[2]); c_st[2]=REL; c_ck[2]=0;
             if :: cur[0]==2 && ho_ph[0]==0 -> cur[0]=0 :: else fi
          :: else fi; v=0 }
  :: atomic { (c_u[2]==0 && c_st[2]==REL && c_id[2]!=NONE && nrep<0 && nf<MAXF && iqn<IQ) ->
       nrep++; nf++; command(c_ck[2],0,c_d[2],c_id[2],0,v);
       if :: v!=DROP -> ipush(RCMD,0,c_d[2],c_id[2],2,c_ck[2],c_s[2]) :: else fi;
       printf("STEP rrc repeat_release ue=0 inst=2 cookie=%d verdict=%d\n", c_ck[2], v); v=0 }
  :: atomic { (c_u[3]==0 && c_st[3]==ACT && c_id[3]!=NONE && !(ho_ph[0]!=0 && ho_tgt[0]==3) && nunt<1 && nf<MAXF && iqn<IQ) ->
       nunt++; nf++; command(0,0,c_d[3],c_id[3],0,v);
       printf("STEP rrc untracked_release ue=0 inst=3 duid=%d verdict=%d\n", c_id[3], v);
       if :: v==UNTR -> ipush(RCMD,0,c_d[3],c_id[3],3,0,c_s[3]); c_st[3]=REL; c_ck[3]=0;
             if :: cur[0]==3 && ho_ph[0]==0 -> cur[0]=0 :: else fi
          :: else fi; v=0 }
  :: atomic { (c_u[3]==0 && c_st[3]==REL && c_id[3]!=NONE && nrep<0 && nf<MAXF && iqn<IQ) ->
       nrep++; nf++; command(c_ck[3],0,c_d[3],c_id[3],0,v);
       if :: v!=DROP -> ipush(RCMD,0,c_d[3],c_id[3],3,c_ck[3],c_s[3]) :: else fi;
       printf("STEP rrc repeat_release ue=0 inst=3 cookie=%d verdict=%d\n", c_ck[3], v); v=0 }
  :: atomic { (c_u[4]==0 && c_st[4]==ACT && c_id[4]!=NONE && !(ho_ph[0]!=0 && ho_tgt[0]==4) && nunt<1 && nf<MAXF && iqn<IQ) ->
       nunt++; nf++; command(0,0,c_d[4],c_id[4],0,v);
       printf("STEP rrc untracked_release ue=0 inst=4 duid=%d verdict=%d\n", c_id[4], v);
       if :: v==UNTR -> ipush(RCMD,0,c_d[4],c_id[4],4,0,c_s[4]); c_st[4]=REL; c_ck[4]=0;
             if :: cur[0]==4 && ho_ph[0]==0 -> cur[0]=0 :: else fi
          :: else fi; v=0 }
  :: atomic { (c_u[4]==0 && c_st[4]==REL && c_id[4]!=NONE && nrep<0 && nf<MAXF && iqn<IQ) ->
       nrep++; nf++; command(c_ck[4],0,c_d[4],c_id[4],0,v);
       if :: v!=DROP -> ipush(RCMD,0,c_d[4],c_id[4],4,c_ck[4],c_s[4]) :: else fi;
       printf("STEP rrc repeat_release ue=0 inst=4 cookie=%d verdict=%d\n", c_ck[4], v); v=0 }
  :: atomic { (iqn>0 && dl[iq[0].d].n<QC) -> ipop();
       if :: tt==SREQ -> if :: alive[td] -> qpush(dl[td],SREQ,tu,NONE,tg,ts,0) :: else fi;
             printf("STEP f1 send SetupReq ue=%d du=%d inst=%d alive=%d\n", tu, td, tg, alive[td])
          :: tt==RCMD -> command(tck,tu,td,tid,1,v);
             if :: v!=DROP && alive[td] -> qpush(dl[td],RCMD,tu,tid,tg,ts,tck) :: else fi;
             printf("STEP f1 send RelCmd ue=%d du=%d duid=%d cookie=%d (meant inst=%d) verdict=%d alive=%d\n", tu, td, tid, tck, tg, v, alive[td])
       fi; tt=0; tu=0; td=0; tid=0; tg=0; tck=0; ts=0; v=0 }
  :: atomic { dl[0].n>0 && ul[0].n<QC -> pick(dl[0],idx); qtake(dl[0],idx);
       if :: tt==SREQ ->
             if :: ctx[0]==0 -> x=0 :: ctx[1]==0 -> x=1 :: (ctx[0]!=0 && ctx[1]!=0) -> x=NONE fi;
             if :: x!=NONE -> ctx[0+x]=tg; dcu[0+x]=tu; qpush(ul[0],SRSP,tu,x,tg,ts,0);
                   printf("STEP du0 setup inst=%d duid=%d\n", tg, x)
                :: else -> qpush(ul[0],SFAIL,tu,NONE,tg,ts,0); printf("STEP du0 setup_fail inst=%d\n", tg) fi
          :: tt==RCMD ->
             if :: ctx[0+tid]!=0 -> x=ctx[0+tid];
                   rel[x]=1; ctx[0+tid]=0; dcu[0+tid]=0; qpush(ul[0],RCPL,tu,tid,x,ts,tans);
                   printf("STEP du0 release inst=%d duid=%d -> RelCompl(ue=%d,duid=%d) answers cookie=%d\n", x, tid, tu, tid, tans)
                :: else ->
                   qpush(ul[0],RCPL,tu,tid,0,ts,tans); printf("STEP du0 unknown ids (ue=%d,duid=%d) -> RelCompl echo, releases nothing, answers cookie=%d\n", tu, tid, tans)
             fi
       fi; idx=0; x=0; tt=0; tu=0; tid=0; tg=0; ts=0; tans=0 }
  :: atomic { ul[0].n>0 && rqn<IQ -> pick(ul[0],idx); qtake(ul[0],idx);
       if :: tt==SRSP || tt==SFAIL -> rpush(tt,tu,0,tid,tg,0,0,0)
          :: tt==RCPL ->
             wire_find_cap(tu,0,tid,p); trk=(p<NE); acc=0; x=0;
             if :: p<NE -> x=E[p].ck;
                   if :: ((1==0 || (alive[E[p].a] && aep[E[p].a]==E[p].ep)) && alive[E[p].a]) && (0 || E[p].tx) && (0 || !E[p].rx) -> acc=1; E[p].rx=1
                      :: else fi
                :: else fi;
             printf("STEP f1 recv RelCompl(ue=%d,duid=%d) from du0 [ghost: released inst=%d, answers cookie=%d] tracked=%d accepted=%d entry_cookie=%d entry_inst=%d\n", tu, tid, tg, tans, trk, acc, x, (p<NE -> E[p].g : 0));
             if :: acc -> assert(tg == E[p].g)  /* P1 */ :: else fi;
             if :: acc && tg==E[p].g -> setok[E[p].ck]=1 :: else fi;
             if :: (trk && !acc) -> skip  /* dropped by the F1 task */
                :: else -> rpush(RCPL,tu,0,tid,tg,tans,trk,x) fi
       fi; p=0; idx=0; x=0; acc=0; trk=0; tt=0; tu=0; tid=0; tg=0; ts=0; tans=0 }
  :: atomic { alive[0] && nclose<1 && nf<MAXF -> nclose++; nf++; lossy=1; qflush(dl[0]); qflush(ul[0]);
       i=0; do :: i<2 -> if :: ctx[0+i]!=0 -> rel[ctx[0+i]]=1; ctx[0+i]=0; dcu[0+i]=0; pend[0+i]=0 :: else fi; i++ :: else -> break od; i=0;
       alive[0]=0;  /* ebar_f1_association_close */
       k=1; do :: k<=4 -> if :: c_d[k]==0 && c_st[k]!=0 && c_st[k]!=GONE -> c_st[k]=GONE :: else fi; k++ :: else -> break od; k=0;
       if :: cur[0]!=0 && c_d[cur[0]]==0 && ho_ph[0]==0 -> cur[0]=0 :: else fi;
       if :: ho_ph[0]!=0 && (c_d[ho_src[0]]==0 || c_d[ho_tgt[0]]==0) ->
             if :: cancel_undispatched(ho_ck[0]) :: skip fi;
             if :: c_d[ho_src[0]]==0 -> cur[0]=0 :: else -> cur[0]=ho_src[0] fi;
             ho_ph[0]=0; ho_src[0]=0; ho_tgt[0]=0; ho_ck[0]=0
          :: else fi;
       printf("STEP close association du0 (in-flight lost, DU contexts released)\n") }
  :: atomic { !alive[0] -> nep++; aep[0]=nep; alive[0]=1; printf("STEP reopen association du0 epoch=%d\n", nep) }
  :: atomic { dl[1].n>0 && ul[1].n<QC -> pick(dl[1],idx); qtake(dl[1],idx);
       if :: tt==SREQ ->
             if :: ctx[2]==0 -> x=0 :: ctx[3]==0 -> x=1 :: (ctx[2]!=0 && ctx[3]!=0) -> x=NONE fi;
             if :: x!=NONE -> ctx[2+x]=tg; dcu[2+x]=tu; qpush(ul[1],SRSP,tu,x,tg,ts,0);
                   printf("STEP du1 setup inst=%d duid=%d\n", tg, x)
                :: else -> qpush(ul[1],SFAIL,tu,NONE,tg,ts,0); printf("STEP du1 setup_fail inst=%d\n", tg) fi
          :: tt==RCMD ->
             if :: ctx[2+tid]!=0 -> x=ctx[2+tid];
                   rel[x]=1; ctx[2+tid]=0; dcu[2+tid]=0; qpush(ul[1],RCPL,tu,tid,x,ts,tans);
                   printf("STEP du1 release inst=%d duid=%d -> RelCompl(ue=%d,duid=%d) answers cookie=%d\n", x, tid, tu, tid, tans)
                :: else ->
                   qpush(ul[1],RCPL,tu,tid,0,ts,tans); printf("STEP du1 unknown ids (ue=%d,duid=%d) -> RelCompl echo, releases nothing, answers cookie=%d\n", tu, tid, tans)
             fi
       fi; idx=0; x=0; tt=0; tu=0; tid=0; tg=0; ts=0; tans=0 }
  :: atomic { ul[1].n>0 && rqn<IQ -> pick(ul[1],idx); qtake(ul[1],idx);
       if :: tt==SRSP || tt==SFAIL -> rpush(tt,tu,1,tid,tg,0,0,0)
          :: tt==RCPL ->
             wire_find_cap(tu,1,tid,p); trk=(p<NE); acc=0; x=0;
             if :: p<NE -> x=E[p].ck;
                   if :: ((1==0 || (alive[E[p].a] && aep[E[p].a]==E[p].ep)) && alive[E[p].a]) && (0 || E[p].tx) && (0 || !E[p].rx) -> acc=1; E[p].rx=1
                      :: else fi
                :: else fi;
             printf("STEP f1 recv RelCompl(ue=%d,duid=%d) from du1 [ghost: released inst=%d, answers cookie=%d] tracked=%d accepted=%d entry_cookie=%d entry_inst=%d\n", tu, tid, tg, tans, trk, acc, x, (p<NE -> E[p].g : 0));
             if :: acc -> assert(tg == E[p].g)  /* P1 */ :: else fi;
             if :: acc && tg==E[p].g -> setok[E[p].ck]=1 :: else fi;
             if :: (trk && !acc) -> skip  /* dropped by the F1 task */
                :: else -> rpush(RCPL,tu,1,tid,tg,tans,trk,x) fi
       fi; p=0; idx=0; x=0; acc=0; trk=0; tt=0; tu=0; tid=0; tg=0; ts=0; tans=0 }
  :: atomic { alive[1] && nclose<1 && nf<MAXF -> nclose++; nf++; lossy=1; qflush(dl[1]); qflush(ul[1]);
       i=0; do :: i<2 -> if :: ctx[2+i]!=0 -> rel[ctx[2+i]]=1; ctx[2+i]=0; dcu[2+i]=0; pend[2+i]=0 :: else fi; i++ :: else -> break od; i=0;
       alive[1]=0;  /* ebar_f1_association_close */
       k=1; do :: k<=4 -> if :: c_d[k]==1 && c_st[k]!=0 && c_st[k]!=GONE -> c_st[k]=GONE :: else fi; k++ :: else -> break od; k=0;
       if :: cur[0]!=0 && c_d[cur[0]]==1 && ho_ph[0]==0 -> cur[0]=0 :: else fi;
       if :: ho_ph[0]!=0 && (c_d[ho_src[0]]==1 || c_d[ho_tgt[0]]==1) ->
             if :: cancel_undispatched(ho_ck[0]) :: skip fi;
             if :: c_d[ho_src[0]]==1 -> cur[0]=0 :: else -> cur[0]=ho_src[0] fi;
             ho_ph[0]=0; ho_src[0]=0; ho_tgt[0]=0; ho_ck[0]=0
          :: else fi;
       printf("STEP close association du1 (in-flight lost, DU contexts released)\n") }
  :: atomic { !alive[1] -> nep++; aep[1]=nep; alive[1]=1; printf("STEP reopen association du1 epoch=%d\n", nep) }
  :: atomic { rqn>0 -> rpop();
       if :: tt==SRSP -> if :: c_st[tg]==SS -> c_st[tg]=ACT; c_id[tg]=tid :: else fi;
             if :: tu==0 && ho_ph[0]==1 && ho_tgt[0]==tg && c_st[tg]==ACT -> ho_ph[0]=2 :: else fi;
             printf("STEP rrc SetupResp inst=%d duid=%d\n", tg, tid)
          :: tt==SFAIL -> if :: c_st[tg]==SS -> c_st[tg]=GONE :: else fi;
             if :: tu==0 && cur[0]==tg -> cur[0]=0 :: else fi;
             if :: tu==0 && ho_ph[0]!=0 && ho_tgt[0]==tg -> cancel_undispatched(ho_ck[0]); ho_ph[0]=0; ho_src[0]=0; ho_tgt[0]=0; ho_ck[0]=0 :: else fi;
             printf("STEP rrc SetupFail inst=%d\n", tg)
          :: tt==RCPL ->
             if :: !ttr -> printf("STEP rrc untracked RelCompl(ue=%d,duid=%d) processed normally\n", tu, tid);
                   k=1; do :: k<=4 -> if :: c_u[k]==tu && c_d[k]==td && c_id[k]==tid && c_st[k]==REL -> c_st[k]=GONE; break :: else fi; k++ :: else -> break od; k=0
                :: else -> /* nr_ebar_dl_release_complete_captured */
                   cookie_find(tck,p);
                   if :: p<NE && E[p].u==tu && E[p].a==td && (0 || E[p].id==tid) && E[p].rx ->
                         nset[tck]++;
                         printf("STEP rrc SETTLE cookie=%d entry_inst=%d by RelCompl[ghost inst=%d]\n", tck, E[p].g, tg);
                         if :: c_st[E[p].g]==REL -> c_st[E[p].g]=GONE :: else fi;
                         if :: 0 -> skip :: else -> clear_ent(p) fi
                      :: else -> printf("STEP rrc stale_cookie ignored cookie=%d\n", tck)
                   fi; p=0
             fi
       fi; tt=0; tu=0; td=0; tid=0; tg=0; tans=0; ttr=0; tck=0 }
  od
}

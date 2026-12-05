/* Recovery model: resource reclamation after a failed F1 procedure (gNB-CU <-> gNB-DU).
 * Every switch is a preprocessor define (spin -DNAME=v).
 *
 * Processes
 *   env      dispatch, procedure failure (HELD->QUAR), association abort, re-setup, timer, CU restart
 *   cuc(k)   CU sender for claim k: normal-completion release command, targeted cleanup (CLEAN)
 *   curx     CU receiver: acceptance of REL_CMPL / ERR (PEND, EPO, NEG checks)
 *   du       DU: SETUP / REL_CMD handling, ghost owner of every context
 *   mon_*    one-step invariant monitors (COUNT, SOUND-INV)
 * Ghost state (never read by CU or DU logic): owner[], message tags, grel[], v_sound, v_gen.
 */

/* ---------------- switches (defaults = full rule set) ---------------- */
#ifndef NC
#define NC 2            /* number of claims (1..3) */
#endif
#ifndef IDF
#define IDF 1           /* id fence: dispatch only an id not referenced by a HELD/QUAR claim */
#endif
#ifndef PEND
#define PEND 1          /* pending check on acceptance */
#endif
#ifndef EPO
#define EPO 1           /* epoch check on acceptance */
#endif
#ifndef NEG
#define NEG 1           /* ERR(id) is accepted as negative evidence */
#endif
#ifndef EPOCHREC
#define EPOCHREC 1      /* re-setup settles every claim of an older epoch */
#endif
#ifndef CLEAN
#define CLEAN 1         /* targeted cleanup REL_CMD for QUAR claims */
#endif
#ifndef CLEANEP
#define CLEANEP 1       /* cleanup only for claims of the current epoch (as specified); 0 = probe */
#endif
#ifndef MAXDUP
#define MAXDUP 1        /* cleanup may send 1+MAXDUP commands per claim per association */
#endif
#ifndef TIMEOUT
#define TIMEOUT 0       /* unsafe on purpose: a QUAR claim may be settled by a timer alone */
#endif
#ifndef DUREUSE
#define DUREUSE 0       /* DU replaces a LIVE context on SETUP and re-allocates a released id */
#endif
#ifndef IDFOUT
#define IDFOUT 0        /* fence also ids with unanswered REL_CMDs */
#endif
#ifndef RESTART
#define RESTART 0       /* CU restart possible */
#endif
#ifndef RVAR
#define RVAR 0          /* 0 = P0 (abort, nothing kept), 1 = P1 (hot, nothing kept), 2 = P2 (hot, table+epoch kept) */
#endif
#ifndef MAXRST
#define MAXRST 1
#endif
#ifndef MAXAB
#define MAXAB 2         /* association aborts */
#endif
#ifndef NORESETUP
#define NORESETUP 0     /* DU unreachable forever after an abort */
#endif
#ifndef DUPREORD
#define DUPREORD 0      /* sensitivity channel: DU->CU may duplicate (bounded) and reorder, unlike SCTP */
#endif
#ifndef MAXDD
#define MAXDD 1         /* duplicate deliveries in the DUPREORD channel */
#endif
#ifndef SCRIPT
#define SCRIPT 0        /* property-5 script: dispatch, REL_CMD, abort, QUAR, [timer]; CU receives nothing */
#endif
#ifndef SFAIL
#define SFAIL 0         /* DU answers a refused SETUP with SETUP_FAIL(id);
                           the CU accepts it as evidence that no context exists for that dispatch */
#endif
#ifndef CHK1
#define CHK1 0         /* property 1 SOUND, checked when a claim becomes DONE */
#endif
#ifndef CHK1I
#define CHK1I 0         /* property 1b SOUND-INV: in every state no LIVE context is owned by a DONE claim */
#endif
#ifndef CHK2
#define CHK2 0          /* property 2 COUNT */
#endif
#ifndef CHK3
#define CHK3 0          /* property 3, generation isolation */
#endif
#ifndef LIVE
#define LIVE 0          /* 1 = property 4 formula, 2 = property 5 boundary formula */
#endif

#define NID 2
#define MAXC 3
#define CAP 12

#define FREE 0
#define HELD 1
#define QUAR 2
#define DONE 3
#define LOST 4          /* P0 only: forgotten by the restarted CU, capacity not usable before re-setup */
#define NONE 0
#define LIVEC 1

mtype = { SETUP, REL_CMD, REL_CMPL, ERR, SETUP_FAIL };

/* CU state */
byte cst[MAXC];
byte cid[MAXC];
byte cep[MAXC];
bool pend[MAXC];
byte ncl[MAXC];
byte oc[NID];           /* unanswered REL_CMDs per id (used only by the IDFOUT probe) */
byte epoch = 0;
bool up = 1;
byte nd = 0;            /* claims dispatched so far (claims are dispatched in index order) */
byte nab = 0;
byte nrst = 0;
byte ndd = 0;
byte sstep = 0;
/* DU state */
byte ctx[NID];
byte owner[NID];        /* ghost */
bool used[NID];         /* DU: id released in this association (DUREUSE=0 does not re-allocate it) */
/* ghost */
bool v_sound = 0;
bool v_gen = 0;
#if SCRIPT
bool grel[MAXC];
#endif

chan c2d = [CAP] of { mtype, byte, byte };   /* type, id, ghost tag */
chan d2c = [CAP] of { mtype, byte, byte };

#define ACTIVE(k) (cst[k]==HELD || cst[k]==QUAR)
#define OCC(k)    (ACTIVE(k) || cst[k]==LOST)
#define REF(i)    ((ACTIVE(0) && cid[0]==(i)) || (ACTIVE(1) && cid[1]==(i)) || (ACTIVE(2) && cid[2]==(i)))
#define CANUSE(i) ((IDF==0 || !(REF(i))) && (IDFOUT==0 || oc[i]==0))
#define OWNS_LIVE(k) ((ctx[0]==LIVEC && owner[0]==(k)) || (ctx[1]==LIVEC && owner[1]==(k)))
#define ACC(k,i)  ((k)<NC && cid[k]==(i) && ACTIVE(k) && (PEND==0 || pend[k]) && (EPO==0 || cep[k]==epoch))
/* SETUP_FAIL acceptance: same id lookup and epoch check; no pending check (it answers the SETUP, not a REL_CMD) */
#define SACC(k,i) ((k)<NC && cid[k]==(i) && ACTIVE(k) && (EPO==0 || cep[k]==epoch))
#define NLIVE    ((ctx[0]==LIVEC -> 1 : 0) + (ctx[1]==LIVEC -> 1 : 0))
#define NOCC      ((OCC(0) -> 1 : 0) + (OCC(1) -> 1 : 0) + (OCC(2) -> 1 : 0))
#define SINV      (!((ctx[0]==LIVEC && cst[owner[0]]==DONE) || (ctx[1]==LIVEC && cst[owner[1]]==DONE)))

/* settle claim sk (capacity given back); sgen: the settlement is caused by a message tagged stg */
inline settle(sk, stg, sgen) {
  cst[sk] = DONE;
  pend[sk] = 0;
#if CHK1
  v_sound = OWNS_LIVE(sk);
  assert(!v_sound);
#endif
#if CHK3
  if
  :: sgen -> v_gen = (stg != sk); assert(!v_gen)
  :: else -> skip
  fi;
#endif
}

inline flush() {
  do
  :: nempty(c2d) -> c2d?_,_,_
  :: empty(c2d) -> break
  od;
  do
  :: nempty(d2c) -> d2c?_,_,_
  :: empty(d2c) -> break
  od;
  oc[0] = 0; oc[1] = 0
}

proctype env() {
  byte k, i;
end:
  do
  /* dispatch(c): SETUP(id), claim HELD at the current epoch */
  :: atomic { up && nd < NC && (CANUSE(0) || CANUSE(1)) && (SCRIPT==0 || sstep==0) ->
       k = nd; nd++;
       if
       :: CANUSE(0) -> i = 0
       :: CANUSE(1) && SCRIPT==0 -> i = 1     /* the property-5 script always uses id 0 */
       fi;
       cst[k] = HELD; cid[k] = i; cep[k] = epoch; pend[k] = 0; ncl[k] = 0;
       c2d!SETUP,i,k;
       printf("EV [CU] dispatch claim %d: send SETUP(id=%d), epoch %d\n", k, i, epoch);
       if :: SCRIPT -> sstep = 1 :: else -> skip fi;
       k = 0; i = 0 }
  /* failure: a HELD claim becomes QUAR */
  :: atomic { (SCRIPT==0 || sstep==3) && (cst[0]==HELD || cst[1]==HELD || cst[2]==HELD) ->
       if
       :: cst[0]==HELD -> k = 0
       :: cst[1]==HELD -> k = 1
       :: cst[2]==HELD -> k = 2
       fi;
       cst[k] = QUAR;
       printf("EV [CU] claim %d fails: HELD -> QUAR\n", k);
       if :: SCRIPT -> sstep = 4 :: else -> skip fi;
       k = 0 }
  /* association abort: both channels emptied, DU contexts stay LIVE */
  :: atomic { up && nab < MAXAB && (SCRIPT==0 || sstep==2) ->
       nab++; up = 0; flush();
       printf("EV [CU] association abort observed (all in-flight messages lost)\n");
       if :: SCRIPT -> sstep = 3 :: else -> skip fi }
  /* re-setup: DU erases every context, epoch++, association up; EPOCHREC */
  :: atomic { !up && NORESETUP==0 ->
       ctx[0] = NONE; ctx[1] = NONE; owner[0] = 0; owner[1] = 0; used[0] = 0; used[1] = 0;
       epoch++; up = 1; ncl[0] = 0; ncl[1] = 0; ncl[2] = 0;
       printf("EV [CU] re-setup completes: new association, epoch %d [DU erased all contexts]\n", epoch);
       for (k : 0 .. NC-1) {
         if
         :: cst[k]==LOST ->
            printf("EV [CU] restarted CU: capacity of forgotten claim %d given back at re-setup\n", k);
            settle(k, k, 0)
         :: EPOCHREC && ACTIVE(k) && cep[k] < epoch ->
            printf("EV [CU] epoch evidence: claim %d (epoch %d) settled\n", k, cep[k]);
            settle(k, k, 0)
         :: else -> skip
         fi
       };
       k = 0 }
#if TIMEOUT
  /* unsafe on purpose: the timer alone settles a QUAR claim */
  :: atomic { (SCRIPT==0 || sstep==4) && (cst[0]==QUAR || cst[1]==QUAR || cst[2]==QUAR) ->
       if
       :: cst[0]==QUAR -> k = 0
       :: cst[1]==QUAR -> k = 1
       :: cst[2]==QUAR -> k = 2
       fi;
       printf("EV [CU] timer expires: claim %d settled without evidence\n", k);
       if :: SCRIPT -> sstep = 5 :: else -> skip fi;
       settle(k, k, 0);
       k = 0 }
#endif
#if RESTART
  :: atomic { nrst < MAXRST ->
       nrst++;
#if RVAR==0
       printf("EV [CU] CU restart (P0): volatile state lost, association aborted\n");
       if :: up -> up = 0; flush() :: else -> skip fi;
       for (k : 0 .. NC-1) {
         if :: ACTIVE(k) -> cst[k] = LOST :: else -> skip fi;
         pend[k] = 0; ncl[k] = 0
       };
       epoch = 0;
#elif RVAR==1
       printf("EV [CU] CU restart (P1, hot, nothing kept): every claim forgotten, capacity free\n");
       for (k : 0 .. NC-1) {
         if :: ACTIVE(k) -> settle(k, k, 0) :: else -> skip fi;
         pend[k] = 0; ncl[k] = 0
       };
       oc[0] = 0; oc[1] = 0;
       epoch = 0;
#else
       printf("EV [CU] CU restart (P2, hot, claim table and epoch kept): HELD claims become QUAR\n");
       for (k : 0 .. NC-1) {
         if :: cst[k]==HELD -> cst[k] = QUAR :: else -> skip fi
       };
       oc[0] = 0; oc[1] = 0;
#endif
       k = 0 }
#endif
  od
}

proctype cuc(byte k) {
end:
  do
  /* normal completion: REL_CMD(id), pending */
  :: atomic { up && cst[k]==HELD && !pend[k] && (SCRIPT==0 || sstep==1) ->
       pend[k] = 1; oc[cid[k]]++;
       c2d!REL_CMD,cid[k],k;
       printf("EV [CU] claim %d completes normally: send REL_CMD(id=%d)\n", k, cid[k]);
       if :: SCRIPT -> sstep = 2 :: else -> skip fi }
#if CLEAN
  /* targeted cleanup of a QUAR claim (may repeat) */
  :: atomic { up && cst[k]==QUAR && (CLEANEP==0 || cep[k]==epoch) && ncl[k] <= MAXDUP && SCRIPT==0 ->
       pend[k] = 1; ncl[k]++; oc[cid[k]]++;
       c2d!REL_CMD,cid[k],k;
       printf("EV [CU] cleanup of QUAR claim %d: send REL_CMD(id=%d) (#%d)\n", k, cid[k], ncl[k]) }
#endif
  od
}

inline handle() {
  printf("EV [CU] receive %e(id=%d)   {ghost tag: claim %d}\n", t, i, tg);
  if :: t != SETUP_FAIL && oc[i] > 0 -> oc[i]-- :: else -> skip fi;
  if
  :: t==SETUP_FAIL && (SACC(0,i) || SACC(1,i) || SACC(2,i)) ->
     if
     :: SACC(0,i) -> k = 0
     :: SACC(1,i) -> k = 1
     :: SACC(2,i) -> k = 2
     fi;
     printf("EV [CU] accept %e(id=%d): claim %d settled\n", t, i, k);
     settle(k, tg, 1)
  :: (t==REL_CMPL || (t==ERR && NEG)) && (ACC(0,i) || ACC(1,i) || ACC(2,i)) ->
     if
     :: ACC(0,i) -> k = 0
     :: ACC(1,i) -> k = 1
     :: ACC(2,i) -> k = 2
     fi;
     printf("EV [CU] accept %e(id=%d): claim %d settled\n", t, i, k);
     settle(k, tg, 1)
  :: else ->
     printf("EV [CU] %e(id=%d) not accepted\n", t, i)
  fi;
  t = 0; i = 0; tg = 0; k = 0
}

proctype curx() {
  mtype t; byte i, tg, k;
end:
  do
  :: atomic { d2c?t,i,tg -> handle() }
#if DUPREORD
  :: atomic { ndd < MAXDD && nempty(d2c) ->
       d2c?<t,i,tg>; ndd++;
       printf("EV [NET] DU->CU duplicate delivery\n");
       handle() }
  :: atomic { len(d2c) > 1 ->
       d2c?t,i,tg; d2c!t,i,tg;
       printf("EV [NET] DU->CU reorder (head message overtaken)\n");
       t = 0; i = 0; tg = 0 }
#endif
  od
}

proctype du() {
  mtype t; byte i, tg;
end:
  do
  :: atomic { c2d?t,i,tg ->
       if
       :: t==SETUP ->
          if
          :: ctx[i]==NONE && (DUREUSE || !used[i]) ->
             ctx[i] = LIVEC; owner[i] = tg; used[i] = 1;
             printf("EV [DU] SETUP(id=%d): create context {owner claim %d}\n", i, tg)
          :: ctx[i]==LIVEC && DUREUSE ->
             printf("EV [DU] SETUP(id=%d): replace context {owner claim %d -> claim %d}\n", i, owner[i], tg);
             owner[i] = tg
          :: else ->
#if SFAIL
             d2c!SETUP_FAIL,i,tg;
#endif
             printf("EV [DU] SETUP(id=%d) refused (id in use or not yet re-usable)\n", i)
          fi
       :: t==REL_CMD ->
          if
          :: ctx[i]==LIVEC ->
             ctx[i] = NONE;
#if SCRIPT
             grel[owner[i]] = 1;
#endif
             d2c!REL_CMPL,i,owner[i];
             printf("EV [DU] REL_CMD(id=%d): release context {owner claim %d}, send REL_CMPL\n", i, owner[i])
          :: else ->
             d2c!ERR,i,tg;
             printf("EV [DU] REL_CMD(id=%d): unknown id, send ERR\n", i)
          fi
       :: else -> skip
       fi;
       t = 0; i = 0; tg = 0 }
  od
}

#if CHK2
proctype mon_count() { assert(NLIVE <= NOCC) }
#endif
#if CHK1I
proctype mon_sinv() { assert(SINV) }
#endif

init {
  atomic {
    run env();
    run du();
#if SCRIPT == 0
    run curx();
#endif
    run cuc(0);
    if :: NC > 1 -> run cuc(1) :: else -> skip fi;
    if :: NC > 2 -> run cuc(2) :: else -> skip fi;
#if CHK2
    run mon_count();
#endif
#if CHK1I
    run mon_sinv();
#endif
  }
}

#if LIVE == 1
/* property 4: if from some point on the association stays up, every QUAR claim eventually becomes DONE
   (fairness: pan -f, weak fairness for every process: env, du, curx, cuc(k)) */
ltl live {
  (<> [] up) -> ( ([] ((cst[0]==QUAR) -> <> (cst[0]==DONE)))
               && ([] ((cst[1]==QUAR) -> <> (cst[1]==DONE)))
               && ([] ((cst[2]==QUAR) -> <> (cst[2]==DONE))) )
}
#endif
#if LIVE == 2
/* property 5 (first half): a run in which the DU released claim 0 but claim 0 stays QUAR forever */
ltl bound { ([] ((cst[0]==QUAR) -> <> (cst[0]==DONE))) || ([] !grel[0]) }
#endif
#if LIVE == 3
/* property 5 variant without the script: some QUAR claim is never settled */
ltl bound2 { [] ((cst[0]==QUAR) -> <> (cst[0]==DONE)) }
#endif

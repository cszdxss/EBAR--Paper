/* EBAR execution-contract model, written by gen_model.py.
 * One serialized CU owner thread (every CU transition is one d_step); two UEs with one
 * accepted refresh each; optionally a third UE with one ordinary F1 booking (ORD=1); a shared
 * resource account of capacity KCAP. The environment (DU/UE/F1/Xn) reorders evidence within a
 * slot and, for UEs in the fault set, delays it without bound, loses it within a budget,
 * overruns holdings, clears contexts and fails procedures. Physical state (what the DU/UE
 * really did) is kept apart from CU state (what the CU has evidence of). use[u] counts key
 * derivations from the accepted NH, act[u] UE applications; the CU never reads either.
 */
#ifndef KCAP
#define KCAP 1
#endif
#ifndef ORD
#define ORD 0            /* third claimant: one ordinary F1 booking of a third UE */
#endif
#ifndef FAULTS
#define FAULTS 0
#endif
#ifndef FMASK
#define FMASK 7          /* bit0 UE1's task, bit1 UE2's task, bit2 the ordinary booking */
#endif
#ifndef MAXF
#define MAXF 2
#endif
#ifndef DELAY1
#define DELAY1 0         /* healthy evidence may lag one slot */
#endif
#ifndef ISOLATE
#define ISOLATE 1        /* OAI_EBAR_DL_ISOLATE_TASK_FAILURE=1 and _ORDINARY_OVERRUN=1 */
#endif
#ifndef RESUME
#define RESUME 1         /* OAI_EBAR_DL_RESUME_AFTER_RELEASE=1 */
#endif
#ifndef FIX_INV
#define FIX_INV 1        /* ebar_dl_invalidate honours isolation (0 = it does not) */
#endif
#ifndef ABL_R4
#define ABL_R4 0
#endif
#if ABL_R4
#define ROLLBACK 1
#define XNRIDE 1
#endif
#ifndef ROLLBACK
#define ROLLBACK 0       /* OAI_EBAR_XN_ROLLBACK build switch: compiled out in the evaluated builds */
#endif
#if ROLLBACK
#define XNRIDE 1
#endif
#ifndef XNRIDE
#define XNRIDE 0         /* consuming handover is the Xn ride instead of the F1 ride */
#endif
#ifndef ABL_R1
#define ABL_R1 0         /* no cross-claim recheck at authorization (holders gate and coverage) */
#endif
#ifndef ABL_COV
#define ABL_COV 0        /* coverage removed, holders gate kept */
#endif
#ifndef ABL_HG
#define ABL_HG 0         /* holders gate removed, coverage kept */
#endif
#ifndef ABL_R2
#define ABL_R2 0
#endif
#ifndef ABL_R3
#define ABL_R3 0
#endif
#ifndef ABL_RS
#define ABL_RS 0         /* resumption without the complete-family test */
#endif
#ifndef CHECK_COMPLETE
#define CHECK_COMPLETE 0
#endif
#ifndef CHECK_CONTAIN
#define CHECK_CONTAIN 0
#endif
#ifndef WIT
#define WIT 0
#endif
#ifndef CHK_SOUND
#define CHK_SOUND 1
#endif
#ifndef CHK_CAP
#define CHK_CAP 1
#endif
#ifndef CHK_ONCE
#define CHK_ONCE 1
#endif
#ifndef CHK_DONE
#define CHK_DONE 1
#endif
#ifndef CHK_ABSORB
#define CHK_ABSORB 1
#endif
#ifndef CHK_FEAS
#define CHK_FEAS 1
#endif
/* ---- Xn takeover and collection. With B1=0 and B2=0 every line below that is not a #define vanishes
 * in the preprocessor. ---- */
#ifndef B1
#define B1 0             /* the outgoing Xn handover takes the refresh over (needs XNRIDE=1) */
#endif
#ifndef B2
#define B2 0             /* a record failed before authorization is collected; second task on the NH */
#endif
#ifndef ABL_R5
#define ABL_R5 0         /* removal: the pair test removed (derivation toward cell parameters already used) */
#endif
#ifndef ABL_KEEP5
#define ABL_KEEP5 0      /* removal: the set of used cell parameters cleared at a new offer instead of staying with the material */
#endif
#ifndef ABL_COLA
#define ABL_COLA 0       /* removal: collection without the 'never authorized (or every authorization undone)' conjunct */
#endif
#ifndef ABL_COLH
#define ABL_COLH 0       /* removal: collection without the 'holds nothing' conjunct */
#endif
#ifndef ABL_COLR
#define ABL_COLR 0       /* removal: 'holds nothing' read as 'no unreleased holding, nothing confirmed' */
#endif
#ifndef ABL_LATE
#define ABL_LATE 0       /* removal: a new offer accepted up to d instead of up to the last authorization instant */
#endif
/* Xn answers, re-establishment, failure report, deferred re-install */
#ifndef XNANS
#define XNANS 0      /* the target's Acknowledge / Preparation Failure is a message naming its preparation; it may
                        arrive late (after expiry, cancel, a second preparation); the CU dispatches the command on it */
#endif
#ifndef ABL_F2
#define ABL_F2 0     /* removal: an answer is applied to whatever preparation is open now */
#endif
#ifndef XREEST
#define XREEST 0     /* the UE may re-establish before the commit point, in the source cell or in another cell */
#endif
#ifndef ABL_F1
#define ABL_F1 0     /* removal: only a re-establishment in the source cell ends the preparation */
#endif
#ifndef REPORT
#define REPORT 0     /* the failure is reported to the caller at the next tick; collection may be called at any step */
#endif
#ifndef ABL_F3
#define ABL_F3 0     /* removal: collection without the 'failure reported' condition */
#endif
#ifndef XDEFER
#define XDEFER 0     /* the re-install after an ending before commit is deferred to the next tick */
#endif
#ifndef ABL_F4
#define ABL_F4 0     /* removal: while the re-install is pending the UE counts as having no task */
#endif
#ifndef CHK_KO
#define CHK_KO 1
#endif
#ifndef CHK_PE
#define CHK_PE 1
#endif
#ifndef CHK_RP
#define CHK_RP 1
#endif
#ifndef CHK_NA
#define CHK_NA 1
#endif
#ifndef CHK_G1
#define CHK_G1 1
#endif
#ifndef CHK_COLL
#define CHK_COLL 1
#endif
#ifndef CHK_DERIV
#define CHK_DERIV 1
#endif

#define LH 3
#define JT 1
#define BSVC 2
#ifndef DL
#define DL 10
#endif
#define LASTAUTH (DL-BSVC)
#ifndef HOR
#define HOR (DL+2)
#endif
#define DUEMIN 1
#ifndef DUEMAX
#define DUEMAX (LASTAUTH-JT)
#endif
#ifndef REQMAX
#define REQMAX LASTAUTH
#endif
#define GUARD 0
#define INF 255

#define T_NONE 0
#define T_ARMED 1
#define T_RUNNING 2
#define T_DONE 3
#define T_FAILED 4
#define T_COLL 5         /* B2: the failed record has been collected (removed); the material stays */
#define T_PEND 6         /* B1 with XDEFER: an ending before commit was handled, the re-install runs at the next tick */

#define K_DED 0
#define K_F1R 1
#define K_XNR 2
#if XNRIDE
#define K_RIDE K_XNR
#else
#define K_RIDE K_F1R
#endif

#define P_NONE 0
#define P_PREP 1
#define P_SENT 2
#define P_APPLIED 3
#define P_REL 4
#define P_PFAIL 5
#define P_CFAIL 6
#define P_ACKD 7         /* XNANS: the target has acknowledged; the command is not yet dispatched */

#define M_ACK 0
#define M_CONF 1
#define M_RET 2
#define M_PFAIL 3
#define M_CFAIL 4
#define M_TAKE 5
#define NP 4

#define O_NONE 0
#define O_BOOKED 1
#define O_TIMEOUT 2
#define O_RELEASED 3

byte now;
byte ph[2];
byte due[2];
byte au[2];
bool aset[2], held[2], rel[2], cnf[2], quar[2], opp[2], cleared[2];
bool broken, caponly;
bool req[2], reqdone[2];
byte att[2];
byte ps[NP];
byte pk[NP];
byte pa[NP];
bool seen[NP];                  /* CU consumed this procedure's Complete (retirement / release requested) */
bool msg[24];
#if DELAY1
bool mold[24];
bool ordold;
#endif
byte use[2], act[2];
byte fl;
bool urgent;
bool wascommitted, washeld;
/* the ordinary booking of a third UE */
byte ordst, ordstart;
bool ordlive, ordreq, ordreqdone, ordret;
/* ghosts */
bool gdone[2], gfail[2], gfailc[2], grefused[2], glateack[2], grolled[2], gauthafter[2], gresumed, gcapstop;
#if B1
bit ppair[NP];                  /* target cell parameters (PCI, SSB frequency) of a procedure's derivation: 0 or 1;
                                   the dedicated refresh derives toward the serving cell, parameters 0 */
byte rs[2];                     /* set (bit mask) of cell parameters of undone derivations; kept with the material */
byte gaw[2];                    /* ghost: cell parameters whose key was given away (a preparation ended before commit) */
bool gbad[2];                   /* ghost: a key sent to the UE equals a key given away */
bool gdup[2];                   /* ghost: a derivation toward cell parameters whose key was given away */
bool grf[2], gex[2];            /* ghosts: re-arm after a reported ending / after the holding expired */
byte tmpd;                      /* scratch, always 0 between steps */
#if XNANS || XREEST || XDEFER
#define XRV 1
#else
#define XRV 0
#endif
#if XRV
bool gko[2];                    /* ghost: the command sent to the UE carries the key of a preparation that is not the open one */
bool gpe[2];                    /* ghost: a command was dispatched for a preparation that a re-establishment had ended */
bool greest[NP];                /* ghost: the UE re-established while this preparation was open (before its commit point) */
bool zKO, zPE;
#if XDEFER
bool gout[2];                   /* ghost: a key derived from the NH was sent to the UE outside an authorization of the account */
bool gbusy[2];                  /* the UE is in a plain handover (removal of the deferred re-install); the pending re-install meets it */
bool zNA;
#endif
#endif
#endif
#if B2 && REPORT
bool rep[2];                    /* the record's failure has been reported to the caller */
bool zRP;
#endif
#if B2
byte tk[2];                     /* index of the UE's current task on its NH: 0 first, 1 second (model bound: one new offer) */
#endif
#if B1 && B2
bool gu1[2];                    /* ghost: the first task had an authorization undone before the new offer */
#define MARKU(u) gu1[u]=grolled[u]
#elif B2
#define MARKU(u) skip
#endif
#if B1 || B2
bool zG1, zCOL, zDER, zW;       /* never set; they only tag the assertions for the classifier */
#endif

#define FAULTY(u) (FAULTS && (((FMASK) >> (u)) & 1))
#define CUR(u) (2*(u)+att[u])
#if B1 && XNANS
#define LIVE(p) (ps[p]==P_PREP || ps[p]==P_ACKD || ps[p]==P_SENT || ps[p]==P_CFAIL || ps[p]==P_APPLIED)
#elif B1
/* after the UE's arrival the source DU context stays live until its Release Complete, for Xn as for F1 */
#define LIVE(p) (ps[p]==P_PREP || ps[p]==P_SENT || ps[p]==P_CFAIL || ps[p]==P_APPLIED)
#else
#define LIVE(p) (ps[p]==P_PREP || ps[p]==P_SENT || ps[p]==P_CFAIL || (ps[p]==P_APPLIED && pk[p]!=K_XNR))
#endif
#define LV(p) (LIVE(p) -> 1 : 0)
#define HOLDS(v) (held[v] && !rel[v])
#define HD(v) (HOLDS(v) -> 1 : 0)
/* claim_of(): ARMED reserves [due, due+JT+LH); an authorized record claims [au, au+LH) until
 * released; with isolation a FAILED unresolved holding is quarantined to INF and a FAILED
 * record without a holding claims nothing. */
#define HAS(v) (ph[v]==T_ARMED || (ph[v]>=T_RUNNING && aset[v]))
#define LO(v) (ph[v]==T_ARMED -> due[v] : au[v])
#define HI(v) (ph[v]==T_ARMED -> (due[v]+JT+LH) : (rel[v] -> au[v] : ((ISOLATE && ph[v]==T_FAILED) -> ((quar[v] && held[v]) -> INF : (held[v] -> (au[v]+LH) : au[v])) : (au[v]+LH))))
#define NE(v) (HAS(v) && HI(v) > LO(v))
#define CT(v,t) ((NE(v) && LO(v) <= (t) && (t) < HI(v)) -> 1 : 0)
/* ord_claim_of(): BOOKED [start, start+LH); TIMEOUT to INF under isolation; RELEASED empty */
#if ORD
#define OHOLD (ordst==O_BOOKED || ordst==O_TIMEOUT)
#define OHI (ordst==O_BOOKED -> (ordstart+LH) : (ordst==O_TIMEOUT -> (ISOLATE -> INF : (ordstart+LH)) : ordstart))
#define ONE (ordst!=O_NONE && OHI > ordstart)
#define CO(t) ((ONE && ordstart <= (t) && (t) < OHI) -> 1 : 0)
#else
#define OHOLD 0
#define OHI 0
#define ONE 0
#define CO(t) 0
#endif
#define OH (OHOLD -> 1 : 0)
#define COV(t) (CT(0,t) + CT(1,t) + CO(t))
/* authorize_check(): holders gate, then point coverage of the requested claim [a, a+LH) at its own
 * start and at every other claim's left endpoint inside it (the anchored exact sweep). */
#define IN(a,x) ((a) <= (x) && (x) < (a)+LH)
#define PT(u,t) (1 + CT(1-(u),t) + CO(t) <= KCAP)
#define FIT(u,a) (PT(u,a) && (!IN(a,LO(1-(u))) || PT(u,LO(1-(u)))) && (!(ONE && IN(a,ordstart)) || PT(u,ordstart)))
#define HG(u) (HD(1-(u)) + OH < KCAP)
#if ABL_R1
#define CAPOK(u,a) 1
#elif ABL_COV
#define CAPOK(u,a) HG(u)
#elif ABL_HG
#define CAPOK(u,a) FIT(u,a)
#else
#define CAPOK(u,a) (HG(u) && FIT(u,a))
#endif
#define WINDOW(u) (ph[u]==T_ARMED && !broken && now <= LASTAUTH && now <= due[u]+JT)
#if B1 || B2
/* CMT(p): the procedure has passed its commit point (command with the key sent to the UE). The CU knows this:
 * for the Xn executor the dispatch of the handover command is its own action (checks, authorization, derivation and send in one step). */
#define CMT(p) (ps[p]==P_SENT || ps[p]==P_APPLIED || ps[p]==P_REL || ps[p]==P_CFAIL)
/* model bound (E7): two procedure slots per NH; an authorization needs a slot that was never used */
#define SLOTOK(u) (ps[CUR(u)]==P_NONE)
#endif
#if B1
/* the pair test at each authorization; it passes whenever the set is empty */
#define R5OK(u,c) (ABL_R5 || !((rs[u] >> (c)) & 1))
#define REP_OK(u) (WINDOW(u) && req[u] && CAPOK(u,now) && SLOTOK(u))
#define FB_OK(u) (WINDOW(u) && now >= due[u] && CAPOK(u,now) && SLOTOK(u) && R5OK(u,0))
#elif B2
#define REP_OK(u) (WINDOW(u) && req[u] && CAPOK(u,now) && SLOTOK(u))
#define FB_OK(u) (WINDOW(u) && now >= due[u] && CAPOK(u,now) && SLOTOK(u))
#else
#define REP_OK(u) (WINDOW(u) && req[u] && CAPOK(u,now))
#define FB_OK(u) (WINDOW(u) && now >= due[u] && CAPOK(u,now))
#endif
#define REFUSABLE(u) (WINDOW(u) && req[u] && !CAPOK(u,now))
/* ord_feasible_at() for the ordinary booking at a */
#define OPT(t) (1 + CT(0,t) + CT(1,t) <= KCAP)
#define OFIT(a) (OPT(a) && (!IN(a,LO(0)) || OPT(LO(0))) && (!IN(a,LO(1)) || OPT(LO(1))))
#define ORD_OK (ORD && ordreq && ordst==O_NONE && !broken && (HD(0) + HD(1) < KCAP) && OFIT(now))
/* quarantine_preserves_all_claims(): coverage at every claim's left endpoint */
#define ALLFEAS ((!NE(0) || COV(LO(0)) <= KCAP) && (!NE(1) || COV(LO(1)) <= KCAP) && (!ONE || COV(ordstart) <= KCAP))
/* rollback_check(): the restored reservation [due, due+JT+LH) against every other claim */
#define INR(a,x) ((a) <= (x) && (x) < (a)+JT+LH)
#define RFIT(u) (PT(u,due[u]) && (!INR(due[u],LO(1-(u))) || PT(u,LO(1-(u)))) && (!(ONE && INR(due[u],ordstart)) || PT(u,ordstart)))
#if B2
/* the install call and admission check for a new offer with planned start d (the same test as RFIT) */
#define RFITD(u,d) (PT(u,d) && (!INR(d,LO(1-(u))) || PT(u,LO(1-(u)))) && (!(ONE && INR(d,ordstart)) || PT(u,ordstart)))
/* collected when it was never authorized (or every authorization was undone: undoing clears aset)
 * and holds nothing; 'holds nothing' as the clause of the code: no holding, not released, not confirmed */
#if ABL_COLR
#define HOLDSNOTHING(u) (!(held[u] && !rel[u]) && !cnf[u])
#else
#define HOLDSNOTHING(u) (!held[u] && !rel[u] && !cnf[u])
#endif
#if REPORT
/* collected only after the failure has been reported to the caller */
#define COLLECTABLE(u) (ph[u]==T_FAILED && (ABL_COLA || !aset[u]) && (ABL_COLH || HOLDSNOTHING(u)) && (ABL_F3 || rep[u]))
#define REPCHK(u) assert(!CHK_RP || zRP || rep[u])
#define REPRESET(u) rep[u]=0
#else
#define COLLECTABLE(u) (ph[u]==T_FAILED && (ABL_COLA || !aset[u]) && (ABL_COLH || HOLDSNOTHING(u)))
#define REPCHK(u) skip
#define REPRESET(u) skip
#endif
/* a new offer is accepted while the material's last authorization instant has not passed */
#if ABL_LATE
#define OFFMAX DL
#else
#define OFFMAX LASTAUTH
#endif
#define REOFFER_OK(u,d) (ph[u]==T_COLL && tk[u]==0 && !cleared[u] && !broken && now <= OFFMAX && (d) >= now && (d) >= DUEMIN && (d) <= OFFMAX && RFITD(u,d))
#if B1 && ABL_KEEP5
#define DROP5(u) rs[u]=0
#else
#define DROP5(u) skip
#endif
#endif
#if B1 || B2
/* G1: a task is decided when it is confirmed or has its failure record (a collected record had one) */
#define DEC(u) (ph[u]==T_DONE || ph[u]==T_FAILED || ph[u]==T_COLL || (ph[u]==T_RUNNING && cnf[u]))
#endif
/* ebar_dl_rollback_opportunity(); att[u]==0 is a MODEL bound (the code allows repeated
 * rides and rollbacks); of the gate's three conjuncts only the stage is modelled, because
 * origin is RIDE_XN and no keyed command is sent before a preparation failure by construction. */
#define ROLLOK(u) (ROLLBACK && !broken && ph[u]==T_RUNNING && opp[u] && !cnf[u] && !rel[u] && now+GUARD < due[u] && att[u]==0 && RFIT(u))
/* healthy-environment obligations (not imposed on UEs in the fault set) */
#if B1
#define PU(p) (ps[p]==P_PREP || (ps[p]==P_SENT && now+1 >= pa[p]+BSVC) || (ps[p]==P_APPLIED && seen[p] && now+1 >= pa[p]+LH))
#else
#define PU(p) (ps[p]==P_PREP || (ps[p]==P_SENT && now+1 >= pa[p]+BSVC) || (ps[p]==P_APPLIED && pk[p]!=K_XNR && seen[p] && now+1 >= pa[p]+LH))
#endif
#define FBU(u) (FB_OK(u) && now == due[u]+JT)
#if DELAY1
#define MSGU0 ((msg[0] && mold[0]) || (msg[1] && mold[1]) || (msg[4] && mold[4]) || (msg[5] && mold[5]) || (msg[8] && mold[8]) || (msg[9] && mold[9]) || (msg[12] && mold[12]) || (msg[13] && mold[13]) || (msg[16] && mold[16]) || (msg[17] && mold[17]) || (msg[20] && mold[20]) || (msg[21] && mold[21]))
#define MSGU1 ((msg[2] && mold[2]) || (msg[3] && mold[3]) || (msg[6] && mold[6]) || (msg[7] && mold[7]) || (msg[10] && mold[10]) || (msg[11] && mold[11]) || (msg[14] && mold[14]) || (msg[15] && mold[15]) || (msg[18] && mold[18]) || (msg[19] && mold[19]) || (msg[22] && mold[22]) || (msg[23] && mold[23]))
#define ORDMU (ordret && ordold)
#else
#define MSGU0 (msg[0] || msg[1] || msg[4] || msg[5] || msg[8] || msg[9] || msg[12] || msg[13] || msg[16] || msg[17] || msg[20] || msg[21])
#define MSGU1 (msg[2] || msg[3] || msg[6] || msg[7] || msg[10] || msg[11] || msg[14] || msg[15] || msg[18] || msg[19] || msg[22] || msg[23])
#define ORDMU ordret
#endif

inline break_hard() { broken=1; caponly=0 }
inline break_capacity() {
  if :: !broken -> caponly=1 :: else -> skip fi;
  broken=1;
  gcapstop=1
}
inline task_failure(u) {
  if :: ph[u]==T_RUNNING -> gfailc[u]=1 :: else -> skip fi;
  ph[u]=T_FAILED;
  if
  :: !ISOLATE -> break_hard()
  :: else ->
     if :: held[u] && !rel[u] -> quar[u]=1 :: else -> skip fi;
     if :: !ALLFEAS -> break_capacity() :: else -> skip fi
  fi
}
inline invalidate(u) {
  if
  :: broken -> skip
  :: else ->
     if
     :: ph[u]==T_DONE || ph[u]==T_FAILED -> skip
     :: else ->
        wascommitted = (ph[u]==T_ARMED || ph[u]==T_RUNNING);
        if :: ph[u]==T_RUNNING -> gfailc[u]=1 :: else -> skip fi;
        ph[u]=T_FAILED;
        if
        :: wascommitted && !(ISOLATE && FIX_INV) -> break_hard()
        :: wascommitted && (ISOLATE && FIX_INV) ->
           if :: held[u] && !rel[u] -> quar[u]=1 :: else -> skip fi;
           if :: !ALLFEAS -> break_capacity() :: else -> skip fi
        :: else -> skip
        fi;
        wascommitted = 0
     fi
  fi
}
inline resume() {
  if
  :: RESUME && ISOLATE && broken && caponly && (ABL_RS || ALLFEAS) -> broken=0; caponly=0; gresumed=1
  :: else -> skip
  fi
}
inline authorize(u, o) {
  ph[u]=T_RUNNING; au[u]=now; aset[u]=1; held[u]=1; rel[u]=0; opp[u]=o;
  ps[CUR(u)]=P_PREP; pa[CUR(u)]=now;
  if :: o -> pk[CUR(u)]=K_RIDE :: else -> pk[CUR(u)]=K_DED fi;
  if :: gfailc[1-(u)] -> gauthafter[u]=1 :: else -> skip fi
}
inline release_book(u) {
  if
  :: rel[u] || !held[u] -> skip
  :: else ->
     held[u]=0; rel[u]=1;
     if
     :: now >= au[u]+LH -> task_failure(u)
     :: else -> if :: ph[u]==T_RUNNING && cnf[u] -> ph[u]=T_DONE :: else -> skip fi
     fi;
     resume()
  fi
}
inline exec_failed(u, nd) {
  if
  :: ph[u]!=T_RUNNING -> skip
  :: else ->
     if
     :: nd && (cnf[u] || rel[u]) -> skip
     :: else ->
        if :: nd -> held[u]=0 :: else -> skip fi;
        task_failure(u)
     fi
  fi
}
inline rollback(u) {
  ph[u]=T_ARMED; held[u]=0; aset[u]=0; au[u]=0; opp[u]=0; att[u]=1; grolled[u]=1
}
#if B1
/* the authorization of the current procedure is undone. Its derivation's cell parameters join the
 * material's set and, as a ghost, the given-away set; a preparation still open is cancelled toward the
 * target (the CU's own action, so the procedure ends with it); the claim is exchanged back. */
inline undo_auth(u) {
  rs[u] = rs[u] | (1 << ppair[CUR(u)]);
  gaw[u] = gaw[u] | (1 << ppair[CUR(u)]);
#if XNANS
  if :: ps[CUR(u)]==P_PREP || ps[CUR(u)]==P_ACKD -> ps[CUR(u)]=P_PFAIL :: else -> skip fi;
#else
  if :: ps[CUR(u)]==P_PREP -> ps[CUR(u)]=P_PFAIL :: else -> skip fi;
#endif
  held[u]=0; aset[u]=0; au[u]=0; opp[u]=0; grolled[u]=1;
  if :: att[u]==0 -> att[u]=1 :: else -> skip fi
}
/* re-arm. The planned start is kept if it has not passed and its
 * reservation is admitted; otherwise the task is installed again from the present instant whenever the present
 * instant is not after the task's last authorization instant (LASTAUTH) and the account admits it; planned
 * start + J no longer bounds the re-install. The admission check is the one of rollback/re-planning (RFIT). If
 * the account does not admit it (or the model has no procedure slot left), the task fails as an ARMED task. */
#if XDEFER
/* the deferred form (the code's xn_rearm): the ending is handled now, the re-install at the next tick; while
 * it is pending the record exists (T_PEND) for every other rule. With no admissible instant left the task
 * fails at once. */
inline reinstall(u) {
  if
  :: !broken && SLOTOK(u) && now < due[u] && RFIT(u) -> ph[u]=T_ARMED; reqdone[u]=0
  :: else ->
     tmpd = due[u]; due[u] = now;
     if
     :: !broken && SLOTOK(u) && now <= LASTAUTH && RFIT(u) -> ph[u]=T_ARMED; reqdone[u]=0
     :: else -> due[u] = tmpd; ph[u]=T_ARMED; task_failure(u)
     fi;
     tmpd = 0
  fi
}
inline rearm(u) {
  undo_auth(u);
  if
  :: now <= LASTAUTH -> ph[u]=T_PEND; reqdone[u]=0    /* the UE may ask for a handover while it is pending */
  :: else -> ph[u]=T_ARMED; task_failure(u)
  fi
}
inline pend_tick(u) {
  if
  :: ph[u]==T_PEND && gbusy[u] -> ph[u]=T_ARMED; task_failure(u)    /* ue_not_ready: the task fails */
  :: ph[u]==T_PEND && !gbusy[u] -> reinstall(u)
  :: else -> skip
  fi
}
#else
inline rearm(u) {
  undo_auth(u);
  if
  :: !broken && SLOTOK(u) && now < due[u] && RFIT(u) -> ph[u]=T_ARMED; reqdone[u]=0
  :: else ->
     tmpd = due[u]; due[u] = now;
     if
     :: !broken && SLOTOK(u) && now <= LASTAUTH && RFIT(u) -> ph[u]=T_ARMED; reqdone[u]=0
     :: else -> due[u] = tmpd; ph[u]=T_ARMED; task_failure(u)
     fi;
     tmpd = 0
  fi
}
#endif
#if XRV
/* XNANS: the command is dispatched on an Acknowledge, carrying the key of the preparation p the answer names */
inline xn_commit(u, p) {
  use[u]++;
  if :: (gaw[u] >> ppair[p]) & 1 -> gbad[u]=1 :: else -> skip fi;
  if :: p != CUR(u) -> gko[u]=1 :: else -> skip fi;
  if :: greest[p] -> gpe[u]=1 :: else -> skip fi;
  ps[CUR(u)]=P_SENT    /* the CU marks the open preparation committed */
}
#endif
#endif
/* confirm_book(); returns through washeld whether the confirmation was booked */
inline confirm_book(u) {
  washeld=0;
  if
  :: cnf[u] || ph[u]!=T_RUNNING -> skip
  :: else ->
     if
     :: now > DL -> task_failure(u)
     :: else ->
        cnf[u]=1; washeld=1;
#if ABL_R3
        rel[u]=1;       /* rule R3 removed: confirmation settles the holding */
#endif
        if :: rel[u] -> ph[u]=T_DONE :: else -> skip fi
     fi
  fi
}
/* evidence handlers; p != CUR(u) is a stale copy (xid / cookie / operation mismatch) */
#if B1 && XNANS
#if ABL_F2
#define XACK_OK(u,p) (ph[u]==T_RUNNING && opp[u] && (ps[CUR(u)]==P_PREP || ps[CUR(u)]==P_ACKD))
#else
/* an answer is handled only by the preparation it names, and only while that preparation is open */
#define XACK_OK(u,p) ((p)==CUR(u) && ph[u]==T_RUNNING && opp[u] && ps[p]==P_ACKD)
#endif
inline cu_ack(u, p) {
  if
  :: pk[p]==K_XNR && XACK_OK(u,p) -> xn_commit(u,p)
  :: pk[p]==K_XNR && !XACK_OK(u,p) -> skip    /* answer to a preparation that has ended: no state change */
  :: pk[p]!=K_XNR && p != CUR(u) -> skip
  :: pk[p]!=K_XNR && p == CUR(u) ->
     if :: cnf[u] && pk[p]==K_DED -> glateack[u]=1 :: else -> skip fi
  fi
}
#else
inline cu_ack(u, p) {
  if
  :: p != CUR(u) -> skip
  :: else ->
     if :: cnf[u] && pk[p]==K_DED -> glateack[u]=1 :: else -> skip fi;
#if ABL_R2
     /* R2 removed: the same-cell exchange matched by UE and phase, not by captured step */
     if :: cnf[u] && ph[u]==T_RUNNING && pk[p]==K_DED -> release_book(u) :: else -> skip fi
#else
     skip
#endif
  fi
}
#endif
inline cu_conf(u, p) {
  if
  :: p != CUR(u) -> skip
  :: else -> seen[p]=1; confirm_book(u); washeld=0
  fi
}
inline cu_ret(u, p) {
  if
  :: p != CUR(u) -> skip
  :: pk[p]==K_DED && cleared[u] -> skip     /* same-cell retirement needs the live UE context */
  :: else -> release_book(u)
  fi
}
inline cu_take(u, p) {
  /* nr_ebar_dl_xn_takeover: confirm, and book the release only if the confirmation was booked */
  if
  :: p != CUR(u) -> skip
  :: else -> confirm_book(u); if :: washeld -> release_book(u) :: else -> skip fi; washeld=0
  fi
}
#if B1
/* a reported ending re-arms only before the commit point (stage test); ABL_R4 removes the stage test,
 * leaving the gate on missing CU evidence alone */
inline xn_failed(u, eligible) {
  if
  :: ph[u]!=T_RUNNING || !opp[u] -> skip   /* XN_HO_FAILED_NO_RIDE */
  :: else ->
     if
     :: eligible && !cnf[u] && !rel[u] && (ABL_R4 || !CMT(CUR(u))) -> grf[u]=1; rearm(u)
     :: else -> invalidate(u)
     fi
  fi
}
#else
inline xn_failed(u, eligible) {
  if
  :: ph[u]!=T_RUNNING || !opp[u] -> skip   /* XN_HO_FAILED_NO_RIDE */
  :: else -> if :: eligible && ROLLOK(u) -> rollback(u) :: else -> invalidate(u) fi
  fi
}
#endif
#if B1 && XNANS && ABL_F2
/* removal: a Preparation Failure of any preparation of the UE is applied to the open one */
inline cu_pfail(u, p) {
  if
  :: pk[p]==K_XNR -> xn_failed(u, 1)
  :: pk[p]!=K_XNR && p != CUR(u) -> skip
  :: pk[p]!=K_XNR && p == CUR(u) -> exec_failed(u, 1)
  fi
}
#else
inline cu_pfail(u, p) {
  if
  :: p != CUR(u) -> skip
  :: pk[p]==K_DED -> exec_failed(u, 1)      /* local non-dispatch: step 1, nothing sent */
  :: else -> xn_failed(u, 1)                /* Xn preparation failure: the only eligible stage */
  fi
}
#endif
inline cu_cfail(u, p) {
  if
  :: p != CUR(u) -> skip
  :: pk[p]==K_DED -> exec_failed(u, 0)      /* DU-returned modification failure: holding retained */
  :: else -> xn_failed(u, ABL_R4)           /* AFTER_COMMAND: never eligible unless R4 is removed */
  fi
}
inline cu_ordret() {
  if
  :: ordst==O_BOOKED || ordst==O_TIMEOUT ->
     if :: now >= ordstart+LH && !ISOLATE -> break_hard() :: else -> skip fi;
     ordst=O_RELEASED;
     resume()
  :: else -> skip
  fi
}
#if B1
/* expiry: an Xn preparation without an answer when the holding interval ends is cancelled and re-armed;
 * after the commit point the same expiry is a failure after commit (no re-arming) */
#define XEXP(u) (ph[u]==T_RUNNING && opp[u] && pk[CUR(u)]==K_XNR && held[u] && !rel[u] && !cnf[u] && now >= au[u]+LH && (ABL_R4 || !CMT(CUR(u))))
inline wd_one(u) {
  if
  :: XEXP(u) -> gex[u]=1; rearm(u)
  :: !XEXP(u) && ph[u]==T_RUNNING && ((!cnf[u] && now > DL) || (held[u] && now >= au[u]+LH)) -> task_failure(u)
  :: ph[u]==T_ARMED && now > due[u]+JT -> task_failure(u)
  :: else -> skip
  fi
}
#else
inline wd_one(u) {
  if
  :: ph[u]==T_RUNNING && ((!cnf[u] && now > DL) || (held[u] && now >= au[u]+LH)) -> task_failure(u)
  :: ph[u]==T_ARMED && now > due[u]+JT -> task_failure(u)
  :: else -> skip
  fi
}
#endif
inline wd_ord() {
  if
  :: ORD && ordst==O_BOOKED && now >= ordstart+LH ->
     ordst=O_TIMEOUT;
     if :: !ISOLATE -> break_hard() :: else -> if :: !ALLFEAS -> break_capacity() :: else -> skip fi fi
  :: else -> skip
  fi
}
#if XDEFER || (B2 && REPORT)
inline tick_pre() {
#if B1 && XDEFER
  pend_tick(0); pend_tick(1);
#endif
  skip
}
/* the timer reports a failure to the caller at the tick after it occurs (dl_terminal_report) */
inline tick_post() {
#if B2 && REPORT
  if :: ph[0]==T_FAILED && !rep[0] -> rep[0]=1 :: else -> skip fi;
  if :: ph[1]==T_FAILED && !rep[1] -> rep[1]=1 :: else -> skip fi;
#endif
  skip
}
#endif
inline update() {
  assert(!CHK_SOUND || (LV(0)+LV(1) <= HD(0) && LV(2)+LV(3) <= HD(1) && (!ordlive || OHOLD)));
  assert(!CHK_CAP || (LV(0)+LV(1)+LV(2)+LV(3)+(ordlive -> 1 : 0) <= KCAP));
#if B1
  /* at most one key derived from the accepted NH is sent to the UE, and no key sent to the UE
   * equals a key given away by a preparation that ended before its commit point */
  assert(!CHK_ONCE || (use[0] <= 1 && use[1] <= 1 && !gbad[0] && !gbad[1]));
  /* and no key is derived toward cell parameters whose key was given away */
  assert(!CHK_DERIV || zDER || (!gdup[0] && !gdup[1]));
#if XRV
  /* the key the UE is commanded to use is the key of the open preparation */
  assert(!CHK_KO || zKO || (!gko[0] && !gko[1]));
  /* no command is dispatched for a preparation that a re-establishment ended before its commit point */
  assert(!CHK_PE || zPE || (!gpe[0] && !gpe[1]));
#endif
#if XDEFER
  /* a key derived from the NH reaches the UE only through an authorization of the account */
  assert(!CHK_NA || zNA || (!gout[0] && !gout[1]));
#endif
  assert(!CHK_DONE || ((ph[0]!=T_DONE || ps[CUR(0)]==P_REL) && (ph[1]!=T_DONE || ps[CUR(1)]==P_REL)));
#else
  assert(!CHK_ONCE || (use[0] <= 1 && use[1] <= 1));
  assert(!CHK_DONE || ((ph[0]!=T_DONE || ps[CUR(0)]==P_REL || (pk[CUR(0)]==K_XNR && ps[CUR(0)]==P_APPLIED)) && (ph[1]!=T_DONE || ps[CUR(1)]==P_REL || (pk[CUR(1)]==K_XNR && ps[CUR(1)]==P_APPLIED))));
#endif
#if B2
  /* ABSORB: DONE never changes; a FAILED record changes only by its collection; a collected record is
   * never reopened (a new offer is a new record, tk=1, whose ghosts start empty) */
  assert(!CHK_ABSORB || ((!gdone[0] || ph[0]==T_DONE) && (!gdone[1] || ph[1]==T_DONE) && (!gfail[0] || ph[0]==T_FAILED || ph[0]==T_COLL) && (!gfail[1] || ph[1]==T_FAILED || ph[1]==T_COLL)));
#else
  assert(!CHK_ABSORB || ((!gdone[0] || ph[0]==T_DONE) && (!gdone[1] || ph[1]==T_DONE) && (!gfail[0] || ph[0]==T_FAILED) && (!gfail[1] || ph[1]==T_FAILED)));
#endif
  assert(!CHK_FEAS || broken || ALLFEAS);
#if B1 || B2
  /* G1 for each task: confirmed by d or one failure record by d (checked from the first instant past d) */
  assert(!CHK_G1 || zG1 || now <= DL || (DEC(0) && DEC(1)));
#endif
  if :: ph[0]==T_DONE -> gdone[0]=1 :: else -> skip fi;
  if :: ph[1]==T_DONE -> gdone[1]=1 :: else -> skip fi;
  if :: ph[0]==T_FAILED -> gfail[0]=1 :: else -> skip fi;
  if :: ph[1]==T_FAILED -> gfail[1]=1 :: else -> skip fi;
  if :: REFUSABLE(0) -> grefused[0]=1 :: else -> skip fi;
  if :: REFUSABLE(1) -> grefused[1]=1 :: else -> skip fi;
  urgent=0;
  if :: !FAULTY(0) && (MSGU0 || PU(0) || PU(1) || FBU(0)) -> urgent=1 :: else -> skip fi;
  if :: !FAULTY(1) && (MSGU1 || PU(2) || PU(3) || FBU(1)) -> urgent=1 :: else -> skip fi;
  if :: ORD && !FAULTY(2) && (ORDMU || (ordlive && now+1 >= ordstart+LH)) -> urgent=1 :: else -> skip fi
}

active proctype system()
{
  byte i;
  select(i : DUEMIN .. DUEMAX); due[0]=i;
  select(i : DUEMIN .. DUEMAX); due[1]=i;
  i=0;
  if
  :: KCAP>=2 || !(due[0] < due[1]+JT+LH && due[1] < due[0]+JT+LH) ->
       d_step { ph[0]=T_ARMED; ph[1]=T_ARMED; update() }
  :: else -> goto refused_install
  fi;
  do
#if B1
  :: d_step { REP_OK(0) && R5OK(0,0) -> req[0]=0; authorize(0,1); ppair[CUR(0)]=0; if :: (gaw[0] >> 0) & 1 -> gdup[0]=1 :: else -> skip fi; update() }  /* Xn: authorized, derived toward 0, request sent */
  :: d_step { REP_OK(0) && R5OK(0,1) -> req[0]=0; authorize(0,1); ppair[CUR(0)]=1; if :: (gaw[0] >> 1) & 1 -> gdup[0]=1 :: else -> skip fi; update() }  /* Xn: authorized, derived toward 1, request sent */
  :: d_step { FB_OK(0) -> authorize(0,0); ppair[CUR(0)]=0; update() }  /* timer: dedicated fallback */
#else
  :: d_step { REP_OK(0) -> req[0]=0; authorize(0,1); update() }  /* handover replaces the fallback */
  :: d_step { FB_OK(0) -> authorize(0,0); update() }  /* timer: dedicated fallback */
#endif
#if B1
  :: d_step { REP_OK(1) && R5OK(1,0) -> req[1]=0; authorize(1,1); ppair[CUR(1)]=0; if :: (gaw[1] >> 0) & 1 -> gdup[1]=1 :: else -> skip fi; update() }  /* Xn: authorized, derived toward 0, request sent */
  :: d_step { REP_OK(1) && R5OK(1,1) -> req[1]=0; authorize(1,1); ppair[CUR(1)]=1; if :: (gaw[1] >> 1) & 1 -> gdup[1]=1 :: else -> skip fi; update() }  /* Xn: authorized, derived toward 1, request sent */
  :: d_step { FB_OK(1) -> authorize(1,0); ppair[CUR(1)]=0; update() }  /* timer: dedicated fallback */
#else
  :: d_step { REP_OK(1) -> req[1]=0; authorize(1,1); update() }  /* handover replaces the fallback */
  :: d_step { FB_OK(1) -> authorize(1,0); update() }  /* timer: dedicated fallback */
#endif
#if DELAY1
  :: d_step { msg[0] -> msg[0]=0; mold[0]=0; cu_ack(0,0); update() }
#else
  :: d_step { msg[0] -> msg[0]=0; cu_ack(0,0); update() }
#endif
#if DELAY1
  :: d_step { msg[1] -> msg[1]=0; mold[1]=0; cu_ack(0,1); update() }
#else
  :: d_step { msg[1] -> msg[1]=0; cu_ack(0,1); update() }
#endif
#if DELAY1
  :: d_step { msg[2] -> msg[2]=0; mold[2]=0; cu_ack(1,2); update() }
#else
  :: d_step { msg[2] -> msg[2]=0; cu_ack(1,2); update() }
#endif
#if DELAY1
  :: d_step { msg[3] -> msg[3]=0; mold[3]=0; cu_ack(1,3); update() }
#else
  :: d_step { msg[3] -> msg[3]=0; cu_ack(1,3); update() }
#endif
#if DELAY1
  :: d_step { msg[4] -> msg[4]=0; mold[4]=0; cu_conf(0,0); update() }
#else
  :: d_step { msg[4] -> msg[4]=0; cu_conf(0,0); update() }
#endif
#if DELAY1
  :: d_step { msg[5] -> msg[5]=0; mold[5]=0; cu_conf(0,1); update() }
#else
  :: d_step { msg[5] -> msg[5]=0; cu_conf(0,1); update() }
#endif
#if DELAY1
  :: d_step { msg[6] -> msg[6]=0; mold[6]=0; cu_conf(1,2); update() }
#else
  :: d_step { msg[6] -> msg[6]=0; cu_conf(1,2); update() }
#endif
#if DELAY1
  :: d_step { msg[7] -> msg[7]=0; mold[7]=0; cu_conf(1,3); update() }
#else
  :: d_step { msg[7] -> msg[7]=0; cu_conf(1,3); update() }
#endif
#if DELAY1
  :: d_step { msg[8] -> msg[8]=0; mold[8]=0; cu_ret(0,0); update() }
#else
  :: d_step { msg[8] -> msg[8]=0; cu_ret(0,0); update() }
#endif
#if DELAY1
  :: d_step { msg[9] -> msg[9]=0; mold[9]=0; cu_ret(0,1); update() }
#else
  :: d_step { msg[9] -> msg[9]=0; cu_ret(0,1); update() }
#endif
#if DELAY1
  :: d_step { msg[10] -> msg[10]=0; mold[10]=0; cu_ret(1,2); update() }
#else
  :: d_step { msg[10] -> msg[10]=0; cu_ret(1,2); update() }
#endif
#if DELAY1
  :: d_step { msg[11] -> msg[11]=0; mold[11]=0; cu_ret(1,3); update() }
#else
  :: d_step { msg[11] -> msg[11]=0; cu_ret(1,3); update() }
#endif
#if DELAY1
  :: d_step { msg[12] -> msg[12]=0; mold[12]=0; cu_pfail(0,0); update() }
#else
  :: d_step { msg[12] -> msg[12]=0; cu_pfail(0,0); update() }
#endif
#if DELAY1
  :: d_step { msg[13] -> msg[13]=0; mold[13]=0; cu_pfail(0,1); update() }
#else
  :: d_step { msg[13] -> msg[13]=0; cu_pfail(0,1); update() }
#endif
#if DELAY1
  :: d_step { msg[14] -> msg[14]=0; mold[14]=0; cu_pfail(1,2); update() }
#else
  :: d_step { msg[14] -> msg[14]=0; cu_pfail(1,2); update() }
#endif
#if DELAY1
  :: d_step { msg[15] -> msg[15]=0; mold[15]=0; cu_pfail(1,3); update() }
#else
  :: d_step { msg[15] -> msg[15]=0; cu_pfail(1,3); update() }
#endif
#if DELAY1
  :: d_step { msg[16] -> msg[16]=0; mold[16]=0; cu_cfail(0,0); update() }
#else
  :: d_step { msg[16] -> msg[16]=0; cu_cfail(0,0); update() }
#endif
#if DELAY1
  :: d_step { msg[17] -> msg[17]=0; mold[17]=0; cu_cfail(0,1); update() }
#else
  :: d_step { msg[17] -> msg[17]=0; cu_cfail(0,1); update() }
#endif
#if DELAY1
  :: d_step { msg[18] -> msg[18]=0; mold[18]=0; cu_cfail(1,2); update() }
#else
  :: d_step { msg[18] -> msg[18]=0; cu_cfail(1,2); update() }
#endif
#if DELAY1
  :: d_step { msg[19] -> msg[19]=0; mold[19]=0; cu_cfail(1,3); update() }
#else
  :: d_step { msg[19] -> msg[19]=0; cu_cfail(1,3); update() }
#endif
#if DELAY1
  :: d_step { msg[20] -> msg[20]=0; mold[20]=0; cu_take(0,0); update() }
#else
  :: d_step { msg[20] -> msg[20]=0; cu_take(0,0); update() }
#endif
#if DELAY1
  :: d_step { msg[21] -> msg[21]=0; mold[21]=0; cu_take(0,1); update() }
#else
  :: d_step { msg[21] -> msg[21]=0; cu_take(0,1); update() }
#endif
#if DELAY1
  :: d_step { msg[22] -> msg[22]=0; mold[22]=0; cu_take(1,2); update() }
#else
  :: d_step { msg[22] -> msg[22]=0; cu_take(1,2); update() }
#endif
#if DELAY1
  :: d_step { msg[23] -> msg[23]=0; mold[23]=0; cu_take(1,3); update() }
#else
  :: d_step { msg[23] -> msg[23]=0; cu_take(1,3); update() }
#endif
  :: d_step { ORD_OK -> ordreq=0; ordst=O_BOOKED; ordstart=now; ordlive=1; update() }  /* ordinary booking */
#if DELAY1
  :: d_step { ordret -> ordret=0; ordold=0; cu_ordret(); update() }
#else
  :: d_step { ordret -> ordret=0; cu_ordret(); update() }
#endif
#if XDEFER || (B2 && REPORT)
#if DELAY1
  :: d_step { now < HOR && !urgent -> now++; mold[0]=msg[0]; mold[1]=msg[1]; mold[2]=msg[2]; mold[3]=msg[3]; mold[4]=msg[4]; mold[5]=msg[5]; mold[6]=msg[6]; mold[7]=msg[7]; mold[8]=msg[8]; mold[9]=msg[9]; mold[10]=msg[10]; mold[11]=msg[11]; mold[12]=msg[12]; mold[13]=msg[13]; mold[14]=msg[14]; mold[15]=msg[15]; mold[16]=msg[16]; mold[17]=msg[17]; mold[18]=msg[18]; mold[19]=msg[19]; mold[20]=msg[20]; mold[21]=msg[21]; mold[22]=msg[22]; mold[23]=msg[23]; ordold=ordret; tick_pre(); wd_one(0); wd_one(1); wd_ord(); tick_post(); update() }  /* tick + watchdog */
#else
  :: d_step { now < HOR && !urgent -> now++; tick_pre(); wd_one(0); wd_one(1); wd_ord(); tick_post(); update() }  /* tick + watchdog */
#endif
#else
#if DELAY1
  :: d_step { now < HOR && !urgent -> now++; mold[0]=msg[0]; mold[1]=msg[1]; mold[2]=msg[2]; mold[3]=msg[3]; mold[4]=msg[4]; mold[5]=msg[5]; mold[6]=msg[6]; mold[7]=msg[7]; mold[8]=msg[8]; mold[9]=msg[9]; mold[10]=msg[10]; mold[11]=msg[11]; mold[12]=msg[12]; mold[13]=msg[13]; mold[14]=msg[14]; mold[15]=msg[15]; mold[16]=msg[16]; mold[17]=msg[17]; mold[18]=msg[18]; mold[19]=msg[19]; mold[20]=msg[20]; mold[21]=msg[21]; mold[22]=msg[22]; mold[23]=msg[23]; ordold=ordret; wd_one(0); wd_one(1); wd_ord(); update() }  /* tick + watchdog */
#else
  :: d_step { now < HOR && !urgent -> now++; wd_one(0); wd_one(1); wd_ord(); update() }  /* tick + watchdog */
#endif
#endif
#if B1 && XNANS
  :: d_step { ps[0]==P_PREP && pk[0]==K_XNR -> ps[0]=P_ACKD; msg[0]=1; update() }  /* target acknowledges */
  :: d_step { ps[0]==P_PREP && pk[0]!=K_XNR -> ps[0]=P_SENT; use[0]++; if :: (gaw[0] >> ppair[0]) & 1 -> gbad[0]=1 :: else -> skip fi; if :: (gaw[0] >> ppair[0]) & 1 -> gdup[0]=1 :: else -> skip fi; msg[0]=1; update() }  /* commit */
  :: d_step { ps[0]==P_SENT -> ps[0]=P_APPLIED; act[0]++; msg[4]=1; update() }
  :: d_step { ps[0]==P_APPLIED && seen[0] -> ps[0]=P_REL; msg[8]=1; update() }
#elif B1
  :: d_step { ps[0]==P_PREP -> ps[0]=P_SENT; use[0]++; if :: (gaw[0] >> ppair[0]) & 1 -> gbad[0]=1 :: else -> skip fi; if :: pk[0]==K_DED && ((gaw[0] >> ppair[0]) & 1) -> gdup[0]=1 :: else -> skip fi; if :: pk[0]!=K_XNR -> msg[0]=1 :: else -> skip fi; update() }  /* commit */
  :: d_step { ps[0]==P_SENT -> ps[0]=P_APPLIED; act[0]++; msg[4]=1; update() }
  :: d_step { ps[0]==P_APPLIED && seen[0] -> ps[0]=P_REL; msg[8]=1; update() }
#else
  :: d_step { ps[0]==P_PREP -> ps[0]=P_SENT; use[0]++; if :: pk[0]!=K_XNR -> msg[0]=1 :: else -> skip fi; update() }
  :: d_step { ps[0]==P_SENT -> ps[0]=P_APPLIED; act[0]++; if :: pk[0]!=K_XNR -> msg[4]=1 :: else -> msg[20]=1 fi; update() }
  :: d_step { ps[0]==P_APPLIED && pk[0]!=K_XNR && seen[0] -> ps[0]=P_REL; msg[8]=1; update() }
#endif
#if B1 && XNANS
  :: d_step { ps[1]==P_PREP && pk[1]==K_XNR -> ps[1]=P_ACKD; msg[1]=1; update() }  /* target acknowledges */
  :: d_step { ps[1]==P_PREP && pk[1]!=K_XNR -> ps[1]=P_SENT; use[0]++; if :: (gaw[0] >> ppair[1]) & 1 -> gbad[0]=1 :: else -> skip fi; if :: (gaw[0] >> ppair[1]) & 1 -> gdup[0]=1 :: else -> skip fi; msg[1]=1; update() }  /* commit */
  :: d_step { ps[1]==P_SENT -> ps[1]=P_APPLIED; act[0]++; msg[5]=1; update() }
  :: d_step { ps[1]==P_APPLIED && seen[1] -> ps[1]=P_REL; msg[9]=1; update() }
#elif B1
  :: d_step { ps[1]==P_PREP -> ps[1]=P_SENT; use[0]++; if :: (gaw[0] >> ppair[1]) & 1 -> gbad[0]=1 :: else -> skip fi; if :: pk[1]==K_DED && ((gaw[0] >> ppair[1]) & 1) -> gdup[0]=1 :: else -> skip fi; if :: pk[1]!=K_XNR -> msg[1]=1 :: else -> skip fi; update() }  /* commit */
  :: d_step { ps[1]==P_SENT -> ps[1]=P_APPLIED; act[0]++; msg[5]=1; update() }
  :: d_step { ps[1]==P_APPLIED && seen[1] -> ps[1]=P_REL; msg[9]=1; update() }
#else
  :: d_step { ps[1]==P_PREP -> ps[1]=P_SENT; use[0]++; if :: pk[1]!=K_XNR -> msg[1]=1 :: else -> skip fi; update() }
  :: d_step { ps[1]==P_SENT -> ps[1]=P_APPLIED; act[0]++; if :: pk[1]!=K_XNR -> msg[5]=1 :: else -> msg[21]=1 fi; update() }
  :: d_step { ps[1]==P_APPLIED && pk[1]!=K_XNR && seen[1] -> ps[1]=P_REL; msg[9]=1; update() }
#endif
#if B1 && XNANS
  :: d_step { ps[2]==P_PREP && pk[2]==K_XNR -> ps[2]=P_ACKD; msg[2]=1; update() }  /* target acknowledges */
  :: d_step { ps[2]==P_PREP && pk[2]!=K_XNR -> ps[2]=P_SENT; use[1]++; if :: (gaw[1] >> ppair[2]) & 1 -> gbad[1]=1 :: else -> skip fi; if :: (gaw[1] >> ppair[2]) & 1 -> gdup[1]=1 :: else -> skip fi; msg[2]=1; update() }  /* commit */
  :: d_step { ps[2]==P_SENT -> ps[2]=P_APPLIED; act[1]++; msg[6]=1; update() }
  :: d_step { ps[2]==P_APPLIED && seen[2] -> ps[2]=P_REL; msg[10]=1; update() }
#elif B1
  :: d_step { ps[2]==P_PREP -> ps[2]=P_SENT; use[1]++; if :: (gaw[1] >> ppair[2]) & 1 -> gbad[1]=1 :: else -> skip fi; if :: pk[2]==K_DED && ((gaw[1] >> ppair[2]) & 1) -> gdup[1]=1 :: else -> skip fi; if :: pk[2]!=K_XNR -> msg[2]=1 :: else -> skip fi; update() }  /* commit */
  :: d_step { ps[2]==P_SENT -> ps[2]=P_APPLIED; act[1]++; msg[6]=1; update() }
  :: d_step { ps[2]==P_APPLIED && seen[2] -> ps[2]=P_REL; msg[10]=1; update() }
#else
  :: d_step { ps[2]==P_PREP -> ps[2]=P_SENT; use[1]++; if :: pk[2]!=K_XNR -> msg[2]=1 :: else -> skip fi; update() }
  :: d_step { ps[2]==P_SENT -> ps[2]=P_APPLIED; act[1]++; if :: pk[2]!=K_XNR -> msg[6]=1 :: else -> msg[22]=1 fi; update() }
  :: d_step { ps[2]==P_APPLIED && pk[2]!=K_XNR && seen[2] -> ps[2]=P_REL; msg[10]=1; update() }
#endif
#if B1 && XNANS
  :: d_step { ps[3]==P_PREP && pk[3]==K_XNR -> ps[3]=P_ACKD; msg[3]=1; update() }  /* target acknowledges */
  :: d_step { ps[3]==P_PREP && pk[3]!=K_XNR -> ps[3]=P_SENT; use[1]++; if :: (gaw[1] >> ppair[3]) & 1 -> gbad[1]=1 :: else -> skip fi; if :: (gaw[1] >> ppair[3]) & 1 -> gdup[1]=1 :: else -> skip fi; msg[3]=1; update() }  /* commit */
  :: d_step { ps[3]==P_SENT -> ps[3]=P_APPLIED; act[1]++; msg[7]=1; update() }
  :: d_step { ps[3]==P_APPLIED && seen[3] -> ps[3]=P_REL; msg[11]=1; update() }
#elif B1
  :: d_step { ps[3]==P_PREP -> ps[3]=P_SENT; use[1]++; if :: (gaw[1] >> ppair[3]) & 1 -> gbad[1]=1 :: else -> skip fi; if :: pk[3]==K_DED && ((gaw[1] >> ppair[3]) & 1) -> gdup[1]=1 :: else -> skip fi; if :: pk[3]!=K_XNR -> msg[3]=1 :: else -> skip fi; update() }  /* commit */
  :: d_step { ps[3]==P_SENT -> ps[3]=P_APPLIED; act[1]++; msg[7]=1; update() }
  :: d_step { ps[3]==P_APPLIED && seen[3] -> ps[3]=P_REL; msg[11]=1; update() }
#else
  :: d_step { ps[3]==P_PREP -> ps[3]=P_SENT; use[1]++; if :: pk[3]!=K_XNR -> msg[3]=1 :: else -> skip fi; update() }
  :: d_step { ps[3]==P_SENT -> ps[3]=P_APPLIED; act[1]++; if :: pk[3]!=K_XNR -> msg[7]=1 :: else -> msg[23]=1 fi; update() }
  :: d_step { ps[3]==P_APPLIED && pk[3]!=K_XNR && seen[3] -> ps[3]=P_REL; msg[11]=1; update() }
#endif
  :: d_step { !reqdone[0] && ph[0]==T_ARMED && now <= REQMAX -> req[0]=1; reqdone[0]=1; update() }
  :: d_step { !reqdone[1] && ph[1]==T_ARMED && now <= REQMAX -> req[1]=1; reqdone[1]=1; update() }
#if B1 && XDEFER
  :: d_step { !reqdone[0] && ph[0]==T_PEND && now <= REQMAX -> req[0]=1; reqdone[0]=1; update() }
#if ABL_F4
  :: d_step { ph[0]==T_PEND && req[0] && !gbusy[0] -> req[0]=0; use[0]++; gout[0]=1; gbusy[0]=1; update() }  /* plain handover takes the NH */
#endif
  :: d_step { !reqdone[1] && ph[1]==T_PEND && now <= REQMAX -> req[1]=1; reqdone[1]=1; update() }
#if ABL_F4
  :: d_step { ph[1]==T_PEND && req[1] && !gbusy[1] -> req[1]=0; use[1]++; gout[1]=1; gbusy[1]=1; update() }  /* plain handover takes the NH */
#endif
#endif
#if B2
#if REPORT
  :: d_step { COLLECTABLE(0) -> assert(!CHK_COLL || zCOL || (use[0]==0 && (LV(0)+LV(1))==0)); assert(!CHK_RP || zRP || rep[0]); ph[0]=T_COLL; held[0]=0; rel[0]=0; cnf[0]=0; quar[0]=0; aset[0]=0; au[0]=0; opp[0]=0; update() }  /* record collected */
#else
  :: d_step { COLLECTABLE(0) -> assert(!CHK_COLL || zCOL || (use[0]==0 && (LV(0)+LV(1))==0)); ph[0]=T_COLL; held[0]=0; rel[0]=0; cnf[0]=0; quar[0]=0; aset[0]=0; au[0]=0; opp[0]=0; update() }  /* record collected */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,1) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=1; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,1) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=1; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,2) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=2; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,2) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=2; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,3) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=3; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,3) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=3; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,4) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=4; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,4) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=4; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,5) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=5; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,5) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=5; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,6) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=6; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,6) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=6; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,7) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=7; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,7) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=7; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,8) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=8; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,8) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=8; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,9) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=9; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,9) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=9; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(0,10) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=10; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); rep[0]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(0,10) -> MARKU(0); ph[0]=T_ARMED; tk[0]=1; due[0]=10; gfail[0]=0; reqdone[0]=0; if :: ps[CUR(0)]!=P_NONE && att[0]==0 -> att[0]=1 :: else -> skip fi; DROP5(0); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { COLLECTABLE(1) -> assert(!CHK_COLL || zCOL || (use[1]==0 && (LV(2)+LV(3))==0)); assert(!CHK_RP || zRP || rep[1]); ph[1]=T_COLL; held[1]=0; rel[1]=0; cnf[1]=0; quar[1]=0; aset[1]=0; au[1]=0; opp[1]=0; update() }  /* record collected */
#else
  :: d_step { COLLECTABLE(1) -> assert(!CHK_COLL || zCOL || (use[1]==0 && (LV(2)+LV(3))==0)); ph[1]=T_COLL; held[1]=0; rel[1]=0; cnf[1]=0; quar[1]=0; aset[1]=0; au[1]=0; opp[1]=0; update() }  /* record collected */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,1) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=1; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,1) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=1; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,2) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=2; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,2) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=2; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,3) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=3; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,3) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=3; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,4) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=4; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,4) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=4; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,5) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=5; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,5) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=5; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,6) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=6; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,6) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=6; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,7) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=7; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,7) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=7; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,8) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=8; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,8) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=8; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,9) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=9; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,9) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=9; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#if REPORT
  :: d_step { REOFFER_OK(1,10) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=10; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); rep[1]=0; update() }  /* new offer */
#else
  :: d_step { REOFFER_OK(1,10) -> MARKU(1); ph[1]=T_ARMED; tk[1]=1; due[1]=10; gfail[1]=0; reqdone[1]=0; if :: ps[CUR(1)]!=P_NONE && att[1]==0 -> att[1]=1 :: else -> skip fi; DROP5(1); update() }  /* new offer */
#endif
#endif
  :: d_step { ORD && !ordreqdone && now <= REQMAX -> ordreq=1; ordreqdone=1; update() }
  :: d_step { ordlive && (FAULTY(2) || !urgent || now+1 >= ordstart+LH) -> ordlive=0; ordret=1; update() }  /* ordinary release */
#if FAULTS
  :: d_step { FAULTY(0) && fl<MAXF && ps[0]==P_PREP -> ps[0]=P_PFAIL; fl++; if :: pk[0]!=K_F1R -> msg[12]=1 :: else -> skip fi; update() }  /* preparation refused / local non-dispatch */
  :: d_step { FAULTY(0) && fl<MAXF && ps[0]==P_PREP && pk[0]==K_DED -> ps[0]=P_PFAIL; fl++; msg[16]=1; update() }  /* DU-returned step-1 failure */
  :: d_step { FAULTY(0) && fl<MAXF && ps[0]==P_SENT -> ps[0]=P_CFAIL; fl++; if :: pk[0]!=K_F1R -> msg[16]=1 :: else -> skip fi; update() }  /* failure after the command was built */
  :: d_step { FAULTY(0) && fl<MAXF && ps[0]==P_SENT -> ps[0]=P_CFAIL; fl++; update() }  /* the UE never applies; nothing is reported */
  :: d_step { ps[0]==P_CFAIL -> ps[0]=P_REL; update() }  /* silent physical cleanup */
  :: d_step { FAULTY(0) && fl<MAXF && ps[1]==P_PREP -> ps[1]=P_PFAIL; fl++; if :: pk[1]!=K_F1R -> msg[13]=1 :: else -> skip fi; update() }  /* preparation refused / local non-dispatch */
  :: d_step { FAULTY(0) && fl<MAXF && ps[1]==P_PREP && pk[1]==K_DED -> ps[1]=P_PFAIL; fl++; msg[17]=1; update() }  /* DU-returned step-1 failure */
  :: d_step { FAULTY(0) && fl<MAXF && ps[1]==P_SENT -> ps[1]=P_CFAIL; fl++; if :: pk[1]!=K_F1R -> msg[17]=1 :: else -> skip fi; update() }  /* failure after the command was built */
  :: d_step { FAULTY(0) && fl<MAXF && ps[1]==P_SENT -> ps[1]=P_CFAIL; fl++; update() }  /* the UE never applies; nothing is reported */
  :: d_step { ps[1]==P_CFAIL -> ps[1]=P_REL; update() }  /* silent physical cleanup */
  :: d_step { FAULTY(1) && fl<MAXF && ps[2]==P_PREP -> ps[2]=P_PFAIL; fl++; if :: pk[2]!=K_F1R -> msg[14]=1 :: else -> skip fi; update() }  /* preparation refused / local non-dispatch */
  :: d_step { FAULTY(1) && fl<MAXF && ps[2]==P_PREP && pk[2]==K_DED -> ps[2]=P_PFAIL; fl++; msg[18]=1; update() }  /* DU-returned step-1 failure */
  :: d_step { FAULTY(1) && fl<MAXF && ps[2]==P_SENT -> ps[2]=P_CFAIL; fl++; if :: pk[2]!=K_F1R -> msg[18]=1 :: else -> skip fi; update() }  /* failure after the command was built */
  :: d_step { FAULTY(1) && fl<MAXF && ps[2]==P_SENT -> ps[2]=P_CFAIL; fl++; update() }  /* the UE never applies; nothing is reported */
  :: d_step { ps[2]==P_CFAIL -> ps[2]=P_REL; update() }  /* silent physical cleanup */
  :: d_step { FAULTY(1) && fl<MAXF && ps[3]==P_PREP -> ps[3]=P_PFAIL; fl++; if :: pk[3]!=K_F1R -> msg[15]=1 :: else -> skip fi; update() }  /* preparation refused / local non-dispatch */
  :: d_step { FAULTY(1) && fl<MAXF && ps[3]==P_PREP && pk[3]==K_DED -> ps[3]=P_PFAIL; fl++; msg[19]=1; update() }  /* DU-returned step-1 failure */
  :: d_step { FAULTY(1) && fl<MAXF && ps[3]==P_SENT -> ps[3]=P_CFAIL; fl++; if :: pk[3]!=K_F1R -> msg[19]=1 :: else -> skip fi; update() }  /* failure after the command was built */
  :: d_step { FAULTY(1) && fl<MAXF && ps[3]==P_SENT -> ps[3]=P_CFAIL; fl++; update() }  /* the UE never applies; nothing is reported */
  :: d_step { ps[3]==P_CFAIL -> ps[3]=P_REL; update() }  /* silent physical cleanup */
  :: d_step { FAULTY(0) && fl<MAXF && (ph[0]==T_ARMED || ph[0]==T_RUNNING) -> fl++; cleared[0]=1; invalidate(0); update() }  /* context cleared / N2 departure */
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[0] -> msg[0]=0; mold[0]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[0] -> msg[0]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[1] -> msg[1]=0; mold[1]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[1] -> msg[1]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[4] -> msg[4]=0; mold[4]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[4] -> msg[4]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[5] -> msg[5]=0; mold[5]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[5] -> msg[5]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[8] -> msg[8]=0; mold[8]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[8] -> msg[8]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[9] -> msg[9]=0; mold[9]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[9] -> msg[9]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[12] -> msg[12]=0; mold[12]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[12] -> msg[12]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[13] -> msg[13]=0; mold[13]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[13] -> msg[13]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[16] -> msg[16]=0; mold[16]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[16] -> msg[16]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[17] -> msg[17]=0; mold[17]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[17] -> msg[17]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[20] -> msg[20]=0; mold[20]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[20] -> msg[20]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(0) && fl<MAXF && msg[21] -> msg[21]=0; mold[21]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(0) && fl<MAXF && msg[21] -> msg[21]=0; fl++; update() }  /* evidence lost */
#endif
  :: d_step { FAULTY(1) && fl<MAXF && (ph[1]==T_ARMED || ph[1]==T_RUNNING) -> fl++; cleared[1]=1; invalidate(1); update() }  /* context cleared / N2 departure */
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[2] -> msg[2]=0; mold[2]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[2] -> msg[2]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[3] -> msg[3]=0; mold[3]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[3] -> msg[3]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[6] -> msg[6]=0; mold[6]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[6] -> msg[6]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[7] -> msg[7]=0; mold[7]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[7] -> msg[7]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[10] -> msg[10]=0; mold[10]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[10] -> msg[10]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[11] -> msg[11]=0; mold[11]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[11] -> msg[11]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[14] -> msg[14]=0; mold[14]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[14] -> msg[14]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[15] -> msg[15]=0; mold[15]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[15] -> msg[15]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[18] -> msg[18]=0; mold[18]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[18] -> msg[18]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[19] -> msg[19]=0; mold[19]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[19] -> msg[19]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[22] -> msg[22]=0; mold[22]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[22] -> msg[22]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(1) && fl<MAXF && msg[23] -> msg[23]=0; mold[23]=0; fl++; update() }  /* evidence lost */
#else
  :: d_step { FAULTY(1) && fl<MAXF && msg[23] -> msg[23]=0; fl++; update() }  /* evidence lost */
#endif
#if DELAY1
  :: d_step { FAULTY(2) && fl<MAXF && ordret -> ordret=0; ordold=0; fl++; update() }  /* ordinary release evidence lost */
#else
  :: d_step { FAULTY(2) && fl<MAXF && ordret -> ordret=0; fl++; update() }  /* ordinary release evidence lost */
#endif
#if B2
  :: d_step { FAULTY(0) && fl<MAXF && ph[0]==T_ARMED -> fl++; task_failure(0); update() }  /* qualification lost while ARMED */
  :: d_step { FAULTY(1) && fl<MAXF && ph[1]==T_ARMED -> fl++; task_failure(1); update() }  /* qualification lost while ARMED */
#endif
#if B1 && XREEST
  :: d_step { FAULTY(0) && fl<MAXF && ph[0]==T_RUNNING && opp[0] && pk[CUR(0)]==K_XNR && (ps[CUR(0)]==P_PREP || ps[CUR(0)]==P_ACKD) -> fl++; greest[CUR(0)]=1; xn_failed(0,1); update() }  /* re-establishment in the source cell */
#if ABL_F1
  :: d_step { FAULTY(0) && fl<MAXF && ph[0]==T_RUNNING && opp[0] && pk[CUR(0)]==K_XNR && (ps[CUR(0)]==P_PREP || ps[CUR(0)]==P_ACKD) -> fl++; greest[CUR(0)]=1; update() }  /* re-establishment in another cell: not an ending (control) */
#else
  :: d_step { FAULTY(0) && fl<MAXF && ph[0]==T_RUNNING && opp[0] && pk[CUR(0)]==K_XNR && (ps[CUR(0)]==P_PREP || ps[CUR(0)]==P_ACKD) -> fl++; greest[CUR(0)]=1; xn_failed(0,1); update() }  /* re-establishment in another cell */
#endif
  :: d_step { FAULTY(1) && fl<MAXF && ph[1]==T_RUNNING && opp[1] && pk[CUR(1)]==K_XNR && (ps[CUR(1)]==P_PREP || ps[CUR(1)]==P_ACKD) -> fl++; greest[CUR(1)]=1; xn_failed(1,1); update() }  /* re-establishment in the source cell */
#if ABL_F1
  :: d_step { FAULTY(1) && fl<MAXF && ph[1]==T_RUNNING && opp[1] && pk[CUR(1)]==K_XNR && (ps[CUR(1)]==P_PREP || ps[CUR(1)]==P_ACKD) -> fl++; greest[CUR(1)]=1; update() }  /* re-establishment in another cell: not an ending (control) */
#else
  :: d_step { FAULTY(1) && fl<MAXF && ph[1]==T_RUNNING && opp[1] && pk[CUR(1)]==K_XNR && (ps[CUR(1)]==P_PREP || ps[CUR(1)]==P_ACKD) -> fl++; greest[CUR(1)]=1; xn_failed(1,1); update() }  /* re-establishment in another cell */
#endif
#endif
#endif
  :: timeout ->
       assert(now == HOR);
       assert(ph[0] >= T_DONE && ph[1] >= T_DONE);
#if CHECK_COMPLETE
       assert(ph[0]==T_DONE && ph[1]==T_DONE);
#endif
#if CHECK_CONTAIN
       assert(ph[1]==T_DONE);
#endif
#if WIT==1
       assert(!(ph[0]==T_DONE && pk[CUR(0)]!=K_DED));
#endif
#if WIT==2
       assert(!(grefused[0] && ph[0]==T_DONE && pk[CUR(0)]==K_DED));
#endif
#if WIT==3
       assert(!(glateack[0] && ph[0]==T_DONE));
#endif
#if WIT==4
       assert(!(grolled[0] && ph[0]==T_DONE));
#endif
#if WIT==5
       assert(!(gresumed && gauthafter[1] && ph[1]==T_DONE));
#endif
#if WIT==6
       assert(!(gfailc[0] && gauthafter[1] && ph[1]==T_DONE));
#endif
#if WIT==7
       assert(!(gcapstop && gresumed && ordst==O_RELEASED && ph[0]==T_DONE));
#endif
#if B2 && WIT==8
       assert(zW || !(tk[0]==1 && ph[0]==T_DONE));   /* first task failed unauthorized, collected; second task done */
#endif
#if B1 && WIT==9
       assert(zW || !(grf[0] && ph[0]==T_DONE));      /* refused preparation, re-armed, done */
#endif
#if B1 && WIT==10
       assert(zW || !(gex[0] && ph[0]==T_DONE));      /* preparation unanswered at the end of the holding, re-armed, done */
#endif
#if B1 && WIT==11
       assert(zW || !(ph[0]==T_FAILED && gfailc[0] && use[0]==1 && !grolled[0] && pk[CUR(0)]==K_XNR));   /* failure after commit, no re-arm */
#endif
#if B1 && B2 && WIT==12
       assert(zW || !(gu1[0] && tk[0]==1 && rs[0]!=0 && ph[0]==T_DONE));   /* first task undone, failed ARMED, collected; second task done */
#endif
       break
  od;
refused_install:
  skip
}

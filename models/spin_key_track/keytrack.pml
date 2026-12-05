/* keytrack.pml: key track of a failed refresh and its retirement.
 *
 * One accepted refresh with next-hop key NH_x, one UE, one CU. The model abstracts keys to labels:
 *   K_OLD   the key in use before the refresh (derivable by the previous source gNB)
 *   K_NEW   the key derived from NH_x
 *   K_HOR   a key derived horizontally from K_OLD at a re-establishment (still derivable by the previous source)
 *   K_FRESH the key of a new AS context set up through the AMF
 * Switches (preprocessor): RETIRE (0 = baseline: a failure is only recorded; 1 = retirement), LISTEN (retirement
 * after a listening window), and three deliberately wrong variants: RETRY (re-arm a failed execution and send the command
 * again), REESTH (accept RRC re-establishment for a failed context, horizontal derivation), REESTV (the same with
 * a vertical derivation from NH_x). Losses: the command, the confirmation and the release may each be lost.
 */
#ifndef RETIRE
#define RETIRE 1
#endif
#ifndef LISTEN
#define LISTEN 0
#endif
#ifndef RETRY
#define RETRY 0
#endif
#ifndef REESTH
#define REESTH 0
#endif
#ifndef REESTV
#define REESTV 0
#endif

#define K_NONE  0
#define K_OLD   1
#define K_NEW   2
#define K_HOR   3
#define K_FRESH 4

/* CU side */
byte kt = 0;          /* key track: 0 ARMED, 1 COMMITTED, 2 CONFIRMED, 3 SPENT */
byte ctx = 0;         /* context track: 0 ACTIVE, 1 LISTENING, 2 RETIRING, 3 RELEASED, 4 new context */
byte cu_key = K_OLD;  /* the key the CU uses for this UE */
byte nh_uses = 0;     /* derivations from NH_x at the CU */
byte der_after_spent = 0;  /* derivations from K_OLD or NH_x for this UE after the key track became SPENT */
byte cu_new_starts = 0;    /* times the CU started protecting traffic under K_NEW from a reset counter */
bool failed = false;       /* the deadline passed without confirmation */

/* UE side */
byte ue_key = K_OLD;
byte ue_st = 0;       /* 0 connected, 1 handover pending, 2 re-establishing, 3 idle, 4 reconnected */
byte ue_new_starts = 0;

/* messages in flight (at most one of each) */
bool cmd_fly = false, conf_fly = false, rrel_fly = false, setup_fly = false, reestab_fly = false;
bool reest_fly = false; byte reest_key = K_NONE;
byte retries = 0;

active proctype CU()
{
  do
  :: atomic { kt == 0 -> kt = 1; nh_uses++; cmd_fly = true }                       /* authorize, derive, send command */
  :: atomic { conf_fly -> conf_fly = false;
       if
       :: kt == 1 && ctx == 0 -> kt = 2; cu_key = K_NEW; cu_new_starts++           /* confirmation in time */
       :: kt == 3 && ctx == 1 -> kt = 2; ctx = 0; cu_key = K_NEW; cu_new_starts++  /* late confirmation while listening */
       :: else -> skip                                                             /* no context that could accept it */
       fi }
  :: atomic { kt == 1 && !failed -> failed = true; kt = 3;                          /* deadline: SPENT */
       if
       :: RETIRE && LISTEN -> ctx = 1
       :: RETIRE && !LISTEN -> ctx = 2
       :: else -> skip                                                             /* baseline: record only */
       fi }
  :: atomic { ctx == 1 -> ctx = 2 }                                                /* end of the listening window */
  :: atomic { ctx == 2 -> cmd_fly = false; rrel_fly = true; cu_key = K_NONE; ctx = 3 } /* retire: release context */
  :: atomic { reest_fly -> reest_fly = false;                                      /* re-establishment request */
       if
       :: ctx == 3 || ctx == 4 -> setup_fly = true                                 /* no context: fallback to setup */
       :: ctx <= 2 && kt == 3 && RETIRE && !(REESTH || REESTV) ->                  /* fence: fallback, retire */
            cmd_fly = false; cu_key = K_NONE; ctx = 3; setup_fly = true
       :: ctx <= 2 && reest_key == cu_key && (!(kt == 3 && RETIRE) || REESTH || REESTV) ->
            ctx = 0;
            if
            :: REESTV && kt == 3 -> nh_uses++; der_after_spent++; cu_key = K_NEW; cu_new_starts++
            :: else -> der_after_spent = der_after_spent + (kt == 3 -> 1 : 0);
                       cu_key = (cu_key == K_NEW -> K_NEW : K_HOR)
            fi;
            reestab_fly = true
       :: else -> cmd_fly = false; cu_key = K_NONE; ctx = 3; setup_fly = true      /* check fails: fallback */
       fi }
  :: atomic { RETRY && kt == 3 && ctx == 0 && retries < 1 ->                        /* wrong variant: re-arm and resend */
       retries++; kt = 1; failed = false; nh_uses++; der_after_spent++; cmd_fly = true }
  od
}

active proctype UE()
{
  do
  :: atomic { cmd_fly && ue_st == 0 -> cmd_fly = false; ue_key = K_NEW; ue_new_starts++; ue_st = 1 }
  :: atomic { ue_st == 1 -> conf_fly = true; ue_st = 0 }                           /* access succeeds, send Complete */
  :: atomic { ue_st == 1 -> ue_key = K_OLD; ue_st = 2; reest_key = K_OLD; reest_fly = true } /* timer expiry: revert */
  :: atomic { ue_st == 0 && ue_key != cu_key && !cmd_fly && !conf_fly && !reest_fly ->       /* radio link failure */
       ue_st = 2; reest_key = ue_key; reest_fly = true }
  :: atomic { reestab_fly && ue_st == 2 -> reestab_fly = false; ue_key = cu_key; ue_st = 0;
       if :: cu_key == K_NEW -> ue_new_starts = ue_new_starts + (REESTV -> 1 : 0) :: else -> skip fi }
  :: atomic { setup_fly -> setup_fly = false; reest_fly = false; ue_key = K_FRESH; ue_st = 4; cu_key = K_FRESH; ctx = 4 }
  :: atomic { rrel_fly -> rrel_fly = false; ue_key = K_NONE; ue_st = 3 }
  :: atomic { ue_st == 3 -> ue_key = K_FRESH; ue_st = 4; cu_key = K_FRESH; ctx = 4 }  /* idle UE returns: new context */
  od
}

active proctype NET()
{
  do
  :: atomic { cmd_fly -> cmd_fly = false }     /* command lost */
  :: atomic { conf_fly -> conf_fly = false }   /* confirmation lost */
  :: atomic { rrel_fly -> rrel_fly = false }   /* release lost */
  od
}

/* safety */
active proctype MON()
{
  do
  :: atomic { !(nh_uses <= 1) -> assert(false) }                         /* K1  one derivation from NH_x */
  :: atomic { !(cu_new_starts <= 1 && ue_new_starts <= 1) -> assert(false) } /* K1c no second start under K_NEW */
  :: atomic { !(der_after_spent == 0) -> assert(false) }                 /* K2  nothing derived for a SPENT execution */
  :: atomic { !(cu_key != K_NEW || ue_new_starts >= 1) -> assert(false) } /* K4  CU uses K_NEW only if the UE derived it */
  :: atomic { !(!(ctx == 3 || ctx == 4) || (cu_key != K_OLD && cu_key != K_HOR)) -> assert(false) } /* K3s */
  od
}

/* K3: after a failure the CU eventually stops using a key the previous source can derive */
ltl k3 { [] (failed -> <> (cu_key != K_OLD && cu_key != K_HOR)) }

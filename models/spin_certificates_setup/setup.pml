/* setup.pml: when may the CU settle claims of an older association epoch?
 *
 * The recovery model treats "DU clears its contexts, epoch changes, association up, old claims settled" as one
 * atomic step. Here the exchange is split into its events, with delay and a further abort allowed in between:
 *   DU sends SETUP_REQ -> CU receives it, sends SETUP_RESP -> DU receives SETUP_RESP and clears its contexts
 *   (this is where the implementation clears: f1_setup_response in the DU) -> later messages.
 * One claim whose context is live at the DU when the old association is lost. Settlement variants (SETTLE):
 *   0  when the CU sends SETUP_RESP
 *   1  when the CU receives any message from the DU on the new association after sending SETUP_RESP
 *   2  when the CU receives the DU's answer to a request (BARRIER_REQ) that the CU sent after SETUP_RESP
 *   3  as 2, with the request being a full F1 Reset: the DU's Reset handler itself clears all UE contexts
 *      before it sends the acknowledgement (TS 38.473 8.2.1.2.1; mac_rrc_dl_handler.c f1_reset_cu_initiated)
 * Switch ASYNC: the DU only starts clearing when it receives SETUP_RESP and finishes in a later step (an
 * implementation that hands the clearing to another task). The request and its answer carry a transaction
 * number; the CU accepts only the answer to its latest request on the current association.
 * Switch DUEARLY: the DU may send an unsolicited message after SETUP_REQ and before it has processed SETUP_RESP
 * (for example an uplink message of a UE that still exists at the DU).
 * Property CLEARED: when the claim is settled, the DU holds no context of an older epoch.
 * Property NOGHOST: the CU never has the claim settled while the old context is live (same thing, as invariant).
 * Progress: if from some point on the association stays up, the claim is eventually settled.
 */
#ifndef SETTLE
#define SETTLE 2
#endif
#ifndef DUEARLY
#define DUEARLY 1
#endif
#ifndef ASYNC
#define ASYNC 0
#endif
#ifndef MAXAB
#define MAXAB 2
#endif

mtype = { SETUP_REQ, SETUP_RESP, UNSOL, BARRIER_REQ, BARRIER_ACK };
chan c2d = [3] of { mtype, byte };   /* message, epoch tag of the association it travels on */
chan d2c = [3] of { mtype, byte };

bool up = false;          /* an association exists */
byte assoc = 0;           /* association number, bumped at every re-association */
byte aborts = 0;

bool du_ctx_old = true;   /* the DU still holds the context of the claim (old epoch) */
bool cleaning = false;    /* ASYNC: clearing started, not finished */
byte txn = 0;             /* CU: number of the latest barrier or reset request */
bool du_setup_sent = false, du_resp_seen = false;
byte unsol = 0;          /* unsolicited DU messages on this association (bounded: process fairness does not
                            choose between the DU's own options, so unbounded traffic could starve the answer) */

bool cu_resp_sent = false, cu_barrier_sent = false;
bool settled = false;

inline lose_all() {
  do
  :: c2d?_,_
  :: d2c?_,_
  :: empty(c2d) && empty(d2c) -> break
  od
}

active proctype ENV()
{
  do
  :: atomic { !up -> up = true; assoc++;                       /* transport re-association */
       du_setup_sent = false; du_resp_seen = false; cu_resp_sent = false; cu_barrier_sent = false; unsol = 0 }
  :: atomic { up && aborts < MAXAB -> aborts++; up = false; lose_all() }  /* abort: in-flight messages lost */
  od
}

active proctype DU()
{
  byte e;
  do
  :: atomic { up && !du_setup_sent && nfull(d2c) -> du_setup_sent = true; d2c!SETUP_REQ(assoc) }
  :: atomic { DUEARLY && up && du_setup_sent && !du_resp_seen && unsol < 2 && nfull(d2c) -> unsol++; d2c!UNSOL(assoc) }
  :: atomic { up && c2d?[SETUP_RESP,e] -> c2d?SETUP_RESP,e;
       if :: e == assoc && !ASYNC -> du_resp_seen = true; du_ctx_old = false   /* clear all UE contexts */
          :: e == assoc && ASYNC -> du_resp_seen = true; cleaning = true         /* clearing handed to another task */
          :: else -> skip fi }
  :: atomic { cleaning -> cleaning = false; du_ctx_old = false }                 /* the other task finishes */
  :: atomic { up && c2d?[BARRIER_REQ,e] && nfull(d2c) -> c2d?BARRIER_REQ,e;   /* e is the transaction number here */
       if :: SETTLE == 3 -> cleaning = false; du_ctx_old = false :: else -> skip fi;   /* Reset handler clears first */
       d2c!BARRIER_ACK(e) }
  :: atomic { up && du_resp_seen && unsol < 2 && nfull(d2c) -> unsol++; d2c!UNSOL(assoc) }   /* ordinary traffic after setup */
  od
}

active proctype CU()
{
  byte e;
  do
  :: atomic { up && d2c?[SETUP_REQ,e] && nfull(c2d) -> d2c?SETUP_REQ,e;
       if
       :: e == assoc -> cu_resp_sent = true; c2d!SETUP_RESP(assoc);
            if :: SETTLE == 0 && !settled -> assert(!du_ctx_old); settled = true :: else -> skip fi
       :: else -> skip
       fi }
  :: atomic { up && cu_resp_sent && !cu_barrier_sent && SETTLE >= 2 && nfull(c2d) ->
       cu_barrier_sent = true; txn++; c2d!BARRIER_REQ(txn) }
  :: atomic { up && d2c?[UNSOL,e] -> d2c?UNSOL,e;
       if :: SETTLE == 1 && e == assoc && cu_resp_sent && !settled -> assert(!du_ctx_old); settled = true
          :: else -> skip fi }
  :: atomic { up && d2c?[BARRIER_ACK,e] -> d2c?BARRIER_ACK,e;
       if :: SETTLE >= 2 && e == txn && cu_barrier_sent && !settled -> assert(!du_ctx_old); settled = true
          :: else -> skip fi }
  od
}

ltl progress { (<>[] up) -> <> settled }

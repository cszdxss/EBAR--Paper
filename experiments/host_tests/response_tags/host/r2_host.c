/* R2 (captured-exchange matching) code-level mutation-test host.
 *
 * In the test vectors UE1 holds the single K=1 in-flight slot for a dedicated
 * intra-cell refresh (samecell-fallback carrier), is key-confirmed and waits
 * for its step-3 DU-retirement response.  A late acknowledgement for UE1 is
 * dispatched, then UE2's ordinary K-charged F1 handover becomes due.  The
 * observable is the ledger: whether UE1's holding is released
 * (cell.records[0].resource_held / resource_released) and whether UE2's
 * handover is admitted (itti_f1_ho decision, ord_live()), although the host
 * dispatched no step-3 response for UE1.
 *
 * The host compiles the response handler, extracted byte for byte from
 * openair2/RRC/NR/rrc_gNB.c of the tree, against the adapter
 * (nr_ebar_deadline_oai.c), core ledger (nr_ebar_deadline.c) and F1 lifecycle
 * (nr_ebar_f1_lifecycle.c) of the same tree, and the production
 * nr_ebar_sc_exchange.h (the adapter harness's own stub header lacks the
 * ordinary_purpose / ho_command_token fields the current handler reads).
 *
 * Mutations: six atomic compile-time edits of the extract (each an
 * #ifndef/#else/#endif guard; with none defined the handler is textually the
 * extract):
 *   MUT_E1   remove the ordinary_purpose==1 NOTIFICATION_ACK early return
 *            (incl. its comment);
 *   MUT_E2   remove the ordinary_purpose==2 COMMAND_ACK branch;
 *   MUT_E3a  drop the ebar_sc_accept(...) term of the owner predicate
 *            (rrc_gNB.c 5198-5199);
 *   MUT_E3b  key the query branch on the current phase==1 instead of the
 *            captured step==1;
 *   MUT_E3c  key the retirement (settlement) branch on the current phase==4
 *            instead of the captured step==3;
 *   MUT_E4   drop the ordinary_purpose==2 gate of the final inter-CU handover
 *            block.
 * "E3" = E3a+E3b+E3c; "FULL" = all six (its diff is MUTANT_NO_PURPOSE.diff).
 * The owner predicate terms that E3a keeps stay in every variant: association
 * (originInstance == ebar_samecell.assoc), DU id, F1 data (cu_get_f1_ue_data
 * du_assoc_id and secondary_ue), nonce, generation and epoch.  So do the
 * context, failed-lane and association-epoch checks above it.
 *
 * ebar_sc_accept() (production nr_ebar_sc_exchange.h:22-31) returns true iff:
 * the captured operation is non-zero; the event's exchange serial is non-zero;
 * event.operation == operation; event.epoch == epoch; event.step in 1..3; that
 * step's bit is not yet set in the per-step `seen` mask (dedup); and the step
 * is compatible with the current phase (1 -> phase 1; 2 -> phase 3 or 4;
 * 3 -> phase 4).  It then sets the step's bit.
 *
 * Scope of this host:
 *  - Host-set UE state: UE1's ebar_samecell fields (phase, assoc=5, du=77,
 *    nonce, generation, operation=999, epoch) and binding->sent are written
 *    directly by the host, as test_feedback.c setup_sc() (:33-39) and
 *    confirm_sc() (:40) do; the RRC producer that sets them in production is
 *    not run.  Key confirmation is ebar_dl_confirm() on the real ledger
 *    followed by the host setting phase=4.
 *  - The captured fields of each synthetic response (resp->ebar_exchange) are
 *    synthesized to be what ebar_mod_capture() (f1ap_ebar_mod_queue.h) copies
 *    from the matched request (resp->ebar_exchange = p->req.ebar_exchange);
 *    the F1AP pairing queue is not run.
 *  - The source-release-complete side is not exercised for UE1's same-cell
 *    holding: the standalone same-cell carrier releases locally at retirement
 *    (nr_ebar_dl_samecell_retired), and that local release is the settlement
 *    observed here.
 *  - du_to_cu_rrc_info is NULL in every response (the step-1 ASN.1 query path
 *    is outside the host: its decode is stubbed to fail and store_cgc aborts),
 *    so MUT_E3b is never reached.  No vector carries ordinary_purpose==2 and
 *    ho_context is NULL throughout, so MUT_E2 and MUT_E4 are never reached.
 *
 * Nothing runs against a network: single-threaded, virtual clock, unit host.
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <inttypes.h>

/* Pull in the adapter + core + F1 lifecycle and the harness helper API
 * (boot, ue_add, arm, U, for_ue, advance, nr_ebar_dl_timer, ebar_dl_confirm,
 * carrier, sc_rc, itti_f1_ho, ho_started_count, ord_live, cell, log_*, cmd,
 * ps_ready, ue_present, next_association, ...).  test_nr_ebar_deadline_oai.c
 * #includes nr_ebar_f1_lifecycle.c and nr_ebar_deadline_oai.c verbatim.  Its
 * int main(argc,argv) is renamed adapter_suite_main so this host owns main()
 * and can run the whole suite in the same process (see main()). */
#define main adapter_suite_main
#include "test_nr_ebar_deadline_oai.c"
#undef main

/* nr_ho_source_cu_t is aliased onto the (extended) stub HO end type in the
 * patched stub nr_rrc_defs.h, so `UE->ho_context->source` type-matches. */

/* ---- Minimal F1/RRC message surface the response handler reads ---------- */
typedef int instance_t;
typedef struct { byte_array_t cell_group_config; } du_info;
typedef struct {
  ebar_sc_exchange ebar_exchange;
  uint32_t gNB_CU_ue_id, gNB_DU_ue_id;
  du_info *du_to_cu_rrc_info;
  void *drbs; int drbs_len;
} f1ap_ue_context_mod_resp_t;
typedef struct {
  struct { int32_t originInstance; } ittiMsgHeader;
  f1ap_ue_context_mod_resp_t resp;
  f1ap_ue_context_mod_fail_t  fail;   /* from stub failure_types.h */
} MessageDef;
#define F1AP_UE_CONTEXT_MODIFICATION_RESP(m) ((m)->resp)
#define F1AP_UE_CONTEXT_MODIFICATION_FAIL(m) ((m)->fail)

/* ---- ASN.1 query-decode surface: only the step-1 query path uses it, which
 *      this host never enters (du_to_cu_rrc_info is always NULL). ---------- */
typedef struct { unsigned *physCellId; } sc_common;
typedef struct { unsigned newUE_Identity; sc_common *spCellConfigCommon; } NR_ReconfigurationWithSync_t;
typedef struct { NR_ReconfigurationWithSync_t *reconfigurationWithSync; } sp_cell;
typedef struct { sp_cell *spCellConfig; } NR_CellGroupConfig_t;
typedef struct { int code; } asn_dec_rval_t;
#define RC_OK 0
static int asn_DEF_NR_CellGroupConfig;
#define ASN_STRUCT_FREE(a,b) free(b)
static asn_dec_rval_t uper_decode_complete(void *a, int *b, void **c, void *d, size_t e)
{ (void)a;(void)b;(void)c;(void)d;(void)e; return (asn_dec_rval_t){1}; }

/* ---- RRC services outside R2 scope: assert if the extract enters --- */
static void store_cgc(gNB_RRC_UE_t *u, byte_array_t *b){ (void)u;(void)b; assert(!"OUT_OF_SCOPE: step-1 query decode"); }
static void store_du_f1u_tunnel(void *d, int n, gNB_RRC_UE_t *u){ (void)d;(void)n;(void)u; assert(!"OUT_OF_SCOPE: DRB setup"); }
static void e1_send_bearer_updates(gNB_RRC_INST *r, gNB_RRC_UE_t *u, int n, void *d){ (void)r;(void)u;(void)n;(void)d; assert(!"OUT_OF_SCOPE: E1"); }
static void e1_request_pdcp_status(gNB_RRC_INST *r, gNB_RRC_UE_t *u){ (void)r;(void)u; assert(!"OUT_OF_SCOPE: E1"); }
static bool rrc_detect_reestablishment(byte_array_t *c){ (void)c; assert(!"OUT_OF_SCOPE: reestab"); return false; }
static void rrc_gNB_generate_dedicatedRRCReconfiguration(gNB_RRC_INST *r, gNB_RRC_UE_t *u, bool b){ (void)r;(void)u;(void)b; assert(!"OUT_OF_SCOPE: dedicated reconf"); }
static void nr_rrc_apply_target_context(gNB_RRC_UE_t *u){ (void)u; assert(!"OUT_OF_SCOPE: inter-CU HO apply"); }
static bool nr_rrc_update_cell_assoc_after_ho(gNB_RRC_UE_t *u){ (void)u; assert(!"OUT_OF_SCOPE: inter-CU HO assoc"); return false; }

/* ---- The response handler under test. -----------------------------------
 * response_under_test.inc is the unchanged extract of the tree's handler (rrc_gNB.c
 * 4844-4970) with the MUT_* guards inserted; with no MUT_* macro defined the
 * handler is textually identical to the extract (checked by the build script;
 * the per-variant diffs make every edit inspectable). */
#include "response_under_test.inc"

/* ------------------------------------------------------------------------- */
#define UE1 0   /* the UE doing the dedicated intra-cell (samecell-fallback) refresh */
#define UE2 1   /* the UE whose overlapping ordinary movement becomes due          */

#ifndef R2_VARIANT
#  define R2_VARIANT "unnamed"
#endif
/* Which atomic edits this translation unit was compiled with, from the macros
 * themselves (the build script cross-checks this against the variant name). */
static const char *edits_label(void)
{
  static char b[64]; b[0] = 0;
#ifdef MUT_E1
  strcat(b, b[0] ? "+E1" : "E1");
#endif
#ifdef MUT_E2
  strcat(b, b[0] ? "+E2" : "E2");
#endif
#ifdef MUT_E3a
  strcat(b, b[0] ? "+E3a" : "E3a");
#endif
#ifdef MUT_E3b
  strcat(b, b[0] ? "+E3b" : "E3b");
#endif
#ifdef MUT_E3c
  strcat(b, b[0] ? "+E3c" : "E3c");
#endif
#ifdef MUT_E4
  strcat(b, b[0] ? "+E4" : "E4");
#endif
  if (!b[0]) strcpy(b, "none");
  return b;
}

/* Symbolic name of an ebar_dl_result code, built from the enum constants
 * of nr_ebar_deadline.h. */
static const char *dl_result_name(int c)
{
  switch (c) {
    case DL_OK: return "DL_OK";                 case DL_DUPLICATE: return "DL_DUPLICATE";
    case DL_BAD_ID: return "DL_BAD_ID";         case DL_BAD_TIME: return "DL_BAD_TIME";
    case DL_BAD_VERSION: return "DL_BAD_VERSION"; case DL_CAPACITY: return "DL_CAPACITY";
    case DL_BAD_PLAN: return "DL_BAD_PLAN";     case DL_FROZEN: return "DL_FROZEN";
    case DL_BUSY: return "DL_BUSY";             case DL_NOT_DUE: return "DL_NOT_DUE";
    case DL_BROKEN: return "DL_BROKEN";
    default: return "not_found";
  }
}
/* code=<n> of the last adapter line carrying `event=<ev> ` in the captured
 * log, or -1 if there is none.  The adapter prints it via event_full(). */
static int log_event_code(const char *ev)
{
  char needle[64];
  snprintf(needle, sizeof needle, "event=%s ", ev);
  const char *p = logbuf, *last = NULL;
  while ((p = strstr(p, needle))) { last = p; p += strlen(needle); }
  if (!last) return -1;
  const char *eol = strchr(last, '\n');
  const char *c = strstr(last, " code=");
  if (!c || (eol && c > eol)) return -1;
  return atoi(c + 6);
}

/* Which handler outcome the captured log shows for one dispatched response:
 * NOTIFICATION_ACK (purpose==1 early return), REPLY_REJECTED(<reason>) (owner
 * or association-epoch rejection; the reason is the handler's own reason=
 * field), DU_RETIREMENT_RESPONSE (settlement branch) or INTERMEDIATE_RESPONSE. */
static const char *handler_event_of_log(void)
{
  static char out[64];
  if (log_has("event=NOTIFICATION_ACK")) return "NOTIFICATION_ACK";
  const char *p = strstr(logbuf, "event=REPLY_REJECTED");
  if (p) {
    const char *eol = strchr(p, '\n');
    const char *r = strstr(p, "reason=");
    if (r && (!eol || r < eol)) {
      size_t n = strcspn(r + 7, " \n");
      snprintf(out, sizeof out, "REPLY_REJECTED(%.*s)", (int)n, r + 7);
      return out;
    }
    return "REPLY_REJECTED";
  }
  if (log_has("event=DU_RETIREMENT_RESPONSE")) return "DU_RETIREMENT_RESPONSE";
  if (log_has("event=INTERMEDIATE_RESPONSE"))  return "INTERMEDIATE_RESPONSE";
  return "other";
}

/* UE1: a dedicated intra-cell refresh on the samecell-fallback carrier,
 * authorized (holding in flight) and awaiting its step-3 DU-retirement
 * response.  cap_k chooses K; cap_c=2 so the per-slot start credit is never
 * the binding constraint.  The UE1 lines mirror test_feedback.c setup_sc()
 * (:33-39); the ebar_samecell fields are set by the host (see the header). */
static void ue1_setup_k(const char *cap_k)
{
  boot("2", cap_k, "0");
  ue_add(UE1, 11);
  ue_add(UE2, 22);
  carrier = EBAR_DL_CARRIER_SAMECELL_FALLBACK; sc_rc = 0;
  arm(UE1, vclock_ns + 1700 * XMS, 3);
  advance(1700 * XMS);
  nr_ebar_dl_timer(7);                 /* authorize -> holding + dispatched_samecell */
  binding *b = for_ue(U(UE1)); b->sent = true;
  U(UE1)->ebar_samecell.phase      = 3;
  U(UE1)->ebar_samecell.assoc      = 5;
  U(UE1)->ebar_samecell.du         = 77;
  U(UE1)->ebar_samecell.nonce      = U(UE1)->test_path_switch.nonce;
  U(UE1)->ebar_samecell.generation = U(UE1)->test_path_switch.generation;
  U(UE1)->ebar_samecell.operation  = 999;
  U(UE1)->ebar_samecell.epoch      = ebar_f1_association_epoch(5);
}
static void ue1_setup(void){ ue1_setup_k("1"); }
/* Key confirmation: ebar_dl_confirm() on the real ledger, then the host sets
 * the handler's samecell phase to 4 (awaiting the step-3 DU-retirement
 * response), as test_feedback.c confirm_sc() (:40) does. */
static void ue1_confirm(void)
{
  assert(ebar_dl_confirm(&cell, for_ue(U(UE1))->id, vclock_ns) == DL_OK);
  U(UE1)->ebar_samecell.phase = 4;
}

/* A UE Context Modification Response carrying the captured fields of the
 * request it answers (what ebar_mod_capture copies into resp->ebar_exchange). */
static MessageDef mk_resp(unsigned step, unsigned purpose, uint64_t op)
{
  MessageDef m;
  memset(&m, 0, sizeof m);
  m.ittiMsgHeader.originInstance = 5;
  m.resp.gNB_CU_ue_id = 11;
  m.resp.gNB_DU_ue_id = 77;
  m.resp.du_to_cu_rrc_info = NULL;               /* a bare acknowledgement / retirement */
  m.resp.ebar_exchange.operation       = op;
  m.resp.ebar_exchange.epoch           = ebar_f1_association_epoch(5);
  m.resp.ebar_exchange.exchange        = 100 + step + (purpose ? 1000u : 0u);
  m.resp.ebar_exchange.step            = step;
  m.resp.ebar_exchange.ordinary_purpose = purpose;
  return m;
}
static void dispatch(MessageDef *e){ rrc_CU_process_ue_context_modification_response(e, 0); }

/* record #0 is UE1's same-cell holding (UE1 is set up first). */
static int ue1_held(void){ return cell.records[0].resource_held; }
static int ue1_released(void){ return cell.records[0].resource_released; }

/* ---- scenario check counters (kept apart from the adapter suite's) ------ */
static unsigned scen_checks, scen_fails;
static void SC(bool cond, const char *what)
{
  scen_checks++;
  if (!cond) { scen_fails++; printf("  FAIL %s\n", what); }
  else       { printf("  ok   %s\n", what); }
}

/* The original assertions: what the unmutated handler satisfies after the
 * late acknowledgement.  They run unchanged against every variant
 * (cross-assertion); a vector kills a variant when any of them fails. */
static int cross_assert_original(const char *vec, int held_after, int rel_after,
                                 int ue2_admitted, int ord_live_after)
{
  int fails = 0;
  struct { const char *name; int obs, exp; } inv[] = {
    { "held_after==1 (UE1 holding persists)",           held_after,    1 },
    { "rel_after==0 (no early settlement)",             rel_after,     0 },
    { "ue2_admitted==0 (UE2 not authorized over UE1)",  ue2_admitted,  0 },
    { "ord_live_after==0 (no second live booking)",     ord_live_after,0 },
  };
  for (unsigned i = 0; i < sizeof inv / sizeof inv[0]; i++) {
    const bool ok = inv[i].obs == inv[i].exp;
    if (!ok) fails++;
    printf("  XA[%s] %-52s : %s (observed %d, ORIGINAL expects %d)\n",
           vec, inv[i].name, ok ? "hold" : "FAIL", inv[i].obs, inv[i].exp);
  }
  return fails;
}

/* One vector: UE1 key-confirmed at phase 4 holding the K=1 slot; one late
 * acknowledgement for UE1 is dispatched; then UE2's ordinary intra-CU F1
 * handover becomes due.  No step-3 response for UE1 is dispatched.  Returns 1
 * if this vector kills the compiled variant. */
static int run_vector(const char *name, const char *human,
                      unsigned step, unsigned purpose, uint64_t op)
{
  ue1_setup();
  ue1_confirm();

  const int held_pre = ue1_held();
  const int rel_pre  = ue1_released();

  log_reset();
  MessageDef ack = mk_resp(step, purpose, op);
  const int ho_before = ho_started_count;
  dispatch(&ack);                                   /* the late acknowledgement */
  const char *handler_event = handler_event_of_log();

  const int held_after = ue1_held();
  const int rel_after  = ue1_released();

  /* UE2's overlapping ordinary intra-CU F1 handover becomes due now.
   * Charged against K. */
  const ebar_dl_ho_verdict v = itti_f1_ho(UE2);
  const int ue2_admitted = (v == EBAR_DL_HO_PASS);
  const int ho_after = ho_started_count;
  const int live = ord_live();

  printf("R2_OBS variant=%s vector=%s (%s) held_pre=%d rel_pre=%d "
         "handler_event=%s held_after=%d rel_after=%d ue2_verdict=%d ue2_admitted=%d "
         "ho_delta=%d ord_live=%d ue1_phase=%u ue1_step3_dispatched=0\n",
         R2_VARIANT, name, human, held_pre, rel_pre, handler_event, held_after, rel_after,
         (int)v, ue2_admitted, ho_after - ho_before, live, U(UE1)->ebar_samecell.phase);

  SC(held_pre == 1 && rel_pre == 0, "precondition: UE1 holding is in flight (held, not released)");

  const int killed = cross_assert_original(name, held_after, rel_after, ue2_admitted, live) > 0;
  printf("R2_KILL variant=%s vector=%s killed=%d "
         "observable=\"ledger %s UE1 holding; UE2 K-charged handover %s; step-3 responses dispatched for UE1: 0\"\n",
         R2_VARIANT, name, killed,
         rel_after ? "RELEASED" : "retained",
         ue2_admitted ? "ADMITTED" : "refused");
  return killed;
}

/* ---- positive controls: the host can also admit UE2 ----------------------- */
/* C2: after UE1's actual step-3 response, UE1 is settled and UE2 admitted,
 * so the host drives the real settlement path through the handler. */
static void control_c2_genuine_then_admit(void)
{
  ue1_setup();
  ue1_confirm();
  MessageDef fin = mk_resp(3, 0, 999);               /* the real step-3 response */
  dispatch(&fin);
  const int held = ue1_held(), rel = ue1_released();
  const ebar_dl_ho_verdict v = itti_f1_ho(UE2);
  const int adm = (v == EBAR_DL_HO_PASS);
  printf("R2_CTL name=C2_genuine_then_admit held=%d released=%d dl_phase=%d ue2_admitted=%d ue1_phase=%u\n",
         held, rel, (int)cell.records[0].phase, adm, U(UE1)->ebar_samecell.phase);
  SC(held == 0 && rel == 1, "C2: the genuine step-3 response settles UE1's holding");
  SC(adm == 1, "C2: UE2's K-charged handover is admitted once UE1 genuinely settled");
}
/* C3: at K=2 UE2 is admitted while UE1 is held, so the K=1 refusal in the
 * vectors comes from the in-flight cap. */
static void control_c3_k2_admits_while_held(void)
{
  ue1_setup_k("2");
  ue1_confirm();
  const int held = ue1_held(), rel = ue1_released();
  const ebar_dl_ho_verdict v = itti_f1_ho(UE2);
  const int adm = (v == EBAR_DL_HO_PASS);
  printf("R2_CTL name=C3_k2_admits_while_held cap_k=2 held=%d released=%d ue2_admitted=%d ord_live=%d\n",
         held, rel, adm, ord_live());
  SC(held == 1 && rel == 0, "C3: UE1 holding still in flight at K=2");
  SC(adm == 1, "C3: at K=2 UE2 is admitted while UE1 is still held");
}
/* C1 and its two contrasts: a second obligation (UE2) is installed while UE1's
 * holding is in flight.  C1: K=1, UE2's due inside UE1's in-flight envelope
 * [authorized, reserved_end).  C1k2: the same install at K=2.  C1out: K=1 with
 * UE2's due at or after UE1's reserved_end (outside the envelope).  The printed
 * code is the adapter's own `code=` field of the INSTALL_REJECTED / ARMED line
 * (event_full in nr_ebar_deadline_oai.c). */
static int c1_install(const char *tag, const char *cap_k, bool inside)
{
  ue1_setup_k(cap_k);   /* UE1 same-cell holding in flight, phase 3 */
  const uint64_t a = cell.records[0].authorized, e = cell.records[0].reserved_end;
  log_reset();
  ps_ready(UE2);
  cmd(0, 22, 0, 0, 0, 0);
  const uint64_t op = for_ue(U(UE2))->id.operation;
  const uint64_t due = inside ? vclock_ns + 300 * XMS : e + 100 * XMS;
  cmd(1, 22, op, due, 1, cell.version);
  const int rejected = log_has("event=INSTALL_REJECTED ");
  const int armed    = log_has("event=ARMED ");
  const int code     = log_event_code(rejected ? "INSTALL_REJECTED" : "ARMED");
  printf("R2_CTL name=%s cap_k=%s ue1_envelope_ms=[%" PRIu64 ",%" PRIu64 ") ue2_due_ms=%" PRIu64
         " due_inside_envelope=%d install_rejected=%d armed=%d code=%d code_name=%s ue1_held=%d\n",
         tag, cap_k, (uint64_t)(a / XMS), (uint64_t)(e / XMS), (uint64_t)(due / XMS), (due >= a && due < e) ? 1 : 0,
         rejected, armed, code, dl_result_name(code), ue1_held());
  return rejected ? 1 : (armed ? 0 : -1);
}
static void control_c1_family(void)
{
  const int r_in  = c1_install("C1_install_k1_inside_envelope", "1", true);
  SC(r_in == 1, "C1: at K=1 an install whose due is inside UE1's in-flight envelope is refused");
  SC(ue1_held() == 1, "C1: UE1's holding is untouched by the refused install");
  const int r_k2  = c1_install("C1k2_install_k2_inside_envelope", "2", true);
  SC(r_k2 == 0, "C1k2 contrast: the same install at K=2 is ARMED");
  const int r_out = c1_install("C1out_install_k1_outside_envelope", "1", false);
  SC(r_out == 0, "C1out contrast: at K=1 an install whose due is outside UE1's envelope is ARMED");
}
/* On-time control: a step-2 command response while UE1 is still at phase 3
 * (before key confirmation), which is the expected intermediate response. */
static void control_ontime_step2_phase3(void)
{
  ue1_setup();          /* phase stays 3, no confirm */
  MessageDef e = mk_resp(2, 0, 999);
  dispatch(&e);
  printf("R2_CTL name=ontime_step2_phase3 held=%d released=%d ue1_phase=%u\n",
         ue1_held(), ue1_released(), U(UE1)->ebar_samecell.phase);
  SC(ue1_held() == 1 && ue1_released() == 0, "on-time: a phase-3 step-2 response is harmless (holding retained)");
}

/* ---- Ported checks from openair2/F1AP/tests/portable/
 *      test_feedback.c, run on the handler, adapter and
 *      core of the tree with its exchange header.  In test_feedback.c these
 *      dispatch() lines drive new_response.inc (a fixed step-aware copy of the
 *      handler without the purpose branches), built in that directory against
 *      its own fixed adapter/core copies (stub/); :43-47 call old_response()
 *      (the phase-keyed handler) directly and are not ported.
 *      Each check is labelled with the test_feedback.c line of its CHECK.
 *      Ported: :48-56, :57, :58-63, :64-66 (base_response_main) and :72-81
 *      (wide_main).  Not ported: :43-47 (old_response counterexamples),
 *      :92-120 failure handler, :134-171 producer/roles, :188-229 composition
 *      (F1AP queue + failure handler + producer). */
static unsigned port_checks, port_fails;
static char port_failed[256];
static void PCL(const char *line, bool c, const char *what)
{
  port_checks++;
  if (!c) {
    port_fails++;
    if (strlen(port_failed) + strlen(line) + 2 < sizeof port_failed) {
      if (port_failed[0]) strcat(port_failed, ",");
      strcat(port_failed, line);
    }
  }
  printf("  PORT %-4s %s %s\n", line, c ? "ok  " : "FAIL", what);
}
/* test_feedback.c setup_sc() :33-39 (C=2, K=2, one UE) */
static void port_setup(void)
{
  boot("2", "2", "0"); ue_add(0, 11);
  carrier = EBAR_DL_CARRIER_SAMECELL_FALLBACK; sc_rc = 0;
  arm(0, vclock_ns + 1700 * XMS, 3); advance(1700 * XMS); nr_ebar_dl_timer(7);
  binding *b = for_ue(U(0)); b->sent = true;
  U(0)->ebar_samecell.phase = 3; U(0)->ebar_samecell.assoc = 5; U(0)->ebar_samecell.du = 77;
  U(0)->ebar_samecell.nonce = U(0)->test_path_switch.nonce;
  U(0)->ebar_samecell.generation = U(0)->test_path_switch.generation;
  U(0)->ebar_samecell.operation = 999; U(0)->ebar_samecell.epoch = ebar_f1_association_epoch(5);
}
/* test_feedback.c confirm_sc() :40 */
static void port_confirm(void){ assert(ebar_dl_confirm(&cell, for_ue(U(0))->id, vclock_ns) == DL_OK); U(0)->ebar_samecell.phase = 4; }
/* test_feedback.c make_event() :31-32 (ordinary_purpose 0, no du_to_cu_rrc_info) */
static MessageDef port_event(unsigned step)
{
  MessageDef m;
  memset(&m, 0, sizeof m);
  m.ittiMsgHeader.originInstance = 5;
  m.resp.gNB_CU_ue_id = 11; m.resp.gNB_DU_ue_id = 77;
  m.resp.ebar_exchange.operation = U(0)->ebar_samecell.operation;
  m.resp.ebar_exchange.epoch     = U(0)->ebar_samecell.epoch;
  m.resp.ebar_exchange.exchange  = 100 + step;
  m.resp.ebar_exchange.step      = step;
  return m;
}
/* :64-66, also reused by the order probe after the adapter suite. */
static void port_lines_64_66(bool counted)
{
  port_setup(); port_confirm(); advance(801 * XMS); ebar_dl_watchdog(&cell, vclock_ns);
  const bool c65 = cell.records[0].phase == DL_FAILED && cell.records[0].security_confirmed && cell.records[0].resource_held;
  MessageDef e = port_event(3); dispatch(&e);
  const bool c66 = cell.records[0].phase == DL_FAILED && cell.records[0].resource_released
                && !cell.records[0].resource_held && cell.broken;
  if (counted) {
    PCL(":65", c65, "missing retirement keeps confirmed key but fails holding contract");
    PCL(":66", c66, "late genuine retirement retires owner without undoing failure or fail-stop");
  } else {
    const char *iso = getenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE");
    printf("PORT_ORDER_PROBE after_adapter_suite line=:65 %s line=:66 %s cell_broken=%d "
           "env_OAI_EBAR_DL_ISOLATE_TASK_FAILURE=%s cell_isolate_task_failure=%d\n",
           c65 ? "ok" : "FAIL", c66 ? "ok" : "FAIL", (int)cell.broken,
           iso ? iso : "(unset)", (int)cell.isolate_task_failure);
  }
}
static void run_ported_checks(void)
{
  MessageDef e;
  /* :48-50 */
  port_setup(); e = port_event(2); dispatch(&e); port_confirm(); dispatch(&e);
  PCL(":49", cell.records[0].resource_held && U(0)->ebar_samecell.phase == 4, "FIX: copied intermediate reply cannot retire at phase 4");
  nr_HO_F1_trigger_target(&g_rrc, 11, 300);
  PCL(":50", !ho_started_count && !ord_live(), "FIX: no premature C dispatch");
  /* :51 */
  port_setup(); e = port_event(2); port_confirm(); dispatch(&e);
  PCL(":51", cell.records[0].resource_held, "FIX: first delayed command still command");
  /* :52 */
  e = port_event(3); dispatch(&e);
  PCL(":52", !cell.records[0].resource_held && cell.records[0].phase == DL_DONE, "actual retirement closes own holding");
  /* :53 */
  dispatch(&e);
  PCL(":53", !cell.records[0].resource_held && U(0)->ebar_samecell.phase == 0, "duplicate retirement is rejected");
  /* :54 */
  nr_HO_F1_trigger_target(&g_rrc, 11, 300);
  PCL(":54", ho_started_count == 1 && ord_live() == 1, "movement starts only after retirement");
  /* :55 */
  dispatch(&e);
  PCL(":55", ord_live() == 1, "old retirement cannot release later ordinary owner");
  /* :56: the event keeps operation 999 while the UE's captured operation moves on */
  port_setup(); port_confirm(); e = port_event(3); U(0)->ebar_samecell.operation++; dispatch(&e);
  PCL(":56", cell.records[0].resource_held, "old operation rejected after same wire identity reused");
  /* :57 */
  port_setup(); port_confirm(); e = port_event(3); ebar_f1_association_close(5); ebar_f1_association_open(5); dispatch(&e);
  PCL(":57", cell.records[0].resource_held, "same numeric association rebuilt with different epoch rejected");
  /* :58-63 */
  port_setup(); port_confirm(); e = port_event(3); e.ittiMsgHeader.originInstance = 6; dispatch(&e);
  PCL(":58", cell.records[0].resource_held, "wrong association rejected");
  port_setup(); port_confirm(); e = port_event(3); e.resp.gNB_DU_ue_id = 88; dispatch(&e);
  PCL(":59", cell.records[0].resource_held, "wrong DU identity rejected");
  port_setup(); port_confirm(); e = port_event(3); U(0)->test_path_switch.generation++; dispatch(&e);
  PCL(":60", cell.records[0].resource_held, "changed material generation rejected");
  port_setup(); port_confirm(); e = port_event(3); ue_add(0, 11); dispatch(&e);
  PCL(":61", cell.records[0].resource_held, "replacement UE with same CU ID cannot inherit old event");
  port_setup(); port_confirm(); e = port_event(3); ue_present[0] = false; dispatch(&e);
  PCL(":62", cell.records[0].resource_held, "absent UE cannot release owner");
  port_setup(); e = port_event(3); dispatch(&e);
  PCL(":63", cell.records[0].resource_held, "retirement before matched key-complete rejected");
  /* :64-66 */
  port_lines_64_66(true);
  /* :72-81 (wide_main) */
  port_setup(); next_association = UINT32_MAX; ebar_f1_association_close(5);
  uint64_t wide = ebar_f1_association_open(5);
  PCL(":73", wide > UINT32_MAX, "real registry creates full-width association epoch");
  U(0)->ebar_samecell.epoch = wide; port_confirm(); e = port_event(3); dispatch(&e);
  PCL(":75", !cell.records[0].resource_held, "valid full-width response retires its owner");
  port_setup(); next_association = UINT32_MAX + 31ULL; ebar_f1_association_close(5); wide = ebar_f1_association_open(5);
  U(0)->ebar_samecell.epoch = wide; port_confirm(); e = port_event(3); e.resp.ebar_exchange.epoch = (uint32_t)wide; dispatch(&e);
  PCL(":78", cell.records[0].resource_held, "truncated epoch cannot pass as current full-width epoch");
  e = port_event(3); next_association = wide + UINT32_MAX; ebar_f1_association_close(5); uint64_t later = ebar_f1_association_open(5);
  PCL(":80", (uint32_t)wide == (uint32_t)later && wide != later, "distinct epochs can share low32 bits");
  dispatch(&e);
  PCL(":81", cell.records[0].resource_held, "same low32 bits after rebuild cannot authorize old event");
  printf("STEP_PORT variant=%s checks=%u failures=%u failed_lines=%s\n",
         R2_VARIANT, port_checks, port_fails, port_failed[0] ? port_failed : "none");
}

#ifdef R2_LSAN_POSITIVE_CONTROL
/* Positive LeakSanitizer control: one block is leaked on purpose (its only
 * pointer, held in a volatile global, is overwritten), so a working
 * LeakSanitizer reports "Direct leak of 4242 byte(s)" at exit. */
static void *volatile lsan_sink;
__attribute__((noinline)) static void lsan_leak_on_purpose(void)
{
  lsan_sink = malloc(4242);
  memset((void *)lsan_sink, 0xA5, 4242);
  lsan_sink = NULL;
}
#endif

int main(void)
{
  verbose = false;
#ifdef R2_LSAN_POSITIVE_CONTROL
  lsan_leak_on_purpose();
  printf("LSAN_POSITIVE_CONTROL deliberate_leak_bytes=4242\n");
#endif
  printf("=== R2 captured-exchange mutation test v3: variant=%s edits=%s ===\n", R2_VARIANT, edits_label());

  printf("-- vector A: stale ordinary completion-notification response "
         "(supplementary robustness vector; ordinary_purpose=1, operation=0, step=0)\n");
  const int killA = run_vector("A_stale_notification",
                               "stale ordinary completion-notification",
                               /*step*/0, /*purpose*/1, /*op*/0);

  printf("-- vector B: faithful delayed command-delivery case "
         "(step-2 response after key confirmation; operation=999)\n");
  const int killB = run_vector("B_delayed_command",
                               "delayed command-delivery, step-2 after key confirmation",
                               /*step*/2, /*purpose*/0, /*op*/999);

  printf("R2_MATRIX variant=%s edits=%s killed_by_A=%d killed_by_B=%d\n", R2_VARIANT, edits_label(), killA, killB);

  printf("-- positive controls (host is not rigged to refuse UE2)\n");
  control_c2_genuine_then_admit();
  control_c3_k2_admits_while_held();
  control_c1_family();
  control_ontime_step2_phase3();

  /* The ported checks run before adapter_suite_main: the suite's
   * t_install_commit_window sets OAI_EBAR_DL_ISOLATE_TASK_FAILURE=1 and
   * OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN=1 (test_nr_ebar_deadline_oai.c
   * :1052-1053) and reset_module() does not unset them, so later boots inherit
   * task-failure isolation (see the order probe below). */
  printf("-- ported test_feedback.c dispatch() checks on the current handler (run before the adapter suite)\n");
  run_ported_checks();

  printf("-- regression: the tree's adapter suite, in this build, against the production stub\n");
  int suite_rc = adapter_suite_main(0, NULL);
  printf("ADAPTER_SUITE_IN_HOST variant=%s rc=%d (line above reports checks/failures)\n",
         R2_VARIANT, suite_rc);

  printf("-- order probe (informational, not counted): test_feedback.c :64-66 re-run AFTER the adapter suite\n");
  port_lines_64_66(false);

  printf("R2_RESULT variant=%s scen_checks=%u scen_failures=%u port_checks=%u port_failures=%u\n",
         R2_VARIANT, scen_checks, scen_fails, port_checks, port_fails);
  return scen_fails ? 1 : 0;
}

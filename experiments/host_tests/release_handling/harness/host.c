/* Host for the release-handling scenarios.
 *
 * Compiles the production adapter nr_ebar_deadline_oai.c of the tree together
 * with nr_ebar_f1_lifecycle.c (both #included verbatim, as tests/adapter/ does, so the scenarios can read the
 * adapter's statics), nr_ebar_deadline.c and nr_ebar_r_claims.c (separate translation units), and these production
 * RRC bodies extracted verbatim by extract.py from the same build:
 *   rrc_gNB.c        deliver_ue_ctxt_release_data_t, rrc_deliver_ue_ctxt_release_cmd, nr_ebar_r_request_core_release,
 *                    nr_ebar_r_send_du_release, nr_ebar_r_send_du_release_cookie,
 *                    rrc_CU_process_ue_context_release_complete, rrc_gNB_generate_RRCRelease
 *   rrc_gNB_NGAP.c   rrc_gNB_process_NGAP_UE_CONTEXT_RELEASE_COMMAND
 *   rrc_gNB_mobility.c nr_rrc_f1_ho_complete, nr_rrc_cancel_f1_ho, nr_rrc_trigger_f1_ho
 * Everything else is a stub or a model and is labelled MODEL below:
 *   - the CU F1 transport (mac_rrc_dl_f1ap.c:155-176 queue stage and the transmit stage
 *     CU_send_UE_CONTEXT_RELEASE_COMMAND() of f1ap_cu_ue_context_management.c, re-implemented with the production
 *     registry calls), which RECORDS every command and decision;
 *   - the F1AP receive stage of a Release Complete (CU_handle_UE_CONTEXT_RELEASE_COMPLETE() of
 *     f1ap_cu_ue_context_management.c);
 *   - a DU that matches a command by DU UE id alone, removes the context (at once without an RRC container,
 *     on its release timer with one), answers an unknown id with an echo (mac_rrc_dl_handler.c:1088-1140);
 *   - the AMF (records Release Requests, sends Release Commands when the scenario says so);
 *   - UE objects, the CU F1 UE table, CU UE number allocation (lowest free), rrc_remove_ue (finalize_ho + table
 *     removal + rrc_gNB_free_mem_ue_context's nr_ebar_dl_context_clear hook), PDCP (synchronous deliver callback);
 *   - the lost-connection handler (rrc_gNB_du.c:1090-1108 + invalidate_du_connections :865-891).
 * Virtual clock; every scenario runs in its own process (argv[1]). */
#define _GNU_SOURCE
#include <assert.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <inttypes.h>
#include "nr_rrc_defs.h"
#include "rrc_gNB_UE_context.h"
#include "openair2/F1AP/f1ap_ids.h"
#include "common/ran_context.h"
#include "common/utils/ocp_itti/intertask_interface.h"
#include "nr_ebar_f1_lifecycle.h"

/* ---- virtual clock -------------------------------------------------------- */
static uint64_t vclock_ns = 1000ULL * 1000ULL * 1000ULL;
int clock_gettime(clockid_t id, struct timespec *t)
{ (void)id; t->tv_sec = (time_t)(vclock_ns / 1000000000ULL); t->tv_nsec = (long)(vclock_ns % 1000000000ULL); return 0; }
#define XMS 1000000ULL
static void advance(uint64_t d) { vclock_ns += d; }

/* ---- log capture: every adapter / production log line ----------------------- */
static char logbuf[1 << 22]; static size_t loglen; static bool echo_log = true;
void ebar_test_log(const char *fmt, ...)
{
  va_list ap; va_start(ap, fmt); char line[4096]; int n = vsnprintf(line, sizeof line, fmt, ap); va_end(ap);
  if (n < 0) return;
  if (loglen + (size_t)n + 1 < sizeof logbuf) { memcpy(logbuf + loglen, line, (size_t)n); loglen += (size_t)n; logbuf[loglen] = 0; }
  if (echo_log) { printf("    | %s", line); if (n && line[n - 1] != '\n') putchar('\n'); }
}
static int log_count(const char *needle)
{ int c = 0; const char *p = logbuf; while ((p = strstr(p, needle))) { c++; p += strlen(needle); } return c; }
static bool log_has(const char *n) { return log_count(n) > 0; }
static void note(const char *fmt, ...)
{ va_list ap; va_start(ap, fmt); printf("  ## "); vprintf(fmt, ap); va_end(ap); putchar('\n'); }

/* ---- RAN objects (MODEL) ------------------------------------------------------- */
#define NUE 8
static gNB_RRC_INST g_rrc;
stub_ran_context_t RC;
static rrc_gNB_ue_context_t ues[NUE];
static bool ue_present[NUE];
static uint64_t object_counter;           /* as in rrc_gNB_UE_context.c: never reused, never 0 */
rrc_gNB_ue_context_t *rrc_gNB_get_ue_context(gNB_RRC_INST *r, uint32_t id)
{ (void)r; for (int i = 0; i < NUE; i++) if (ue_present[i] && ues[i].ue_context.rrc_ue_id == id) return &ues[i]; return NULL; }
struct rrc_gNB_ue_context_s *host_rb_next(int *cur)
{ while (*cur < NUE && !ue_present[*cur]) (*cur)++; return *cur < NUE ? &ues[*cur] : NULL; }
static uint64_t nonce_ctr = 0x1000;
uint64_t nr_test_path_switch_next_nonce(void) { return ++nonce_ctr; }
int timer_setup(uint32_t a, uint32_t b, int c, int d, timer_type_t e, void *f, long *g)
{ (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; *g = 7; return 0; }
uint32_t nr_rrc_ebar_h1_arm_f1(uint32_t ue, int m, int n, bool fresh) { (void)ue; (void)m; (void)n; (void)fresh; return 1; }
bool nr_rrc_ebar_h1_disarm_f1(uint32_t ue, uint32_t epoch) { (void)ue; (void)epoch; return true; }
bool nr_rrc_ebar_h1_grant_xn_carrier(uint32_t id) { (void)id; return true; }
void nr_rrc_ebar_h1_revoke_xn_carrier(uint32_t id) { (void)id; }
bool nr_rrc_ebar_h1_backend_ready(uint32_t id) { (void)id; return true; }
int nr_rrc_trigger_standalone_rekey(gNB_RRC_INST *r, gNB_RRC_UE_t *u, int m, int n) { (void)r; (void)u; (void)m; (void)n; return -1; }
void nr_ebar_dl_v8_disposal_stop_up(gNB_RRC_INST *r, gNB_RRC_UE_t *u, uint64_t op) { (void)r; (void)u; (void)op; }
bool nr_HO_XNAP_trigger_telnet(gNB_RRC_INST *r, uint32_t u, uint32_t t) { (void)r; (void)u; (void)t; return false; }
bool rrc_gNB_xnap_release_source_after_obligation_failure(gNB_RRC_INST *r, gNB_RRC_UE_t *u, const char *s) { (void)r; (void)u; (void)s; return false; }

/* CU F1 UE table (cu_*_f1_ue_data), keyed by CU UE number (MODEL of openair2/F1AP/f1ap_ids.c) */
static struct { bool used; f1_ue_data_t d; } f1tab[64];
bool cu_exists_f1_ue_data(uint32_t id) { return id < 64 && f1tab[id].used; }
f1_ue_data_t cu_get_f1_ue_data(uint32_t id)
{
  if (!cu_exists_f1_ue_data(id)) { printf("HOST FATAL: cu_get_f1_ue_data(%u) without an entry (production asserts)\n", id); abort(); }
  return f1tab[id].d;
}
/* cells: DU-A (assoc 5, gNB-DU id 1234, cell 100); DU-B (assoc 6, gNB-DU id 1235, cell 200) */
static nr_rrc_cell_container_t cell_a = {.assoc_id = 5, .info = {.cell_id = 100, .pci = 1}};
static nr_rrc_cell_container_t cell_b = {.assoc_id = 6, .info = {.cell_id = 200, .pci = 2}};
static nr_rrc_cell_container_t cell_c = {.assoc_id = 7, .info = {.cell_id = 300, .pci = 3}};   /* DU-C (gNB-DU id 1236): the bystander's DU */
nr_rrc_cell_container_t *rrc_get_pcell_for_ue(gNB_RRC_INST *r, const gNB_RRC_UE_t *u)
{
  (void)r; if (!cu_exists_f1_ue_data(u->rrc_ue_id)) return NULL;
  const int32_t a = f1tab[u->rrc_ue_id].d.du_assoc_id;
  return a == cell_a.assoc_id ? &cell_a : a == cell_b.assoc_id ? &cell_b : a == cell_c.assoc_id ? &cell_c : NULL;
}
bool nr_rrc_f1_activation_cells(gNB_RRC_INST *r, const gNB_RRC_UE_t *u, nr_rrc_cell_container_t **s, nr_rrc_cell_container_t **d)
{ *s = rrc_get_pcell_for_ue(r, u); *d = *s == &cell_b ? &cell_a : &cell_b; return *s != NULL; }
bool nr_rrc_f1_activation_route(gNB_RRC_INST *r, const gNB_RRC_UE_t *u, int32_t *a, int32_t *t)
{ nr_rrc_cell_container_t *s, *d; if (!nr_rrc_f1_activation_cells(r, u, &s, &d)) return false; *a = s->assoc_id; *t = d->assoc_id; return true; }
/* MODEL of rrc_gNB_mobility.c nr_rrc_f1_route_valid (pcell / cell-tree / assoc checks) */
bool nr_rrc_f1_route_valid(gNB_RRC_INST *r, const gNB_RRC_UE_t *u, const nr_rrc_cell_container_t *s, const nr_rrc_cell_container_t *t)
{
  if (!r || !u || !s || !t || !cu_exists_f1_ue_data(u->rrc_ue_id)) return false;
  if (rrc_get_pcell_for_ue(r, u) != s) return false;
  return s->assoc_id == f1tab[u->rrc_ue_id].d.du_assoc_id && s->assoc_id >= 0 && t->assoc_id >= 0;
}
/* same-cell carrier: MODEL of rrc_gNB.c nr_rrc_trigger_samecell_rekey (refusal conditions copied from :3305-3330;
 * the only message is the UE Context Modification (query) at the end; sc_queue_fail models its queue refusal) */
static int sc_calls, sc_sent; static bool sc_queue_fail;
bool nr_ebar_dl_nh_allowed(const gNB_RRC_UE_t *ue);
int nr_rrc_trigger_samecell_rekey(gNB_RRC_INST *r, gNB_RRC_UE_t *u)
{
  sc_calls++;
  bool busy = u->ho_context != NULL; for (int i = 0; i < NR_RRC_TRANSACTION_IDENTIFIER_NUMBER; i++) busy |= u->xids[i] != RRC_ACTION_NONE;
  if (!u || u->ebar_samecell.phase || busy || !u->Srb[1].Active || !cu_exists_f1_ue_data(u->rrc_ue_id) || !nr_ebar_dl_nh_allowed(u)) return -1;
  const f1_ue_data_t id = cu_get_f1_ue_data(u->rrc_ue_id);
  if (id.du_assoc_id <= 0) return -1;
  u->ebar_samecell.phase = 1; u->ebar_samecell.assoc = id.du_assoc_id; u->ebar_samecell.du = id.secondary_ue;
  u->ebar_samecell.operation = nr_test_path_switch_next_nonce(); u->ebar_samecell.epoch = ebar_f1_association_epoch(id.du_assoc_id);
  u->ebar_samecell.gnb_du_id = ebar_f1_association_du(id.du_assoc_id);   /* as in rrc_gNB.c of the tree, unconditional */
  if (sc_queue_fail) return -1;
  sc_sent++;
  ebar_test_log("HOST EBAR_SC QUERY_SENT (UE Context Modification) ue=%u assoc=%d du=%u (left the CU)\n", u->rrc_ue_id, id.du_assoc_id, id.secondary_ue);
  return 0;
}
void nr_ebar_r5_stop_decision(uint32_t ue_id, const char *cause, uint64_t operation)
{ ebar_test_log("HOST STOP_DECISION ue=%u cause=%s operation=%" PRIu64 "\n", ue_id, cause, operation); }
static uint64_t reset_txn; static int reset_sent_assoc = -1;
uint64_t nr_ebar_r_send_f1_reset(int32_t assoc)
{ reset_sent_assoc = assoc; ebar_test_log("HOST F1_RESET_SENT assoc=%d txn=%" PRIu64 "\n", assoc, reset_txn + 1); return ++reset_txn; }

/* ---- the code under test, verbatim ----------------------------------------- */
#include "nr_ebar_f1_lifecycle.c"
#include "nr_ebar_deadline_oai.c"

/* ---- stubs/models for the extracted RRC bodies --------------------------------- */
#define DevAssert(x) assert(x)
#define AssertFatal(c, ...) do { if (!(c)) { printf("AssertFatal: " __VA_ARGS__); abort(); } } while (0)
#define UNUSED(x) (void)(x)
#define RETURN_IF_INVALID_ASSOC_ID(assoc_id) { if (assoc_id == 0) { LOG_E(NR_RRC, "cannot send data: invalid assoc_id 0, DU offline\n"); return; } }
#define LOG_UE_DL_EVENT(ue, fmt, ...) ebar_test_log("[DL] UE %u " fmt, (ue)->rrc_ue_id __VA_OPT__(,) __VA_ARGS__)
#define NR_RRC_BUF_SIZE 64
#define DL_SCH_LCID_DCCH 1
typedef struct { struct { instance_t originInstance; } ittiMsgHeader;
                 f1ap_ue_context_rel_cplt_t rel_cplt; struct { uint32_t gNB_ue_ngap_id; } ngap_rel_cmd; } MessageDef;
#define F1AP_UE_CONTEXT_RELEASE_COMPLETE(m) ((m)->rel_cplt)
#define NGAP_UE_CONTEXT_RELEASE_COMMAND(m) ((m)->ngap_rel_cmd)
#define ITTI_MSG_ORIGIN_INSTANCE(m) ((m)->ittiMsgHeader.originInstance)
typedef struct { int type; int value; } ngap_cause_t;
#define NGAP_CAUSE_RADIO_NETWORK 0
#define NGAP_CAUSE_RADIO_NETWORK_RELEASE_DUE_TO_NGRAN_GENERATED_REASON 1
static uint64_t ebar_r5_now_ns(void) { return vclock_ns; }
typedef void (*ho_req_ack_t)(gNB_RRC_INST *, gNB_RRC_UE_t *);
typedef ho_req_ack_t ho_success_t;
typedef ho_req_ack_t ho_cancel_t;
static uint32_t rrc_gNB_mui;
static int do_NR_RRCRelease(uint8_t *b, int n, int xid) { (void)xid; memset(b, 0x2a, 8); (void)n; return 8; }
static int rrc_gNB_get_next_transaction_identifier(int m) { (void)m; return 1; }
static int do_NR_HandoverPreparationInformation(const void *p, size_t n, uint8_t *b, size_t z) { (void)p; (void)n; (void)b; (void)z; return 0; }

/* AMF (MODEL) */
static struct { uint32_t ue; uint64_t object; uint64_t t; } amf_req[64]; static int n_amf_req;
static struct { uint32_t ue; uint64_t t; } ngap_cplt[64]; static int n_ngap_cplt;
static void rrc_gNB_send_NGAP_UE_CONTEXT_RELEASE_REQ(int inst, rrc_gNB_ue_context_t *ctx, ngap_cause_t cause)
{ (void)inst; (void)cause; amf_req[n_amf_req].ue = ctx->ue_context.rrc_ue_id; amf_req[n_amf_req].object = ctx->ue_context.ebar_object; amf_req[n_amf_req++].t = vclock_ns;
  ebar_test_log("HOST AMF <- NGAP UE CONTEXT RELEASE REQUEST cu_ue=%u object=%" PRIu64 "\n", ctx->ue_context.rrc_ue_id, ctx->ue_context.ebar_object); }
static void rrc_gNB_send_NGAP_UE_CONTEXT_RELEASE_COMPLETE(instance_t inst, uint32_t id, seq_arr_t *p)
{ (void)inst; (void)p; ngap_cplt[n_ngap_cplt].ue = id; ngap_cplt[n_ngap_cplt++].t = vclock_ns; ebar_test_log("HOST AMF <- NGAP UE CONTEXT RELEASE COMPLETE cu_ue=%u\n", id); }
static bool ue_associated_to_cuup(const gNB_RRC_UE_t *u) { return u->host_cuup; }
static sctp_assoc_t get_existing_cuup_for_ue(const gNB_RRC_UE_t *u) { (void)u; return 99; }
static bool rrc_gNB_xnap_source_f1_release_complete(gNB_RRC_INST *r, gNB_RRC_UE_t *u) { (void)r; (void)u; return true; }

/* UE object removal (MODEL of rrc_remove_ue -> rrc_delete_ue_data -> nr_rrc_finalize_ho;
 * rrc_gNB_remove_ue_context -> cu_remove_f1_ue_data; rrc_gNB_free_mem_ue_context -> nr_ebar_dl_context_clear) */
static struct { uint32_t ue; uint64_t object; uint64_t t; } removed[32]; static int n_removed;
static nr_handover_context_t ho_pool[NUE]; static nr_ho_source_cu_t hs_pool[NUE]; static nr_ho_target_cu_t ht_pool[NUE];
static void rrc_remove_ue(gNB_RRC_INST *r, rrc_gNB_ue_context_t *ctx)
{
  (void)r; gNB_RRC_UE_t *u = &ctx->ue_context;
  removed[n_removed].ue = u->rrc_ue_id; removed[n_removed].object = u->ebar_object; removed[n_removed++].t = vclock_ns;
  ebar_test_log("HOST UE_OBJECT_REMOVED cu_ue=%u object=%" PRIu64 "\n", u->rrc_ue_id, u->ebar_object);
  u->ho_context = NULL;                      /* nr_rrc_finalize_ho: frees, commands neither DU context */
  f1tab[u->rrc_ue_id].used = false;
  nr_ebar_dl_context_clear(u);
  ue_present[ctx - ues] = false;
}
static nr_handover_context_t *alloc_ho_ctx(ho_ctx_type_t kind)
{
  (void)kind;
  for (int i = 0; i < NUE; i++) { bool used = false; for (int j = 0; j < NUE; j++) if (ue_present[j] && ues[j].ue_context.ho_context == &ho_pool[i]) used = true;
    if (!used) { hs_pool[i] = (nr_ho_source_cu_t){0}; ht_pool[i] = (nr_ho_target_cu_t){0}; ho_pool[i] = (nr_handover_context_t){.source = &hs_pool[i], .target = &ht_pool[i]}; return &ho_pool[i]; } }
  assert(!"host HO pool exhausted"); return NULL;
}
/* pending configuration query (nr_rrc_has_pending_configuration_query() in rrc_gNB.c) and its deferral
 * (nr_rrc_defer_mobility_after_query()): scenario-controlled */
static bool host_pending_query[64]; static int n_deferred;
bool nr_rrc_has_pending_configuration_query(const gNB_RRC_UE_t *ue) { return ue && ue->rrc_ue_id < 64 && host_pending_query[ue->rrc_ue_id]; }
void nr_rrc_defer_mobility_after_query(gNB_RRC_INST *rrc, gNB_RRC_UE_t *u, const nr_rrc_cell_container_t *s, const nr_rrc_cell_container_t *t)
{ (void)rrc; (void)s; n_deferred++; ebar_test_log("HOST V732_MOBILITY event=DEFER ue=%u target=%" PRIu64 " (not retried by the host)\n", u->rrc_ue_id, t ? t->info.cell_id : 0); }
static void nr_rrc_f1_ho_acknowledge(gNB_RRC_INST *r, gNB_RRC_UE_t *u) { (void)r; (void)u; }
/* UE Context Setup Request to the target DU: the first message that leaves the CU for an F1 handover */
static int n_ue_ctx_setup;
static void nr_initiate_handover(const gNB_RRC_INST *r, gNB_RRC_UE_t *u, const nr_rrc_cell_container_t *source, byte_array_t *hpi,
                                 ho_req_ack_t ack, ho_success_t success, ho_cancel_t cancel, void *unused)
{ (void)r; (void)source; (void)hpi; (void)ack; (void)success; (void)cancel; (void)unused; n_ue_ctx_setup++;
  ebar_test_log("HOST F1 UE_CONTEXT_SETUP_REQUEST -> target assoc=%d cu_ue=%u (left the CU)\n", u->ho_context->target->cell->assoc_id, u->rrc_ue_id); }

/* ---- DU model --------------------------------------------------------------- */
#define NDUCTX 32
typedef struct { bool used, pending; int32_t assoc; uint32_t du_ue_id; uint32_t ghost; uint64_t owner_object; uint32_t cu_ue; } du_ctx;
static du_ctx duc[NDUCTX]; static uint32_t ghost_ctr;
static du_ctx *du_find(int32_t assoc, uint32_t du) { for (int i = 0; i < NDUCTX; i++) if (duc[i].used && duc[i].assoc == assoc && duc[i].du_ue_id == du) return &duc[i]; return NULL; }
static du_ctx *du_create(int32_t assoc, uint32_t du, uint64_t owner, uint32_t cu)
{ assert(!du_find(assoc, du)); for (int i = 0; i < NDUCTX; i++) if (!duc[i].used) { duc[i] = (du_ctx){.used = true, .assoc = assoc, .du_ue_id = du, .ghost = ++ghost_ctr, .owner_object = owner, .cu_ue = cu}; return &duc[i]; } abort(); }

/* ---- CU F1 transport + F1AP stages (MODEL; production registry calls) ------------ */
typedef struct { int seq; const char *sender; uint64_t for_object; int32_t assoc; uint64_t epoch; uint32_t cu, du; uint64_t cookie; bool container;
                 const char *queue; const char *tx; const char *du_action; uint32_t du_ghost; uint64_t du_owner; } cmd_rec;
static cmd_rec cmds[128]; static int n_cmds;
static const char *cur_sender = "?"; static uint64_t cur_object;
static bool drop_after_queue = false;   /* (v): queued (transport true) but never transmitted */
static bool tx_hold = false;           /* the F1AP task has not processed its queue yet */
static bool host_release_command(sctp_assoc_t assoc, const f1ap_ue_context_rel_cmd_t *c)
{
  cmd_rec *r = &cmds[n_cmds]; *r = (cmd_rec){.seq = n_cmds + 1, .sender = cur_sender, .for_object = cur_object, .assoc = assoc,
                                            .epoch = ebar_f1_association_epoch(assoc), .cu = c->gNB_CU_ue_id, .du = c->gNB_DU_ue_id,
                                            .cookie = c->ebar_cookie, .container = c->rrc_container != NULL, .tx = "pending"};
  n_cmds++;
  if (ebar_f1_queue_command(c->ebar_cookie, c->gNB_CU_ue_id, assoc, c->gNB_DU_ue_id) == EBAR_F1_DROP) { r->queue = "DROPPED_AT_QUEUE"; r->tx = "-"; return false; }
  r->queue = "queued"; if (drop_after_queue) r->tx = "LOST_BEFORE_TX";
  ebar_test_log("HOST F1_REL_CMD_QUEUED #%d sender=%s assoc=%d cu_ue=%u du_ue=%u cookie=%" PRIu64 " container=%d\n", r->seq, r->sender, assoc, r->cu, r->du, r->cookie, (int)r->container);
  return true;
}
/* Release Completes on their way to the CU */
typedef struct { int32_t assoc; uint32_t cu, du; bool echo; uint32_t ghost; int cmd_seq; bool delivered; const char *cu_result; int certified; int settled; } cplt_rec;
static int certified_instances(void)
{ int n = 0; for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); for (size_t k = 0; c && k < c->n_inst; k++) n += c->inst[k].certified; } return n; }
static int settled_claims(void)
{ int n = 0; for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); n += c && c->holding_settled; } return n; }
static cplt_rec cplts[128]; static int n_cplts;
static void du_receive(cmd_rec *r)
{
  du_ctx *x = du_find(r->assoc, r->du);
  if (!x) { r->du_action = "ECHO(unknown id)"; cplts[n_cplts++] = (cplt_rec){.assoc = r->assoc, .cu = r->cu, .du = r->du, .echo = true, .cmd_seq = r->seq}; return; }
  r->du_ghost = x->ghost; r->du_owner = x->owner_object;
  if (r->container) { if (x->pending) { r->du_action = "already pending (timer re-armed)"; return; } x->pending = true; r->du_action = "RRCRelease forwarded, removal on timer"; x->cu_ue = r->cu; return; }
  r->du_action = "REMOVED"; cplts[n_cplts++] = (cplt_rec){.assoc = r->assoc, .cu = r->cu, .du = r->du, .ghost = x->ghost, .cmd_seq = r->seq}; x->used = false;
}
/* F1AP transmit stage for every queued command, then the DU acts */
static void f1_transmit_all(void)
{
  for (int i = 0; i < n_cmds; i++) {
    cmd_rec *r = &cmds[i]; if (strcmp(r->tx, "pending")) continue;
    if (ebar_f1_transmit_command(r->cookie, r->cu, r->assoc, r->du) == EBAR_F1_DROP) { r->tx = "DROPPED_AT_TRANSMIT"; continue; }
    if (tx_hold) continue;                 /* still in the F1AP task queue */
    /* production transmit stage: registry check only; an SCTP send on a dead association is lost */
    if (!ebar_f1_association_epoch(r->assoc)) { r->tx = "lost (association down at transmission)"; continue; }
    r->tx = "TRANSMITTED"; du_receive(r);
  }
}
static void du_fire_release_timers(void)
{
  for (int i = 0; i < NDUCTX; i++) if (duc[i].used && duc[i].pending) {
    int seq = 0; for (int k = n_cmds - 1; k >= 0; k--) if (cmds[k].assoc == duc[i].assoc && cmds[k].du == duc[i].du_ue_id && cmds[k].du_ghost == duc[i].ghost) { seq = cmds[k].seq; break; }
    cplts[n_cplts++] = (cplt_rec){.assoc = duc[i].assoc, .cu = duc[i].cu_ue, .du = duc[i].du_ue_id, .ghost = duc[i].ghost, .cmd_seq = seq};
    duc[i].used = false;
  }
}
/* F1AP receive stage (CU_handle_UE_CONTEXT_RELEASE_COMPLETE()), then RRC (extracted handler) */
static void rrc_CU_process_ue_context_release_complete(MessageDef *msg_p);
static void deliver_one_complete(int i)
{
  cplt_rec *c = &cplts[i]; if (c->delivered) return; c->delivered = true;
  if (!ebar_f1_association_epoch(c->assoc)) { c->cu_result = "lost (association down)"; return; }
  const ebar_f1_capture cap = ebar_f1_capture_complete(c->cu, c->assoc, c->du);
  if (cap.tracked && !cap.accepted) { c->cu_result = "dropped at F1AP (tracked, not accepted)"; return; }
  MessageDef m = {.ittiMsgHeader = {.originInstance = c->assoc}, .rel_cplt = {.gNB_CU_ue_id = c->cu, .gNB_DU_ue_id = c->du, .ebar_cookie = cap.cookie, .ebar_tracked = cap.tracked}};
  const int before = n_removed, cert0 = certified_instances(), set0 = settled_claims();
  ebar_test_log("HOST F1_REL_COMPLETE -> RRC assoc=%d cu_ue=%u du_ue=%u %s tracked=%d\n", c->assoc, c->cu, c->du, c->echo ? "ECHO" : "real", (int)cap.tracked);
  rrc_CU_process_ue_context_release_complete(&m);
  c->cu_result = n_removed > before ? "UE object removed" : "no UE removal";
  c->certified = certified_instances() - cert0; c->settled = settled_claims() - set0;
}
static void deliver_completes(void) { for (int i = 0; i < n_cplts; i++) deliver_one_complete(i); }
static void f1_round(void) { f1_transmit_all(); deliver_completes(); }

/* ---- PDCP (MODEL: encode and deliver synchronously) ----------------------------- */
typedef void (*deliver_pdu)(void *data, ue_id_t ue_id, int srb_id, char *buf, int size, int sdu_id);
static void nr_pdcp_data_req_srb(ue_id_t ue, int srb, uint32_t mui, int size, uint8_t *buf, deliver_pdu cb, void *data)
{ (void)mui; char enc[64]; memcpy(enc, buf, (size_t)size < sizeof enc ? (size_t)size : sizeof enc); cb(data, ue, srb, enc, size, 0); }

/* ---- the production RRC bodies, verbatim -------------------------------------- */
#include "extracted.inc"

/* ---- scenario helpers ---------------------------------------------------------- */
static int checks, fails;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  FAIL "); } else printf("  ok   "); printf(__VA_ARGS__); putchar('\n'); } while (0)
static bool release_state_variant(void) {
#ifdef RELEASE_STATE
  return true;
#else
  return false;
#endif
}
static bool table_on(void) { const char *v = getenv("OAI_EBAR_R_RELEASE_STATE"); return release_state_variant() && v && !strcmp(v, "1"); }
static void boot(const char *carrier)
{
  setenv("OAI_EBAR_DEADLINE_ENABLE", "1", 1);
  setenv("OAI_EBAR_DEADLINE_CAP_C", "2", 1); setenv("OAI_EBAR_DEADLINE_CAP_K", "1", 0); setenv("OAI_EBAR_DEADLINE_BG", "0", 1);
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE", "1", 1); setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN", "1", 1);
  setenv("OAI_EBAR_DL_RESUME_AFTER_RELEASE", "1", 1); setenv("OAI_EBAR_R_RETIRE", "1", 1);
  setenv("OAI_EBAR_R_RETIRE_ORDINARY", "1", 1); setenv("OAI_EBAR_R_RETIRE_ORDINARY_RETURN", "1", 1);
  if (carrier) setenv("OAI_EBAR_DEADLINE_CARRIER", carrier, 1);
  RC.nrrrc[0] = &g_rrc; g_rrc.mac_rrc.ue_context_release_command = host_release_command;
  echo_log = false;
  ebar_f1_association_open(5); ebar_f1_association_open(6); ebar_f1_association_open(7);
  nr_ebar_dl_initialize();
  assert(EBAR_DL_ENABLED());
  nr_ebar_r_du_resetup(5, 1234); nr_ebar_r_du_resetup(6, 1235); nr_ebar_r_du_resetup(7, 1236);   /* F1 Setup of DU-A and DU-B: records the gNB-DU ids */
  echo_log = true;
  printf("  build=%s release_table=%s t7_fix=%s carrier=%s K=%" PRIu64 " C=%" PRIu64 " retire=%d\n", release_state_variant() ? "with_release_state" : "without_release_state",
         table_on() ? "ON" : "off", getenv("OAI_EBAR_R_T7_FIX") ? getenv("OAI_EBAR_R_T7_FIX") : "unset", carrier ? carrier : "f1", cell.cap_k, cell.cap_c, (int)g_r_retire);
}
/* a new UE object at (assoc, du_ue_id): lowest free CU UE number, as the uid allocator does */
static int ue_new(int32_t assoc, uint32_t du)
{
  int s = -1; for (int i = 0; i < NUE; i++) if (!ue_present[i]) { s = i; break; } assert(s >= 0);
  uint32_t id = 1; for (;; id++) { bool used = false; for (int i = 0; i < NUE; i++) if (ue_present[i] && ues[i].ue_context.rrc_ue_id == id) used = true; if (!used) break; }
  memset(&ues[s], 0, sizeof ues[s]);
  gNB_RRC_UE_t *u = &ues[s].ue_context; u->rrc_ue_id = id; u->ebar_object = ++object_counter;
  u->Srb[1].Active = true; u->drbs.n = 1; ue_present[s] = true;
  f1tab[id].used = true; f1tab[id].d = (f1_ue_data_t){.secondary_ue = du, .e1_assoc_id = -1, .du_assoc_id = assoc};
  du_create(assoc, du, u->ebar_object, id);
#ifdef RELEASE_STATE
  nr_ebar_rs_context_learned(assoc, du);   /* as in rrc_gNB.c: a new DU context of this UE */
#endif
  ebar_test_log("HOST UE_OBJECT_CREATED cu_ue=%u object=%" PRIu64 " assoc=%d du_ue=%u\n", id, u->ebar_object, assoc, du);
  return s;
}
static gNB_RRC_UE_t *U(int s) { return &ues[s].ue_context; }
static void cmd(uint32_t kind, uint32_t ue, uint64_t op, uint64_t due, uint32_t local, uint64_t ver)
{ rrc_ebar_deadline_command_t m = {.kind = kind, .ue = ue, .local = local, .session = cell.session, .operation = op, .due_ns = due, .version = ver}; nr_ebar_dl_message(&g_rrc, &m); }
static uint64_t arm(int s, uint64_t due_abs, uint32_t local)
{
  nr_test_path_switch_t *ps = &U(s)->test_path_switch;
  ps->phase = NR_TEST_PATH_SWITCH_ACKED_PENDING; ps->nonce = nr_test_path_switch_next_nonce(); ps->t_req_ns = vclock_ns; ps->t_pending_ns = vclock_ns; ps->generation = 1;
  cmd(0, U(s)->rrc_ue_id, 0, 0, 0, 0);
  binding *b = for_ue(U(s)); if (!b) return 0;
  cmd(1, U(s)->rrc_ue_id, b->id.operation, due_abs, local, cell.version);
  return b->id.operation;
}
static uint64_t tick_object;   /* the UE object a retirement in this tick is expected to be for (labels S4 records) */
static void tick(void) { cur_sender = "S4(timer:retirement)"; cur_object = tick_object; nr_ebar_dl_timer(7); cur_sender = "?"; cur_object = 0; }
static void amf_release(uint32_t cu_ue)
{
  rrc_gNB_ue_context_t *c = rrc_gNB_get_ue_context(&g_rrc, cu_ue);
  cur_sender = "S6(NGAP release command)"; cur_object = c ? c->ue_context.ebar_object : 0;
  MessageDef m = {.ngap_rel_cmd = {.gNB_ue_ngap_id = cu_ue}};
  ebar_test_log("HOST AMF -> NGAP UE CONTEXT RELEASE COMMAND cu_ue=%u (object %" PRIu64 ")\n", cu_ue, cur_object);
  rrc_gNB_process_NGAP_UE_CONTEXT_RELEASE_COMMAND(&m, 0);
  cur_sender = "?"; cur_object = 0;
}
/* lost association (MODEL of f1ap_cu_task.c:48-57 then rrc_gNB_du.c:1090-1108 / :865-891) */
static void association_lost(int32_t assoc)
{
  ebar_f1_association_close(assoc);
#ifdef RELEASE_STATE
  nr_ebar_rs_assoc_closed(assoc);           /* as in rrc_gNB_du.c */
#endif
  for (int i = 0; i < NUE; i++) if (ue_present[i] && f1tab[ues[i].ue_context.rrc_ue_id].d.du_assoc_id == assoc) {
    f1tab[ues[i].ue_context.rrc_ue_id].d.du_assoc_id = 0;
    rrc_gNB_send_NGAP_UE_CONTEXT_RELEASE_REQ(0, &ues[i], (ngap_cause_t){0, 0});
  }
  for (int i = 0; i < NDUCTX; i++) if (duc[i].used && duc[i].assoc == assoc) duc[i].used = false;   /* the DU restarts: contexts gone */
  ebar_test_log("HOST F1 association %d lost\n", assoc);
}
static void association_reestablished(int32_t assoc, uint64_t gnb_du)
{
  ebar_f1_association_open(assoc);           /* SCTP up: new epoch */
  nr_ebar_r_du_resetup(assoc, gnb_du);       /* F1 Setup handled: maybe a full Reset is sent, gate closed */
}
static int holders(void)
{ int n = 0; for (size_t i = 0; i < cell.count; i++) if (cell.records[i].resource_held && !cell.records[i].resource_released) n++; return n; }
static void dump_records(const char *when)
{
  printf("  records %s: count=%zu holders=%d broken=%d\n", when, cell.count, holders(), (int)cell.broken);
  for (size_t i = 0; i < cell.count; i++) { const ebar_dl_record *r = &cell.records[i];
    printf("    rec[%zu] ue=%u op=%" PRIu64 " phase=%d authorized_set=%d held=%d released=%d quarantined=%d confirmed=%d ctx_released=%d | binding: qualified=%d q_assoc=%d q_du=%u q_target=%d identity_reserved=%d retiring=%d\n",
           i, binds[i].ue, r->task.id.operation, (int)r->phase, (int)r->authorized_set, (int)r->resource_held, (int)r->resource_released,
           (int)r->holding_quarantined, (int)r->security_confirmed, (int)r->context_released, (int)binds[i].qualified, binds[i].qualified_assoc,
           binds[i].qualified_du, binds[i].qualified_target, (int)binds[i].identity_reserved, (int)binds[i].retiring); }
}
static const char *du_name(int32_t assoc) { return assoc == 5 ? "DU-A" : assoc == 6 ? "DU-B" : assoc == 7 ? "DU-C" : assoc == 8 ? "DU-A(new assoc)" : "DU-?"; }
static void dump_claims(void)
{
  printf("  claims: %zu open\n", ebar_r_claims_size(&r_claims));
  for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); if (!c) continue;
    printf("    claim[%d] cu_ue=%u op=%" PRIu64 " n_inst=%zu settled=%d\n", i, c->ue, c->rec.operation, (size_t)c->n_inst, (int)c->holding_settled);
    for (size_t k = 0; k < c->n_inst; k++) { const ebar_r_instance *in = &c->inst[k];
      printf("      inst[%zu] assoc=%d (%s) epoch=%" PRIu64 " gnb_du_id=%" PRIu64 " du_ue=%u release_sent=%d certified=%d cert_kind=%d"
#ifdef RELEASE_STATE
             " cmd_serial=%" PRIu64
#endif
             "\n", k, in->assoc, du_name(in->assoc), in->epoch, in->gnb_du_id, in->du_ue_id, (int)in->release_sent, (int)in->certified, (int)in->cert_kind
#ifdef RELEASE_STATE
             , in->cmd_serial
#endif
             ); } }
}
static void dump_cmds(void)
{
  printf("  F1 UE Context Release Commands: %d\n", n_cmds);
  for (int i = 0; i < n_cmds; i++) { cmd_rec *r = &cmds[i];
    printf("    #%d %-26s for_object=%" PRIu64 " assoc=%d(%s) epoch=%" PRIu64 " cu_ue=%u du_ue=%u cookie=%" PRIu64 " container=%d queue=%s tx=%s du=%s ghost=%u du_ctx_owner_object=%" PRIu64 "\n",
           r->seq, r->sender, r->for_object, r->assoc, du_name(r->assoc), r->epoch, r->cu, r->du, r->cookie, (int)r->container, r->queue ? r->queue : "-", r->tx,
           r->du_action ? r->du_action : "-", r->du_ghost, r->du_owner); }
  printf("  Release Completes: %d\n", n_cplts);
  for (int i = 0; i < n_cplts; i++) { cplt_rec *c = &cplts[i];
    printf("    c%d assoc=%d cu_ue=%u du_ue=%u %s ghost=%u answers_cmd=#%d delivered=%d cu=%s claim_instances_certified=%d claims_settled=%d\n", i, c->assoc, c->cu, c->du, c->echo ? "ECHO" : "after-removal",
           c->ghost, c->cmd_seq, (int)c->delivered, c->cu_result ? c->cu_result : "-", c->certified, c->settled); }
}
static void dump_world(void)
{
  printf("  table sizes: claims=%zu records=%zu\n", ebar_r_claims_size(&r_claims), cell.count);
  printf("  UE objects:"); for (int i = 0; i < NUE; i++) if (ue_present[i]) printf(" [cu_ue=%u object=%" PRIu64 " an_release=%d f1=(%d,%u)]", U(i)->rrc_ue_id, U(i)->ebar_object, (int)U(i)->an_release, f1tab[U(i)->rrc_ue_id].d.du_assoc_id, f1tab[U(i)->rrc_ue_id].d.secondary_ue); putchar('\n');
  printf("  DU contexts:"); for (int i = 0; i < NDUCTX; i++) if (duc[i].used) printf(" [%s du_ue=%u ghost=%u owner_object=%" PRIu64 "%s]", du_name(duc[i].assoc), duc[i].du_ue_id, duc[i].ghost, duc[i].owner_object, duc[i].pending ? " pending" : ""); putchar('\n');
  printf("  AMF: release requests=%d NGAP release completes=%d; UE objects removed=%d\n", n_amf_req, n_ngap_cplt, n_removed);
}
#ifdef RELEASE_STATE
static void dump_rs(void)
{
  if (!table_on()) return;
  printf("  release table:\n");
  for (size_t i = 0; i < EBAR_RS_MAX; i++) { const ebar_rs_entry *e = &r_rs.e[i]; if (!e->used) continue;
    printf("    serial=%" PRIu64 " object=%" PRIu64 " assoc=%d epoch=%" PRIu64 " du_ue=%u cu_ue=%u phase=%d sender=S%d cookie=%" PRIu64 "\n", e->serial, e->object, e->assoc, e->epoch, e->du_ue_id, e->cu_ue_id, (int)e->phase, (int)e->sender, e->cookie); }
}
#else
static void dump_rs(void) {}
#endif
/* a second UE's admission: arm an obligation for it and let its due arrive */
static bool second_ue_admitted(int s2)
{
  const int before = log_count("FALLBACK_AUTHORIZED");
  const uint64_t due = vclock_ns + 100 * XMS; uint64_t op = arm(s2, due, 1);
  if (!op) { note("second UE: prepare refused"); return false; }
  const ebar_dl_record *r = ebar_dl_query(&cell, for_ue(U(s2))->id);
  if (!r || r->phase != DL_ARMED) { note("second UE: install refused (phase %d)", r ? (int)r->phase : -1); return false; }
  advance(101 * XMS); tick();
  const bool ok = log_count("FALLBACK_AUTHORIZED") > before;
  note("second UE (cu_ue=%u): dedicated authorization at due %s", U(s2)->rrc_ue_id, ok ? "GRANTED" : "REFUSED");
  return ok;
}

#include SCEN_FILE

int main(int argc, char **argv)
{
  if (argc < 2) { printf("usage: %s <scenario>\n", argv[0]); return 2; }
  const int rc = run_scenario(argv[1]);
  printf("RESULT scenario=%s build=%s table=%s t7=%s checks=%d failed=%d\n", argv[1], release_state_variant() ? "with_release_state" : "without_release_state", table_on() ? "on" : "off",
         getenv("OAI_EBAR_R_T7_FIX") ? getenv("OAI_EBAR_R_T7_FIX") : "-", checks, fails);
  return rc;
}

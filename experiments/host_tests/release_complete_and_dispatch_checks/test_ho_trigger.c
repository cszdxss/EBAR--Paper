/* Host for the body of nr_rrc_trigger_f1_ho of the tree (extracted by gen_dispatch_host.py).
 * The checks state the expected behaviour: no F1 handover is dispatched, deferred or booked for a UE whose
 * release the core has commanded.  On the body without the dispatch check the two release scenarios fail; on the
 * body with the check all checks pass.  Stubs are the controlled boundaries: the configuration-query deferral, the
 * two adapter gates, the registry entry point (nr_ebar_dl_f1_begin), the handover-context allocation and the
 * handover initiation.  No radio, no peer, no keys. */
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct { uint8_t *buf; size_t len; } byte_array_t;
typedef struct { int n; } seq_arr_t;
typedef struct { int assoc_id; } nr_rrc_cell_container_t;
typedef struct { uint64_t ebar_release_cookie; } nr_ho_source_cu_t;
typedef struct { const nr_rrc_cell_container_t *cell; } nr_ho_target_cu_t;
typedef struct { nr_ho_source_cu_t *source; nr_ho_target_cu_t *target; } nr_handover_context_t;
enum { RRC_ACTION_NONE = 0, NR_RRC_TRANSACTION_IDENTIFIER_NUMBER = 4, NR_RRC_BUF_SIZE = 64, HO_CTX_BOTH = 3 };
typedef enum { EBAR_DL_HO_REFUSE = 0, EBAR_DL_HO_PASS = 1 } ebar_dl_ho_verdict;
typedef struct {
  uint32_t rrc_ue_id; bool an_release; int xids[NR_RRC_TRANSACTION_IDENTIFIER_NUMBER];
  seq_arr_t drbs; byte_array_t ue_cap_buffer; nr_handover_context_t *ho_context;
} gNB_RRC_UE_t;
typedef struct gNB_RRC_INST_s { int dummy; } gNB_RRC_INST;
typedef struct { uint32_t secondary_ue; int32_t e1_assoc_id; int32_t du_assoc_id; } f1_ue_data_t;
typedef void (*ho_req_ack_t)(void);
typedef void (*ho_success_t)(void);
typedef void (*ho_cancel_t)(void);
#define DevAssert(c) do { if (!(c)) { fprintf(stderr, "HOST FATAL: DevAssert\n"); abort(); } } while (0)

static char logbuf[4096];
static void host_log(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void host_log(const char *fmt, ...)
{ va_list ap; va_start(ap, fmt); size_t n = strlen(logbuf); vsnprintf(logbuf + n, sizeof(logbuf) - n, fmt, ap); va_end(ap); }
#define LOG_W(comp, ...) host_log(__VA_ARGS__)
#define LOG_I(comp, ...) host_log(__VA_ARGS__)
#define LOG_A(comp, ...) host_log(__VA_ARGS__)
#define LOG_E(comp, ...) host_log(__VA_ARGS__)

/* ---- controlled boundaries ---- */
static bool pending_query, gate_request_pass = true, gate_allowed = true, begin_ok = true;
static int n_defer, n_request, n_allowed, n_begin, n_ho_done, n_alloc, n_initiate;
static bool ho_done_arg;
static f1_ue_data_t f1_now;
static nr_ho_source_cu_t h_src; static nr_ho_target_cu_t h_tgt; static nr_handover_context_t h_ctx;

static bool nr_rrc_has_pending_configuration_query(const gNB_RRC_UE_t *ue) { (void)ue; return pending_query; }
static void nr_rrc_defer_mobility_after_query(gNB_RRC_INST *r, gNB_RRC_UE_t *u, const nr_rrc_cell_container_t *s, const nr_rrc_cell_container_t *t)
{ (void)r; (void)u; (void)s; (void)t; n_defer++; }
static ebar_dl_ho_verdict nr_ebar_dl_f1_request(gNB_RRC_INST *r, uint32_t id, const nr_rrc_cell_container_t *s, const nr_rrc_cell_container_t *t)
{ (void)r; (void)id; (void)s; (void)t; n_request++; return gate_request_pass ? EBAR_DL_HO_PASS : EBAR_DL_HO_REFUSE; }
static bool nr_ebar_dl_ho_allowed(const gNB_RRC_UE_t *ue) { (void)ue; n_allowed++; return gate_allowed; }
static size_t seq_arr_size(const seq_arr_t *a) { return (size_t)a->n; }
static int do_NR_HandoverPreparationInformation(const uint8_t *cap, size_t caplen, uint8_t *buf, size_t n) { (void)cap; (void)caplen; (void)buf; (void)n; return 8; }
static f1_ue_data_t cu_get_f1_ue_data(uint32_t id) { (void)id; return f1_now; }
static bool nr_ebar_dl_f1_begin(gNB_RRC_UE_t *ue, int32_t assoc, uint32_t du, const nr_rrc_cell_container_t *t) { (void)ue; (void)assoc; (void)du; (void)t; n_begin++; return begin_ok; }
static void nr_ebar_dl_ordinary_ho_done(bool started) { n_ho_done++; ho_done_arg = started; }
static nr_handover_context_t *alloc_ho_ctx(int kind) { (void)kind; n_alloc++; h_src = (nr_ho_source_cu_t){0}; h_tgt = (nr_ho_target_cu_t){0}; h_ctx = (nr_handover_context_t){.source = &h_src, .target = &h_tgt}; return &h_ctx; }
static uint64_t nr_ebar_dl_f1_cookie(uint32_t ue, int32_t assoc, uint32_t du) { (void)ue; (void)assoc; (void)du; return 41; }
static void nr_rrc_f1_ho_acknowledge(void) {}
static void nr_rrc_f1_ho_complete(void) {}
static void nr_rrc_cancel_f1_ho(void) {}
static void nr_initiate_handover(gNB_RRC_INST *r, gNB_RRC_UE_t *u, const nr_rrc_cell_container_t *s, byte_array_t *hpi, ho_req_ack_t a, ho_success_t ok, ho_cancel_t c, void *x)
{ (void)r; (void)u; (void)s; (void)hpi; (void)a; (void)ok; (void)c; (void)x; n_initiate++; }

/* ---- the production function, verbatim ---- */
#include "production_function.h"

/* ---- scenarios ---- */
static int checks, failed;
#define CHECK(cond, what) do { checks++; if (!(cond)) { failed++; printf("  FAIL  %s\n", what); } else printf("  ok    %s\n", what); } while (0)
static gNB_RRC_INST inst; static gNB_RRC_UE_t ue;
static nr_rrc_cell_container_t cell_a = {.assoc_id = 696}, cell_b = {.assoc_id = 740};
static void reset(bool an_release)
{
  memset(&ue, 0, sizeof ue); ue.rrc_ue_id = 1; ue.an_release = an_release; ue.drbs.n = 1;
  pending_query = false; gate_request_pass = true; gate_allowed = true; begin_ok = true;
  n_defer = n_request = n_allowed = n_begin = n_ho_done = n_alloc = n_initiate = 0; ho_done_arg = false;
  f1_now = (f1_ue_data_t){.secondary_ue = 268, .du_assoc_id = 696}; logbuf[0] = 0;
}
static bool no_side_effect(void) { return n_defer == 0 && n_request == 0 && n_allowed == 0 && n_begin == 0 && n_alloc == 0 && n_initiate == 0 && ue.ho_context == NULL; }

int main(void)
{
  printf("D1 ordinary dispatch for a UE that is not being released (stock behaviour)\n");
  reset(false); nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(n_request == 1 && n_allowed == 1 && n_begin == 1, "D1 both gates consulted and the source identity registered once");
  CHECK(n_alloc == 1 && n_initiate == 1 && ue.ho_context != NULL && ue.ho_context->source->ebar_release_cookie == 41, "D1 handover initiated with the registry cookie of its source");

  printf("D2 dispatch for a UE whose release the core has commanded\n");
  reset(true); nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(n_begin == 0, "D2 the source identity is NOT registered (no tracked procedure starts)");
  CHECK(no_side_effect(), "D2 nothing is deferred, no ticket is consumed, nothing is booked, no handover context exists");

  printf("D3 the same while a configuration query is pending\n");
  reset(true); pending_query = true; nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(n_defer == 0, "D3 no retained movement attempt is left behind for a UE under release");
  CHECK(no_side_effect(), "D3 no other effect");

  printf("D4 pending configuration query, UE not being released (stock behaviour)\n");
  reset(false); pending_query = true; nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(n_defer == 1 && n_begin == 0, "D4 stock behaviour kept: the attempt is deferred");

  printf("D5 adapter gate refuses, UE not being released (stock behaviour)\n");
  reset(false); gate_allowed = false; nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(n_begin == 0 && n_initiate == 0 && ue.ho_context == NULL, "D5 stock behaviour kept: refused by the gate, nothing registered");

  printf("D6 registry refuses the source identity, UE not being released (stock behaviour)\n");
  reset(false); begin_ok = false; nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(n_begin == 1 && n_ho_done == 1 && ho_done_arg == false && n_initiate == 0, "D6 stock behaviour kept: provisional booking cancelled");

#ifdef ND1_PATCHED
  printf("D7 [patched only] the refusal is logged with the UE number and its reason\n");
  reset(true); nr_rrc_trigger_f1_ho(&inst, &ue, &cell_a, &cell_b);
  CHECK(strstr(logbuf, "event=HO_DISPATCH_REFUSED") && strstr(logbuf, "ue=1 reason=release_commanded"), "D7 HO_DISPATCH_REFUSED line present");
#endif
  printf("TOTAL handover-trigger checks=%d failed=%d\n", checks, failed);
  return failed ? 1 : 0;
}

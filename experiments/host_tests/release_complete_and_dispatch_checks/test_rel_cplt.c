/* Host for the body of rrc_CU_process_ue_context_release_complete of the tree (extracted by
 * gen_release_complete_host.py).  The checks state the expected behaviour: a Release Complete finishes the release of
 * a UE object only when it names a DU UE id that object holds on the sending association.  On the body without the
 * Release Complete check they fail exactly where the handler acts on the holder of a reused number; on the body with
 * the check they all pass.
 * Stubs are the controlled boundaries: the adapter's evidence routing (its return value is set per scenario),
 * UE lookup by number, the F1 identity table, the two outputs (NGAP UE Context Release Complete, removal of the
 * UE object), the Xn source-release completion, and logging.  No radio, no peer, no keys. */
#define _GNU_SOURCE
#include <inttypes.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef int sctp_assoc_t;
typedef long instance_t;
typedef struct { uint32_t gNB_CU_ue_id, gNB_DU_ue_id; uint64_t ebar_cookie; bool ebar_tracked; } f1ap_ue_context_rel_cplt_t;
typedef struct { struct { instance_t originInstance; } ittiMsgHeader; f1ap_ue_context_rel_cplt_t rel_cplt; } MessageDef;
#define F1AP_UE_CONTEXT_RELEASE_COMPLETE(m) ((m)->rel_cplt)
#define ITTI_MSG_ORIGIN_INSTANCE(m) ((m)->ittiMsgHeader.originInstance)
typedef struct { int assoc_id; struct { int pci; } info; } nr_rrc_cell_container_t;
typedef struct { const nr_rrc_cell_container_t *cell; uint32_t du_ue_id; } nr_ho_source_cu_t;
typedef struct { const nr_rrc_cell_container_t *cell; uint32_t du_ue_id; } nr_ho_target_cu_t;
typedef struct { nr_ho_source_cu_t *source; nr_ho_target_cu_t *target; } nr_handover_context_t;
typedef struct { int dummy; } seq_arr_t;
typedef struct {
  bool valid; sctp_assoc_t source_du_assoc_id; uint32_t source_du_ue_id;
  struct { uint64_t amf_ue_ngap_id; int xnap_assoc_id; unsigned xnap_stream; uint32_t source_ue_xnap_id, target_ue_xnap_id; } correlation;
} xnap_source_release_t;
typedef struct {
  uint32_t rrc_ue_id; nr_handover_context_t *ho_context; bool an_release; seq_arr_t pduSessions;
  uint64_t ebar_object; /* member of the tree's UE object */
  xnap_source_release_t xnap_source_release;
} gNB_RRC_UE_t;
typedef struct { gNB_RRC_UE_t ue_context; } rrc_gNB_ue_context_t;
typedef struct gNB_RRC_INST_s { int dummy; } gNB_RRC_INST;
typedef struct { uint32_t secondary_ue; int32_t e1_assoc_id; int32_t du_assoc_id; } f1_ue_data_t;

/* ---- logging ---- */
static char logbuf[8192];
static void host_log(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void host_log(const char *fmt, ...)
{
  va_list ap; va_start(ap, fmt);
  size_t n = strlen(logbuf);
  vsnprintf(logbuf + n, sizeof(logbuf) - n, fmt, ap);
  va_end(ap);
}
#define LOG_W(comp, ...) host_log(__VA_ARGS__)
#define LOG_I(comp, ...) host_log(__VA_ARGS__)
#define LOG_A(comp, ...) host_log(__VA_ARGS__)
#define LOG_E(comp, ...) host_log(__VA_ARGS__)

/* ---- controlled boundaries ---- */
static struct { gNB_RRC_INST *nrrrc[1]; } RC;
static rrc_gNB_ue_context_t *ue_table[8];              /* index = CU UE number */
static struct { bool used; f1_ue_data_t d; } f1_table[8];
static int n_adapter, n_ngap_rel_cplt, n_removed, n_xn_cplt;
static uint32_t ngap_rel_cplt_id; static rrc_gNB_ue_context_t *removed_ctx;
static bool adapter_returns = true;
static struct { uint32_t cu, du; int assoc; bool tracked; uint64_t cookie; } adapter_last;

static bool nr_ebar_dl_release_complete_captured(uint32_t ue_id, int32_t assoc, uint32_t du, bool tracked, uint64_t cookie)
{ n_adapter++; adapter_last.cu = ue_id; adapter_last.du = du; adapter_last.assoc = assoc; adapter_last.tracked = tracked; adapter_last.cookie = cookie; return adapter_returns; }
static rrc_gNB_ue_context_t *rrc_gNB_get_ue_context(gNB_RRC_INST *rrc, uint32_t id) { (void)rrc; return id < 8 ? ue_table[id] : NULL; }
static bool cu_exists_f1_ue_data(uint32_t id) { return id < 8 && f1_table[id].used; }
static f1_ue_data_t cu_get_f1_ue_data(uint32_t id)
{
  if (!cu_exists_f1_ue_data(id)) { fprintf(stderr, "HOST FATAL: cu_get_f1_ue_data(%u) without an entry (production dereferences NULL here)\n", id); abort(); }
  return f1_table[id].d;
}
static bool rrc_gNB_xnap_source_f1_release_complete(gNB_RRC_INST *rrc, gNB_RRC_UE_t *ue) { (void)rrc; (void)ue; n_xn_cplt++; return true; }
static void rrc_gNB_send_NGAP_UE_CONTEXT_RELEASE_COMPLETE(int inst, uint32_t id, seq_arr_t *pdus) { (void)inst; (void)pdus; n_ngap_rel_cplt++; ngap_rel_cplt_id = id; }
static void rrc_remove_ue(gNB_RRC_INST *rrc, rrc_gNB_ue_context_t *ctx)
{ (void)rrc; n_removed++; removed_ctx = ctx; ue_table[ctx->ue_context.rrc_ue_id] = NULL; f1_table[ctx->ue_context.rrc_ue_id].used = false; }

/* ---- release table off (nr_ebar_rs_tracks() false: the decision without the table) ---- */
static int n_rs_last_complete;
static bool nr_ebar_rs_tracks(int32_t assoc) { (void)assoc; return false; }
static bool nr_ebar_rs_last_complete(uint64_t *object) { n_rs_last_complete++; if (object) *object = 0; return false; }

/* ---- the production function, verbatim ---- */
#include "production_function.h"

/* ---- scenarios ---- */
static int checks, failed;
#define CHECK(cond, what) do { checks++; if (!(cond)) { failed++; printf("  FAIL  %s\n", what); } else printf("  ok    %s\n", what); } while (0)
static gNB_RRC_INST inst;
static rrc_gNB_ue_context_t objs[4];
static nr_rrc_cell_container_t cell_a = {.assoc_id = 696, .info = {.pci = 1}}, cell_b = {.assoc_id = 740, .info = {.pci = 2}};
static nr_ho_source_cu_t hsrc; static nr_ho_target_cu_t htgt; static nr_handover_context_t hctx;

static void reset(void)
{
  memset(ue_table, 0, sizeof ue_table); memset(f1_table, 0, sizeof f1_table); memset(objs, 0, sizeof objs);
  n_adapter = n_ngap_rel_cplt = n_removed = n_xn_cplt = 0; ngap_rel_cplt_id = 0; removed_ctx = NULL;
  adapter_returns = true; logbuf[0] = 0; RC.nrrrc[0] = &inst;
  hsrc = (nr_ho_source_cu_t){0}; htgt = (nr_ho_target_cu_t){0}; hctx = (nr_handover_context_t){0};
}
/* a UE object that holds number `id`, attached at (assoc, du) */
static rrc_gNB_ue_context_t *holder(int slot, uint32_t id, int assoc, uint32_t du, bool an_release)
{
  objs[slot].ue_context.rrc_ue_id = id; objs[slot].ue_context.an_release = an_release; ue_table[id] = &objs[slot];
  f1_table[id].used = true; f1_table[id].d = (f1_ue_data_t){.secondary_ue = du, .du_assoc_id = assoc};
  return &objs[slot];
}
static void complete(uint32_t cu, uint32_t du, int assoc)
{
  MessageDef m = {.ittiMsgHeader = {.originInstance = assoc}, .rel_cplt = {.gNB_CU_ue_id = cu, .gNB_DU_ue_id = du}};
  rrc_CU_process_ue_context_release_complete(&m);
}
static bool untouched(void) { return n_ngap_rel_cplt == 0 && n_removed == 0 && n_xn_cplt == 0; }

int main(void)
{
  rrc_gNB_ue_context_t *u;

  printf("C1 the UE's own Release Complete while its release is commanded\n");
  reset(); u = holder(0, 1, 696, 268, true);
  complete(1, 268, 696);
  CHECK(n_adapter == 1 && adapter_last.cu == 1 && adapter_last.du == 268 && adapter_last.assoc == 696, "C1 evidence is routed by the adapter first, with the message's own ids");
  CHECK(n_ngap_rel_cplt == 1 && ngap_rel_cplt_id == 1 && n_removed == 1 && removed_ctx == u, "C1 NGAP completion sent once and that UE object removed");

  printf("C2 late Release Complete of an EARLIER holder, same DU association, number reused, current holder under release\n");
  reset(); u = holder(0, 1, 696, 268, true);      /* the UE that holds number 1 now; the AMF has commanded its release */
  complete(1, 15635, 696);                        /* the earlier holder's DU context */
  CHECK(n_adapter == 1, "C2 the evidence still reaches the adapter (claims and bookings are settled there by saved identity)");
  CHECK(n_removed == 0 && ue_table[1] == u, "C2 the current holder is NOT removed");
  CHECK(n_ngap_rel_cplt == 0, "C2 no NGAP UE Context Release Complete is sent for the current holder");

  printf("C3 DU echo of a second command for a context already removed (the 20-step trace of the identifier-reuse model)\n");
  reset(); u = holder(0, 1, 696, 268, true);      /* earlier holder under release, its two commands in flight */
  complete(1, 268, 696);                          /* first completion: real removal */
  CHECK(n_removed == 1 && removed_ctx == u, "C3 the earlier holder is removed by its own completion");
  u = holder(1, 1, 696, 9001, true);              /* number 1 handed to a new UE, now under release itself */
  n_ngap_rel_cplt = n_removed = 0; removed_ctx = NULL;
  complete(1, 268, 696);                          /* the echo, same two ids as before */
  CHECK(n_removed == 0 && ue_table[1] == u && n_ngap_rel_cplt == 0, "C3 the echo does not finish the release of the new holder");
  n_ngap_rel_cplt = n_removed = 0; removed_ctx = NULL;
  complete(1, 9001, 696);                         /* the new holder's own completion */
  CHECK(n_removed == 1 && removed_ctx == u && n_ngap_rel_cplt == 1, "C3 the new holder is removed by its own completion");

  printf("C4 late Release Complete of an earlier holder on ANOTHER association\n");
  reset(); u = holder(0, 1, 740, 4471, true);
  complete(1, 23174, 736);
  CHECK(untouched() && ue_table[1] == u, "C4 ignored");

  printf("C5 Release Complete for a UE whose release was not commanded by the core (stock behaviour)\n");
  reset(); u = holder(0, 1, 696, 268, false);
  complete(1, 268, 696);
  CHECK(untouched() && ue_table[1] == u, "C5 stock behaviour kept: nothing happens to the UE object");

  printf("C6 no UE object holds the number\n");
  reset();
  complete(5, 77, 696);
  CHECK(n_adapter == 1 && untouched(), "C6 stock behaviour kept: evidence routed, nothing else");

  printf("C7 the adapter stops the handler (stale tracked cookie)\n");
  reset(); u = holder(0, 1, 696, 268, true); adapter_returns = false;
  complete(1, 268, 696);
  CHECK(untouched() && ue_table[1] == u, "C7 stock behaviour kept: handler stops, UE object untouched");

  printf("C8 holder in a handover and under release; completion from its SOURCE DU context\n");
  reset(); u = holder(0, 1, 740, 901, true);      /* F1 identity already at the target */
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  complete(1, 268, 696);
  CHECK(n_removed == 1 && removed_ctx == u && n_ngap_rel_cplt == 1, "C8 stock behaviour kept: an identity of this UE object's own handover completes its release");

  printf("C9 holder in a handover and under release; completion from its TARGET DU context\n");
  reset(); u = holder(0, 1, 696, 268, true);
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  complete(1, 901, 740);
  CHECK(n_removed == 1 && removed_ctx == u && n_ngap_rel_cplt == 1, "C9 stock behaviour kept");

  printf("C10 holder in a handover and under release; late completion of an earlier holder on its source association\n");
  reset(); u = holder(0, 1, 696, 268, true);
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  complete(1, 15635, 696);
  CHECK(untouched() && ue_table[1] == u, "C10 ignored: neither removed nor reported to the core");

  printf("C11 Xn source release pending: the handler's own identity check decides (unchanged path)\n");
  reset(); u = holder(0, 1, 696, 268, false);
  u->ue_context.xnap_source_release = (xnap_source_release_t){.valid = true, .source_du_assoc_id = 696, .source_du_ue_id = 268};
  complete(1, 268, 696);
  CHECK(n_xn_cplt == 1 && n_removed == 0 && n_ngap_rel_cplt == 0, "C11 matching completion goes to the Xn source-release path once");
  reset(); u = holder(0, 1, 696, 268, false);
  u->ue_context.xnap_source_release = (xnap_source_release_t){.valid = true, .source_du_assoc_id = 696, .source_du_ue_id = 268};
  complete(1, 15635, 696);
  CHECK(untouched(), "C11 a completion naming another DU UE id is rejected by the existing check");

  printf("C12 two holders in sequence: the SAME completion before and after the number changes hands\n");
  reset(); u = holder(0, 1, 696, 15635, true);    /* earlier holder, its own DU context */
  complete(1, 15635, 696);
  CHECK(n_removed == 1 && removed_ctx == u, "C12 while the earlier holder exists the completion is its own");
  reset(); u = holder(1, 1, 696, 268, true);      /* number handed to a new object */
  complete(1, 15635, 696);
  CHECK(untouched() && ue_table[1] == u, "C12 after the hand-over of the number the same completion touches nobody");

  printf("C15 UE under release whose DU association was lost (detached by the lost-connection handler); its completion arrives on the re-established association\n");
  reset(); u = holder(0, 1, 0, 268, true);        /* du_assoc_id 0 = DU offline */
  complete(1, 268, 812);                          /* the DU's deferred removal answered on the new association */
  CHECK(n_removed == 1 && removed_ctx == u && n_ngap_rel_cplt == 1, "C15 stock behaviour kept: a detached UE under release is still finished");

#ifdef RC1_PATCHED
  printf("C13 [patched only] UE object under release without an F1 identity and without a handover context\n");
  reset(); objs[0].ue_context.rrc_ue_id = 1; objs[0].ue_context.an_release = true; ue_table[1] = &objs[0];
  complete(1, 15635, 696);
  CHECK(untouched(), "C13 ignored without reading a missing F1 entry");
  printf("C14 [patched only] the log line names both identities\n");
  reset(); holder(0, 1, 696, 268, true);
  complete(1, 15635, 696);
  CHECK(strstr(logbuf, "event=REL_COMPLETE_NOT_APPLIED") && strstr(logbuf, "cu_ue=1 du_ue=15635 assoc=696") && strstr(logbuf, "held_assoc=696 held_du_ue=268"),
        "C14 REL_COMPLETE_NOT_APPLIED carries the message's and the holder's identity");
#endif
  printf("TOTAL release-complete checks=%d failed=%d\n", checks, failed);
  return failed ? 1 : 0;
}

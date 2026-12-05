/* Host for the body of rrc_CU_process_ue_context_release_request of the tree (extracted by
 * gen_release_request_host.py).  The checks state the expected behaviour: a release request acts on a UE object only
 * when it names a DU UE id that object holds.  On the body without the check they fail where the stack
 * failed (scenario S1: the stale DU context of an earlier holder on the same DU, the case of the `S2N_*` runs in
 * experiments/stack_variants); on the body with the check they all pass.
 * Stubs are the controlled boundaries: UE lookup by number, the F1 identity table, the three outputs
 * (NGAP release request, F1 release command, auto-generated release for an unknown number), handover
 * finalisation, and logging.  No radio, no peer, no keys. */
#define _GNU_SOURCE
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef int sctp_assoc_t;
typedef struct { uint32_t gNB_CU_ue_id, gNB_DU_ue_id; } f1ap_ue_context_rel_req_t;
typedef struct { f1ap_ue_context_rel_req_t rel_req; } MessageDef;
#define F1AP_UE_CONTEXT_RELEASE_REQ(m) ((m)->rel_req)
typedef struct { uint32_t gNB_CU_ue_id, gNB_DU_ue_id; int cause; long cause_value; int *srb_id; } f1ap_ue_context_rel_cmd_t;
typedef struct { int assoc_id; struct { int pci; } info; } nr_rrc_cell_container_t;
typedef struct { const nr_rrc_cell_container_t *cell; uint32_t du_ue_id; } nr_ho_source_cu_t;
typedef struct { const nr_rrc_cell_container_t *cell; uint32_t du_ue_id; } nr_ho_target_cu_t;
typedef struct { nr_ho_source_cu_t *source; nr_ho_target_cu_t *target; } nr_handover_context_t;
typedef struct { uint32_t rrc_ue_id; nr_handover_context_t *ho_context; uint64_t ebar_object; /* member of the tree's UE object */ } gNB_RRC_UE_t;
typedef struct { gNB_RRC_UE_t ue_context; } rrc_gNB_ue_context_t;
typedef struct gNB_RRC_INST_s {
  struct { bool (*ue_context_release_command)(sctp_assoc_t, const f1ap_ue_context_rel_cmd_t *); } mac_rrc;
} gNB_RRC_INST;
typedef struct { gNB_RRC_INST *rrc; f1ap_ue_context_rel_cmd_t *release_cmd; sctp_assoc_t assoc_id; uint64_t ebar_object; int ebar_sender; /* members of the tree's release data */ } deliver_ue_ctxt_release_data_t;
typedef struct { int type; int value; } ngap_cause_t;
typedef struct { uint32_t secondary_ue; int32_t e1_assoc_id; int32_t du_assoc_id; } f1_ue_data_t;
enum { NR_RRC_BUF_SIZE = 64, F1AP_CAUSE_RADIO_NETWORK = 1, NGAP_CAUSE_RADIO_NETWORK = 1,
       NGAP_CAUSE_RADIO_NETWORK_RADIO_CONNECTION_WITH_UE_LOST = 21 };

/* ---- logging ---- */
static char logbuf[8192];
static void host_log(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
#include <stdarg.h>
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
#define RETURN_IF_INVALID_ASSOC_ID(assoc_id) { if (assoc_id == 0) { LOG_E(NR_RRC, "cannot send data: invalid assoc_id 0, DU offline\n"); return; } }

/* ---- controlled boundaries ---- */
static struct { gNB_RRC_INST *nrrrc[1]; } RC;
static rrc_gNB_ue_context_t *ue_table[8];              /* index = CU UE number */
static struct { bool used; f1_ue_data_t d; } f1_table[8];
static int n_ngap_rel_req, n_f1_rel_cmd, n_auto_release, n_finalize_ho;
static rrc_gNB_ue_context_t *ngap_rel_req_ctx;
static sctp_assoc_t f1_rel_cmd_assoc; static uint32_t f1_rel_cmd_du;
static int rrc_gNB_mui;

static rrc_gNB_ue_context_t *rrc_gNB_get_ue_context(gNB_RRC_INST *rrc, uint32_t id) { (void)rrc; return id < 8 ? ue_table[id] : NULL; }
static bool cu_exists_f1_ue_data(uint32_t id) { return id < 8 && f1_table[id].used; }
static f1_ue_data_t cu_get_f1_ue_data(uint32_t id)
{
  if (!cu_exists_f1_ue_data(id)) { fprintf(stderr, "HOST FATAL: cu_get_f1_ue_data(%u) without an entry (production dereferences NULL here)\n", id); abort(); }
  return f1_table[id].d;
}
static int do_NR_RRCRelease(uint8_t *b, int n, int xid) { (void)b; (void)n; (void)xid; return 3; }
static int rrc_gNB_get_next_transaction_identifier(int i) { (void)i; return 0; }
static void rrc_deliver_ue_ctxt_release_cmd(void) {}
static void nr_pdcp_data_req_srb(uint32_t ue, int srb, int mui, int size, uint8_t *buf, void (*cb)(void), void *data)
{ (void)ue; (void)srb; (void)mui; (void)size; (void)buf; (void)cb; (void)data; n_auto_release++; }
static void nr_rrc_finalize_ho(gNB_RRC_UE_t *ue) { (void)ue; n_finalize_ho++; }
static void rrc_gNB_send_NGAP_UE_CONTEXT_RELEASE_REQ(int inst, rrc_gNB_ue_context_t *ctx, ngap_cause_t c)
{ (void)inst; (void)c; n_ngap_rel_req++; ngap_rel_req_ctx = ctx; }
static bool host_f1_rel_cmd(sctp_assoc_t a, const f1ap_ue_context_rel_cmd_t *c) { n_f1_rel_cmd++; f1_rel_cmd_assoc = a; f1_rel_cmd_du = c->gNB_DU_ue_id; return true; }

/* ---- the tree's release-table entry, switch-off path (untracked association: plain transport) ---- */
static bool nr_ebar_rs_release_command(gNB_RRC_INST *rrc, uint64_t object, int32_t assoc, const f1ap_ue_context_rel_cmd_t *cmd,
                                       int sender, int *verdict)
{ (void)object; (void)sender; if (verdict) *verdict = 0; return rrc->mac_rrc.ue_context_release_command(assoc, cmd); }

/* ---- the production function, verbatim ---- */
#include "production_function.h"

/* ---- scenarios ---- */
static int checks, failed;
#define CHECK(cond, what) do { checks++; if (!(cond)) { failed++; printf("  FAIL  %s\n", what); } else printf("  ok    %s\n", what); } while (0)
static gNB_RRC_INST inst = {.mac_rrc = {.ue_context_release_command = host_f1_rel_cmd}};
static rrc_gNB_ue_context_t objs[4];
static nr_rrc_cell_container_t cell_a = {.assoc_id = 696, .info = {.pci = 1}}, cell_b = {.assoc_id = 740, .info = {.pci = 2}};
static nr_ho_source_cu_t hsrc; static nr_ho_target_cu_t htgt; static nr_handover_context_t hctx;

static void reset(void)
{
  memset(ue_table, 0, sizeof ue_table); memset(f1_table, 0, sizeof f1_table); memset(objs, 0, sizeof objs);
  n_ngap_rel_req = n_f1_rel_cmd = n_auto_release = n_finalize_ho = 0; ngap_rel_req_ctx = NULL;
  f1_rel_cmd_assoc = 0; f1_rel_cmd_du = 0; logbuf[0] = 0; RC.nrrrc[0] = &inst;
  hsrc = (nr_ho_source_cu_t){0}; htgt = (nr_ho_target_cu_t){0}; hctx = (nr_handover_context_t){0};
}
/* a UE object that holds number `id`, attached at (assoc, du) */
static rrc_gNB_ue_context_t *holder(int slot, uint32_t id, int assoc, uint32_t du)
{
  objs[slot].ue_context.rrc_ue_id = id; ue_table[id] = &objs[slot];
  f1_table[id].used = true; f1_table[id].d = (f1_ue_data_t){.secondary_ue = du, .du_assoc_id = assoc};
  return &objs[slot];
}
static void request(uint32_t cu, uint32_t du, int assoc)
{
  MessageDef m = {.rel_req = {.gNB_CU_ue_id = cu, .gNB_DU_ue_id = du}};
  rrc_CU_process_ue_context_release_request(&m, assoc);
}
static bool untouched(void) { return n_ngap_rel_req == 0 && n_f1_rel_cmd == 0 && n_finalize_ho == 0 && n_auto_release == 0; }

int main(void)
{
  printf("S1 stale DU instance of an earlier holder, SAME DU, number reused\n");
  reset(); holder(0, 1, 696, 268);                 /* the UE that holds number 1 now */
  request(1, 15635, 696);                          /* the earlier holder's left-over instance */
  CHECK(n_ngap_rel_req == 0, "S1 the current holder is NOT reported to the AMF for release");
  CHECK(untouched(), "S1 nothing is sent and no handover state is changed");

  printf("S2 genuine request from the UE's own DU instance\n");
  reset(); rrc_gNB_ue_context_t *u = holder(0, 1, 696, 268);
  request(1, 268, 696);
  CHECK(n_ngap_rel_req == 1 && ngap_rel_req_ctx == u, "S2 forwarded to the AMF once, for that UE object");
  CHECK(n_f1_rel_cmd == 0 && n_finalize_ho == 0 && n_auto_release == 0, "S2 no other effect");

  printf("S3 stale instance on ANOTHER association\n");
  reset(); holder(0, 1, 740, 4471);
  request(1, 23174, 736);
  CHECK(untouched(), "S3 ignored");

  printf("S4 the current holder is in a handover; stale request arrives on its SOURCE association\n");
  reset(); u = holder(0, 1, 696, 268);
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  request(1, 15635, 696);
  CHECK(n_f1_rel_cmd == 0, "S4 no release command is sent to the holder's source instance");
  CHECK(n_finalize_ho == 0 && n_ngap_rel_req == 0, "S4 the holder's handover is not finalised, nothing goes to the AMF");

  printf("S5 handover in progress; genuine request from the source DU instance\n");
  reset(); u = holder(0, 1, 696, 268);
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  request(1, 268, 696);
  CHECK(n_f1_rel_cmd == 1 && f1_rel_cmd_assoc == 696 && f1_rel_cmd_du == 268, "S5 stock behaviour kept: release command to the source instance");
  CHECK(n_finalize_ho == 1 && n_ngap_rel_req == 0, "S5 stock behaviour kept: handover finalised, AMF not asked");

  printf("S6 handover in progress; genuine request from the target DU instance\n");
  reset(); u = holder(0, 1, 696, 268);
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  request(1, 901, 740);
  CHECK(n_finalize_ho == 1 && n_ngap_rel_req == 1 && ngap_rel_req_ctx == u, "S6 stock behaviour kept: finalised and forwarded to the AMF");
  CHECK(n_f1_rel_cmd == 0, "S6 no release command");

  printf("S7 handover in progress; stale request arrives on the TARGET association\n");
  reset(); u = holder(0, 1, 696, 268);
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  request(1, 15635, 740);
  CHECK(untouched(), "S7 ignored: handover not finalised, AMF not asked");

  printf("S8 no UE object holds the number\n");
  reset();
  request(5, 77, 696);
  CHECK(n_auto_release == 1 && n_ngap_rel_req == 0, "S8 stock behaviour kept: auto-generated release for the unknown number");

  printf("S9 handover in progress after the F1 identity moved to the target (source id kept in the handover context)\n");
  reset(); u = holder(0, 1, 740, 901);             /* F1 table already points at the target */
  hsrc = (nr_ho_source_cu_t){.cell = &cell_a, .du_ue_id = 268}; htgt = (nr_ho_target_cu_t){.cell = &cell_b, .du_ue_id = 901};
  hctx = (nr_handover_context_t){.source = &hsrc, .target = &htgt}; u->ue_context.ho_context = &hctx;
  request(1, 268, 696);
  CHECK(n_f1_rel_cmd == 1 && f1_rel_cmd_du == 268 && n_finalize_ho == 1, "S9 stock behaviour kept: source request still recognised");

  printf("S10 two holders in sequence: the SAME stale request before and after the number changes hands\n");
  reset(); u = holder(0, 1, 696, 15635);           /* earlier holder, its own instance */
  request(1, 15635, 696);
  CHECK(n_ngap_rel_req == 1 && ngap_rel_req_ctx == u, "S10 while the earlier holder exists the request is its own and is forwarded");
  reset(); holder(1, 1, 696, 268);                 /* number handed to a new object */
  request(1, 15635, 696);
  CHECK(untouched(), "S10 after the hand-over of the number the same request touches nobody");

#ifdef RR1_PATCHED
  printf("S11 [patched only] UE object without an F1 identity and without a handover context\n");
  reset(); objs[0].ue_context.rrc_ue_id = 1; ue_table[1] = &objs[0];
  request(1, 15635, 696);
  CHECK(untouched(), "S11 ignored without reading a missing F1 entry");
  printf("S12 [patched only] the ignore line names both identities\n");
  reset(); holder(0, 1, 696, 268);
  request(1, 15635, 696);
  CHECK(strstr(logbuf, "event=REL_REQ_IGNORED") && strstr(logbuf, "cu_ue=1 du_ue=15635 assoc=696") && strstr(logbuf, "held_assoc=696 held_du_ue=268"),
        "S12 REL_REQ_IGNORED carries the request's and the holder's identity");
#endif
  printf("TOTAL release-request checks=%d failed=%d\n", checks, failed);
  return failed ? 1 : 0;
}

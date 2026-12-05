/* Test-only stand-in for openair2/RRC/NR/nr_rrc_defs.h, used in place of the adapter suite's stub.
 *
 * Base: openair2/RRC/NR/tests/adapter/stub/nr_rrc_defs.h of the tree.  The adapter reads fields and types (release
 * table, same-cell exchange) that the suite's stub does not declare.  This file adds exactly those, with the names
 * and types the adapter uses; nothing that the stub declares is removed or retyped:
 *   - stub_ho_end_t: + ebar_command_token, du_ue_id, old_rnti (appended; the first two members keep
 *     their order, so positional initialisers of the host still work).  This is the same line the
 *     R2 mutation harness writes into its own copy of the stub.
 *   - nr_ho_source_cu_t / nr_ho_target_cu_t: typedefs of stub_ho_end_t (rs_held_by_other_object()).
 *   - gNB_RRC_UE_t: + ebar_samecell.gnb_du_id, + ebar_object.
 *   - f1ap_ue_context_rel_cmd_t and the mac_rrc.ue_context_release_command hook
 *     (nr_ebar_rs_release_command / nr_ebar_rs_begin_cmd read gNB_CU_ue_id, gNB_DU_ue_id,
 *     rrc_container, ebar_cookie).  rrc_container is only compared with NULL by the adapter.
 *   - int xids[4] in gNB_RRC_UE_t, the field that the portable drivers read,
 *     so that one overlay serves the adapter host and the portable drivers.
 *   - rrc_ue_head + RB_FOREACH (rs_held_by_other_object()).  The iterator is defined in
 *     host_glue.c and ABORTS when reached: that code runs only with OAI_EBAR_R_RELEASE_STATE=1,
 *     which no suite that uses this overlay sets.  A suite that needs the release table on uses the
 *     release-handling harness, which has its own host with a real iterator.
 * Nothing here is compiled into the CU. */
#ifndef EBAR_TEST_NR_RRC_DEFS_H
#define EBAR_TEST_NR_RRC_DEFS_H
#include <stdbool.h>
#include "failure_types.h"
typedef int32_t sctp_assoc_t;
#include <stdint.h>
#include <stddef.h>
typedef enum {
  NR_TEST_PATH_SWITCH_IDLE = 0, NR_TEST_PATH_SWITCH_QUEUED, NR_TEST_PATH_SWITCH_SENT,
  NR_TEST_PATH_SWITCH_ACKED_PENDING, NR_TEST_PATH_SWITCH_EXCLUDED_NSCI,
  NR_TEST_PATH_SWITCH_POISONED, NR_TEST_PATH_SWITCH_ACTIVATED,
} nr_test_path_switch_phase_t;
typedef struct {
  nr_test_path_switch_phase_t phase;
  uint64_t nonce;
  uint32_t generation;
  uint8_t pending_ncc;
  uint64_t t_req_ns, t_pending_ns;
  bool pending_new_security_context_ind;
  bool pending_security_indication_present;
} nr_test_path_switch_t;
typedef struct { bool Active; } stub_srb_t;
typedef struct { size_t n; } seq_arr_t;
struct nr_rrc_cell_container_t;
typedef struct {const struct nr_rrc_cell_container_t *cell;uint64_t ebar_release_cookie;uint64_t ebar_command_token;uint32_t du_ue_id;uint16_t old_rnti;} stub_ho_end_t;
typedef stub_ho_end_t nr_ho_source_cu_t; /* overlay of the tree's type */
typedef stub_ho_end_t nr_ho_target_cu_t; /* overlay of the tree's type */
typedef struct {stub_ho_end_t *source,*target;} stub_ho_context_t;
typedef struct {
  bool valid;
  bool activation_in_flight;
  uint8_t activation_xid;
  bool activation_timer_active;
  long activation_timer_id;
  void *activation_timer_arg;
  bool release_trigger_queued;
  bool release_tx_queued;
  /* EBAR-Xn.  True when the queued release is the INDEPENDENT cleanup
   * path (the obligation or its activation failed) rather than the normal
   * post-confirmation release.  Both send the same XnAP message; the flag
   * exists so the ledger can tell the two apart offline. */
  bool release_reason_cleanup;
  int32_t assoc_id;
  uint16_t stream;
  uint32_t source_ue_xnap_id;
  uint32_t target_ue_xnap_id;
  uint64_t path_switch_nonce;
  uint32_t path_switch_generation;
} nr_xnap_pending_release_t;

typedef struct gNB_RRC_UE_s {
  nr_xnap_pending_release_t xnap_pending_release;
  uint32_t rrc_ue_id;
  int xids[4];                     /* read by the portable drivers */
  struct { unsigned phase; uint8_t xid; int32_t assoc; uint32_t du,generation; uint64_t nonce,cell,operation,epoch;unsigned responses_seen; uint64_t gnb_du_id;} ebar_samecell;
  uint16_t rnti;
  uint64_t ebar_deadline_context;
  uint64_t ebar_object;            /* UE object identity read by the release table */
  struct {bool blocked;int32_t assoc;uint32_t du;uint64_t epoch;} ebar_mod_failure;
  stub_ho_context_t *ho_context;
  struct {void *buf;size_t len;} ue_cap_buffer;
  stub_srb_t Srb[3];
  seq_arr_t drbs;
  nr_test_path_switch_t test_path_switch;
  int ciphering_algorithm,integrity_algorithm;
} gNB_RRC_UE_t;
typedef struct nr_rrc_cell_container_t {
  int32_t assoc_id;
  struct { uint64_t cell_id; unsigned pci; } info;
} nr_rrc_cell_container_t;
/* overlay: the members of openair2/COMMON/f1ap_messages_types.h that the tree's adapter reads. */
typedef struct { uint8_t *buf; size_t len; } ebar_pr4_stub_bytes_t;
typedef struct f1ap_ue_context_rel_cmd_s {
  uint64_t ebar_cookie;
  uint32_t gNB_CU_ue_id;
  uint32_t gNB_DU_ue_id;
  f1ap_Cause_t cause;
  long cause_value;
  ebar_pr4_stub_bytes_t *rrc_container;
  int *srb_id;
} f1ap_ue_context_rel_cmd_t;
typedef bool (*ue_context_release_command_func_t)(sctp_assoc_t assoc_id, const f1ap_ue_context_rel_cmd_t *cmd);
struct rrc_gNB_ue_context_s;
struct rrc_nr_ue_tree_s { struct rrc_gNB_ue_context_s *rbh_root; };
typedef struct gNB_RRC_INST_s {
  int dummy,cells,module_id;
  struct {bool do_drb_ciphering,do_drb_integrity;} security;
  struct { ue_context_release_command_func_t ue_context_release_command; } mac_rrc; /* overlay of the tree's member */
  struct rrc_nr_ue_tree_s rrc_ue_head;                                            /* overlay of the tree's member */
} gNB_RRC_INST;
/* overlay: defined in host_glue.c; aborts if reached (release table off in every user). */
struct rrc_gNB_ue_context_s *ebar_pr4_host_rb_next(int *cursor);
#define RB_FOREACH(x, name, head) for (int _host_rb = 0; ((x) = ebar_pr4_host_rb_next(&_host_rb)) != NULL; _host_rb++)
static inline size_t seq_arr_size(const seq_arr_t *a) { return a->n; }
uint64_t nr_test_path_switch_next_nonce(void);
void nr_HO_F1_trigger_telnet(gNB_RRC_INST *, uint32_t);
#endif

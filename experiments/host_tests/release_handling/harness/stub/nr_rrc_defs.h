/* Host stand-in for openair2/RRC/NR/nr_rrc_defs.h (release-handling harness).
 * Extended from tests/adapter/stub/nr_rrc_defs.h: it declares the fields the adapter reads and the
 * fields the production RRC bodies extracted verbatim by extract.py read (release command handling, F1 handover
 * entry, NGAP release command, Release Complete).  Layouts are host-only; field NAMES and TYPES follow the real
 * header where the production code touches them.  Nothing here is compiled into the CU. */
#ifndef EBAR_TEST_NR_RRC_DEFS_H
#define EBAR_TEST_NR_RRC_DEFS_H
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "failure_types.h"
typedef int32_t sctp_assoc_t;
typedef long instance_t;
typedef uint16_t rnti_t;
typedef uint64_t ue_id_t;
typedef struct { uint8_t *buf; size_t len; } byte_array_t;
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
typedef struct nr_rrc_cell_container_t {
  int32_t assoc_id;
  struct { uint64_t cell_id; unsigned pci; } info;
} nr_rrc_cell_container_t;
/* rrc_gNB_mobility.h:32-89 (the members the extracted bodies and the adapter read) */
typedef struct nr_ho_source_cu {
  uint64_t ebar_command_token;
  uint64_t ebar_release_cookie;
  const nr_rrc_cell_container_t *cell;
  uint32_t du_ue_id;
  rnti_t old_rnti;
  byte_array_t old_cgc;
} nr_ho_source_cu_t;
typedef struct nr_ho_target_cu {
  const nr_rrc_cell_container_t *cell;
  uint32_t du_ue_id;
  rnti_t new_rnti;
} nr_ho_target_cu_t;
typedef struct nr_handover_context_s {
  nr_ho_source_cu_t *source;
  nr_ho_target_cu_t *target;
} nr_handover_context_t;
typedef enum { HO_CTX_BOTH, HO_CTX_SOURCE, HO_CTX_TARGET } ho_ctx_type_t;
typedef struct {
  bool valid;
  bool activation_in_flight;
  uint8_t activation_xid;
  bool activation_timer_active;
  long activation_timer_id;
  void *activation_timer_arg;
  bool release_trigger_queued;
  bool release_tx_queued;
  bool release_reason_cleanup;
  int32_t assoc_id;
  uint16_t stream;
  uint32_t source_ue_xnap_id;
  uint32_t target_ue_xnap_id;
  uint64_t path_switch_nonce;
  uint32_t path_switch_generation;
} nr_xnap_pending_release_t;
typedef struct {
  bool valid;
  sctp_assoc_t source_du_assoc_id;
  uint32_t source_du_ue_id;
  struct { uint64_t amf_ue_ngap_id; int xnap_assoc_id; unsigned xnap_stream; uint32_t source_ue_xnap_id, target_ue_xnap_id; } correlation;
} nr_xnap_source_release_t;
#define NR_RRC_TRANSACTION_IDENTIFIER_NUMBER 4
typedef enum { RRC_ACTION_NONE = 0, RRC_ACTION_HOST_OTHER } rrc_action_t;

typedef struct gNB_RRC_UE_s {
  nr_xnap_pending_release_t xnap_pending_release;
  nr_xnap_source_release_t xnap_source_release;
  uint32_t rrc_ue_id;
  struct { unsigned phase; uint8_t xid; int32_t assoc; uint32_t du,generation; uint64_t nonce,cell,operation,epoch;unsigned responses_seen; uint64_t gnb_du_id;} ebar_samecell;
  uint16_t rnti;
  uint64_t ebar_deadline_context;
  uint64_t ebar_object;            /* UE object identity */
  bool an_release;
  rrc_action_t xids[NR_RRC_TRANSACTION_IDENTIFIER_NUMBER];
  struct {bool blocked;int32_t assoc;uint32_t du;uint64_t epoch;} ebar_mod_failure;
  nr_handover_context_t *ho_context;
  struct {void *buf;size_t len;} ue_cap_buffer;
  stub_srb_t Srb[3];
  seq_arr_t drbs;
  seq_arr_t pduSessions;
  nr_test_path_switch_t test_path_switch;
  int ciphering_algorithm,integrity_algorithm;
  bool host_cuup;                  /* host only: ue_associated_to_cuup() answers this */
} gNB_RRC_UE_t;

/* openair2/COMMON/f1ap_messages_types.h:635-646 */
typedef struct f1ap_ue_context_rel_cmd_s {
  uint64_t ebar_cookie;
  uint32_t gNB_CU_ue_id;
  uint32_t gNB_DU_ue_id;
  f1ap_Cause_t cause;
  long cause_value;
  byte_array_t *rrc_container;
  int *srb_id;
  uint32_t *old_gNB_DU_ue_id;
} f1ap_ue_context_rel_cmd_t;
typedef struct { uint32_t gNB_CU_ue_id, gNB_DU_ue_id; uint64_t ebar_cookie; bool ebar_tracked; } f1ap_ue_context_rel_cplt_t;
typedef bool (*ue_context_release_command_func_t)(sctp_assoc_t assoc_id, const f1ap_ue_context_rel_cmd_t *cmd);
#define F1AP_CauseRadioNetwork_normal_release 10
typedef struct { int type; int value; } e1ap_cause_t;
#define E1AP_CAUSE_RADIO_NETWORK 0
#define E1AP_RADIO_CAUSE_NORMAL_RELEASE 0
typedef struct { uint32_t gNB_cu_cp_ue_id, gNB_cu_up_ue_id; e1ap_cause_t cause; } e1ap_bearer_release_cmd_t;

struct rrc_gNB_ue_context_s;
struct rrc_nr_ue_tree_s { struct rrc_gNB_ue_context_s *rbh_root; };
typedef struct gNB_RRC_INST_s {
  int dummy,cells,module_id;
  struct {bool do_drb_ciphering,do_drb_integrity;} security;
  struct { ue_context_release_command_func_t ue_context_release_command; } mac_rrc;
  struct { void (*bearer_context_release)(sctp_assoc_t, const e1ap_bearer_release_cmd_t *); } cucp_cuup;
  struct rrc_nr_ue_tree_s rrc_ue_head;
} gNB_RRC_INST;
/* RB_FOREACH over the host's UE-object slots (insertion order instead of the RB tree's key order). */
struct rrc_gNB_ue_context_s *host_rb_next(int *cursor);
#define RB_FOREACH(x, name, head) for (int _host_rb = 0; ((x) = host_rb_next(&_host_rb)) != NULL; _host_rb++)
static inline size_t seq_arr_size(const seq_arr_t *a) { return a->n; }
uint64_t nr_test_path_switch_next_nonce(void);
void nr_HO_F1_trigger_telnet(gNB_RRC_INST *, uint32_t);
#endif

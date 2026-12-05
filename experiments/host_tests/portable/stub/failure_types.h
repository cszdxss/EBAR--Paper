/* Test-only stand-in. */
#ifndef FAILURE_TYPES_H
#define FAILURE_TYPES_H
#include "nr_ebar_sc_exchange.h"
typedef enum F1ap_Cause_e {
  F1AP_CAUSE_NOTHING,  /* No components present */
  F1AP_CAUSE_RADIO_NETWORK,
  F1AP_CAUSE_TRANSPORT,
  F1AP_CAUSE_PROTOCOL,
  F1AP_CAUSE_MISC,
} f1ap_Cause_t;

/* Only the IDs/Cause below are wire fields. Result and provenance are CU-local. */
typedef enum {
  EBAR_MOD_REMOTE_FAILURE=0, EBAR_MOD_UNSENT, EBAR_MOD_DEPENDENCY_CANCELLED,
  EBAR_MOD_ASSOC_LOST, EBAR_MOD_LOCAL_REJECT, EBAR_MOD_PARTIAL_FAILURE
} ebar_mod_result;
typedef struct {
  uint32_t gNB_CU_ue_id, gNB_DU_ue_id;
  f1ap_Cause_t cause;
  long cause_value;
  ebar_sc_exchange ebar_exchange;
  ebar_mod_result result;
} f1ap_ue_context_mod_fail_t;
#endif

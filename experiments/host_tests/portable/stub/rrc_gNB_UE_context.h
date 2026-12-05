/* Test-only stand-in: UE context lookup, implemented by the driver. */
#ifndef EBAR_TEST_UE_CONTEXT_H
#define EBAR_TEST_UE_CONTEXT_H
#include "nr_rrc_defs.h"
typedef struct rrc_gNB_ue_context_s { gNB_RRC_UE_t ue_context; } rrc_gNB_ue_context_t;
rrc_gNB_ue_context_t *rrc_gNB_get_ue_context(gNB_RRC_INST *, uint32_t);
#endif

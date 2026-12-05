/* Test-only stand-in: only RC.nrrrc[0] is read. */
#ifndef EBAR_TEST_RAN_CONTEXT_H
#define EBAR_TEST_RAN_CONTEXT_H
#include "nr_rrc_defs.h"
typedef struct { gNB_RRC_INST *nrrrc[1]; } stub_ran_context_t;
extern stub_ran_context_t RC;
#endif

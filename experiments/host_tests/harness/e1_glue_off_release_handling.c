/* Release-handling harness only (link-only).  The E1 evidence entry points that the adapter and the extracted
 * production bodies call (nr_ebar_deadline_oai.c; rrc_gNB_process_NGAP_UE_CONTEXT_RELEASE_COMMAND calls
 * nr_e1x4_request(UE, assoc_id, E1EV_PROC_RELEASE)).  Defined in production in rrc_gNB.c (nr_ebar_e1x4_glue.c);
 * these are its switch-off paths, OAI_EBAR_E1X_REQUIRE_UP unset: on() false, request() true ("permit"),
 * refresh_ended() returns at once.  The harness has its own UE-tree iterator, so host_glue.c is not linked. */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nr_ebar_e1_evidence.h"
struct gNB_RRC_UE_s;
bool nr_e1x4_on(void)
{
  const char *e = getenv("OAI_EBAR_E1X_REQUIRE_UP");
  if (e && !strcmp(e, "1")) {
    fprintf(stderr, "HOST FATAL: OAI_EBAR_E1X_REQUIRE_UP=1 -- the E1 evidence module is not linked in this host\n");
    abort();
  }
  return false;
}
void nr_e1x4_refresh_ended(uint32_t ue, uint64_t context, uint64_t operation)
{
  (void)ue; (void)context; (void)operation;
  if (!nr_e1x4_on())
    return;
}
bool nr_e1x4_request(struct gNB_RRC_UE_s *ue, int32_t assoc, e1ev_proc_kind_t kind)
{
  (void)ue; (void)assoc; (void)kind;
  if (!nr_e1x4_on())
    return true;
  return true;
}

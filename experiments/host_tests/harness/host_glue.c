/* Link-only glue for the adapter suite.
 * 1) The RB_FOREACH iterator that harness/nr_rrc_defs.h declares.
 *    The adapter iterates the UE tree only in rs_held_by_other_object(), which is reached only with
 *    OAI_EBAR_R_RELEASE_STATE=1.  No suite that links this file sets that switch, so reaching this
 *    function means a test configuration error: it says so and aborts instead of answering "no UE".
 * 2) The two E1 evidence entry points the adapter calls (nr_ebar_deadline_oai.c, terminal report
 *    and disposal), defined in production in rrc_gNB.c (nr_ebar_e1x4_glue.c).  These are the production
 *    switch-off paths: with OAI_EBAR_E1X_REQUIRE_UP unset (no suite sets it) nr_e1x4_on() is false and
 *    nr_e1x4_refresh_ended() returns at once.  A suite that sets the switch aborts here. */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct rrc_gNB_ue_context_s;
struct rrc_gNB_ue_context_s *ebar_pr4_host_rb_next(int *cursor)
{
  (void)cursor;
  fprintf(stderr, "HOST FATAL: RB_FOREACH over the UE tree reached (release table on?) -- not modelled by this host\n");
  abort();
}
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

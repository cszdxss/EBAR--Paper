/* Scenario dispatcher (included by host.c). */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"   /* three further scenarios (rv_*) */
static int run_scenario(const char *name)
{
  if (!strncmp(name, "t7_", 3)) return run_t7(name);
  if (!strncmp(name, "rv_", 3)) return run_review(name);
  return run_faults(name);
}

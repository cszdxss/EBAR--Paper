/* No-op stubs for the retirement and stop glue that lives in rrc_gNB.c / rrc_gNB_NGAP.c (not linked in
 * the adapter host).  Used only to link test_task_containment.c against that glue; the generic
 * adapter suite defines its own instrumented versions.  Linker does not type-check across TUs. */
#include <stdint.h>
#include <stdbool.h>
void nr_ebar_r_request_core_release(void *ue){ (void)ue; }
bool nr_ebar_r_send_du_release(uint32_t cu, int32_t assoc, uint32_t du){ (void)cu;(void)assoc;(void)du; return true; }
bool nr_ebar_r_send_du_release_cookie(uint32_t cu, int32_t assoc, uint32_t du, uint64_t cookie){ (void)cu;(void)assoc;(void)du;(void)cookie; return true; }
uint64_t nr_ebar_r_send_f1_reset(int32_t assoc){ static uint64_t txn=1000; (void)assoc; return ++txn; }
void nr_ebar_r5_stop_decision(uint32_t ue, const char *cause, uint64_t op){ (void)ue;(void)cause;(void)op; }
void nr_ebar_dl_v8_disposal_stop_up(void *rrc, void *ue, uint64_t op){ (void)rrc;(void)ue;(void)op; }

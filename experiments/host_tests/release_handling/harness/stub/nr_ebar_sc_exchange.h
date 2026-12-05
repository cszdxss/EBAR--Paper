/* Test-only stand-in. */
#ifndef NR_EBAR_SC_EXCHANGE_H
#define NR_EBAR_SC_EXCHANGE_H
#include <stdint.h>
#include <stdbool.h>
/* CU-local only; never encoded on F1AP. Captured before the RRC queue. */
typedef struct {
  uint64_t operation, epoch, exchange, context;
  unsigned step; /* 0 ordinary, 1 query, 2 RRC command, 3 DU retirement */
} ebar_sc_exchange;
static inline bool ebar_sc_accept(ebar_sc_exchange event, uint64_t operation,
                                 uint64_t epoch, unsigned phase, unsigned *seen)
{
  if (!operation || !event.exchange || event.operation != operation || event.epoch != epoch
      || event.step < 1 || event.step > 3 || (*seen & (1u << event.step))) return false;
  if ((event.step == 1 && phase != 1) || (event.step == 2 && phase != 3 && phase != 4)
      || (event.step == 3 && phase != 4)) return false;
  *seen |= 1u << event.step;
  return true;
}
#endif

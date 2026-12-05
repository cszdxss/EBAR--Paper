/* Test-only stand-in: just the one ITTI payload the adapter reads. */
#ifndef EBAR_TEST_RRC_MSG_TYPES_H
#define EBAR_TEST_RRC_MSG_TYPES_H
#include <stdint.h>
typedef struct {
  uint32_t kind, ue, local;
  uint64_t session, operation, due_ns, version;
} rrc_ebar_deadline_command_t;
#endif

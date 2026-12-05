
#ifndef NR_EBAR_DEADLINE_H
#define NR_EBAR_DEADLINE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define EBAR_DL_MAX 32




































#define EBAR_DL_ORD_MAX 8







#define EBAR_DL_CLAIM_MAX (EBAR_DL_MAX + EBAR_DL_ORD_MAX + 1)







































#define EBAR_DL_DEFAULT_CAP_C 1u
#define EBAR_DL_DEFAULT_CAP_K 1u
#define EBAR_DL_DEFAULT_BG    0u
typedef struct { uint64_t session, context, handle, operation; } ebar_dl_id;
typedef struct {
  ebar_dl_id id;
  uint64_t exposure, release, last_authorize, endpoint_deadline;
  uint64_t issue_activation_budget, occupancy, jitter;
} ebar_dl_task;
typedef enum { DL_UNARMED, DL_ARMED, DL_RUNNING, DL_DONE, DL_FAILED } ebar_dl_phase;
typedef enum {
  DL_OK, DL_DUPLICATE, DL_BAD_ID, DL_BAD_TIME, DL_BAD_VERSION,
  DL_CAPACITY, DL_BAD_PLAN, DL_FROZEN, DL_BUSY, DL_NOT_DUE, DL_BROKEN
} ebar_dl_result;




typedef enum { EBAR_DL_CAP_EXACT, EBAR_DL_CAP_PAIRWISE } ebar_dl_cap_mode;
typedef struct {
  ebar_dl_task task;
  ebar_dl_phase phase;
  uint64_t due, authorized, confirmed, released, reserved_end;







  bool due_set;









  bool authorized_set;
  bool security_confirmed, resource_held, resource_released, opportunity;
  bool holding_quarantined;








  bool context_released;
} ebar_dl_record;















































typedef enum {
  DL_ORD_FREE,
  DL_ORD_BOOKED,
  DL_ORD_RELEASED,
  DL_ORD_CANCELLED,
  DL_ORD_TIMEOUT
} ebar_dl_ord_state;
typedef struct {
  ebar_dl_id id;
  uint64_t start, end, released;
  ebar_dl_ord_state state;
  bool carried;
  bool late;
} ebar_dl_ordinary;
typedef struct { uint64_t operation, due; } ebar_dl_entry;
typedef struct {
  uint64_t session, version, slot, guard, last_clock;



  uint64_t cap_c, cap_k, bg;
  ebar_dl_cap_mode cap_mode;
  bool broken;



  bool resume_after_release, capacity_stop_only;
  uint64_t resume_count, last_resume;


  bool isolate_ordinary_overrun;
  bool isolate_task_failure;









  bool retire_failed;




  bool collect_unauthorized_failed;
  size_t count;
  ebar_dl_record records[EBAR_DL_MAX];


  uint64_t collected_operation;
  size_t collected_records;





  size_t ord_count;
  ebar_dl_ordinary ords[EBAR_DL_ORD_MAX];






  size_t ord_reclaimed;
  uint64_t ord_reclaimed_op;
} ebar_dl_cell;












ebar_dl_result ebar_dl_collect_completed(ebar_dl_cell *, uint64_t now,
                                       size_t map[EBAR_DL_MAX], size_t *collected);










ebar_dl_result ebar_dl_context_released(ebar_dl_cell *, ebar_dl_id, uint64_t now);




ebar_dl_result ebar_dl_init(ebar_dl_cell *, uint64_t session, uint64_t slot, uint64_t guard,
                            uint64_t now, uint64_t cap_c, uint64_t cap_k, uint64_t bg);
ebar_dl_result ebar_dl_register(ebar_dl_cell *, const ebar_dl_task *, uint64_t now);

ebar_dl_result ebar_dl_install(ebar_dl_cell *, uint64_t expected_version, const ebar_dl_entry *, size_t, uint64_t now);
const ebar_dl_record *ebar_dl_query(const ebar_dl_cell *, ebar_dl_id);
ebar_dl_result ebar_dl_authorize(ebar_dl_cell *, ebar_dl_id, bool opportunity, uint64_t now);







ebar_dl_result ebar_dl_can_authorize(const ebar_dl_cell *, ebar_dl_id, bool opportunity, uint64_t now);
ebar_dl_result ebar_dl_confirm(ebar_dl_cell *, ebar_dl_id, uint64_t now);
ebar_dl_result ebar_dl_release(ebar_dl_cell *, ebar_dl_id, uint64_t now);
ebar_dl_result ebar_dl_execution_failed(ebar_dl_cell *, ebar_dl_id, uint64_t now, bool never_dispatched);
ebar_dl_result ebar_dl_invalidate(ebar_dl_cell *, ebar_dl_id, uint64_t now);
ebar_dl_result ebar_dl_watchdog(ebar_dl_cell *, uint64_t now);




void ebar_dl_set_cap_mode(ebar_dl_cell *, ebar_dl_cap_mode);




























ebar_dl_result ebar_dl_rollback_opportunity(ebar_dl_cell *, ebar_dl_id, uint64_t now);








ebar_dl_result ebar_dl_rollback_unarm(ebar_dl_cell *, ebar_dl_id, uint64_t now);













ebar_dl_result ebar_dl_ordinary_check(const ebar_dl_cell *, uint64_t now,
                                      uint64_t envelope, uint64_t *next_free);












ebar_dl_result ebar_dl_ordinary_book(ebar_dl_cell *, ebar_dl_id, uint64_t now,
                                     uint64_t envelope, uint64_t *next_free);





ebar_dl_result ebar_dl_ordinary_release(ebar_dl_cell *, ebar_dl_id, uint64_t now);



ebar_dl_result ebar_dl_ordinary_cancel(ebar_dl_cell *, ebar_dl_id, uint64_t now);





ebar_dl_result ebar_dl_ordinary_absorb(ebar_dl_cell *, ebar_dl_id ordinary,
                                       ebar_dl_id obligation, uint64_t now);
const ebar_dl_ordinary *ebar_dl_ordinary_query(const ebar_dl_cell *, ebar_dl_id);


const ebar_dl_ordinary *ebar_dl_ordinary_live(const ebar_dl_cell *, uint64_t context);



uint64_t ebar_dl_inflight(const ebar_dl_cell *, uint64_t now);
#endif

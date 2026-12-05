















#ifndef NR_EBAR_ROOM_H
#define NR_EBAR_ROOM_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "nr_ebar_deadline.h"


typedef enum {
  EBAR_ROOM_TAKEOVER,
  EBAR_ROOM_BOOKING
} ebar_room_proc;

typedef struct {
  uint64_t step;
  uint64_t margin;
  uint64_t envelope;
  uint64_t min_after_exposure;
  uint64_t ord_ctx_tag;
} ebar_room_params;



typedef bool (*ebar_room_exec_fn)(void *arg, const ebar_dl_cell *cell, uint64_t ctx, uint64_t *start);





bool ebar_room_exec_from_cell(void *arg, const ebar_dl_cell *cell, uint64_t ctx, uint64_t *start);




typedef bool (*ebar_room_movable_fn)(void *arg, const ebar_dl_cell *cell, const ebar_dl_record *r);

typedef struct {
  uint64_t operation, context, old_due, new_due;
} ebar_room_move;

struct ebar_room_report_s;





typedef ebar_dl_result (*ebar_room_precommit_fn)(void *arg, ebar_dl_cell *cell, ebar_dl_cell *family,
                                                 const struct ebar_room_report_s *rep);

typedef struct {
  ebar_room_exec_fn exec; void *exec_arg;
  ebar_room_movable_fn movable; void *movable_arg;
  ebar_room_precommit_fn precommit; void *precommit_arg;
} ebar_room_hooks;

typedef enum {
  EBAR_ROOM_ADMITTED,
  EBAR_ROOM_NOT_BY_RESERVATIONS,
  EBAR_ROOM_NO_START,
  EBAR_ROOM_FINAL_REFUSED,
  EBAR_ROOM_BAD_ARGS,
  EBAR_ROOM_COMMIT_REFUSED
} ebar_room_outcome;

typedef struct ebar_room_report_s {
  ebar_room_outcome outcome;
  size_t candidates_considered;
  size_t set_size;
  size_t tries;
  size_t nmoves;
  ebar_room_move moves[EBAR_DL_MAX];
  ebar_dl_result p_rc;
} ebar_room_report;


















ebar_dl_result ebar_room_admit(ebar_dl_cell *cell, ebar_room_proc proc, ebar_dl_id p, uint64_t ue_context,
                               uint64_t now, ebar_dl_result original, const ebar_room_params *prm, bool commit,
                               const ebar_room_hooks *hooks, ebar_room_report *rep);




size_t ebar_room_candidates(uint64_t due, uint64_t step, uint64_t lo_window, uint64_t hi_window,
                            uint64_t lo, uint64_t top, uint64_t *out, size_t max);

const char *ebar_room_outcome_name(ebar_room_outcome o);
#endif

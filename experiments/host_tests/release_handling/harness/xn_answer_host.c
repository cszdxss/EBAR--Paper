/* Host scenarios: which answers the two Xn answer handlers of the source RRC act on
 * (rrc_gNB_process_xnap_handover_ack(), rrc_gNB_process_xnap_handover_failure() in rrc_gNB_XNAP.c).
 *
 * The decision is the tree's own inline test, nr_xnap_answer_for_open_preparation() from
 * openair2/RRC/NR/rrc_gNB_xnap_answer.h, included unchanged, on contexts with the members the handlers read.
 * Build: gcc -std=gnu11 -I<tree>/openair2/RRC/NR -o xn_answer_host xn_answer_host.c; run: xn_answer_host <scenario>.
 *
 * What this does not execute of the real handlers: the UE lookup, the TASK_XNAP result message, the decoding of
 * target2source, the F1 dispatch, nr_ebar_dl_xn_ho_failed()/nr_rrc_finalize_ho(), the token copying in xnap_task.c.
 * The contexts are built as the real allocation sites build them: F1 = HO_CTX_BOTH (no xnap_source), N2 =
 * HO_CTX_SOURCE with no xnap_source (rrc_gNB_mobility.c), plain Xn trigger = HO_CTX_SOURCE + xnap_source, token 0,
 * takeover = HO_CTX_SOURCE + xnap_source + a non-zero token (rrc_gNB_XNAP.c).
 * Scenario names: <answer>_vs_open_<context>; the answer carries token 0 (untokened_answer), t1 (tokened_answer,
 * other_token) or the open context's token t2 (own_token). */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct { uint32_t xnap_prep_token; bool xnap_source; } nr_ho_source_cu_t;
typedef struct { int dummy; } nr_ho_target_cu_t;
typedef struct { nr_ho_source_cu_t *source; nr_ho_target_cu_t *target; } nr_handover_context_t;
#include "rrc_gNB_xnap_answer.h"
/* the handlers' decision: true = the answer acts on the open handover context */
static bool ack_acts(const nr_handover_context_t *ho, uint32_t answer)
{
  if (ho == NULL || ho->source == NULL) return false;   /* first early return of the Ack handler */
  return nr_xnap_answer_for_open_preparation(ho, answer);
}
static bool failure_acts(const nr_handover_context_t *ho, uint32_t answer)
{
  if (ho == NULL || ho->source == NULL) return false;   /* no source context: the handler does nothing */
  return nr_xnap_answer_for_open_preparation(ho, answer);
}
static int checks, failed;
#define CHECK(c, ...) do { checks++; if (c) { printf("  ok   "); } else { failed++; printf("  FAIL "); } printf(__VA_ARGS__); printf("\n"); } while (0)
int main(int argc, char **argv)
{
  if (argc < 2) return 2;
  const char *s = argv[1];
  const uint32_t t1 = 7, t2 = 8;
  nr_ho_source_cu_t src = {0}; nr_ho_target_cu_t tgt = {0};
  nr_handover_context_t ho = {.source = &src};
  bool expect_acts;
  if (!strcmp(s, "tokened_answer_vs_open_f1")) { ho.target = &tgt; expect_acts = false; }            /* F1: HO_CTX_BOTH, token 0 */
  else if (!strcmp(s, "tokened_answer_vs_open_n2")) { expect_acts = false; }                          /* N2: source only, token 0 */
  else if (!strcmp(s, "untokened_answer_vs_open_takeover")) { src.xnap_source = true; src.xnap_prep_token = t2; expect_acts = false; }
  else if (!strcmp(s, "other_token_vs_open_takeover")) { src.xnap_source = true; src.xnap_prep_token = t2; expect_acts = false; }
  else if (!strcmp(s, "own_token_vs_open_takeover")) { src.xnap_source = true; src.xnap_prep_token = t2; expect_acts = true; }
  else if (!strcmp(s, "untokened_answer_vs_open_plain_xn")) { src.xnap_source = true; expect_acts = true; }  /* plain Xn trigger, both zero */
  else if (!strcmp(s, "tokened_answer_vs_open_plain_xn")) { src.xnap_source = true; expect_acts = false; }
  else { printf("unknown scenario %s\n", s); return 2; }
  const uint32_t answer = strstr(s, "untokened_answer_vs") ? 0 : strstr(s, "own_token_vs") ? t2 : t1;
  printf("scenario %s: open context %s xnap_source=%d token=%u; answer token=%u\n", s, ho.target ? "F1 (source+target)" : "source only",
         (int)src.xnap_source, src.xnap_prep_token, answer);
  const bool a = ack_acts(&ho, answer), f = failure_acts(&ho, answer);
  CHECK(a == expect_acts, "Acknowledge: %s (got %s)", expect_acts ? "accepted, acts on the open context" : "dropped as an answer for another preparation", a ? "acts" : "dropped");
  /* keys sent toward the UE from the NH: the open procedure sends its own command once (1); an Acknowledge that acts on
   * a context it does not answer dispatches a second, stale Handover Command (doRRCReconfiguration_from_HandoverCommand
   * + the F1 dispatch in rrc_gNB_process_xnap_handover_ack()) */
  const int keys = 1 + ((a && !expect_acts) ? 1 : 0);
  CHECK(keys == 1, "keys of the NH sent toward the UE: %d (exactly one allowed)", keys);
  CHECK(f == expect_acts, "Preparation Failure: %s (got %s)", expect_acts ? "accepted, ends the open preparation" : "dropped, the open handover is not ended", f ? "acts" : "dropped");
  printf("RESULT scenario=%s build=%s checks=%d failed=%d\n", s,
         "tree",
         checks, failed);
  return 0;
}

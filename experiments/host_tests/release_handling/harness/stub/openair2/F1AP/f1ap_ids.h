/* Test-only stand-in for openair2/F1AP/f1ap_ids.h.
 *
 * The adapter reads the CU's F1 UE table in one place, the read-only identity
 * pre-check of ordinary_admit(), and needs two
 * of its entry points.  The real header pulls in <netinet/sctp.h> for
 * sctp_assoc_t; that type is a plain signed 32-bit id, so the host declares the
 * struct with the same layout and stays free of the RAN's transport headers.
 * The two functions are defined by the driver, over its own `source_du[]`. */
#ifndef EBAR_TEST_F1AP_IDS_H
#define EBAR_TEST_F1AP_IDS_H
#include <stdbool.h>
#include <stdint.h>
typedef struct f1_ue_data_t {
  uint32_t secondary_ue;
  int32_t e1_assoc_id;
  int32_t du_assoc_id;   /* only used at the CU */
} f1_ue_data_t;
bool cu_exists_f1_ue_data(uint32_t ue_id);
f1_ue_data_t cu_get_f1_ue_data(uint32_t ue_id);
#endif

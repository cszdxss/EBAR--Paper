/* Test-only stand-in: the adapter includes it but uses nothing from it. */
#ifndef EBAR_TEST_MOBILITY_H
#define EBAR_TEST_MOBILITY_H
#include "nr_rrc_defs.h"
bool nr_rrc_f1_activation_cells(gNB_RRC_INST *, const gNB_RRC_UE_t *, nr_rrc_cell_container_t **, nr_rrc_cell_container_t **);
bool nr_rrc_f1_route_valid(gNB_RRC_INST *, const gNB_RRC_UE_t *, const nr_rrc_cell_container_t *, const nr_rrc_cell_container_t *);
void nr_rrc_trigger_f1_ho(gNB_RRC_INST *, gNB_RRC_UE_t *, const nr_rrc_cell_container_t *, const nr_rrc_cell_container_t *);
#endif

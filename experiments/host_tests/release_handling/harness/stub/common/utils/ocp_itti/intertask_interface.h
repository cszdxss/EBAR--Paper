/* Test-only stand-in: only timer_setup() is called. */
#ifndef EBAR_TEST_ITTI_H
#define EBAR_TEST_ITTI_H
#include <stdint.h>
#define TASK_RRC_GNB 1
typedef enum { TIMER_PERIODIC = 0, TIMER_ONE_SHOT } timer_type_t;
int timer_setup(uint32_t, uint32_t, int, int, timer_type_t, void *, long *);
#endif

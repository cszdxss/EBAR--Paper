/* Test-only stand-in: every LOG_* line is captured by the driver so the tests
 * can assert on the ledger text the CU prints. */
#ifndef EBAR_TEST_LOG_H
#define EBAR_TEST_LOG_H
#include <stdio.h>
#define NR_RRC 0
void ebar_test_log(const char *fmt, ...);
#define LOG_A(c, ...) ebar_test_log(__VA_ARGS__)
#define LOG_E(c, ...) ebar_test_log(__VA_ARGS__)
#define LOG_W(c, ...) ebar_test_log(__VA_ARGS__)
#define LOG_I(c, ...) ebar_test_log(__VA_ARGS__)
#define LOG_D(c, ...) ebar_test_log(__VA_ARGS__)
#endif

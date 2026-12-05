/* Adapter table census for one EBAR_DL_MAX / EBAR_DL_ORD_MAX build.
 * Includes the tree's adapter test host (which #includes nr_ebar_f1_lifecycle.c and
 * nr_ebar_deadline_oai.c verbatim against the stub headers), renames its main, and
 * prints the byte size of every static table the adapter keeps.  Nothing is executed
 * from the adapter itself. */
#define main archived_adapter_main
#include "test_nr_ebar_deadline_oai.c"
#undef main
int main(void)
{
  printf("{\"kind\":\"adapter_sizes\",\"N\":%d,\"ord_max\":%d,"
         "\"EBAR_F1_LIVE_MAX\":%d,\"EBAR_F1_IDENTITIES_MAX\":%d,\"EBAR_F1_ASSOC_MAX\":%d,"
         "\"sizeof_binding\":%zu,\"binds_bytes\":%zu,"
         "\"sizeof_ord_binding\":%zu,\"ord_binds_bytes\":%zu,"
         "\"sizeof_ord_pair_tomb\":%zu,\"ord_tombs_bytes\":%zu,"
         "\"sizeof_f1_live\":%zu,\"f1_lives_bytes\":%zu,\"f1_associations_bytes\":%zu,"
         "\"cell_bytes\":%zu}\n",
         EBAR_DL_MAX,EBAR_DL_ORD_MAX,
         (int)EBAR_F1_LIVE_MAX,(int)EBAR_F1_IDENTITIES_MAX,(int)EBAR_F1_ASSOC_MAX,
         sizeof(binding),sizeof(binds),
         sizeof(ord_binding),sizeof(ord_binds),
         sizeof(ord_pair_tomb),sizeof(ord_tombs),
         sizeof(ebar_f1_live),sizeof(lives),sizeof(associations),
         sizeof(cell));
  return 0;
}

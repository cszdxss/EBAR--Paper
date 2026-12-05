/* Does -DEBAR_DL_MAX=... / -DEBAR_DL_ORD_MAX=... on the command line take effect
 * against the UNMODIFIED header?  Compiled by run_scalability.sh with those -D flags. */
#include <stdio.h>
#include "nr_ebar_deadline.h"
int main(void)
{
  printf("{\"kind\":\"define_probe\",\"EBAR_DL_MAX\":%d,\"EBAR_DL_ORD_MAX\":%d,\"EBAR_DL_CLAIM_MAX\":%d,\"sizeof_cell\":%zu}\n",
         EBAR_DL_MAX,EBAR_DL_ORD_MAX,EBAR_DL_CLAIM_MAX,sizeof(ebar_dl_cell));
  return 0;
}

"""Writes host_xn.c: the release-handling host.c with models of the RRC functions that the Xn takeover calls (the
RRC files are not compiled on the host).  The models replace the stub of
rrc_gNB_xnap_release_source_after_obligation_failure(); scen_xn_takeover.c is built against host_xn.c.

usage: python3 add_xn_hooks.py host.c host_xn.c"""
import sys
src, out = sys.argv[1], sys.argv[2]
t = open(src).read()
old = 'bool rrc_gNB_xnap_release_source_after_obligation_failure(gNB_RRC_INST *r, gNB_RRC_UE_t *u, const char *s) { (void)r; (void)u; (void)s; return false; }'
assert old in t, 'release stub not found'
new = r'''/* ---- models of the Xn takeover hooks: release toward the previous source, NH restore and forget, Handover Cancel ---- */
void ebar_test_log(const char *fmt, ...);
static int n_src_release, n_release_now, n_cancel; static bool hx_snap;
bool rrc_gNB_xnap_release_source_after_obligation_failure(gNB_RRC_INST *r, gNB_RRC_UE_t *u, const char *s)
{ (void)r; n_src_release++; ebar_test_log("HOST XN UE_CONTEXT_RELEASE -> previous source (self-message) cu_ue=%u reason=%s\n", u->rrc_ue_id, s); return true; }
int get_ssb_arfcn(const struct nr_rrc_cell_container_t *c) { (void)c; return 620000; }
bool nr_rrc_ebar_h1_xn_restore_fresh_nh(gNB_RRC_UE_t *u)
{ if (!hx_snap) return false; hx_snap = false; u->test_path_switch.phase = NR_TEST_PATH_SWITCH_ACKED_PENDING; ebar_test_log("HOST FRESH_NH_RESTORED cu_ue=%u\n", u->rrc_ue_id); return true; }
void nr_rrc_ebar_h1_xn_forget_fresh_nh(const gNB_RRC_UE_t *u) { (void)u; hx_snap = false; }
bool nr_rrc_ebar_xn_cancel_preparation(gNB_RRC_INST *r, gNB_RRC_UE_t *u, bool fin)
{ (void)r; n_cancel++; ebar_test_log("HOST XN HANDOVER_CANCEL -> target cu_ue=%u finalize=%d\n", u->rrc_ue_id, (int)fin); if (fin) u->ho_context = NULL; return true; }
bool rrc_gNB_xnap_release_source_now(gNB_RRC_INST *r, gNB_RRC_UE_t *u, const char *why)
{ (void)r; n_release_now++; ebar_test_log("HOST XN UE_CONTEXT_RELEASE -> previous source (now) cu_ue=%u reason=%s\n", u->rrc_ue_id, why); return true; }'''
t = t.replace(old, new)
open(out, 'w').write(t)
print('host_xn.c written')

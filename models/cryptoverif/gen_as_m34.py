# Writes the m = 3 and m = 4 versions of keysec_as, keysec_as_unused, ctrl_as_kstar and
# ctrl_as_nodist from the m = 2 files. Only the chain in Ostart changes, and a note on the chain is
# put in front of the header comment.
#   python3 gen_as_m34.py [SRC_DIR [OUT_DIR]]
# SRC_DIR holds the m = 2 files and defaults to the directory of this script; OUT_DIR receives the
# new files and defaults to SRC_DIR.
import pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
PKG = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else PKG

OLD = (
    "    nh_1: key <- kdf(k_amf, in_nh(k_gnb0));\n"
    "    nh_prev: key <- kdf(k_amf, in_nh(nh_1));\n"
    "    k_target: key <- kdf(nh_prev, in_star(pci_T, arfcn_T));\n"
    "    return(k_gnb0, nh_1, nh_prev, k_target);\n"
)
NEW = {
    3: (
        "    nh_1: key <- kdf(k_amf, in_nh(k_gnb0));\n"
        "    nh_2: key <- kdf(k_amf, in_nh(nh_1));\n"
        "    nh_prev: key <- kdf(k_amf, in_nh(nh_2));          (* NH_3 *)\n"
        "    k_target: key <- kdf(nh_prev, in_star(pci_T, arfcn_T));\n"
        "    return(k_gnb0, nh_1, nh_2, nh_prev, k_target);\n"
    ),
    4: (
        "    nh_1: key <- kdf(k_amf, in_nh(k_gnb0));\n"
        "    nh_2: key <- kdf(k_amf, in_nh(nh_1));\n"
        "    nh_3: key <- kdf(k_amf, in_nh(nh_2));\n"
        "    nh_prev: key <- kdf(k_amf, in_nh(nh_3));          (* NH_4 *)\n"
        "    k_target: key <- kdf(nh_prev, in_star(pci_T, arfcn_T));\n"
        "    return(k_gnb0, nh_1, nh_2, nh_3, nh_prev, k_target);\n"
    ),
}
CHAIN = {
    3: ("keysec_chain_m3.ocv",
        "K_gNB0 -> NH_1 -> NH_2 -> NH_prev = NH_3 -> NH_fresh = NH_4",
        "K_gNB0, NH_1, NH_2, NH_prev = NH_3 and K_target = KDF(NH_3, PCI_T, ARFCN_T)"),
    4: ("keysec_chain_m4.ocv",
        "K_gNB0 -> NH_1 -> NH_2 -> NH_3 -> NH_prev = NH_4 -> NH_fresh = NH_5",
        "K_gNB0, NH_1, NH_2, NH_3, NH_prev = NH_4 and K_target = KDF(NH_4, PCI_T, ARFCN_T)"),
}

for base in ["keysec_as", "keysec_as_unused", "ctrl_as_kstar", "ctrl_as_nodist"]:
    src = (PKG / (base + ".ocv")).read_text(encoding="utf-8")
    assert src.count(OLD) == 1, base
    assert src.startswith("(* "), base
    for m in (3, 4):
        chainfile, chain, adv = CHAIN[m]
        note = (
            "(* [m = %d version of %s.ocv]\n"
            "   Identical to %s.ocv except for the chain, which is the m = %d chain of %s\n"
            "   instead of the m = 2 chain of keysec_chain.ocv:\n"
            "     %s,  all under the same K_AMF,\n"
            "   and the adversary receives %s.\n\n   "
        ) % (m, base, base, m, chainfile, chain, adv)
        out = note + src[3:].replace(OLD, NEW[m])
        name = "%s_m%d.ocv" % (base, m)
        (OUT / name).write_text(out, encoding="utf-8", newline="\n")
        print("wrote", name)

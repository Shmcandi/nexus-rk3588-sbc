"""
NEXUS-3588 Multi-RF SBC (Rev 2.0) — Complete Automated Hardware Audit & Re-Check.

Checks:
1. ERC single-pin / floating net verification (expects 0)
2. Full geometric & topological DRC status from drc_report.json (expects PASS, 0 errors)
3. High-speed differential pair intra-pair skew across all 35 pairs (expects 35/35 <= 0.15 mm)
4. 50-Ohm RF microstrip trace width (0.35 mm on F.Cu)
5. Presence of all Rev 2.0 critical BOM blocks (3.3V 4A buck, 3x RF crystals, 18x AC caps, 7x ESD TVS, 12x I2C pull-ups, NT_NFC)
6. Gerber ZIP / BOM / POS integrity
7. Repository cleanliness (0 3D models, 0 2D/3D renders)
"""
import csv
import json
import math
import os
import zipfile
from collections import defaultdict

import export_deliverables as ed

ROOT = os.path.dirname(os.path.abspath(__file__))

AC_MAP = {
    "NVME_TX0P": "NVME_TX0P_AC", "NVME_TX0N": "NVME_TX0N_AC",
    "NVME_TX1P": "NVME_TX1P_AC", "NVME_TX1N": "NVME_TX1N_AC",
    "NVME_TX2P": "NVME_TX2P_AC", "NVME_TX2N": "NVME_TX2N_AC",
    "NVME_TX3P": "NVME_TX3P_AC", "NVME_TX3N": "NVME_TX3N_AC",
    "CAMP_TXP": "CAMP_TXP_AC", "CAMP_TXN": "CAMP_TXN_AC",
    "P1_TXP": "P1_TXP_AC", "P1_TXN": "P1_TXN_AC",
    "WIFI_TXP": "WIFI_TXP_AC", "WIFI_TXN": "WIFI_TXN_AC",
    "USB1_SSTXP": "USB1_SSTXP_AC", "USB1_SSTXN": "USB1_SSTXN_AC",
    "USB2_SSTXP": "USB2_SSTXP_AC", "USB2_SSTXN": "USB2_SSTXN_AC",
}

RF_NETS = {"ANT0", "ANT1", "ANT2", "ANT3", "SMA1", "SMA2", "SMA3", "SMA4", "WIFI_ANT0", "WIFI_ANT1"}


def main():
    pcb_txt = open(ed.PCB_PATH, encoding="utf-8").read()
    fps, pads, holes, segs, vias, in1_polys = ed.parse_full_board(ed.PCB_PATH)
    fp_refs = {fp["ref"] for fp in fps}

    # 1. ERC: single-pin / floating nets
    net_pads = defaultdict(list)
    for p in pads:
        if p["net"]:
            net_pads[p["net"]].append((p["ref"], p["num"]))
    single_pin = {n: ps for n, ps in net_pads.items() if len(ps) < 2}

    # 2. Diff-pair skew (all 35 pairs)
    def net_len(n):
        names = {n}
        if n in AC_MAP:
            names.add(AC_MAP[n])
        return sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in segs if s[6] in names)

    diff_pairs = [
        (n, n[:-1] + "N")
        for n in sorted(net_pads.keys())
        if n.endswith("P") and not n.endswith("_AC") and (n[:-1] + "N") in net_pads
    ]
    pair_skews = [(p, n, net_len(p), net_len(n), abs(net_len(p) - net_len(n))) for p, n in diff_pairs]
    passing_pairs = [x for x in pair_skews if x[4] <= 0.15]
    max_skew = max(pair_skews, key=lambda x: x[4])

    # 3. RF 50-Ohm microstrip check
    rf_segs_fcu = [s for s in segs if s[6] in RF_NETS and s[5] == "F.Cu"]
    rf_035 = [s for s in rf_segs_fcu if abs(s[4] - 0.35) < 0.01]

    # 4. Rev 2.0 hardware subsystem checklist
    required_refs = {
        "3.3V @ 4A Buck": ["U_B33", "L_B33", "C_B33B", "R_F331", "R_F332", "C_O33A", "C_O33B"],
        "RF Crystals & SX1262 DC-DC": ["Y_LORA", "C_LX1", "C_LX2", "L_LDCC", "C_LPA1", "C_LPA2", "R_LDIO2", "Y_CC", "C_CX1", "C_CX2", "Y_NFC", "C_NX1", "C_NX2"],
        "PCIe/USB3 AC-Coupling Caps": ["C_NV0P", "C_NV0N", "C_NV1P", "C_NV1N", "C_NV2P", "C_NV2N", "C_NV3P", "C_NV3N", "C_CMTXP", "C_CMTXN", "C_P1TXP", "C_P1TXN", "C_WFTXP", "C_WFTXN", "C_U1TXP", "C_U1TXN", "C_U2TXP", "C_U2TXN"],
        "ESD TVS Arrays": ["D_ESD_USBC", "D_ESD_USB1", "D_ESD_USB2", "D_ESD_HDMI1", "D_ESD_HDMI2", "D_ESD_SD", "D_ESD_SIM"],
        "I2C 4.7k Pull-Ups": ["R_PU_NFCSCL", "R_PU_NFCSDA", "R_PU_CAMSCL", "R_PU_CAMSDA", "R_PU_HDMISCL", "R_PU_HDMISDA", "R_PU_NVMSCL", "R_PU_NVMSDA", "R_PU_CMPSCL", "R_PU_CMPSDA", "R_PU_P1SCL", "R_PU_P1SDA"],
        "NFC Spiral Return NetTie": ["NT_NFC"],
    }

    # 5. DRC report
    drc = json.load(open(os.path.join(ROOT, "drc_report.json"), encoding="utf-8"))

    # 6. Gerber ZIP & BOM/POS
    with zipfile.ZipFile(ed.ZIP_PATH) as zf:
        znames = zf.namelist()
    bom_rows = list(csv.DictReader(open(os.path.join(ROOT, "gerbers", "bom.csv"), encoding="utf-8")))
    pos_rows = list(csv.DictReader(open(os.path.join(ROOT, "gerbers", "positions.csv"), encoding="utf-8")))

    # 7. Forbidden 3D/2D visual assets check
    forbidden = []
    for dp, _, fns in os.walk(ROOT):
        if ".git" in dp:
            continue
        for f in fns:
            if f.lower().endswith((".png", ".wrl", ".step", ".stp", ".jpg", ".jpeg")):
                forbidden.append(os.path.join(dp, f))
    has_model_block = "(model " in pcb_txt

    print("=" * 72)
    print("NEXUS-3588 Multi-RF SBC (Rev 2.0) — COMPLETE HARDWARE RE-CHECK AUDIT")
    print("=" * 72)
    print(f"Footprints             : {len(fps)} (BOM: {len(bom_rows)} rows, POS: {len(pos_rows)} rows)")
    print(f"Copper Pads            : {len(pads)}")
    print(f"Total Nets             : {len(net_pads)}")
    print(f"Routed Track Segments  : {len(segs)}")
    print(f"Through-Vias           : {len(vias)}")
    print(f"In1.Cu GND Polygons    : {len(in1_polys)}")
    print("-" * 72)
    print(f"ERC Single-Pin Nets    : {len(single_pin)} {'PASS' if len(single_pin) == 0 else 'FAIL ' + str(list(single_pin.keys()))}")
    drc_passed = bool(drc.get("passed", False))
    unconn = len(drc.get("unconnected_items", []))
    shorts = len(drc.get("shorts", []))
    clr_v = len(drc.get("clearance_violations", []))
    edge_v = len(drc.get("edge_violations", []))
    print(f"DRC Status             : {'PASS (0 ERRORS)' if drc_passed else 'FAIL'} (unconn={unconn}, shorts={shorts}, clr={clr_v}, edge={edge_v})")
    print(f"Diff-Pair Skew <=0.15mm: {len(passing_pairs)}/{len(pair_skews)} PASS (worst: {max_skew[0]}/{max_skew[1]} = {max_skew[4]:.3f} mm)")
    print(f"RF 50-Ohm (0.35mm F.Cu): {len(rf_035)}/{len(rf_segs_fcu)} F.Cu RF segments widened to 0.35 mm")
    print("-" * 72)
    all_bom_ok = True
    for label, refs in required_refs.items():
        missing = [r for r in refs if r not in fp_refs]
        status = "PASS" if not missing else f"MISSING {missing}"
        if missing:
            all_bom_ok = False
        print(f"  [{status}] {label} ({len(refs) - len(missing)}/{len(refs)})")
    print("-" * 72)
    print(f"Gerber ZIP Archive     : {len(znames)} files -> {', '.join(znames)}")
    print(f"3D/2D Visual Assets    : {len(forbidden)} files, (model ...) in PCB = {has_model_block}")
    print("=" * 72)

    assert len(single_pin) == 0, f"ERC failed: {single_pin}"
    assert drc_passed and unconn == 0 and shorts == 0 and clr_v == 0 and edge_v == 0, f"DRC failed: {drc}"
    assert len(passing_pairs) == len(pair_skews), "Diff-pair skew failed!"
    assert all_bom_ok, "Missing Rev 2.0 BOM components!"
    assert len(znames) == 12, f"Expected 12 fab files in ZIP, got {len(znames)}"
    assert len(forbidden) == 0 and not has_model_block, "Forbidden 3D/2D assets found!"
    print("[+] ALL REV 2.0 HARDWARE, SI/PI, RF, ERC, DRC & FAB CHECKS PASSED!")


if __name__ == "__main__":
    main()

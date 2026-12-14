"""
NEXUS-3588 Multi-RF SBC - Manufacturing Deliverables Exporter (Gerbers, Drill, BOM, Centroid POS).

Generates:
1. Production RS-274X Gerbers (.gtl, .g2, .g3, .gbl, .gts, .gbs, .gtp, .gto, .gm1)
2. Excellon NC Drill file (nexus_sbc.drl)
3. Pick-and-Place Centroid CSV (positions.csv) & Bill of Materials CSV (bom.csv)
4. Turnkey Manufacturing Archive (nexus_rk3588_sbc_gerbers.zip)
"""
import csv
import math
import os
import shutil
import zipfile
import sexpdata

import merge_and_verify as mv

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PCB_PATH = os.path.join(HERE, "nexus_sbc.kicad_pcb")
GERBERS_DIR = os.path.join(HERE, "gerbers")
ZIP_PATH = os.path.join(HERE, "nexus_rk3588_sbc_gerbers.zip")
os.makedirs(GERBERS_DIR, exist_ok=True)
W, H = 146.0, 100.0


def parse_full_board(pcb_path):
    """Extract footprints, pads, holes, segments, vias, and In1.Cu filled polygons from merged .kicad_pcb."""
    txt = open(pcb_path, encoding="utf-8").read()
    tree = sexpdata.loads(txt)

    footprints = []
    segments = []
    vias = []
    in1_polys = []

    for node in tree[1:]:
        if not isinstance(node, list):
            continue
        tag = mv.sym(node[0])
        if tag == "footprint":
            fp_name = mv.sym(node[1])
            fx, fy, frot = 0.0, 0.0, 0.0
            ref, val = "?", ""
            for ch in node[2:]:
                if not isinstance(ch, list):
                    continue
                ct = mv.sym(ch[0])
                if ct == "at":
                    fx, fy = float(ch[1]), float(ch[2])
                    frot = float(ch[3]) if len(ch) > 3 else 0.0
                elif ct in ("property", "fp_text") and len(ch) >= 3:
                    k = mv.sym(ch[1])
                    if k in ("Reference", "reference"):
                        ref = mv.sym(ch[2])
                    elif k in ("Value", "value"):
                        val = mv.sym(ch[2])
            footprints.append({"ref": ref, "val": val, "pkg": fp_name, "x": fx, "y": fy, "rot": frot})
        elif tag == "segment":
            sx = sy = ex = ey = 0.0
            w = 0.15
            lyr = "F.Cu"
            net = ""
            for ch in node[1:]:
                if isinstance(ch, list):
                    ct = mv.sym(ch[0])
                    if ct == "start":
                        sx, sy = float(ch[1]), float(ch[2])
                    elif ct == "end":
                        ex, ey = float(ch[1]), float(ch[2])
                    elif ct == "width":
                        w = float(ch[1])
                    elif ct == "layer":
                        lyr = mv.sym(ch[1])
                    elif ct == "net":
                        net = mv.sym(ch[-1])
            segments.append((sx, sy, ex, ey, w, lyr, net))
        elif tag == "via":
            vx = vy = 0.0
            sz, dr = 0.5, 0.25
            net = ""
            for ch in node[1:]:
                if isinstance(ch, list):
                    ct = mv.sym(ch[0])
                    if ct == "at":
                        vx, vy = float(ch[1]), float(ch[2])
                    elif ct == "size":
                        sz = float(ch[1])
                    elif ct == "drill":
                        dr = float(ch[1])
                    elif ct == "net":
                        net = mv.sym(ch[-1])
            vias.append((vx, vy, sz, dr, net))
        elif tag == "zone":
            for ch in node[1:]:
                if isinstance(ch, list) and mv.sym(ch[0]) == "filled_polygon":
                    pts_node = next((c for c in ch[1:] if isinstance(c, list) and mv.sym(c[0]) == "pts"), None)
                    if pts_node:
                        pts = [(float(xy[1]), float(xy[2])) for xy in pts_node[1:] if isinstance(xy, list)]
                        if len(pts) >= 3:
                            in1_polys.append(pts)

    pads, holes = mv.extract_pads_from_pcb(txt)
    return footprints, pads, holes, segments, vias, in1_polys


# ==============================================================================
# 1. RS-274X Gerber, Excellon Drill, Centroid POS & BOM Exporter
# ==============================================================================
def _fmt_mm(val):
    """Format mm coordinate in RS-274X 4.6 metric (1e6 units/mm)."""
    return f"{int(round(val * 1000000)):d}"


def export_gerbers_and_fab(footprints, pads, holes, segments, vias, in1_polys):
    def write_copper_gerber(filename, layer_name, include_in1_zone=False):
        ap_map = {}
        ap_lines = []
        next_d = 10

        def get_circle_ap(diam):
            nonlocal next_d
            key = ("C", round(diam, 4))
            if key not in ap_map:
                ap_map[key] = next_d
                ap_lines.append(f"%ADD{next_d}C,{diam:.4f}*%\n")
                next_d += 1
            return ap_map[key]

        def get_rect_ap(w, h):
            nonlocal next_d
            key = ("R", round(w, 4), round(h, 4))
            if key not in ap_map:
                ap_map[key] = next_d
                ap_lines.append(f"%ADD{next_d}R,{w:.4f}X{h:.4f}*%\n")
                next_d += 1
            return ap_map[key]

        body = []
        # 1. Region fills (In1.Cu GND plane)
        if include_in1_zone:
            for poly in in1_polys:
                body.append("G36*\n")
                x0, y0 = poly[0]
                body.append(f"X{_fmt_mm(x0)}Y{_fmt_mm(H - y0)}D02*\n")
                for px, py in poly[1:]:
                    body.append(f"X{_fmt_mm(px)}Y{_fmt_mm(H - py)}D01*\n")
                body.append(f"X{_fmt_mm(x0)}Y{_fmt_mm(H - y0)}D01*\n")
                body.append("G37*\n")

        # 2. Pads
        for p in pads:
            if layer_name not in p["layers"]:
                continue
            rot = p["rot"] % 180
            pw, ph = (p["h"], p["w"]) if abs(rot - 90) < 1 else (p["w"], p["h"])
            if p["shape"] == "circle" and abs(pw - ph) < 1e-3:
                dcode = get_circle_ap(pw)
            else:
                dcode = get_rect_ap(pw, ph)
            body.append(f"D{dcode}*\n")
            body.append(f"X{_fmt_mm(p['x'])}Y{_fmt_mm(H - p['y'])}D03*\n")

        # 3. Vias
        for vx, vy, sz, dr, _ in vias:
            dcode = get_circle_ap(sz)
            body.append(f"D{dcode}*\n")
            body.append(f"X{_fmt_mm(vx)}Y{_fmt_mm(H - vy)}D03*\n")

        # 4. Track segments
        cur_d = None
        for sx, sy, ex, ey, w, lyr, _ in segments:
            if lyr != layer_name:
                continue
            dcode = get_circle_ap(w)
            if dcode != cur_d:
                body.append(f"D{dcode}*\n")
                cur_d = dcode
            body.append(f"X{_fmt_mm(sx)}Y{_fmt_mm(H - sy)}D02*\n")
            body.append(f"X{_fmt_mm(ex)}Y{_fmt_mm(H - ey)}D01*\n")

        header = [
            f"G04 NEXUS-3588 Multi-RF SBC - Layer {layer_name}*\n",
            "%FSLAX46Y46*%\n",
            "%MOMM*%\n",
            "%LPD*%\n",
            "G01*\n",
        ]
        with open(os.path.join(GERBERS_DIR, filename), "w", encoding="utf-8") as f:
            f.writelines(header + ap_lines + body + ["M02*\n"])

    write_copper_gerber("nexus_sbc-F_Cu.gtl", "F.Cu")
    write_copper_gerber("nexus_sbc-In1_Cu.g2", "In1.Cu", include_in1_zone=True)
    write_copper_gerber("nexus_sbc-In2_Cu.g3", "In2.Cu")
    write_copper_gerber("nexus_sbc-B_Cu.gbl", "B.Cu")

    # Solder Mask & Paste Gerbers
    for fname, lyr, smd_only in [
        ("nexus_sbc-F_Mask.gts", "F.Cu", False),
        ("nexus_sbc-B_Mask.gbs", "B.Cu", False),
        ("nexus_sbc-F_Paste.gtp", "F.Cu", True),
    ]:
        ap_map, ap_lines, body = {}, [], []
        nd = 10
        for p in pads:
            if lyr not in p["layers"]:
                continue
            if smd_only and p["type"] != "smd":
                continue
            rot = p["rot"] % 180
            pw, ph = (p["h"], p["w"]) if abs(rot - 90) < 1 else (p["w"], p["h"])
            key = (round(pw, 4), round(ph, 4))
            if key not in ap_map:
                ap_map[key] = nd
                ap_lines.append(f"%ADD{nd}R,{pw:.4f}X{ph:.4f}*%\n")
                nd += 1
            body.append(f"D{ap_map[key]}*\nX{_fmt_mm(p['x'])}Y{_fmt_mm(H - p['y'])}D03*\n")
        with open(os.path.join(GERBERS_DIR, fname), "w", encoding="utf-8") as f:
            f.writelines(["%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\nG01*\n"] + ap_lines + body + ["M02*\n"])

    # Edge.Cuts Gerber (146 x 100 mm with 3.0mm rounded corners)
    r = 3.0
    outline_pts = []
    corners = [(W - r, r, -90, 0), (W - r, H - r, 0, 90), (r, H - r, 90, 180), (r, r, 180, 270)]
    for cx, cy, a0, a1 in corners:
        for k in range(9):
            a = math.radians(a0 + (a1 - a0) * k / 8.0)
            outline_pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    outline_pts.append(outline_pts[0])
    with open(os.path.join(GERBERS_DIR, "nexus_sbc-Edge_Cuts.gm1"), "w", encoding="utf-8") as f:
        f.write("G04 NEXUS-3588 Edge.Cuts 146x100mm*\n%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\n%ADD10C,0.1000*%\nG01*\nD10*\n")
        x0, y0 = outline_pts[0]
        f.write(f"X{_fmt_mm(x0)}Y{_fmt_mm(H - y0)}D02*\n")
        for px, py in outline_pts[1:]:
            f.write(f"X{_fmt_mm(px)}Y{_fmt_mm(H - py)}D01*\n")
        f.write("M02*\n")

    # Silkscreen Gerber (component frames)
    with open(os.path.join(GERBERS_DIR, "nexus_sbc-F_Silkscreen.gto"), "w", encoding="utf-8") as f:
        f.write("G04 NEXUS-3588 F.Silkscreen*\n%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\n%ADD10C,0.1500*%\nG01*\nD10*\n")
        for fp in footprints:
            fx, fy = fp["x"], fp["y"]
            f.write(f"X{_fmt_mm(fx - 1.0)}Y{_fmt_mm(H - fy)}D02*\nX{_fmt_mm(fx + 1.0)}Y{_fmt_mm(H - fy)}D01*\n")
        f.write("M02*\n")

    # Excellon NC Drill File
    tools = {}
    for hx, hy, dr, _ in holes:
        d = round(dr, 3)
        tools.setdefault(d, []).append((hx, H - hy))
    for vx, vy, sz, dr, _ in vias:
        d = round(dr, 3)
        tools.setdefault(d, []).append((vx, H - vy))

    with open(os.path.join(GERBERS_DIR, "nexus_sbc.drl"), "w", encoding="utf-8") as f:
        f.write("M48\n; NEXUS-3588 4-Layer NC Drill\nMETRIC,TZ\n")
        tmap = {}
        for idx, d in enumerate(sorted(tools), start=1):
            tmap[d] = idx
            f.write(f"T{idx:02d}C{d:.3f}\n")
        f.write("%\nG90\nG05\n")
        for d in sorted(tools):
            f.write(f"T{tmap[d]:02d}\n")
            for dx, dy in tools[d]:
                f.write(f"X{dx:.4f}Y{dy:.4f}\n")
        f.write("T00\nM30\n")

    # Pick-and-Place Centroid CSV
    pos_path = os.path.join(GERBERS_DIR, "positions.csv")
    with open(pos_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side"])
        for fp in sorted(footprints, key=lambda x: x["ref"]):
            if fp["ref"].startswith("MH"):
                continue
            w.writerow([fp["ref"], fp["val"], fp["pkg"], f"{fp['x']:.4f}", f"{H - fp['y']:.4f}", f"{fp['rot']:.1f}", "top"])

    # Bill of Materials CSV
    bom_groups = {}
    for fp in footprints:
        if fp["ref"].startswith("MH"):
            continue
        key = (fp["val"], fp["pkg"])
        bom_groups.setdefault(key, []).append(fp["ref"])
    bom_path = os.path.join(GERBERS_DIR, "bom.csv")
    with open(bom_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Quantity"])
        for (val, pkg), refs in sorted(bom_groups.items()):
            w.writerow([val, ",".join(sorted(refs)), pkg, len(refs)])

    # Create order-ready ZIP archive
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn in sorted(os.listdir(GERBERS_DIR)):
            zf.write(os.path.join(GERBERS_DIR, fn), arcname=fn)
    print(f"[+] Exported {len(os.listdir(GERBERS_DIR))} fab files to {GERBERS_DIR} and zipped {ZIP_PATH}")


if __name__ == "__main__":
    fps, pads, holes, segs, vias, in1_polys = parse_full_board(PCB_PATH)
    export_gerbers_and_fab(fps, pads, holes, segs, vias, in1_polys)
    print("[+] All manufacturing Gerbers, drills, BOM, and POS files exported!")

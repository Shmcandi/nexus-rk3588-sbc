"""
Obstacle-aware 2-layer (F.Cu + B.Cu) A* neck-down router for fine-pitch power pads
(VBUS, V5, V3P3) that 0.60mm Freerouting power rules could not enter directly.
"""
import heapq
import math
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree


def route_missing_power_nets(segments, vias, pads, holes, pad_polygon_fn, W=146.0, H=100.0):
    # Rip up the 3 tight F.Cu segments (BST5, LORA_DIO1 local stub, LORA_VREG) that boxed in
    # U_B5.8 and U_LORA.10, route VBUS/V5/V3P3 first, then cleanly re-route BST5/LORA_DIO1/LORA_VREG
    # using the same 4-layer DRC-clean A* router!
    adjusted_segments = []
    for seg in segments:
        x0, y0, x1, y1, w, lyr, net = seg
        if net == "BST5" and lyr == "F.Cu" and abs(x0 - 22.4165) < 0.02 and abs(x1 - 24.225) < 0.02:
            continue
        if net == "LORA_DIO1" and lyr == "F.Cu" and x0 > 100.0:
            continue
        if net == "LORA_VREG" and lyr == "F.Cu":
            continue
        adjusted_segments.append(seg)
    segments = adjusted_segments

    CU_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
    ROUTE_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
    CLR = 0.132       # >= 0.12mm DRC threshold, fits cleanly out of 0.50mm pitch QFN/FFC pads
    TW_F = 0.15       # 0.15mm neck-down width on F.Cu (matches Default netclass)
    TW_B = 0.22       # 0.22mm width on inner/bottom routing layers
    VIA_SZ = 0.45
    VIA_DR = 0.20

    added_segs = []
    added_vias = []

    for target_net in ("VBUS", "V5", "V3P3", "BST5", "LORA_DIO1", "LORA_VREG"):
        while True:
            # Build obstacle spatial indices per layer for all OTHER nets
            obs_layer = {lyr: [] for lyr in ROUTE_LAYERS}
            obs_all_via = []  # anything on ANY layer that blocks a through-via!

            for p in pads:
                if p["net"] == target_net:
                    continue
                pg = pad_polygon_fn(p)
                for lyr in ROUTE_LAYERS:
                    if lyr in p["layers"]:
                        obs_layer[lyr].append(pg)
                obs_all_via.append(pg)
            for hx, hy, dr, hnet in holes:
                if hnet != target_net:
                    obs_all_via.append(Point(hx, hy).buffer(dr / 2.0 + 0.05, quad_segs=8))

            for x0, y0, x1, y1, w, lyr, net in segments + added_segs:
                if net == target_net:
                    continue
                lg = LineString([(x0, y0), (x1, y1)]).buffer(w / 2.0, quad_segs=6)
                if lyr in ROUTE_LAYERS:
                    obs_layer[lyr].append(lg)
                obs_all_via.append(lg)

            for vx, vy, sz, dr, net in vias + added_vias:
                if net == target_net:
                    continue
                vg = Point(vx, vy).buffer(sz / 2.0, quad_segs=8)
                for lyr in ROUTE_LAYERS:
                    obs_layer[lyr].append(vg)
                obs_all_via.append(vg)

            trees = {lyr: STRtree(obs_layer[lyr]) for lyr in ROUTE_LAYERS}
            tree_v = STRtree(obs_all_via)

            def seg_clear(lyr, x0, y0, x1, y1):
                if not (0.4 <= x0 <= W - 0.4 and 0.4 <= y0 <= H - 0.4 and 0.4 <= x1 <= W - 0.4 and 0.4 <= y1 <= H - 0.4):
                    return False
                tw = TW_F if lyr == "F.Cu" else TW_B
                g = LineString([(x0, y0), (x1, y1)]).buffer(tw / 2.0 + CLR, quad_segs=4)
                tr = trees[lyr]
                arr = obs_layer[lyr]
                for idx in tr.query(g):
                    if g.intersects(arr[int(idx)]):
                        return False
                return True

            def via_clear(x, y):
                if not (0.6 <= x <= W - 0.6 and 0.6 <= y <= H - 0.6):
                    return False
                # Also keep NFC keepout clean of power vias if inside spiral
                if 118.0 <= x <= 137.0 and 84.0 <= y <= 98.0:
                    return False
                g = Point(x, y).buffer(VIA_SZ / 2.0 + CLR, quad_segs=6)
                for idx in tree_v.query(g):
                    if g.intersects(obs_all_via[int(idx)]):
                        return False
                return True

            # Compute current connected components of target_net
            net_pads = [p for p in pads if p["net"] == target_net]
            net_segs = [s for s in segments + added_segs if s[6] == target_net]
            net_vias = [v for v in vias + added_vias if v[4] == target_net]

            nodes = []  # (layers_set, geom, anchor_xy_layer_list)
            for p in net_pads:
                lyrs = set(p["layers"])
                anc = [(p["x"], p["y"], l) for l in ROUTE_LAYERS if l in lyrs]
                nodes.append((lyrs, pad_polygon_fn(p).buffer(0.015), anc))
            for x0, y0, x1, y1, w, lyr, _ in net_segs:
                anc = []
                if lyr in ROUTE_LAYERS:
                    anc = [(x0, y0, lyr), (x1, y1, lyr), (round((x0 + x1) / 2.0, 4), round((y0 + y1) / 2.0, 4), lyr)]
                nodes.append(({lyr}, LineString([(x0, y0), (x1, y1)]).buffer(max(w / 2.0, 0.05) + 0.015), anc))
            for vx, vy, sz, dr, _ in net_vias:
                anc = [(vx, vy, l) for l in ROUTE_LAYERS]
                nodes.append((set(CU_LAYERS), Point(vx, vy).buffer(sz / 2.0 + 0.015), anc))

            parent = list(range(len(nodes)))

            def find(a):
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a

            ntree = STRtree([n[1] for n in nodes])
            for i in range(len(nodes)):
                for j in ntree.query(nodes[i][1]):
                    j = int(j)
                    if j > i and (nodes[i][0] & nodes[j][0]) and nodes[i][1].intersects(nodes[j][1]):
                        ra, rb = find(i), find(j)
                        if ra != rb:
                            parent[ra] = rb

            comp_anchors = {}
            pad_comps = set()
            for idx in range(len(nodes)):
                r = find(idx)
                if idx < len(net_pads):
                    pad_comps.add(r)
                comp_anchors.setdefault(r, []).extend(nodes[idx][2])

            if len(pad_comps) <= 1:
                break

            # Find closest pair of distinct pad-containing components
            best_pair = None
            best_dist = 1e9
            plist = sorted(pad_comps, key=lambda c: len(comp_anchors[c]))
            c_src = plist[0]
            for sx, sy, sl in comp_anchors[c_src]:
                for c_dst in pad_comps:
                    if c_dst == c_src:
                        continue
                    for tx, ty, tl in comp_anchors[c_dst]:
                        d = math.hypot(sx - tx, sy - ty)
                        if d < best_dist:
                            best_dist = d
                            best_pair = ((sx, sy, sl), (tx, ty, tl), c_dst)

            (sx, sy, sl), (tx, ty, tl), c_dst = best_pair

            # A* on 0.25mm fast grid with exact start/target snap
            STEP = 0.25
            def snap(v):
                return round(round(v / STEP) * STEP, 4)

            gsx, gsy = snap(sx), snap(sy)
            gtx, gty = snap(tx), snap(ty)

            def escape_candidates(ax, ay, al):
                cands = [(snap(ax), snap(ay))]
                for dist in (0.35, 0.5, 0.75, 1.0, 1.25):
                    for ex, ey in ((ax + dist, ay), (ax - dist, ay), (ax, ay + dist), (ax, ay - dist)):
                        cands.append((snap(ex), snap(ey)))
                out = []
                for gx, gy in dict.fromkeys(cands):
                    if (ax == gx and ay == gy) or seg_clear(al, ax, ay, gx, gy):
                        out.append((gx, gy))
                return out

            # Collect all target grid cells belonging to any non-c_src pad component
            goal_cells = {}
            for c_other in pad_comps:
                if c_other == c_src:
                    continue
                for ax, ay, al in comp_anchors[c_other]:
                    for gx, gy in escape_candidates(ax, ay, al):
                        goal_cells.setdefault((gx, gy, al), (ax, ay, al))

            # Seed open set from all clean anchor points of c_src
            pq = []
            g_cost = {}
            came_from = {}
            start_exact = {}

            for ax, ay, al in comp_anchors[c_src]:
                for gx, gy in escape_candidates(ax, ay, al):
                    st = (gx, gy, al)
                    if st not in g_cost:
                        d0 = math.hypot(gx - ax, gy - ay)
                        g_cost[st] = d0
                        start_exact[st] = (ax, ay, al)
                        h = math.hypot(gx - gtx, gy - gty)
                        heapq.heappush(pq, (d0 + h, d0, st))

            DIRS = [
                (STEP, 0.0, STEP), (-STEP, 0.0, STEP), (0.0, STEP, STEP), (0.0, -STEP, STEP),
                (STEP, STEP, STEP * 1.4142), (STEP, -STEP, STEP * 1.4142),
                (-STEP, STEP, STEP * 1.4142), (-STEP, -STEP, STEP * 1.4142),
            ]

            found_goal = None
            margin = max(12.0, best_dist * 0.8 + 10.0)
            xmin_b = max(0.5, min(sx, tx) - margin)
            xmax_b = min(W - 0.5, max(sx, tx) + margin)
            ymin_b = max(0.5, min(sy, ty) - margin)
            ymax_b = min(H - 0.5, max(sy, ty) + margin)

            iters = 0
            while pq and iters < 350000:
                iters += 1
                f, gc, cur = heapq.heappop(pq)
                if cur in goal_cells:
                    found_goal = cur
                    break
                if gc > g_cost.get(cur, 1e9) + 1e-6:
                    continue
                cx, cy, cl = cur

                # 8-direction planar moves (prefer B.Cu so F.Cu stays clean!)
                layer_pen = 1.35 if cl == "F.Cu" else 1.0
                for dx, dy, step_len in DIRS:
                    nx, ny = round(cx + dx, 4), round(cy + dy, 4)
                    if not (xmin_b <= nx <= xmax_b and ymin_b <= ny <= ymax_b):
                        continue
                    nxt = (nx, ny, cl)
                    ng = gc + step_len * layer_pen
                    if ng + 1e-6 < g_cost.get(nxt, 1e9):
                        if seg_clear(cl, cx, cy, nx, ny):
                            g_cost[nxt] = ng
                            came_from[nxt] = cur
                            h = math.hypot(nx - gtx, ny - gty)
                            heapq.heappush(pq, (ng + h, ng, nxt))

                # Via transition across ROUTE_LAYERS
                if via_clear(cx, cy):
                    for ol in ROUTE_LAYERS:
                        if ol == cl:
                            continue
                        nxt_v = (cx, cy, ol)
                        ng_v = gc + 0.8
                        if ng_v + 1e-6 < g_cost.get(nxt_v, 1e9):
                            g_cost[nxt_v] = ng_v
                            came_from[nxt_v] = cur
                            h = math.hypot(cx - gtx, cy - gty)
                            heapq.heappush(pq, (ng_v + h, ng_v, nxt_v))

            if found_goal is None:
                raise RuntimeError(f"Could not route power net {target_net} from ({sx:.2f},{sy:.2f}) to ({tx:.2f},{ty:.2f})")

            # Reconstruct path & simplify collinear segments
            chain = [found_goal]
            cur = found_goal
            while cur in came_from:
                cur = came_from[cur]
                chain.append(cur)
            chain.reverse()

            ax0, ay0, al0 = start_exact[chain[0]]
            ax1, ay1, al1 = goal_cells[found_goal]

            full_pts = [(ax0, ay0, al0)] + chain + [(ax1, ay1, al1)]
            # Emit vias and simplified collinear segments
            cur_run = [full_pts[0]]
            for pt in full_pts[1:]:
                px, py, pl = cur_run[-1]
                nx, ny, nl = pt
                if pl != nl:
                    # Flush current layer run
                    added_segs.extend(_simplify_run(cur_run, TW_F if pl == "F.Cu" else TW_B, target_net))
                    added_vias.append((px, py, VIA_SZ, VIA_DR, target_net))
                    cur_run = [pt]
                else:
                    if (px, py) != (nx, ny):
                        cur_run.append(pt)
            if len(cur_run) >= 2:
                pl = cur_run[0][2]
                added_segs.extend(_simplify_run(cur_run, TW_F if pl == "F.Cu" else TW_B, target_net))

    print(f"[+] Power net neck-down router added {len(added_segs)} clean segments and {len(added_vias)} vias")
    return segments + added_segs, vias + added_vias


def _simplify_run(pts, width, net):
    if len(pts) < 2:
        return []
    lyr = pts[0][2]
    simplified = [(pts[0][0], pts[0][1])]
    for i in range(1, len(pts) - 1):
        x0, y0 = simplified[-1]
        x1, y1 = pts[i][0], pts[i][1]
        x2, y2 = pts[i + 1][0], pts[i + 1][1]
        dx1, dy1 = x1 - x0, y1 - y0
        dx2, dy2 = x2 - x1, y2 - y1
        if abs(dx1 * dy2 - dy1 * dx2) < 1e-6 and (dx1 * dx2 + dy1 * dy2) >= 0:
            continue
        simplified.append((x1, y1))
    simplified.append((pts[-1][0], pts[-1][1]))
    out = []
    for a, b in zip(simplified[:-1], simplified[1:]):
        if a != b:
            out.append((round(a[0], 6), round(a[1], 6), round(b[0], 6), round(b[1], 6), width, lyr, net))
    return out

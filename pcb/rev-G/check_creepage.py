"""Surface creepage across the rev G 240 V barrier (mason, 4 Dec 2026; r6 rewrite after Tess's review).

What it does
  For every 240 V copper item (pad, track, via on a net in HV, rev-F/common.py) and every LV copper item (any other
  named net) on the same copper side, the shortest path over that board surface, staying on the board:
  - board region = ALL Edge.Cuts outlines with their inner cut-outs, minus NPTH holes (internal slots are obstacles;
    a point ON any edge, outer or inner, counts as on the board)
  - shortest path = straight line if clear, else a visibility graph over every boundary vertex + Dijkstra. Copper
    items are their real copper polygons (not boxes), so the distance legs are exact to the polygon.
  - narrow-slot rule (IEC 62368-1 Annex O): a cut narrower than X is bridged (a straight leg may cross air for
    less than X at a time). X = 1.5 mm for PD3 (default), 1.0 mm PD2.
  - floating copper (Annex O): un-netted pads take the potential of any copper closer than X, through chains of
    un-netted pads. A floating chain within X of BOTH 240 V and LV copper is a BRIDGE (FAIL).
  - run twice: at the drawn (nominal) outline, and with every edge moved out by --slot-tol (default 0.1 mm: the
    2.0 mm cut at its 1.8 mm fab minimum, Cora S16). PASS/FAIL is on the worst of the two.
  - pairs whose straight-line copper gap is >= --range (default target + 4 mm) are not path-searched: creepage is
    never shorter than the straight line, so they pass. Every pair inside the range is reported, including pairs
    with no surface path at all (separate board pieces) as NO PATH.
  - mains nets (r7, Tess / Cora S18): taken from the BOARD, netclass MainsSide (build.py puts every net of
    rev-F/common.py HV in it). Boards without that class (r6 and older) fall back to common.HV, with a note; a net
    in one list and not the other is reported. KiCad no-connect nets (unconnected-*) are floating, not LV.
  - over-the-edge paths (r7, Cora S18(3)): mains copper on one side -> any board edge (outer, cut, hole) -> across
    the edge face (board thickness --thick, default 1.6 mm; a diagonal across the same straight edge counted as
    sqrt(t^2 + run^2)) -> LV copper on the other side. Surface legs use the same obstacle-aware paths. Edge points
    sampled every 0.25 mm (a path through a point between samples can be up to about 0.01 mm shorter than shown).
    Diagonals that turn a corner of the edge face are not credited (small; corners only).
  - --release (Cora S18(4) gate): also FAIL on any copper pad with no net (unplated NPTH holes excepted). A pin
    meant to be unconnected must carry KiCad's no-connect net (unconnected-*) from the schematic. r15: a NUMBERED
    pad with no copper layer also FAILs (missing land), and so does a no-copper pad that carries a net (KiCad drops
    the number of a no-copper pad on save); only unnumbered, net-less paste-only apertures are skipped.
Not modelled (say so in any report): solder mask, coatings, part bodies (a part body over the barrier, e.g. PS2,
U1, PS1, is the part maker's insulation and is outside this check).

Usage: kicad python check_creepage.py board.kicad_pcb [--target 8.0] [--pd 3] [--slot-tol 0.1] [--range R] [--all]
       [--release] [--thick 1.6]
Exit code: 0 PASS, 1 FAIL, 2 error. KiCad's own DRC creepage reports only the worst pair per net pair; this lists
every pair."""
import sys, math, heapq, argparse
import pcbnew
from pcbnew import ToMM, FromMM

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rev-F"))
from common import HV as COMMON_HV                          # the one 240 V net list (also used by build.py)
MAINS_SIDE = "MainsSide"
HV = set(COMMON_HV)                                         # replaced in main() by the board's MainsSide class
EPS = 1e-4


# ---------------- geometry (mm, plain python) ----------------
def seg_pt(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]; L = ax * ax + ay * ay
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L))
    q = (a[0] + t * ax, a[1] + t * ay)
    return math.dist(p, q), q


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def seg_seg(a, b, c, d):
    """distance and closest points between segments ab and cd"""
    d1, d2, d3, d4 = _cross(a, b, c), _cross(a, b, d), _cross(c, d, a), _cross(c, d, b)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0, a, a
    best = None
    for p, (s, e), first in ((a, (c, d), True), (b, (c, d), True), (c, (a, b), False), (d, (a, b), False)):
        dd, q = seg_pt(p, s, e)
        if best is None or dd < best[0]:
            best = (dd, p, q) if first else (dd, q, p)
    return best


def edges(poly):
    return list(zip(poly, poly[1:] + poly[:1]))


def in_poly(p, poly):
    x, y = p; n = False
    for (x1, y1), (x2, y2) in edges(poly):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            n = not n
    return n


def on_poly(p, poly):
    return any(seg_pt(p, a, b)[0] < EPS for a, b in edges(poly))


def poly_dist(P, Q):
    """min distance between two filled polygons (0 if they touch/overlap) and all closest segments"""
    if any(in_poly(v, Q) for v in P[:1]) or any(in_poly(v, P) for v in Q[:1]):
        return 0.0, []
    best, segs = 1e18, []
    for a, b in edges(P):
        for c, d in edges(Q):
            dd, p, q = seg_seg(a, b, c, d)
            if dd < best - 1e-6:
                best, segs = dd, [(p, q)]
            elif dd < best + 1e-6:
                segs.append((p, q))
    return best, segs


def pt_poly(p, P):
    if in_poly(p, P):
        return 0.0, [p]
    best, pts = 1e18, []
    for a, b in edges(P):
        dd, q = seg_pt(p, a, b)
        if dd < best - 1e-6:
            best, pts = dd, [q]
        elif dd < best + 1e-6:
            pts.append(q)
    return best, pts


# ---------------- board region ----------------
class Region:
    def __init__(self, board, grow_mm):
        ps = pcbnew.SHAPE_POLY_SET(); board.GetBoardPolygonOutlines(ps, False)
        if grow_mm:
            ps.Inflate(FromMM(grow_mm), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, FromMM(0.005))
        cv = lambda ch: [(ToMM(ch.CPoint(i).x), ToMM(ch.CPoint(i).y)) for i in range(ch.PointCount())]
        self.outers, self.holes = [], []
        for i in range(ps.OutlineCount()):
            self.outers.append(cv(ps.Outline(i)))
            for j in range(ps.HoleCount(i)):
                self.holes.append(cv(ps.Hole(i, j)))
        for f in board.GetFootprints():                       # NPTH holes are obstacles too (not copper)
            for p in f.Pads():
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    c, r = (ToMM(p.GetPosition().x), ToMM(p.GetPosition().y)), ToMM(p.GetDrillSize().x) / 2
                    self.holes.append([(c[0] + r * math.cos(2 * math.pi * k / 32), c[1] + r * math.sin(2 * math.pi * k / 32))
                                       for k in range(32)])
        self.polys = self.outers + self.holes
        self.bedges = [e for P in self.polys for e in edges(P)]
        self.nodes = [v for P in self.polys for v in P]

    def inside(self, p):
        if not any(in_poly(p, P) or on_poly(p, P) for P in self.outers):
            return False
        return not any(in_poly(p, H) and not on_poly(p, H) for H in self.holes)

    def clear(self, p, q, X):
        """True if the straight leg p-q stays on the board, except air runs shorter than X (narrow-slot rule)."""
        ts = [0.0, 1.0]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        if L < EPS:
            return True
        for a, b in self.bedges:
            ex, ey = b[0] - a[0], b[1] - a[1]
            den = dx * ey - dy * ex
            if abs(den) < 1e-12:
                continue
            t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den
            u = ((a[0] - p[0]) * dy - (a[1] - p[1]) * dx) / den
            if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
                ts.append(min(1.0, max(0.0, t)))
        ts.sort(); run = 0.0
        for t0, t1 in zip(ts, ts[1:]):
            if t1 - t0 < 1e-9:
                continue
            m = (p[0] + dx * (t0 + t1) / 2, p[1] + dy * (t0 + t1) / 2)
            if self.inside(m):
                run = 0.0
            else:
                run += (t1 - t0) * L
                if run >= X - 1e-9:
                    return False
        return True


# ---------------- copper items ----------------
def copper_items(board):
    items = []                                              # dict: name, net, layer, poly, bbox
    def add(name, net, layer, it):
        sp = pcbnew.SHAPE_POLY_SET()
        it.TransformShapeToPolygon(sp, layer, 0, FromMM(0.005), pcbnew.ERROR_INSIDE)   # real copper shape
        for i in range(sp.OutlineCount()):
            o = sp.Outline(i)
            poly = [(ToMM(o.CPoint(k).x), ToMM(o.CPoint(k).y)) for k in range(o.PointCount())]
            xs, ys = [v[0] for v in poly], [v[1] for v in poly]
            items.append(dict(name=name, net=net, layer=layer, poly=poly, bb=(min(xs), min(ys), max(xs), max(ys))))
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                continue
            for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                if p.IsOnLayer(L):
                    add(f"{f.GetReference()}.{p.GetNumber()}", p.GetNetname(), L, p)
    for t in board.GetTracks():
        nm = ("via" if t.GetClass() == "PCB_VIA" else "track") + f"@{ToMM(t.GetStart().x):.2f},{ToMM(t.GetStart().y):.2f}"
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            if t.IsOnLayer(L):
                add(nm, t.GetNetname(), L, t)
    return items


def is_float(net):
    return (not net) or net.startswith("unconnected-")


def mains_nets(board):
    """240 V nets from the board's MainsSide netclass; falls back to rev-F/common.py HV. Returns (set, notes)."""
    ns = board.GetDesignSettings().m_NetSettings
    names = [str(n) for n in board.GetNetsByName().keys() if str(n)]
    cls = {n for n in names if MAINS_SIDE in ns.GetEffectiveNetClass(n).GetName().split(",")}
    notes = []
    if not cls:
        notes.append(f"note: board has no {MAINS_SIDE} netclass members; using rev-F/common.py HV")
        return set(COMMON_HV), notes
    for n in sorted(set(COMMON_HV) & set(names) - cls):
        notes.append(f"WARNING: {n} is in common.py HV but not in netclass {MAINS_SIDE}: treated as mains anyway")
    for n in sorted(cls - set(COMMON_HV)):
        notes.append(f"note: {n} is in netclass {MAINS_SIDE} but not in common.py HV: treated as mains")
    return cls | (set(COMMON_HV) & set(names)), notes


def bbgap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0); dy = max(a[1] - b[3], b[1] - a[3], 0); return math.hypot(dx, dy)


def assign_floating(items, X):
    """Annex O: un-netted copper takes the potential of copper closer than X, through chains. Returns bridge list."""
    flo = [i for i in items if is_float(i['net'])]
    net = [i for i in items if not is_float(i['net'])]
    parent = list(range(len(flo)))
    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]; k = parent[k]
        return k
    for a in range(len(flo)):
        for b in range(a + 1, len(flo)):
            A, B = flo[a], flo[b]
            if A['layer'] == B['layer'] and bbgap(A['bb'], B['bb']) < X and poly_dist(A['poly'], B['poly'])[0] < X:
                parent[find(a)] = find(b)
    groups = {}
    for k in range(len(flo)):
        groups.setdefault(find(k), []).append(flo[k])
    bridges = []
    for g in groups.values():
        touch = {}
        for f in g:
            for n in net:
                if n['layer'] == f['layer'] and bbgap(f['bb'], n['bb']) < X:
                    d = poly_dist(f['poly'], n['poly'])[0]
                    if d < X and (n['net'] not in touch or d < touch[n['net']][0]):
                        touch[n['net']] = (d, n['name'], f['name'])
        hv = {k: v for k, v in touch.items() if k in HV}
        lv = {k: v for k, v in touch.items() if k not in HV}
        names = ",".join(sorted({f['name'] for f in g}))
        if hv and lv:
            bridges.append((names, hv, lv))
            for f in g:
                f['net'], f['float'] = "BRIDGE", names
        elif hv or lv:
            k, (d, via, fm) = min((hv or lv).items(), key=lambda kv: kv[1][0])
            for f in g:
                f['net'], f['float'] = k, f"floating, via {via} {d:.2f} mm from {fm}"
    return bridges


def run(board, args, grow):
    R = Region(board, grow)
    items = copper_items(board)
    bridges = assign_floating(items, args.X)
    hv = [i for i in items if i['net'] in HV]
    lv = [i for i in items if not is_float(i['net']) and i['net'] not in HV and i['net'] != "BRIDGE"]
    nodes = R.nodes
    vis = {}
    def nvis(i, j):
        k = (min(i, j), max(i, j))
        if k not in vis:
            vis[k] = R.clear(nodes[i], nodes[j], args.X)
        return vis[k]
    def item_node(it, i):                                       # distance item -> node (only if a closest leg is clear)
        d, pts = pt_poly(nodes[i], it['poly'])
        return d if any(R.clear(q, nodes[i], args.X) for q in pts) else math.inf
    res = []
    for h in hv:
        cand = [l for l in lv if l['layer'] == h['layer'] and bbgap(h['bb'], l['bb']) < args.range]
        if not cand:
            continue
        dist = [item_node(h, i) for i in range(len(nodes))]
        pq = [(d, i) for i, d in enumerate(dist) if d < math.inf]; heapq.heapify(pq)
        while pq:
            d, i = heapq.heappop(pq)
            if d > dist[i]:
                continue
            for j in range(len(nodes)):
                if j != i:
                    w = d + math.dist(nodes[i], nodes[j])
                    if w < dist[j] - 1e-9 and nvis(i, j):
                        dist[j] = w; heapq.heappush(pq, (w, j))
        for l in cand:
            straight, segs = poly_dist(h['poly'], l['poly'])
            if straight >= args.range:
                continue
            best = straight if (straight == 0 or any(R.clear(p, q, args.X) for p, q in segs)) else math.inf
            for i in range(len(nodes)):
                if dist[i] < best:
                    best = min(best, dist[i] + item_node(l, i))
            res.append((best, straight, h, l))
    return res, bridges, len(nodes), R, hv, lv


def geo_from(R, srcs, pts, X, limit):
    """obstacle-aware surface distance from the nearest item in srcs to each point in pts (inf if >= limit)"""
    nodes = R.nodes
    dist = [math.inf] * len(nodes)
    for it in srcs:
        for i, v in enumerate(nodes):
            if bbgap(it['bb'], (v[0], v[1], v[0], v[1])) < min(limit, dist[i]):
                d, q = pt_poly(v, it['poly'])
                if d < dist[i] and any(R.clear(qq, v, X) for qq in q):
                    dist[i] = d
    pq = [(d, i) for i, d in enumerate(dist) if d < limit]; heapq.heapify(pq)
    while pq:
        d, i = heapq.heappop(pq)
        if d > dist[i]:
            continue
        for j, v in enumerate(nodes):
            w = d + math.dist(nodes[i], v)
            if j != i and w < dist[j] - 1e-9 and w < limit and R.clear(nodes[i], v, X):
                dist[j] = w; heapq.heappush(pq, (w, j))
    out = []
    for p in pts:
        best = limit
        for it in srcs:
            if bbgap(it['bb'], (p[0], p[1], p[0], p[1])) < best:
                d, q = pt_poly(p, it['poly'])
                if d < best and any(R.clear(qq, p, X) for qq in q):
                    best = d
        for i, v in enumerate(nodes):
            w = dist[i] + math.dist(v, p)
            if w < best and R.clear(v, p, X):
                best = w
        out.append(best if best < limit else math.inf)
    return out


def edge_check(R, hv, lv, a):
    """Cora S18(3): mains copper on one side, over a board edge, to LV copper on the other side.
    The edge face is the board outline (or a cut / hole contour) extruded through the board: a developable surface,
    so it unrolls flat and the shortest way across it, from a top point to a bottom point on the SAME contour, is
    sqrt(thick^2 + s^2), s = distance ALONG the contour (r8: credits diagonals across arcs and round corners; r7
    only allowed them within one straight segment, about 0.44 mm too long, Tess)."""
    limit = a.target - a.thick                                   # each surface leg must be < this to matter
    samples = []                                                 # (contour id, position along it, point, length)
    for c, P in enumerate(R.polys):
        pos, Lc = 0.0, sum(math.dist(p, q) for p, q in edges(P))
        for p, q in edges(P):
            d = math.dist(p, q); n = max(1, int(math.ceil(d / 0.25)))
            samples += [(c, pos + d * t / n, (p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n), Lc)
                        for t in range(n)]
            pos += d
    pts = [sm[2] for sm in samples]
    near_pt = lambda it, i: bbgap(it['bb'], (pts[i][0], pts[i][1]) * 2) < limit
    lvf = {}
    for L in (pcbnew.F_Cu, pcbnew.B_Cu):
        lvl = [l for l in lv if l['layer'] == L]
        near = [i for i in range(len(pts)) if any(near_pt(l, i) for l in lvl)]
        lvf[L] = {i: d for i, d in zip(near, geo_from(R, lvl, [pts[i] for i in near], a.X, limit)) if d < math.inf}
    out = []
    for h in hv:
        other = pcbnew.B_Cu if h['layer'] == pcbnew.F_Cu else pcbnew.F_Cu
        top = [i for i in range(len(pts)) if near_pt(h, i)]       # edge points the mains leg can reach
        dh = {i: d for i, d in zip(top, geo_from(R, [h], [pts[i] for i in top], a.X, limit)) if d < math.inf}
        best, where = math.inf, None
        bot = {}
        for j in lvf[other]:
            bot.setdefault(samples[j][0], []).append(j)
        for i, di in dh.items():
            c, si, _, Lc = samples[i]
            for j in bot.get(c, ()):
                ds = abs(samples[j][1] - si); ds = min(ds, Lc - ds)       # along the contour, either way round
                if ds < limit:
                    t = di + math.hypot(a.thick, ds) + lvf[other][j]
                    if t < best:
                        best, where = t, pts[i]
        out.append((best, h, where))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board"); ap.add_argument("--target", type=float, default=8.0)
    ap.add_argument("--pd", type=int, default=3, choices=(2, 3)); ap.add_argument("--slot-tol", type=float, default=0.1)
    ap.add_argument("--range", type=float, default=None); ap.add_argument("--all", action="store_true")
    ap.add_argument("--release", action="store_true"); ap.add_argument("--thick", type=float, default=1.6)
    a = ap.parse_args()
    a.X = {2: 1.0, 3: 1.5}[a.pd]
    a.range = a.range or a.target + 4.0
    try:
        board = pcbnew.LoadBoard(a.board)
    except Exception as e:
        board = None; print("ERROR loading board:", e)
    if board is None:                                # LoadBoard returns None e.g. for a non-.kicad_pcb file name
        print(f"ERROR: could not load {a.board} (copy a .bak to a name ending .kicad_pcb)"); sys.exit(2)
    lname = lambda L: "F" if L == pcbnew.F_Cu else "B"
    lab = lambda it: f"{it['name']}[{lname(it['layer'])}] {it['net']}" + (f" ({it['float']})" if it.get('float') else "")
    global HV
    fail, worst_all, worst_edge = False, math.inf, math.inf
    HV, notes = mains_nets(board)
    print(f"check_creepage: target {a.target} mm, PD{a.pd} (X = {a.X} mm), path search for straight gaps < {a.range} mm"
          + ("  [RELEASE gate]" if a.release else ""))
    print("mains nets:", ", ".join(sorted(HV)))
    for n in notes:
        print(n)
    if a.release and notes:                          # (Tess r8) at release a missing or disagreeing class is a FAIL
        fail = True
        print("RELEASE FAIL: the mains net list must come from netclass MainsSide and match rev-F/common.py HV")
    if a.release:
        # r15 (Tess r14, Otto item 6): only UNNUMBERED, NET-LESS pads with no copper are skipped (paste-only apertures:
        # A7670SA 2.10 pads' 0.80 windows, U5 / U6 / U8 exposed-pad paste). A NUMBERED pad with no copper is a pin
        # whose land is missing: FAIL. Every other copper pad (numbered or not, NPTH excepted) must carry a net.
        nonet, nocu, skipped = [], [], 0
        for f in board.GetFootprints():
            for p in f.Pads():
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    continue
                tag = f"{f.GetReference()}.{p.GetNumber() or '(unnumbered)'}"
                if not p.IsOnCopperLayer():
                    # KiCad 10 drops the NUMBER of a pad with no copper layer when the board is saved and reloaded
                    # (mutation test r15: U8.5 made paste-only came back as '' but still carrying net UART1_RX_3V3),
                    # so a lost pin shows up as an unnumbered aperture WITH a net: that is a FAIL too.
                    if p.GetNumber() == "" and not p.GetNetname(): skipped += 1
                    else: nocu.append(tag + (f"[{p.GetNetname()}]" if p.GetNetname() else ""))
                elif not p.GetNetname():
                    nonet.append(tag)
        print(f"release: {skipped} unnumbered paste-only apertures skipped")
        if nocu:
            fail = True
            print(f"RELEASE FAIL: {len(nocu)} pin pads with no copper (missing land; numbered, or carrying a net): " + " ".join(sorted(nocu)))
        if nonet:
            fail = True
            print(f"RELEASE FAIL: {len(nonet)} copper pads with no net (give NC pins the schematic no-connect net): "
                  + " ".join(sorted(nonet)))
        if not nocu and not nonet:
            print("release: every copper pad has a net and every numbered pad has copper")
    for tag, grow in (("nominal outline", 0.0), (f"edges moved out {a.slot_tol} mm (cut at fab minimum)", a.slot_tol)):
        res, bridges, nn, R, hvi, lvi = run(board, a, grow)
        res.sort(key=lambda r: r[0])
        print(f"\n== {tag}: {nn} boundary vertices, {len(res)} HV-LV pairs inside range")
        for names, hv, lv in bridges:
            fail = True
            print(f"BRIDGE (FAIL): floating copper {names} is within X of 240 V {sorted(hv)} AND LV {sorted(lv)}")
        nopath = [r for r in res if r[0] == math.inf]
        for r in nopath:
            print(f"NO PATH  {lab(r[2])} <-> {lab(r[3])} (straight {r[1]:.2f} mm): no surface path on this side")
        shown = [r for r in res if r[0] < math.inf]
        if not a.all:
            shown = [r for r in shown if r[0] < a.target + 2.0] or shown[:5]
        for best, st, h, l in shown:
            flag = "FAIL" if best < a.target - 1e-9 else "ok  "
            print(f"{flag} {best:7.2f} mm (straight {st:5.2f})  {lab(h)} <-> {lab(l)}")
        fin = [r[0] for r in res if r[0] < math.inf]
        if fin:
            worst_all = min(worst_all, min(fin))
        if any(x < a.target - 1e-9 for x in fin):
            fail = True
        if not res:
            print("(no HV-LV copper pairs within range on the same side)")
        eo = edge_check(R, hvi, lvi, a)
        short = sorted([e for e in eo if e[0] < math.inf], key=lambda e: e[0])
        print(f"-- over the edge (thickness {a.thick} mm): {len(eo)} mains copper items checked, "
              f"{len(eo) - len(short)} have no edge point with LV copper on the other side within {a.target} mm in total")
        for best, h, w in (short if a.all else short[:8]):
            flag = "FAIL" if best < a.target - 1e-9 else "ok  "
            print(f"{flag} {best:7.2f} mm over the edge at ({w[0]:.2f}, {w[1]:.2f})  from {lab(h)}")
            if best < a.target - 1e-9:
                fail = True
        if short:
            worst_edge = min(worst_edge, short[0][0])
    ew = f"{worst_edge:.2f} mm" if worst_edge < math.inf else f">= {a.target} mm (none shorter)"
    print(f"\nRESULT: {'FAIL' if fail else 'PASS'}  shortest path {worst_all:.2f} mm, over the edge {ew}, "
          f"vs target {a.target} mm (PD{a.pd})" + ("  [RELEASE gate]" if a.release else ""))
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()

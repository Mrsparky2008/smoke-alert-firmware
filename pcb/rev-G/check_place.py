import pcbnew, sys
from pcbnew import ToMM
b = pcbnew.LoadBoard(sys.argv[1]); W, H, BX1, BX2 = 67.5, 55.5, 13.0, 19.0
items = []; bad = 0
for f in b.GetFootprints():
    xs, ys, side = [], [], None
    for it in f.GraphicalItems():
        L = it.GetLayer()
        if L in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            bb = it.GetBoundingBox(); xs += [bb.GetLeft(), bb.GetRight()]; ys += [bb.GetTop(), bb.GetBottom()]
            side = 'B' if L == pcbnew.B_CrtYd else 'F'
    if not xs:   # (Tess, r6) a part with no courtyard cannot be placement-checked: count it, top or bottom
        print(f"NO COURTYARD {f.GetReference()} ({'bottom' if f.IsFlipped() else 'top'}): overlap/barrier checks cannot run"); bad += 1; continue
    items.append((f.GetReference(), side, ToMM(min(xs)), ToMM(min(ys)), ToMM(max(xs)), ToMM(max(ys))))
for r, s, x1, y1, x2, y2 in items:
    if x1 < -0.01 or y1 < -0.01 or x2 > W + 0.01 or y2 > H + 0.01: print(f'OFF BOARD {r} {x1:.1f},{y1:.1f}-{x2:.1f},{y2:.1f}'); bad += 1
    if x1 < BX2 and x2 > BX1 and r not in ("U1", "PS1", "PS2") and s == 'F': print(f'IN BARRIER {r} {x1:.1f}-{x2:.1f}'); bad += 1
    if s == 'B' and x1 < BX2: print(f'BOTTOM PART UNDER 240V/BARRIER {r}'); bad += 1
# Overlap (r15, mason): bounding boxes first; when two boxes overlap and BOTH parts have a closed courtyard outline,
# the real courtyard polygons decide (BT1's courtyard is shaped: narrow at the tabs). Otherwise the box overlap counts.
fps = {f.GetReference(): f for f in b.GetFootprints()}
def _cy(r, side):
    f = fps[r]; f.BuildCourtyardCaches()
    ps = f.GetCourtyard(pcbnew.B_CrtYd if side == 'B' else pcbnew.F_CrtYd)
    return ps if ps.OutlineCount() and ps.Outline(0).PointCount() >= 3 else None
for i, a in enumerate(items):
    for c in items[i+1:]:
        if a[1] == c[1] and a[2] < c[4] and c[2] < a[4] and a[3] < c[5] and c[3] < a[5]:
            pa, pc = _cy(a[0], a[1]), _cy(c[0], c[1])
            if pa is not None and pc is not None:
                x = pcbnew.SHAPE_POLY_SET(pa); x.BooleanIntersection(pc)
                if x.OutlineCount() == 0 or x.Area() <= 0:
                    print(f'  boxes overlap but courtyards do not: {a[0]} / {c[0]}'); continue
            print(f'OVERLAP {a[0]} / {c[0]}'); bad += 1
# through-hole pad copper on the bottom vs other parts' bottom courtyards (added 4 Dec 2026, mason): >= 0.5 mm.
# Uses the real courtyard polygon (not its bounding box), so shaped courtyards like BT1's are measured correctly.
def _segd(a, b, c, d):
    def pd(p, q, r):
        qx, qy = r[0] - q[0], r[1] - q[1]; L = qx * qx + qy * qy
        t = 0 if L == 0 else max(0, min(1, ((p[0] - q[0]) * qx + (p[1] - q[1]) * qy) / L))
        return ((p[0] - q[0] - t * qx) ** 2 + (p[1] - q[1] - t * qy) ** 2) ** 0.5
    return min(pd(a, c, d), pd(b, c, d), pd(c, a, b), pd(d, a, b))
def _inside(pt, poly):
    x, y = pt; n = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: n = not n
    return n
crt = {}
for f in b.GetFootprints():
    if not f.IsFlipped(): continue
    f.BuildCourtyardCaches(); ps = f.GetCourtyard(pcbnew.B_CrtYd)
    if ps.OutlineCount() and ps.Outline(0).PointCount() >= 3:
        o = ps.Outline(0); crt[f.GetReference()] = [(ToMM(o.CPoint(i).x), ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]
    else:   # open / malformed / missing courtyard outline: say so and fall back to the bounding box (Tess, 4 Dec 2026)
        bx = next((it for it in items if it[0] == f.GetReference()), None)
        if bx is None:
            print(f'NO BOTTOM COURTYARD {f.GetReference()}: bottom-pad check cannot run for it'); bad += 1; continue
        print(f'note: {f.GetReference()} bottom courtyard is not a closed outline, using its bounding box')
        crt[f.GetReference()] = [(bx[2], bx[3]), (bx[4], bx[3]), (bx[4], bx[5]), (bx[2], bx[5])]
for f in b.GetFootprints():
    for pad in f.Pads():
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_PTH or not pad.IsOnLayer(pcbnew.B_Cu): continue
        pb = pad.GetBoundingBox(); x1, y1, x2, y2 = ToMM(pb.GetLeft()), ToMM(pb.GetTop()), ToMM(pb.GetRight()), ToMM(pb.GetBottom())
        rc = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
        for r, poly in crt.items():
            if r == f.GetReference(): continue
            if any(_inside(c, poly) for c in rc) or any(_inside(c, rc) for c in poly): gap = -1.0
            else: gap = min(_segd(a, c, p1, p2) for a, c in zip(rc, rc[1:] + rc[:1]) for p1, p2 in zip(poly, poly[1:] + poly[:1]))
            if gap < 0.5:
                print(f'BOTTOM PAD {f.GetReference()}.{pad.GetNumber()} vs {r} courtyard: ' + ('OVERLAP' if gap < 0 else f'{gap:.2f} mm') + ' (< 0.5)'); bad += 1
            elif gap < 3.0:
                print(f'  bottom pad {f.GetReference()}.{pad.GetNumber()} vs {r} courtyard: {gap:.2f} mm OK')
print(len(items), 'parts,', bad, 'problems')
for it in sorted(items): print('  %-4s %s  %5.1f,%5.1f  %5.1f,%5.1f' % it)
sys.exit(1 if bad else 0)   # (Tess, r7) non-zero exit when there are problems

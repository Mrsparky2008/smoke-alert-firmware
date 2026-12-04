import pcbnew, sys
from pcbnew import ToMM
b = pcbnew.LoadBoard(sys.argv[1]); W, H, BX1, BX2 = float(sys.argv[2]), float(sys.argv[3]), 13.0, 19.0
HY1 = float(sys.argv[4]) if len(sys.argv) > 4 else None
items = []
for f in b.GetFootprints():
    xs, ys, side = [], [], None
    for it in f.GraphicalItems():
        L = it.GetLayer()
        if L in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            bb = it.GetBoundingBox(); xs += [bb.GetLeft(), bb.GetRight()]; ys += [bb.GetTop(), bb.GetBottom()]
            side = 'B' if L == pcbnew.B_CrtYd else 'F'
    if not xs: print('no courtyard', f.GetReference()); continue
    items.append((f.GetReference(), side, ToMM(min(xs)), ToMM(min(ys)), ToMM(max(xs)), ToMM(max(ys))))
bad = 0
for r, s, x1, y1, x2, y2 in items:
    if x1 < -0.01 or y1 < -0.01 or x2 > W + 0.01 or y2 > H + 0.01: print(f'OFF BOARD {r} {x1:.1f},{y1:.1f}-{x2:.1f},{y2:.1f}'); bad += 1
    if HY1 is not None and y1 < HY1 + 6 and y2 > HY1 and x1 < BX2 and r not in ('U1','PS1','PS2') and s == 'F': print(f'IN BARRIER ACROSS {r}'); bad += 1
    if x1 < BX2 and x2 > BX1 and (HY1 is None or y1 < HY1 + 6) and r not in ("U1", "PS1", "PS2") and s == 'F': print(f'IN BARRIER {r} {x1:.1f}-{x2:.1f}'); bad += 1
    if s == 'B' and x1 < BX2 and (HY1 is None or y1 < HY1 + 6): print(f'BOTTOM PART UNDER 240V/BARRIER {r}'); bad += 1
for i, a in enumerate(items):
    for c in items[i+1:]:
        if a[1] == c[1] and a[2] < c[4] and c[2] < a[4] and a[3] < c[5] and c[3] < a[5]:
            print(f'OVERLAP {a[0]} / {c[0]}'); bad += 1
print(len(items), 'parts,', bad, 'problems')
for it in sorted(items): print('  %-4s %s  %5.1f,%5.1f  %5.1f,%5.1f' % it)

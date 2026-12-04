"""Measures the closest approach between 240 V-side copper and low-voltage copper.
Run with KiCad's Python after routing. Must report >= 6.0 mm."""
import os, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
HV = {"AC_L", "AC_LF", "N", "I", "Q1B", "Q1E", "LED_A", "TEST_V", "TEST_D", "TEST_SRC"}   # rev C: TEST_SRC = PS3 +Vo
b = pcbnew.LoadBoard(os.path.join(HERE, "opto-interface.kicad_pcb"))
items = []
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname():
            items.append((p.GetNetname(), f"{f.GetReference()}.{p.GetNumber()}", p))
for t in b.GetTracks():
    items.append((t.GetNetname(), "track", t))
hv = [i for i in items if i[0] in HV]
lv = [i for i in items if i[0] not in HV]
worst = None
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    for hn, hd, h in hv:
        if not h.IsOnLayer(layer):
            continue
        hs = h.GetEffectiveShape(layer)
        for ln, ld, l in lv:
            if not l.IsOnLayer(layer):
                continue
            lo, hi = 0.0, 20.0                     # binary-search the gap, 0.01 mm resolution
            if l.GetEffectiveShape(layer).Collide(hs, pcbnew.FromMM(hi)) is False:
                continue
            while hi - lo > 0.01:
                mid = (lo + hi) / 2
                if l.GetEffectiveShape(layer).Collide(hs, pcbnew.FromMM(mid)):
                    hi = mid
                else:
                    lo = mid
            if worst is None or lo < worst[0]:
                worst = (lo, hn, hd, ln, ld, pcbnew.LayerName(layer))
print("closest 240V-side to low-voltage copper: %.2f mm  (%s %s  <->  %s %s on %s)" % worst)
print("PASS" if worst[0] >= 6.0 else "FAIL: under 6 mm")

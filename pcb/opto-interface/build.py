"""Smoke Alert opto interface, rev A: builds the KiCad board from scratch.

Run with KiCad's own Python:
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build.py place     -> opto-interface.kicad_pcb + .dsn
  (Freerouting routes the .dsn into a .ses)
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build.py import    -> tracks from the .ses into the board

Circuit (DESIGN.md 8b/8e, trial-schematic.html). The 5 V supply is on the board (Mean Well IRM-10-5).

  I/N side (left of the slot). In a lost neutral I and N sit at 240 V to earth, so this side is
  treated as mains.
    J1 A, N, I.  F1 1 A slow-blow on A -> PS2 IRM-10-5 (Class II, no earth pin; E stays in the box).
    Alarm input: I -> Q1/Q2 BC548 current limiter (R1 10k, R2 220R, ~3 mA) -> U1 4N25 LED -> N.
                 D1 1N4004 across the LED (cathode on pin 1) in case I ever goes negative.
    Remote-test output: PS1 REM1-3.305S +Vout -> D3 1N5819 -> R5 220R -> I, -Vout -> N.
                 R9 10k bleeds the output so it drops fast when the test ends.
                 D3 stops the alarm's own interconnect voltage feeding back into the module.
  Isolation slot: 1.5 mm milled slot plus a 6 mm copper keep-out.
    Only U1 (4N25, 5.3 kV), PS1 (RECOM REM1, reinforced 250 VAC) and PS2 (Mean Well IRM-10, 3 kVAC)
    cross it.
  Low-voltage side (right)
    PS2 +V -> D2 1N5822 (3 A Schottky: modem peaks ~2 A) -> VBUS, C3 470u. D2 stops USB or the
                 4G board back-feeding the supply.
    U1 output: pin 5 -> IO32 (R3 10k pull-up to the 4G board's 3V3, C1 100n), pin 4 -> GND.
    Remote test: PS1 +Vin on 3V3 (C2 10u). Q3 BC337 switches -Vin to GND when IO21 is HIGH
                 (R4 1k base, R8 10k pull-down so a floating IO21 = off). The module only runs
                 during a test, from the 4G board's 3V3, so it works in a blackout on the battery.
    Power sense: VBUS -> R6 10k -> IO39 -> R7 10k -> GND.
    Link to the 4G board: J3 RJ45, or J4 solder pads for a cut Cat6 lead. Same pinout (T568B):
      1,2 VBUS  3 GND  4 IO32  5 3V3  6 GND  7 IO39  8 IO21
"""
import sys, os
import pcbnew
from pcbnew import VECTOR2I, FromMM

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "opto-interface.kicad_pcb")
DSN = os.path.join(HERE, "opto-interface.dsn")
SES = os.path.join(HERE, "opto-interface.ses")
FPDIR = os.path.join(os.environ["LOCALAPPDATA"], r"Programs\KiCad\10.0\share\kicad\footprints")

W, H = 100.0, 74.0      # board size, mm
X0 = 42.0               # centre line of the isolation slot
SLOT_Y = (7.0, 20.0)    # rev B: slot only under U1 (pins at y 9.5..14.5)
MID_HOLE = (X0, 28.0)   # rev B: support in the middle of the barrier
GAP = 6.0               # copper keep-out width across the slot (39..45)
RES = "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"


def P(x, y):
    return VECTOR2I(FromMM(x), FromMM(y))


def place():
    board = pcbnew.NewBoard(PCB)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = FromMM(0.2)
    ds.m_MinClearance = FromMM(0.25)

    ns = ds.m_NetSettings
    dflt = ns.GetDefaultNetclass()
    dflt.SetTrackWidth(FromMM(0.4)); dflt.SetClearance(FromMM(0.3))
    dflt.SetViaDiameter(FromMM(0.9)); dflt.SetViaDrill(FromMM(0.45))
    pw = pcbnew.NETCLASS("Power")
    pw.SetTrackWidth(FromMM(0.8)); pw.SetClearance(FromMM(0.3))
    pw.SetViaDiameter(FromMM(1.2)); pw.SetViaDrill(FromMM(0.6))
    ns.SetNetclass("Power", pw)
    for n in ["VBUS", "5V_IN", "GND", "3V3", "TEST_NEG", "N", "I"]:
        ns.SetNetclassPatternAssignment(n, "Power")
    mn = pcbnew.NETCLASS("Mains")      # Active: 2.5 mm from everything else
    mn.SetTrackWidth(FromMM(1.0)); mn.SetClearance(FromMM(2.4))
    mn.SetViaDiameter(FromMM(1.2)); mn.SetViaDrill(FromMM(0.6))
    ns.SetNetclass("Mains", mn)
    for n in ["AC_L", "AC_LF"]:
        ns.SetNetclassPatternAssignment(n, "Mains")

    nets = {}
    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name)
            board.Add(n)
            nets[name] = n
        return nets[name]

    def fp(lib, name, ref, value, x, y, rot=0, padnets=None):
        f = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
        if f is None:
            raise SystemExit(f"footprint not found: {lib}:{name}")
        f.SetReference(ref); f.SetValue(value)
        f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
        board.Add(f)
        for pad in f.Pads():
            n = (padnets or {}).get(pad.GetNumber())
            if n:
                pad.SetNet(net(n))
        return f

    # ---------- 240 V / I-N side ----------
    fp("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal",
       "J1", "A N I", 10, 13, 0, {"1": "AC_L", "2": "N", "3": "I"})
    f1 = fp("Fuse", "Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal",
            "F1", "1A T 5x20", 5, 24, 270, {"1": "AC_L", "2": "AC_LF"})
    if min(pcbnew.ToMM(p.GetPosition().y) for p in f1.Pads()) < 23:
        f1.SetOrientationDegrees(90)          # make the fuse run downwards from y = 24
    f1.Reference().SetVisible(False)
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-10-xx_THT",
       "PS2", "IRM-10-5", 14, 56, 0, {"1": "N", "2": "AC_LF", "3": "GND", "4": "5V_IN"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q1", "BC548", 25.5, 10, 0, {"1": "I", "2": "Q1B", "3": "Q1E"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q2", "BC548", 28.04, 17, 0, {"1": "Q1B", "2": "Q1E", "3": "LED_A"})
    fp("Resistor_THT", RES, "R1", "10k", 14, 21, 0, {"1": "I", "2": "Q1B"})
    fp("Resistor_THT", RES, "R2", "220R", 24, 24, 0, {"1": "Q1E", "2": "LED_A"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N4004", 25, 29, 0, {"1": "LED_A", "2": "N"})
    fp("Resistor_THT", RES, "R5", "220R", 10, 30, 0, {"1": "TEST_D", "2": "I"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D3", "1N5819", 10, 35, 0, {"1": "TEST_D", "2": "TEST_V"})
    fp("Resistor_THT", RES, "R9", "10k", 25, 35, 0, {"1": "TEST_V", "2": "N"})

    # ---------- across the slot ----------
    fp("Package_DIP", "DIP-6_W7.62mm", "U1", "4N25", X0 - 3.81, 12, 0,
       {"1": "LED_A", "2": "N", "5": "IO32", "4": "GND"})

    # RECOM REM1-3.305S, SIP7 with pins 3-5 absent (datasheet "Pin Connections" and footprint).
    # Pins 1,2 (input) on the low-voltage side, 6,7 (output) on the I/N side, centred on the slot.
    py = 40.0
    rem = pcbnew.FOOTPRINT(board)
    rem.SetReference("PS1"); rem.SetValue("REM1-3.305S"); rem.SetPosition(P(X0, py))
    board.Add(rem)
    a = X0 + 7.62                       # pin 1; pin 2 is 2.54 to its left, pins 6 and 7 at 12.70 and 15.24
    for num, x, n in [("1", a, "3V3"), ("2", a - 2.54, "TEST_NEG"), ("6", a - 12.70, "N"), ("7", a - 15.24, "TEST_V")]:
        pad = pcbnew.PAD(rem)
        pad.SetNumber(num)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT if num == "1" else pcbnew.PAD_SHAPE_CIRCLE)
        pad.SetSize(VECTOR2I(FromMM(1.6), FromMM(1.6)))
        pad.SetDrillSize(VECTOR2I(FromMM(1.0), FromMM(1.0)))
        pad.SetLayerSet(pcbnew.PAD.PTHMask())
        rem.Add(pad)
        pad.SetPosition(P(x, py))
        pad.SetNet(net(n))
    def fpshape(f, layer, x1, y1, x2, y2, width):
        s = pcbnew.PCB_SHAPE(f); s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(layer); s.SetWidth(FromMM(width))
        f.Add(s)
    fpshape(rem, pcbnew.F_SilkS, a - 15.24 - 2.18, py - 3.0, a + 2.18, py + 3.0, 0.12)
    fpshape(rem, pcbnew.F_CrtYd, a - 15.24 - 2.43, py - 3.25, a + 2.43, py + 3.25, 0.05)
    rem.Reference().SetPosition(P(X0 + 7, py - 4.2))
    rem.Value().SetLayer(pcbnew.F_Fab)

    # ---------- low-voltage side ----------
    fp("Resistor_THT", RES, "R3", "10k", 50, 6, 0, {"1": "IO32", "2": "3V3"})
    fp("Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P5.00mm", "C1", "100n", 51, 12, 0, {"1": "IO32", "2": "GND"})
    fp("Resistor_THT", RES, "R6", "10k", 50, 19, 0, {"1": "VBUS", "2": "IO39"})
    fp("Resistor_THT", RES, "R7", "10k", 50, 24, 0, {"1": "IO39", "2": "GND"})
    fp("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm", "C2", "10u 16V", 54, 31, 0, {"1": "3V3", "2": "GND"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q3", "BC337", 56, 37, 0, {"1": "TEST_NEG", "2": "Q3B", "3": "GND"})
    fp("Resistor_THT", RES, "R4", "1k", 64, 30, 0, {"1": "IO21", "2": "Q3B"})
    fp("Resistor_THT", RES, "R8", "10k", 64, 36, 0, {"1": "Q3B", "2": "GND"})
    fp("Diode_THT", "D_DO-201AD_P15.24mm_Horizontal", "D2", "1N5822", 62, 58, 0, {"1": "VBUS", "2": "5V_IN"})
    fp("Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", "C3", "470u 10V", 66, 66, 0, {"1": "VBUS", "2": "GND"})
    link = {"1": "VBUS", "2": "VBUS", "3": "GND", "4": "IO32", "5": "3V3", "6": "GND", "7": "IO39", "8": "IO21"}
    rj = fp("Connector_RJ", "RJ45_Amphenol_54602-x08_Horizontal", "J3", "RJ45 to 4G board", 0, 0, 90, link)
    bb = rj.GetBoundingBox(False)   # opening on the right-hand board edge
    rj.Move(VECTOR2I(FromMM(W - 1.0) - bb.GetRight(), FromMM(17.0) - bb.GetCenter().y))
    fp("Connector_PinHeader_2.54mm", "PinHeader_1x08_P2.54mm_Vertical", "J4", "Cat6 solder pads", 80, 31, 0, link).Reference().SetVisible(False)

    # Corners, plus four inboard supports (rev B) so the board can't flex under the Mean Well
    # or across the slot: middle of the barrier, beside the supply, left of it, right edge.
    # Use NYLON standoffs and screws: H5, H6 and H8 sit on or beside the 240 V side.
    for i, (x, y) in enumerate([(4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4), MID_HOLE, (64, 49), (94, 40), (14, 41)]):
        h = fp("MountingHole", "MountingHole_3.2mm_M3", f"H{i+1}", "M3", x, y)
        h.Reference().SetVisible(False); h.Value().SetVisible(False)

    # ---------- hand-routed Active (fuse in, fuse out to the supply) ----------
    def track(netname, pts, layer=pcbnew.F_Cu, width=1.0):
        for p1, p2 in zip(pts, pts[1:]):
            tr = pcbnew.PCB_TRACK(board)
            tr.SetStart(P(*p1)); tr.SetEnd(P(*p2)); tr.SetWidth(FromMM(width)); tr.SetLayer(layer)
            tr.SetNet(net(netname)); tr.SetLocked(True)
            board.Add(tr)
    pads = {n: sorted(pcbnew.ToMM(p.GetPosition().y) for p in f1.Pads() if p.GetNumber() == n) for n in "12"}
    fx = pcbnew.ToMM(f1.GetPosition().x)
    track("AC_L", [(10, 13), (10, 17), (fx, pads["1"][0])])          # routed here so Freerouting avoids them;
    track("AC_LF", [(fx, pads["2"][-1]), (fx, 66.75), (14, 66.75)])  # re-added on import

    # ---------- outline and isolation slot ----------
    def edge_poly(pts):
        for p1, p2 in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(P(*p1)); s.SetEnd(P(*p2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            board.Add(s)
    edge_poly([(0, 0), (W, 0), (W, H), (0, H)])
    # Milled slot under the opto only (rev B). The 6 mm keep-out does the isolation along the rest
    # of the barrier; a full-length slot left the board hinged on two 5 mm bridges.
    edge_poly([(X0 - 0.75, SLOT_Y[0]), (X0 + 0.75, SLOT_Y[0]), (X0 + 0.75, SLOT_Y[1]), (X0 - 0.75, SLOT_Y[1])])

    z = pcbnew.ZONE(board)          # copper keep-out across the barrier, full board height
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in [(X0 - GAP / 2, 0), (X0 + GAP / 2, 0), (X0 + GAP / 2, H), (X0 - GAP / 2, H)]:
        o.Append(FromMM(x), FromMM(y))
    z.SetZoneName("ISOLATION BARRIER")
    board.Add(z)

    # ---------- silkscreen ----------
    def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS, bold=False):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(size * 0.15))
        t.SetBold(bold)
        board.Add(t)
        return t
    text("A", 10, 6.3, 1.5, bold=True); text("N", 15.08, 6.3, 1.5, bold=True); text("I", 20.16, 6.3, 1.5, bold=True)
    text("DANGER 240V SIDE", 24, 72, 1.2, bold=True)
    text("SLOT", X0, 2.5, 0.9); text("ISOLATION", X0 + 9, 72, 0.9)
    text("LOW VOLTAGE ONLY", 70, 3.0, 1.1, bold=True)
    text("MR SPARKY OSCAR-4G  OPTO rev B", 79, 72, 0.9, bold=True)
    # labels added with the Oscar-4G name (rev B)
    text("240V AC IN", 15.08, 2.6, 0.9, bold=True)              # above A N I
    text("CLASS II - NO EARTH", 24, 69.6, 0.8)                   # under the supply, above DANGER
    ft = text("F1  1A T 250V", 1.15, 34, 0.8)                     # fuse rating, along the fuse's outer edge
    ft.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    text("TO 4G BOARD (CAT6 T568A)", 89, 26.2, 0.8)                    # under J3
    # J4: the solder-in alternative to the J3 jack, labelled pin by pin
    # Pin, signal and T568A wire colour (the Australian standard), so a cut lead can be soldered in
    jt = text("J4 = J3 PINS  T568A", 77.4, 39.9, 0.8)
    jt.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    t568a = ["WH/GN", "GN", "WH/OR", "BL", "WH/BL", "OR", "WH/BR", "BR"]
    for k, sig in enumerate(["VBUS", "VBUS", "GND", "IO32", "3V3", "GND", "IO39", "IO21"]):
        lt = text(f"{k + 1} {sig} {t568a[k]}", 82.0, 31 + k * 2.54, 0.8)
        lt.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    # serial number: a solid white patch to write on or stick a label over
    sn = pcbnew.PCB_SHAPE(board); sn.SetShape(pcbnew.SHAPE_T_RECT)
    sn.SetStart(P(84.5, 59.5)); sn.SetEnd(P(95.5, 64.5)); sn.SetLayer(pcbnew.F_SilkS)
    sn.SetWidth(FromMM(0.15)); sn.SetFilled(True); board.Add(sn)
    text("S/N", 90, 58.0, 0.9, bold=True)
    for i, line in enumerate(["Mr Sparky Oscar-4G", "opto board rev B  Nov 2026"]):
        bt = text(line, 85, 65.5 + i * 1.6, 0.9, layer=pcbnew.B_SilkS)
        bt.SetMirrored(True)
    # tidy reference labels that collided with other silkscreen
    for f in board.GetFootprints():
        r = f.GetReference()
        if r == "J1": f.Reference().SetVisible(False)              # A N I says it all
        if r == "C3": f.Reference().SetPosition(P(73.5, 66))
        if r == "PS2": f.Reference().SetPosition(P(33, 57))

    board.Save(PCB)
    print("saved", PCB, "dsn:", pcbnew.ExportSpecctraDSN(board, DSN))


def _sexp(text):
    """Tiny s-expression reader for the Specctra session file."""
    import re
    toks = re.findall(r'"[^"]*"|\(|\)|[^\s()]+', text)
    stack = [[]]
    for tk in toks:
        if tk == "(":
            stack.append([])
        elif tk == ")":
            done = stack.pop(); stack[-1].append(done)
        else:
            stack[-1].append(tk.strip('"'))
    return stack[0][0]


def do_import():
    """Replace the board's tracks with the routes in the Freerouting .ses file."""
    board = pcbnew.LoadBoard(PCB)
    board.GetDesignSettings().m_TrackMinWidth = FromMM(0.2)
    # read part positions first: walking footprints after adding tracks crashes KiCad 10's Python
    mm = lambda v: (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))
    pos = {}
    for f in board.GetFootprints():
        for pd in f.Pads():
            pos.setdefault((f.GetReference(), pd.GetNumber()), []).append(mm(pd.GetPosition()))
    ax, ay = pos[("J1", "1")][0]
    f1in = min(pos[("F1", "1")], key=lambda q: q[1])
    f1out = max(pos[("F1", "2")], key=lambda q: q[1])
    lx, ly = pos[("PS2", "2")][0]

    ses = _sexp(open(SES, encoding="utf-8").read())
    routes = next(x for x in ses if isinstance(x, list) and x[0] == "routes")
    res = next(x for x in routes if isinstance(x, list) and x[0] == "resolution")
    scale = {"um": 1e-3, "mm": 1.0, "mil": 0.0254}[res[1]] / float(res[2])   # file units -> mm
    vias = {}
    lib = next((x for x in routes if isinstance(x, list) and x[0] == "library_out"), [])
    for ps in lib[1:]:
        if isinstance(ps, list) and ps[0] == "padstack":
            shape = next(s for s in ps if isinstance(s, list) and s[0] == "shape")
            vias[ps[1]] = float(shape[1][2]) * scale
    for tr in list(board.GetTracks()):
        board.Remove(tr)
    layers = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}

    def seg(netname, a, b, width, layer, locked=False):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(FromMM(width))
        t.SetLayer(layer); t.SetNet(board.FindNet(netname)); t.SetLocked(locked)
        board.Add(t)

    nw = next(x for x in routes if isinstance(x, list) and x[0] == "network_out")
    nwires = nvias = 0
    for n in nw[1:]:
        if n[1] in ("AC_L", "AC_LF"):
            continue                                  # Active is hand-routed below
        for item in n[2:]:
            if item[0] == "wire":
                path = item[1]
                width = float(path[2]) * scale
                xy = [float(v) * scale for v in path[3:]]
                pts = [(xy[i], -xy[i + 1]) for i in range(0, len(xy), 2)]
                for a, b in zip(pts, pts[1:]):
                    seg(n[1], a, b, width, layers[path[1]]); nwires += 1
            elif item[0] == "via":
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(P(float(item[2]) * scale, -float(item[3]) * scale))
                d = vias.get(item[1], 0.9)
                v.SetWidth(FromMM(d)); v.SetDrill(FromMM(round(d / 2, 2)))
                v.SetNet(board.FindNet(n[1]))
                board.Add(v); nvias += 1

    # Active: wide, 2.4 mm clear of everything. Terminal -> fuse; fuse -> supply AC/L.
    for a, b in [((ax, ay), (ax, ay + 4)), ((ax, ay + 4), f1in)]:
        seg("AC_L", a, b, 1.0, pcbnew.F_Cu, True)
    for a, b in [(f1out, (f1out[0], ly)), ((f1out[0], ly), (lx, ly))]:
        seg("AC_LF", a, b, 1.0, pcbnew.F_Cu, True)
    for netname, num in [("AC_L", "1"), ("AC_LF", "2")]:   # join the two legs of each fuse clip
        legs = sorted(pos[("F1", num)], key=lambda q: q[1])
        seg(netname, legs[0], legs[-1], 1.0, pcbnew.F_Cu, True)
    board.Save(PCB)
    print(f"imported {nwires} track segments, {nvias} vias")


if __name__ == "__main__":
    {"place": place, "import": do_import}[sys.argv[1]]()

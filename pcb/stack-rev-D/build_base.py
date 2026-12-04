"""Oscar-4G stacked set, rev D: the BASE (mains) board. Builds the KiCad board from scratch.

  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build_base.py place
  java -jar freerouting.jar --gui.enabled=false -de base.dsn -do base.ses --router.autorouter.max_passes=30
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build_base.py import

The stack (bottom to top), all on one set of nylon M3 standoffs through the 4G board's four holes:
  BASE (this board, 84 x 120)  ->  ELV DECK (4G board outline)  ->  4G board (battery up)
The 4G board's hole pattern sits in the base's left part (offset SX, SY). The base carries everything
mains; the only link up to the deck is J5, 8 pins of extra-low voltage in the LV strip at the bottom.

Circuit: rev C's, with the low-voltage parts split between this board's LV strip and the deck.
  I/N side (everything above the barrier):
    J1 I N A (A on the right, next to the fuse). F1 Schurter OGN 1 A T -> PS3 IRM-02-5 and PS2 IRM-10-5.
    Alarm input: I -> Q1/Q2 BC548 limiter (R1 10k, R2 220R) -> U1 4N25 LED -> N. D1 across the LED.
    Remote test: PS3 +Vo (TEST_SRC) -> U2 AQY212EH output -> TEST_V -> D3 1N5819 -> R5 220R -> I.
                 PS3 -Vo -> N. R9 10k bleeds TEST_V to N.
  Barrier: horizontal 6 mm copper keep-out across the full width (y 89..95), milled slot under U1 and U2.
    Only U1, U2 and PS2 cross it.
  LV strip (below the barrier):
    PS2 +Vo = 5V_IN -> ideal diode (U3 LTC4412 + Q4 DMG2305UX) -> VBUS, C2 10u on 5V_IN, C3 470u on VBUS.
    Mains sense: 5V_IN (BEFORE the ideal diode) -> R6 10k -> IO39 -> R7 10k -> GND. Sensing 5V_IN
      rather than VBUS means USB on the 4G board can no longer look like mains.
    Remote test drive: IO21 -> R10 470R -> U2 LED; R8 10k pull-down.
    U1 output: pin 5 = IO32 (pull-up R3 and C1 are on the deck), pin 4 = GND.
    J5 link to the deck: 1 VBUS  2 VBUS  3 GND  4 GND  5 IO32  6 IO21  7 IO39  8 GND
"""
import sys, os
import pcbnew
from pcbnew import VECTOR2I, FromMM

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "base.kicad_pcb")
DSN = os.path.join(HERE, "base.dsn")
SES = os.path.join(HERE, "base.ses")
FPDIR = os.path.join(os.environ["LOCALAPPDATA"], r"Programs\KiCad\10.0\share\kicad\footprints")

W, H = 84.0, 120.0
SX, SY = 4.0, 4.0                         # where the 4G board's outline (top-left) sits on the base
# 4G board holes and J5, in the 4G board's own frame (from the maker's DXF; top = antenna end)
# Made exactly symmetric (centre 16.565): the 4G board is mounted flipped, which mirrors its holes (they are
# within 0.15 mm of this either way; 3.46 mm holes on M3 screws take that up).
STACK_HOLES = [(2.66, 2.66), (30.47, 2.66), (2.66, 108.22), (30.47, 108.22)]
J5_FRAME = (7.6, 103.5)                   # J5 pin 1; pins run +x at 2.54 (same spot on the deck)
YB = 92.0                                 # barrier centre line
GAP = 6.0
SLOT_X = (8.0, 34.0)                      # slot under U1 and U2
RES = "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
ACLF_Y = 52.0                             # Active (after the fuse) runs across here, between PS3 and PS2


def P(x, y):
    return VECTOR2I(FromMM(x), FromMM(y))


def S(x, y):                              # 4G-board frame -> base
    return SX + x, SY + y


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
    for n in ["VBUS", "5V_IN", "GND", "N", "I"]:
        ns.SetNetclassPatternAssignment(n, "Power")
    mn = pcbnew.NETCLASS("Mains")
    mn.SetTrackWidth(FromMM(1.0)); mn.SetClearance(FromMM(2.4))
    mn.SetViaDiameter(FromMM(1.2)); mn.SetViaDrill(FromMM(0.6))
    ns.SetNetclass("Mains", mn)
    for n in ["AC_L", "AC_LF"]:
        ns.SetNetclassPatternAssignment(n, "Mains")

    nets = {}
    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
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

    def padxy(f, num):
        p = next(p for p in f.Pads() if p.GetNumber() == num)
        return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)

    def opto(lib, name, ref, value, x, hv_pins, lv_pins, padnets):
        """A DIP across the horizontal barrier: hv_pins' row at YB-3.81, lv_pins' row at YB+3.81."""
        f = fp(lib, name, ref, value, x, YB - 3.81, 90, padnets)
        if padxy(f, hv_pins[0])[1] > padxy(f, lv_pins[0])[1]:
            f.SetOrientationDegrees(270)
        hx, hy = padxy(f, hv_pins[0])
        f.Move(VECTOR2I(FromMM(x - hx), FromMM((YB - 3.81) - hy)))
        return f

    # ---------- mains side: terminal, fuse, supplies (right-hand part, clear of the stack) ----------
    j1 = fp("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal",
            "J1", "I N A", 52, 9, 0, {"1": "I", "2": "N", "3": "AC_L"})
    f1 = fp("Fuse", "Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open",
            "F1", "OGN 1A T 5x20", 77, 16, 270, {"1": "AC_L", "2": "AC_LF"})
    if padxy(f1, "2")[1] < padxy(f1, "1")[1]:
        f1.SetOrientationDegrees(90)
    x1, y1 = padxy(f1, "1"); f1.Move(VECTOR2I(FromMM(77 - x1), FromMM(16 - y1)))
    f1.Reference().SetVisible(False)
    ps3 = fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-02-xx_THT",
             "PS3", "IRM-02-5", 66, 18, 270, {"1": "N", "2": "AC_LF", "3": "N", "4": "TEST_SRC"})
    ps2 = fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-10-xx_THT",
             "PS2", "IRM-10-5", 66, 61, 270, {"1": "N", "2": "AC_LF", "3": "GND", "4": "5V_IN"})

    # ---------- mains side under the stack: alarm input and remote-test output (all low parts) ----------
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q1", "BC548", 12, 20, 0, {"1": "I", "2": "Q1B", "3": "Q1E"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q2", "BC548", 22, 26, 0, {"1": "Q1B", "2": "Q1E", "3": "LED_A"})
    fp("Resistor_THT", RES, "R1", "10k", 9, 33, 0, {"1": "I", "2": "Q1B"})
    fp("Resistor_THT", RES, "R2", "220R", 9, 40, 0, {"1": "Q1E", "2": "LED_A"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N4004", 9, 47, 0, {"1": "LED_A", "2": "N"})
    fp("Resistor_THT", RES, "R5", "220R", 24, 58, 0, {"1": "TEST_D", "2": "I"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D3", "1N5819", 24, 65, 0, {"1": "TEST_D", "2": "TEST_V"})
    fp("Resistor_THT", RES, "R9", "10k", 24, 72, 0, {"1": "TEST_V", "2": "N"})

    # ---------- across the barrier ----------
    opto("Package_DIP", "DIP-6_W7.62mm", "U1", "4N25", 12, ["1"], ["4"],
         {"1": "LED_A", "2": "N", "5": "IO32", "4": "GND"})
    opto("Package_DIP", "DIP-4_W7.62mm", "U2", "AQY212EH", 26, ["4"], ["1"],
         {"1": "LED_T", "2": "GND", "3": "TEST_V", "4": "TEST_SRC"})

    # ---------- LV strip ----------
    fp("Resistor_THT", RES, "R10", "470R", 38, 98, 0, {"1": "IO21", "2": "LED_T"})
    fp("Resistor_THT", RES, "R8", "10k", 38, 102, 0, {"1": "IO21", "2": "GND"})
    fp("Resistor_THT", RES, "R6", "10k", 42, 108, 0, {"1": "5V_IN", "2": "IO39"})
    fp("Resistor_THT", RES, "R7", "10k", 42, 113, 0, {"1": "IO39", "2": "GND"})
    fp("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm", "C2", "10u 16V", 58, 110, 0, {"1": "5V_IN", "2": "GND"})
    fp("Package_TO_SOT_SMD", "TSOT-23-6", "U3", "LTC4412", 65, 113, 0,
       {"1": "5V_IN", "2": "GND", "3": "GND", "5": "GATE", "6": "VBUS"})
    fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "DMG2305UX", 71, 113, 0, {"1": "GATE", "2": "VBUS", "3": "5V_IN"})
    fp("Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", "C3", "470u 10V", 76, 108, 0, {"1": "VBUS", "2": "GND"})
    link = {"1": "VBUS", "2": "VBUS", "3": "GND", "4": "GND", "5": "IO32", "6": "IO21", "7": "IO39", "8": "GND"}
    jx, jy = S(*J5_FRAME)
    fp("Connector_PinSocket_2.54mm", "PinSocket_1x08_P2.54mm_Vertical", "J5", "LINK TO DECK", jx, jy, 90, link)

    # ---------- holes: the 4G board's four (go right up through the stack) + three for the base ----------
    holes = [S(x, y) for x, y in STACK_HOLES] + [(80, 4), (80, 116.5), (44, 72)]
    for i, (x, y) in enumerate(holes):
        h = fp("MountingHole", "MountingHole_3.2mm_M3", f"H{i+1}", "M3", x, y)
        h.Reference().SetVisible(False); h.Value().SetVisible(False)

    # ---------- hand-routed Active ----------
    def track(netname, pts, layer=pcbnew.F_Cu, width=1.0):
        for p1, p2 in zip(pts, pts[1:]):
            tr = pcbnew.PCB_TRACK(board)
            tr.SetStart(P(*p1)); tr.SetEnd(P(*p2)); tr.SetWidth(FromMM(width)); tr.SetLayer(layer)
            tr.SetNet(net(netname)); tr.SetLocked(True); board.Add(tr)
    for netname, pts in active_routes(padxy(j1, "3"), padxy(f1, "1"), padxy(f1, "2"), padxy(ps3, "2"), padxy(ps2, "2")):
        track(netname, pts)

    # ---------- outline, slot, barrier ----------
    def edge_poly(pts):
        for p1, p2 in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(P(*p1)); s.SetEnd(P(*p2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            board.Add(s)
    edge_poly([(0, 0), (W, 0), (W, H), (0, H)])
    edge_poly([(SLOT_X[0], YB - 0.75), (SLOT_X[1], YB - 0.75), (SLOT_X[1], YB + 0.75), (SLOT_X[0], YB + 0.75)])
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in [(0, YB - GAP / 2), (W, YB - GAP / 2), (W, YB + GAP / 2), (0, YB + GAP / 2)]:
        o.Append(FromMM(x), FromMM(y))
    z.SetZoneName("ISOLATION BARRIER"); board.Add(z)

    # ---------- silkscreen ----------
    def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS, bold=False, angle=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(size * 0.15))
        t.SetBold(bold)
        if angle: t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        board.Add(t); return t
    jxs = [padxy(j1, n)[0] for n in "123"]
    for lab, x in zip("INA", jxs):
        text(lab, x, 2.4, 1.5, bold=True)
    text("240V AC IN", 70, 2.4, 0.9, bold=True)
    text("F1  1A T 250V", 71.0, 27, 0.8, angle=90)
    text("DANGER 240V SIDE", 20, 86.2, 1.2, bold=True)
    text("CLASS II - NO EARTH", 62, 54.6, 0.8)
    text("REMOTE TEST", 29, 77.0, 0.8)
    text("ISOLATION", 47, 92, 0.9)
    text("LOW VOLTAGE (ELV)", 22, 114.8, 1.0, bold=True)
    text("J5 TO DECK", 13.4, 103.2, 0.8, bold=True)
    text("1-2 VBUS 3-4 GND 5 IO32 6 IO21 7 IO39 8 GND", 22.5, 104.8, 0.8)
    text("IDEAL DIODE", 68, 117.6, 0.8)
    text("OSCAR-4G  BASE rev D", 44, 118.6, 0.9, bold=True)
    text("4G BOARD ABOVE - ANTENNA END ^", 21, 1.6, 0.8)
    for i, line in enumerate(["Oscar-4G stack", "base (mains) rev D  Nov 2026"]):
        bt = text(line, 62, 116 + i * 1.6, 0.9, layer=pcbnew.B_SilkS); bt.SetMirrored(True)
    for f in board.GetFootprints():
        r = f.GetReference()
        if r == "J1": f.Reference().SetVisible(False)
        if r == "PS2": f.Reference().SetPosition(P(64, 80))
        if r == "PS3": f.Reference().SetPosition(P(58, 32))
        if r == "J5": f.Reference().SetVisible(False)
        if r == "C3": f.Reference().SetPosition(P(76, 114))
        if r == "R8": f.Reference().SetPosition(P(35.4, 102))
        if r == "R10": f.Reference().SetPosition(P(35.4, 98))
    board.Save(PCB)
    print("saved", PCB, "dsn:", pcbnew.ExportSpecctraDSN(board, DSN))


def active_routes(j1a, f1in, f1out, ps3l, ps2l):
    ax, ay = j1a
    return [
        ("AC_L", [(ax, ay), (ax + 8, ay), f1in]),
        ("AC_LF", [f1out, (f1out[0], ACLF_Y), (ps3l[0], ACLF_Y), ps3l]),
        ("AC_LF", [(ps2l[0], ACLF_Y), ps2l]),
    ]


def _sexp(text):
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
    board = pcbnew.LoadBoard(PCB)
    board.GetDesignSettings().m_TrackMinWidth = FromMM(0.2)
    mm = lambda v: (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))
    pos = {}
    for f in board.GetFootprints():
        for pd in f.Pads():
            pos.setdefault((f.GetReference(), pd.GetNumber()), []).append(mm(pd.GetPosition()))
    act = active_routes(pos[("J1", "3")][0], pos[("F1", "1")][0], pos[("F1", "2")][0], pos[("PS3", "2")][0], pos[("PS2", "2")][0])
    import_ses(board, SES, act)
    board.Save(PCB)


def import_ses(board, ses_path, fixed=()):
    ses = _sexp(open(ses_path, encoding="utf-8").read())
    routes = next(x for x in ses if isinstance(x, list) and x[0] == "routes")
    res = next(x for x in routes if isinstance(x, list) and x[0] == "resolution")
    scale = {"um": 1e-3, "mm": 1.0, "mil": 0.0254}[res[1]] / float(res[2])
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
        t.SetLayer(layer); t.SetNet(board.FindNet(netname)); t.SetLocked(locked); board.Add(t)
    nw = next(x for x in routes if isinstance(x, list) and x[0] == "network_out")
    nwires = nvias = 0
    for n in nw[1:]:
        if n[1] in ("AC_L", "AC_LF"):
            continue
        for item in n[2:]:
            if item[0] == "wire":
                path = item[1]; width = float(path[2]) * scale
                xy = [float(v) * scale for v in path[3:]]
                pts = [(xy[i], -xy[i + 1]) for i in range(0, len(xy), 2)]
                for a, b in zip(pts, pts[1:]):
                    seg(n[1], a, b, width, layers[path[1]]); nwires += 1
            elif item[0] == "via":
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(P(float(item[2]) * scale, -float(item[3]) * scale))
                d = vias.get(item[1], 0.9)
                v.SetWidth(FromMM(d)); v.SetDrill(FromMM(round(d / 2, 2)))
                v.SetNet(board.FindNet(n[1])); board.Add(v); nvias += 1
    for netname, pts in fixed:
        for a, b in zip(pts, pts[1:]):
            seg(netname, a, b, 1.0, pcbnew.F_Cu, True)
    print(f"imported {nwires} track segments, {nvias} vias")


if __name__ == "__main__":
    {"place": place, "import": do_import}[sys.argv[1]]()

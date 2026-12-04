"""Oscar-4G opto board, rev C: builds the KiCad board from scratch.

Run with KiCad's own Python:
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build.py place     -> opto-interface.kicad_pcb + .dsn
  (Freerouting routes the .dsn into a .ses)
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build.py import    -> tracks from the .ses into the board

Rev C (24 Nov 2026), changed from rev B:
  - F1: a covered Schurter OGN 0031.8201 holder (pins 22.5 mm apart) + clear cover 0853.0551, instead of
    two open Littelfuse clips. No exposed Active once the cover is on.
  - D2 (1N5822 diode / wire link) replaced by an ideal diode: U3 LTC4412 + Q4 DMG2305UX P-FET.
    Blocks back-feed like the diode but drops ~0.1 V at the modem's 2 A peaks instead of ~0.5 V.
  - Remote test: the $27 isolated RECOM (PS1) is gone. A Mean Well IRM-02-5 (PS3) on the I/N side makes
    5 V referenced to N, and an AQY212EH photoMOS relay (U2, 5 kV) switches it onto I when IO21 is HIGH.
    Trade-off: the remote test now needs mains present (it no longer runs from the battery in a
    blackout). Alarm detection and mains-loss reporting are unchanged and still work in a blackout.
    Q3, R4 and PS1 are gone; R8 stays as the IO21 pull-down; R10 470R drives U2's LED.
  - Board 100 x 100 mm (was 100 x 74) to fit PS3. Still inside JLC's cheapest 100 x 100 size.
  - Silkscreen: "OSCAR-4G OPTO rev C". No Mr Sparky name on the board.

Circuit (DESIGN.md 8b/8e).

  I/N side (left of the slot). In a lost neutral I and N sit at 240 V to earth, so this side is
  treated as mains.
    J1 A, N, I.  F1 1 A slow-blow on A -> PS2 IRM-10-5 and PS3 IRM-02-5 (both Class II, no earth pin).
    Alarm input: I -> Q1/Q2 BC548 current limiter (R1 10k, R2 220R, ~3 mA) -> U1 4N25 LED -> N.
                 D1 1N4004 across the LED (cathode on pin 1) in case I ever goes negative.
    Remote-test output: PS3 +Vo (TEST_SRC) -> U2 output -> TEST_V -> D3 1N5819 -> R5 220R -> I.
                 PS3 -Vo -> N. R9 10k bleeds TEST_V to N so it drops fast when the test ends.
                 D3 stops the alarm's own interconnect voltage feeding back into PS3.
  Isolation slot: 1.5 mm milled slot under U1 and U2, plus a 6 mm copper keep-out the full height.
    Only U1 (4N25, 5.3 kV), U2 (AQY212EH, 5 kV) and PS2 (Mean Well IRM-10, 3 kVAC) cross it.
  Low-voltage side (right)
    PS2 +V (5V_IN) -> Q4 P-FET (drain on 5V_IN, source on VBUS) -> VBUS, C3 470u.
                 U3 LTC4412: VIN = 5V_IN, SENSE = VBUS, GATE -> Q4 gate, CTL = GND, STAT unused.
                 C2 10u on 5V_IN.
    U1 output: pin 5 -> IO32 (R3 10k pull-up to the 4G board's 3V3, C1 100n), pin 4 -> GND.
    Remote test: IO21 -> R10 470R -> U2 LED (pin 1), pin 2 -> GND. R8 10k pull-down: floating IO21 = off.
    Power sense: VBUS -> R6 10k -> IO39 -> R7 10k -> GND.
    Link to the 4G board: J3 RJ45, or J4 solder pads for a cut Cat6 lead. Same pinout (T568A colours):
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

W, H = 100.0, 100.0     # board size, mm (rev C: taller, to fit PS3)
X0 = 42.0               # centre line of the isolation slot
SLOT_Y = (7.0, 26.0)    # slot under U1 (pins y 12..17) and U2 (pins y 21.5..24)
MID_HOLE = (X0, 33.0)   # support in the middle of the barrier, below the slot
GAP = 6.0               # copper keep-out width across the slot (39..45)
RES = "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
F1_X, F1_Y1 = 5.5, 21.0                 # fuse holder: pin 1 here, pin 2 22.5 mm below
PS3_AT = (8.0, 50.0)                    # IRM-02-5 pin 1
PS2_AT = (14.0, 81.0)                   # IRM-10-5 pin 1
ACLF_X = 2.5                            # Active (after the fuse) runs down the left edge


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
    for n in ["VBUS", "5V_IN", "GND", "3V3", "N", "I"]:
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

    def padxy(f, num):
        p = next(p for p in f.Pads() if p.GetNumber() == num)
        return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)

    # ---------- 240 V / I-N side ----------
    fp("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal",
       "J1", "A N I", 10, 13, 0, {"1": "AC_L", "2": "N", "3": "I"})
    # Covered fuse holder, running downwards: pin 1 (in from A) at the top, pin 2 (to the supplies) below.
    f1 = fp("Fuse", "Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open",
            "F1", "OGN 1A T 5x20", F1_X, F1_Y1, 270, {"1": "AC_L", "2": "AC_LF"})
    if padxy(f1, "2")[1] < padxy(f1, "1")[1]:
        f1.SetOrientationDegrees(90)
    x1, y1 = padxy(f1, "1")
    f1.Move(VECTOR2I(FromMM(F1_X - x1), FromMM(F1_Y1 - y1)))
    f1.Reference().SetVisible(False)
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-02-xx_THT",
       "PS3", "IRM-02-5", PS3_AT[0], PS3_AT[1], 0, {"1": "N", "2": "AC_LF", "3": "N", "4": "TEST_SRC"})
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-10-xx_THT",
       "PS2", "IRM-10-5", PS2_AT[0], PS2_AT[1], 0, {"1": "N", "2": "AC_LF", "3": "GND", "4": "5V_IN"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q1", "BC548", 25.5, 10, 0, {"1": "I", "2": "Q1B", "3": "Q1E"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q2", "BC548", 28.04, 17, 0, {"1": "Q1B", "2": "Q1E", "3": "LED_A"})
    fp("Resistor_THT", RES, "R1", "10k", 14, 21, 0, {"1": "I", "2": "Q1B"})
    fp("Resistor_THT", RES, "R2", "220R", 24, 24, 0, {"1": "Q1E", "2": "LED_A"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N4004", 25, 29, 0, {"1": "LED_A", "2": "N"})
    fp("Resistor_THT", RES, "R5", "220R", 12, 33, 0, {"1": "TEST_D", "2": "I"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D3", "1N5819", 13, 37.5, 0, {"1": "TEST_D", "2": "TEST_V"})
    fp("Resistor_THT", RES, "R9", "10k", 25, 33.5, 0, {"1": "TEST_V", "2": "N"})

    # ---------- across the slot ----------
    fp("Package_DIP", "DIP-6_W7.62mm", "U1", "4N25", X0 - 3.81, 12, 0,
       {"1": "LED_A", "2": "N", "5": "IO32", "4": "GND"})
    # AQY212EH: LED (pins 1, 2) on the low-voltage side, MOSFET output (pins 3, 4) on the I/N side.
    fp("Package_DIP", "DIP-4_W7.62mm", "U2", "AQY212EH", X0 + 3.81, 24, 180,
       {"1": "LED_T", "2": "GND", "3": "TEST_V", "4": "TEST_SRC"})

    # ---------- low-voltage side ----------
    fp("Resistor_THT", RES, "R3", "10k", 50, 6, 0, {"1": "IO32", "2": "3V3"})
    fp("Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P5.00mm", "C1", "100n", 51, 12, 0, {"1": "IO32", "2": "GND"})
    fp("Resistor_THT", RES, "R6", "10k", 50, 19, 0, {"1": "VBUS", "2": "IO39"})
    fp("Resistor_THT", RES, "R7", "10k", 50, 24, 0, {"1": "IO39", "2": "GND"})
    fp("Resistor_THT", RES, "R10", "470R", 50, 29.5, 0, {"1": "IO21", "2": "LED_T"})
    fp("Resistor_THT", RES, "R8", "10k", 50, 34.5, 0, {"1": "IO21", "2": "GND"})
    # Ideal diode (replaces D2): Q4 drain on 5V_IN, source on VBUS; U3 drives its gate.
    fp("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm", "C2", "10u 16V", 60, 75, 0, {"1": "5V_IN", "2": "GND"})
    fp("Package_TO_SOT_SMD", "TSOT-23-6", "U3", "LTC4412", 64, 82, 0,
       {"1": "5V_IN", "2": "GND", "3": "GND", "5": "GATE", "6": "VBUS"})
    fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "DMG2305UX", 70, 82, 0, {"1": "GATE", "2": "VBUS", "3": "5V_IN"})
    fp("Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", "C3", "470u 10V", 76, 90, 0, {"1": "VBUS", "2": "GND"})
    link = {"1": "VBUS", "2": "VBUS", "3": "GND", "4": "IO32", "5": "3V3", "6": "GND", "7": "IO39", "8": "IO21"}
    rj = fp("Connector_RJ", "RJ45_Amphenol_54602-x08_Horizontal", "J3", "RJ45 to 4G board", 0, 0, 90, link)
    bb = rj.GetBoundingBox(False)   # opening on the right-hand board edge
    rj.Move(VECTOR2I(FromMM(W - 1.0) - bb.GetRight(), FromMM(17.0) - bb.GetCenter().y))
    fp("Connector_PinHeader_2.54mm", "PinHeader_1x08_P2.54mm_Vertical", "J4", "Cat6 solder pads", 80, 31, 0, link).Reference().SetVisible(False)

    # Corners, plus four inboard supports: middle of the barrier, beside the supplies, right edge.
    # Use NYLON standoffs and screws: H5 and H8 sit on or beside the 240 V side.
    for i, (x, y) in enumerate([(4, 4), (W - 4, 4), (6, H - 3), (W - 4, H - 4), MID_HOLE, (62, 66), (94, 40), (29, 42.5)]):
        h = fp("MountingHole", "MountingHole_3.2mm_M3", f"H{i+1}", "M3", x, y)
        h.Reference().SetVisible(False); h.Value().SetVisible(False)

    # ---------- hand-routed Active (fuse in, fuse out to both supplies) ----------
    def track(netname, pts, layer=pcbnew.F_Cu, width=1.0):
        for p1, p2 in zip(pts, pts[1:]):
            tr = pcbnew.PCB_TRACK(board)
            tr.SetStart(P(*p1)); tr.SetEnd(P(*p2)); tr.SetWidth(FromMM(width)); tr.SetLayer(layer)
            tr.SetNet(net(netname)); tr.SetLocked(True)
            board.Add(tr)
    for netname, pts in active_routes(padxy(board.FindFootprintByReference("J1"), "1"), padxy(f1, "1"), padxy(f1, "2"),
                                      padxy(board.FindFootprintByReference("PS3"), "2"),
                                      padxy(board.FindFootprintByReference("PS2"), "2")):
        track(netname, pts)          # routed here so Freerouting avoids them; re-added on import

    # ---------- outline and isolation slot ----------
    def edge_poly(pts):
        for p1, p2 in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(P(*p1)); s.SetEnd(P(*p2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            board.Add(s)
    edge_poly([(0, 0), (W, 0), (W, H), (0, H)])
    # Milled slot under the two optos only. The 6 mm keep-out does the isolation along the rest
    # of the barrier; a full-length slot would leave the board hinged on thin bridges.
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
    text("240V AC IN", 15.08, 2.6, 0.9, bold=True)
    text("DANGER 240V SIDE", 20, 97.8, 1.2, bold=True)
    text("CLASS II - NO EARTH", 20, 44.6, 0.8)
    text("SLOT", X0, 2.5, 0.9); text("ISOLATION", X0 + 9, 97.8, 0.9)
    text("LOW VOLTAGE ONLY", 70, 3.0, 1.1, bold=True)
    text("OSCAR-4G  OPTO rev C", 79, 97.8, 0.9, bold=True)
    ft = text("F1  1A T 250V", 11.6, 27, 0.8)                      # fuse rating, beside the holder
    ft.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    text("REMOTE TEST", 18, 40.6, 0.8)
    text("IDEAL DIODE", 68, 76.8, 0.8)
    text("TO 4G BOARD (CAT6 T568A)", 89, 26.2, 0.8)                    # under J3
    jt = text("J4 = J3 PINS  T568A", 77.4, 39.9, 0.8)
    jt.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    t568a = ["WH/GN", "GN", "WH/OR", "BL", "WH/BL", "OR", "WH/BR", "BR"]
    for k, sig in enumerate(["VBUS", "VBUS", "GND", "IO32", "3V3", "GND", "IO39", "IO21"]):
        lt = text(f"{k + 1} {sig} {t568a[k]}", 82.0, 31 + k * 2.54, 0.8)
        lt.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    sn = pcbnew.PCB_SHAPE(board); sn.SetShape(pcbnew.SHAPE_T_RECT)    # serial number patch
    sn.SetStart(P(84.5, 59.5)); sn.SetEnd(P(95.5, 64.5)); sn.SetLayer(pcbnew.F_SilkS)
    sn.SetWidth(FromMM(0.15)); sn.SetFilled(True); board.Add(sn)
    text("S/N", 90, 58.0, 0.9, bold=True)
    for i, line in enumerate(["Oscar-4G", "opto board rev C  Nov 2026"]):
        bt = text(line, 85, 66.5 + i * 1.6, 0.9, layer=pcbnew.B_SilkS)
        bt.SetMirrored(True)
    for f in board.GetFootprints():
        r = f.GetReference()
        if r == "J1": f.Reference().SetVisible(False)              # A N I says it all
        if r == "PS2": f.Reference().SetPosition(P(33, 86))
        if r == "PS3": f.Reference().SetPosition(P(22, 58))

    board.Save(PCB)
    print("saved", PCB, "dsn:", pcbnew.ExportSpecctraDSN(board, DSN))


def active_routes(j1a, f1in, f1out, ps3l, ps2l):
    """Active, as straight segments: terminal -> fuse; fuse -> down the left edge -> both supplies."""
    ax, ay = j1a
    return [
        ("AC_L", [(ax, ay), (ax, ay + 4), f1in]),
        ("AC_LF", [f1out, (ACLF_X, f1out[1] + 3), (ACLF_X, ps3l[1]), (ACLF_X, ps2l[1]), ps2l]),
        ("AC_LF", [(ACLF_X, ps3l[1]), ps3l]),
    ]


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
    routes_active = active_routes(pos[("J1", "1")][0], pos[("F1", "1")][0], pos[("F1", "2")][0],
                                  pos[("PS3", "2")][0], pos[("PS2", "2")][0])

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

    for netname, pts in routes_active:                # Active: wide, 2.4 mm clear of everything
        for a, b in zip(pts, pts[1:]):
            seg(netname, a, b, 1.0, pcbnew.F_Cu, True)
    board.Save(PCB)
    print(f"imported {nwires} track segments, {nvias} vias")


if __name__ == "__main__":
    {"place": place, "import": do_import}[sys.argv[1]]()

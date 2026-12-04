"""Oscar-4G stacked set, rev D: the ELV DECK. Exactly the 4G board's outline and holes.

  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build_deck.py place
  java -jar freerouting.jar --gui.enabled=false -de deck.dsn -do deck.ses --router.autorouter.max_passes=30
  "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" build_deck.py import

The 4G board (T-A7670) sits on top, FLIPPED: battery holder facing up, components facing down, its pin
headers soldered on the component side pointing down into the two 16-way sockets here. Flipping swaps
its rows left to right, so seen from above: PX on the LEFT (PX1 at the antenna end), PY on the RIGHT
(PY16 at the antenna end). Pin functions from the maker's schematic (T-A7670X V1.4):
  PX: 1 TXD 2 RXD 3 3V3 4 GND 5 IO22 6 IO21 7 IO23 8 IO19 9 IO18 10 IO5 11 IO39 12 IO36 13 IO0 14 EN 15 GND 16 VBUS
  PY: 1 VBAT 2 IO12 3 IO13 4 IO14 5 IO15 6 IO2 7 IO4 8 IO27 9 IO26 10 IO25 11 IO35 12 IO34 13 IO33 14 IO32 15 GND 16 3V3
Nothing on this board is mains. It carries R3 (IO32 pull-up to the 4G board's 3V3) and C1, and J5,
8 pins of ELV down to the base:  1 VBUS  2 VBUS  3 GND  4 GND  5 IO32  6 IO21  7 IO39  8 GND
"""
import sys, os
import pcbnew
from pcbnew import VECTOR2I, FromMM
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_base as B

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "deck.kicad_pcb")
DSN = os.path.join(HERE, "deck.dsn")
SES = os.path.join(HERE, "deck.ses")
FPDIR = B.FPDIR
DX = 1.5                                   # deck is 1.5 mm wider than the 4G board each side (pads clear of the edge)
W, H = 33.13 + 2 * DX, 110.54              # the 4G board is 33.13 x 110.54 (maker's DXF)
ROW_L, ROW_R, ROW_Y = 1.327 + DX, 31.807 + DX, 7.26  # header rows: x, and y of the top pin
P = B.P


def place():
    board = pcbnew.NewBoard(PCB)
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = FromMM(0.2); ds.m_MinClearance = FromMM(0.2)
    ns = ds.m_NetSettings
    dflt = ns.GetDefaultNetclass()
    dflt.SetTrackWidth(FromMM(0.4)); dflt.SetClearance(FromMM(0.25))
    dflt.SetViaDiameter(FromMM(0.8)); dflt.SetViaDrill(FromMM(0.4))
    pw = pcbnew.NETCLASS("Power")
    pw.SetTrackWidth(FromMM(0.8)); pw.SetClearance(FromMM(0.25))
    pw.SetViaDiameter(FromMM(1.0)); pw.SetViaDrill(FromMM(0.5))
    ns.SetNetclass("Power", pw)
    for n in ["VBUS", "GND"]:
        ns.SetNetclassPatternAssignment(n, "Power")
    nets = {}
    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
        return nets[name]
    def fp(lib, name, ref, value, x, y, rot=0, padnets=None):
        f = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
        if f is None:
            raise SystemExit(f"footprint not found: {lib}:{name}")
        f.SetReference(ref); f.SetValue(value); f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
        board.Add(f)
        for pad in f.Pads():
            n = (padnets or {}).get(pad.GetNumber())
            if n: pad.SetNet(net(n))
        return f

    px = {"3": "3V3", "4": "GND", "6": "IO21", "11": "IO39", "15": "GND", "16": "VBUS"}          # pad n = PXn
    py = {"1": "3V3", "2": "GND", "3": "IO32"}                                                  # pad n = PY(17-n)
    fp("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical", "J1", "PX (4G board)", ROW_L, ROW_Y, 0, px)
    fp("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical", "J2", "PY (4G board)", ROW_R, ROW_Y, 0, py)
    fp("Resistor_SMD", "R_1206_3216Metric", "R3", "10k", 26.5 + DX, 13.5, 90, {"1": "IO32", "2": "3V3"})
    fp("Capacitor_SMD", "C_1206_3216Metric", "C1", "100n", 22.5 + DX, 13.5, 90, {"1": "IO32", "2": "GND"})
    link = {"1": "VBUS", "2": "VBUS", "3": "GND", "4": "GND", "5": "IO32", "6": "IO21", "7": "IO39", "8": "GND"}
    jx, jy = B.J5_FRAME[0] + DX, B.J5_FRAME[1]
    fp("Connector_PinHeader_2.54mm", "PinHeader_1x08_P2.54mm_Vertical", "J5", "LINK TO BASE", jx, jy, 90, link)
    for i, (x, y) in enumerate(B.STACK_HOLES):
        h = fp("MountingHole", "MountingHole_3.2mm_M3", f"H{i+1}", "M3", x + DX, y)
        h.Reference().SetVisible(False); h.Value().SetVisible(False)

    for p1, p2 in zip(*(lambda q: (q, q[1:] + q[:1]))([(0, 0), (W, 0), (W, H), (0, H)])):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*p1)); s.SetEnd(P(*p2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1)); board.Add(s)

    # no tracks within 0.6 mm of the edge (Freerouting otherwise hugs it)
    for x1, y1, x2, y2 in [(0, 0, W, 0.6), (0, H - 0.6, W, H), (0, 0, 0.6, H), (W - 0.6, 0, W, H)]:
        z = pcbnew.ZONE(board); z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
            o.Append(FromMM(x), FromMM(y))
        board.Add(z)

    for layer in (pcbnew.B_Cu, pcbnew.F_Cu):   # ground pour on both layers, inside the 0.6 mm edge border
        gz = pcbnew.ZONE(board)
        gz.SetLayer(layer); gz.SetNet(net("GND")); gz.SetLocalClearance(FromMM(0.3))
        gz.SetMinThickness(FromMM(0.25)); gz.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        go = gz.Outline(); go.NewOutline()
        for x, y in [(0.6, 0.6), (W - 0.6, 0.6), (W - 0.6, H - 0.6), (0.6, H - 0.6)]:
            go.Append(FromMM(x), FromMM(y))
        board.Add(gz)

    def text(s, x, y, size=0.9, layer=pcbnew.F_SilkS, bold=False, angle=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(size * 0.15)); t.SetBold(bold)
        if angle: t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        board.Add(t); return t
    text("ANTENNA END", W / 2, 1.4, 0.8, bold=True)
    text("PX", ROW_L + 2.6, 5.4, 0.8, bold=True); text("PY", ROW_R - 2.6, 5.4, 0.8, bold=True)
    text("4G BOARD ON TOP", W / 2, 56, 0.9, bold=True)
    text("BATTERY UP", W / 2, 57.8, 0.9, bold=True)
    text("PX16 = VBUS", ROW_L + 7.0, 45.4, 0.8)
    text("ELV ONLY", W / 2, 66, 0.9, bold=True)
    text("NO MAINS", W / 2, 67.8, 0.9, bold=True)
    text("J5 TO BASE", W / 2, 100.4, 0.8, bold=True)
    text("1 VBUS 2 VBUS 3 GND 4 GND", W / 2, 106.6, 0.8)
    text("5 IO32 6 IO21 7 IO39 8 GND", W / 2, 108.1, 0.8)
    text("OSCAR-4G", W / 2, 80, 0.9, bold=True)
    text("ELV DECK rev D", W / 2, 81.8, 0.9, bold=True)
    bt = text("Oscar-4G stack  ELV deck rev D  Nov 2026", W / 2, 60, 0.9, layer=pcbnew.B_SilkS, angle=90)
    bt.SetMirrored(True)
    for f in board.GetFootprints():
        if f.GetReference() in ("J1", "J2", "J5"):
            f.Reference().SetVisible(False)
    board.Save(PCB)
    print("saved", PCB, "dsn:", pcbnew.ExportSpecctraDSN(board, DSN))


def do_import():
    board = pcbnew.LoadBoard(PCB)
    board.GetDesignSettings().m_TrackMinWidth = FromMM(0.2)
    B.import_ses(board, SES)
    board.Save(PCB)


if __name__ == "__main__":
    {"place": place, "import": do_import}[sys.argv[1]]()

"""Oscar-4G rev F: ONE board, everything 240 V on it, the 4G board (T-A7670) plugged straight on top.

  python build.py place ; freerouting -de rev-f.dsn -do rev-f.ses ; python build.py import

  Seen from above:
    left column (x 0..42): 240 V. Nothing above it, so the fuse is reachable and the IRM-10 can stand tall.
        J1 upright pluggable header (Phoenix MSTBVA 2,5/3-G-5,08) along the short edge, bottom-left. The field tail
        (0.5 m 3-core flex, no green/yellow core) enters through a gland high in the short end wall and drops onto it;
        a straight-entry push-in plug takes the cores from the top, so it is terminated from above with the lid off.
        F1 OGN 1 A T. PS2 IRM-10-5 (5 V for the 4G board). PS3 IRM-02-5 (remote-test supply, N-referenced).
        Alarm input Q1/Q2/R1/R2/D1 -> U1 LED. Remote test U2 -> D3 -> R5 -> I, R9 bleed.
    top-left strip (y 0..17): low voltage. PS2 5 V out, ideal diode U3 + Q4 -> VBUS, C2, C3.
    right column (x 48..): low voltage only, under the 4G board. Two 16-way sockets take its own header pins
        (soldered pins-down, board flipped, battery up). Sense R6/R7, IO21 R8/R10, IO32 R3/C1.
  Barrier: 6 mm copper keep-out, L-shaped: across the left column at y 17..23, then down x 42..48.
  U1 and U2 straddle it over a milled slot. No 240 V anywhere under the 4G board.
"""
import sys, os
import pcbnew
from pcbnew import VECTOR2I, FromMM
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Board, P, RES, import_ses

HERE = os.path.dirname(os.path.abspath(__file__))
PCB, DSN, SES = (os.path.join(HERE, "rev-f." + e) for e in ("kicad_pcb", "dsn", "ses"))
LX, LW, LL = 49.0, 33.13, 110.54          # 4G board outline on this board
W, H = LX + LW + 1.5, LL                  # 1.5 mm margin beyond its PY row
ROW_L, ROW_R, ROW_Y = LX + 1.323, LX + 31.807, 7.26
BX = 45.0                                 # vertical barrier centre (keep-out 42..48)
BY = 20.0                                 # horizontal barrier centre (keep-out 17..23)
HOLES = [(LX + 2.66, 2.66), (LX + 30.47, 2.66), (LX + 2.66, 108.22), (LX + 30.47, 108.22), (3.0, 3.0), (40.0, 108.0)]


def place():
    B = Board(PCB)
    fp = B.fp
    # ---------- 240 V column ----------
    # J1: upright pluggable header; the plug on the field tail goes in from above (tail through a gland)
    fp("Connector_Phoenix_MSTB", "PhoenixContact_MSTBVA_2,5_3-G-5,08_1x03_P5.08mm_Vertical", "J1", "I N A",
       5.0, 105.5, 0, {"1": "I", "2": "N", "3": "AC_L"})          # along the short (bottom) edge, I N A left to right
    fp("Fuse", "Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open", "F1", "OGN 1A T", 30.0, 107.0, 90,
       {"1": "AC_L", "2": "AC_LF"})
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-10-xx_THT", "PS2", "IRM-10-5", 12.5, 50.5, 90,
       {"1": "N", "2": "AC_LF", "3": "GND", "4": "5V_IN"})
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-02-xx_THT", "PS3", "IRM-02-5", 4.8, 87.0, 90,
       {"1": "N", "2": "AC_LF", "3": "N", "4": "TEST_SRC"})
    fp("Resistor_THT", RES, "R1", "10k", 28.5, 26.5, 0, {"1": "I", "2": "Q1B"})
    fp("Resistor_THT", RES, "R2", "220R", 28.5, 31.0, 0, {"1": "Q1E", "2": "LED_A"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N4004", 28.5, 35.5, 0, {"1": "LED_A", "2": "N"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q1", "BC548", 29.5, 42.0, 0, {"1": "I", "2": "Q1B", "3": "Q1E"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q2", "BC548", 29.5, 49.0, 0, {"1": "Q1B", "2": "Q1E", "3": "LED_A"})
    fp("Resistor_THT", RES, "R5", "220R", 25.6, 62.0, 0, {"1": "TEST_D", "2": "I"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D3", "1N5819", 25.6, 66.5, 0, {"1": "TEST_D", "2": "TEST_V"})
    fp("Resistor_THT", RES, "R9", "10k", 25.6, 71.0, 0, {"1": "TEST_V", "2": "N"})
    # ---------- across the barrier: 240 V pins at x = BX-3.81, low-voltage pins at BX+3.81 ----------
    fp("Package_DIP", "DIP-6_W7.62mm", "U1", "4N25", BX - 3.81, 55.5, 0, {"1": "LED_A", "2": "N", "4": "GND", "5": "IO32"})
    fp("Package_DIP", "DIP-4_W7.62mm", "U2", "AQY212EH", BX + 3.81, 70.0, 180,
       {"1": "LED_T", "2": "GND", "3": "TEST_V", "4": "TEST_SRC"})
    # ---------- low voltage: top-left strip ----------
    fp("Package_TO_SOT_SMD", "TSOT-23-6", "U3", "LTC4412", 12.0, 4.0, 0,
       {"1": "5V_IN", "2": "GND", "3": "GND", "5": "GATE", "6": "VBUS"})
    fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "DMG2305UX", 17.5, 4.0, 0, {"1": "GATE", "2": "VBUS", "3": "5V_IN"})
    fp("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm", "C2", "10u 16V", 22.0, 3.5, 0, {"1": "5V_IN", "2": "GND"})
    fp("Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", "C3", "470u 10V", 30.0, 9.0, 0, {"1": "VBUS", "2": "GND"})
    # ---------- low voltage: under the 4G board ----------
    fp("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical", "J2", "PX (4G board)", ROW_L, ROW_Y, 0,
       {"3": "3V3", "4": "GND", "6": "IO21", "11": "IO39", "15": "GND", "16": "VBUS"})
    fp("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical", "J3", "PY (4G board)", ROW_R, ROW_Y, 0,
       {"1": "3V3", "2": "GND", "3": "IO32"})                       # pad n = PY(17-n): flipped board
    for ref, val, y, nets in [("R6", "10k", 50, ("5V_IN", "IO39")), ("R7", "10k", 54, ("IO39", "GND")),
                              ("R8", "10k", 58, ("IO21", "GND")), ("R10", "470R", 62, ("IO21", "LED_T")),
                              ("R3", "10k", 66, ("IO32", "3V3"))]:
        fp("Resistor_THT", RES, ref, val, 54.0, y, 0, {"1": nets[0], "2": nets[1]})
    fp("Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P2.50mm", "C1", "100n", 54.0, 70.0, 0, {"1": "IO32", "2": "GND"})
    for i, (x, y) in enumerate(HOLES):
        B.hole(i + 1, x, y)

    # ---------- outline, slot, barrier ----------
    B.edge_poly([(0, 0), (W, 0), (W, H), (0, H)])
    B.edge_poly([(BX - 0.75, 53.0), (BX + 0.75, 53.0), (BX + 0.75, 72.5), (BX - 0.75, 72.5)])
    B.keepout(0, BY - 3, BX + 3, BY + 3, "ISOLATION BARRIER")
    B.keepout(BX - 3, BY - 3, BX + 3, H, "ISOLATION BARRIER")
    for x1, y1, x2, y2 in [(0, 0, W, 0.6), (0, H - 0.6, W, H), (0, 0, 0.6, H), (W - 0.6, 0, W, H)]:
        B.keepout(x1, y1, x2, y2)

    # ---------- silkscreen ----------
    t = B.text
    t("LOW VOLTAGE", 20.0, 15.6, 0.9, bold=True)
    t("DANGER 240V", 31.0, 77.6, 1.1, bold=True)
    t("ISOLATION", BX, 40.0, 0.8, angle=90)
    for lab, x in zip(["I", "N", "A"], [5.0, 10.08, 15.16]):
        t(lab, x, 98.9, 1.3, bold=True)
    t("240V IN", 10.1, 92.4, 0.9, bold=True)
    t("TAIL FROM ABOVE", 10.1, 94.6, 0.8)
    t("F1 1A T 250V", 37.6, 96.0, 0.8, angle=90)
    t("CLASS II - NO EARTH", 31.0, 80.0, 0.8)
    t("4G BOARD ON TOP - BATTERY UP", LX + 16.5, 85.0, 0.9, bold=True)
    t("ANTENNA END", LX + 16.5, 1.2, 0.8)
    t("PX", ROW_L + 2.4, 5.2, 0.8, bold=True)
    t("PY", ROW_R - 2.4, 5.2, 0.8, bold=True)
    t("ELV ONLY UNDER 4G BOARD", LX + 16.5, 88.0, 0.8)
    t("OSCAR-4G rev F", LX + 16.5, 100.0, 1.0, bold=True)
    for i, line in enumerate(["Oscar-4G rev F", "single board  Nov 2026"]):
        t(line, LX + 16.5, 95 + i * 1.6, 0.9, layer=pcbnew.B_SilkS, mirrored=True)
    for f in B.b.GetFootprints():
        r = f.GetReference()
        if r in ("J1", "J2", "J3", "F1"):
            f.Reference().SetVisible(False)
        if r in ("R1", "R2", "D1", "R5", "D3", "R9", "R3", "R6", "R7", "R8", "R10"):   # label on the body
            f.Reference().SetPosition(f.GetBoundingBox(False, False).GetCenter())
            f.Reference().SetTextSize(VECTOR2I(FromMM(0.8), FromMM(0.8))); f.Reference().SetTextThickness(FromMM(0.12))
        if r == "C2":
            f.Reference().SetPosition(P(26.0, 2.0))
        if r == "C1":
            f.Reference().SetPosition(P(59.5, 70.0))
        if r == "PS2":
            f.Reference().SetPosition(P(14.0, 32.0))
        if r == "PS3":
            f.Reference().SetPosition(P(12.4, 74.0))
    fixed_tracks(B.b, B.net)
    B.save(DSN)


AC_LF_PATH = [(30.0, 84.5), (20.0, 84.5), (20.0, 87.0)]   # fuse out -> IRM-02, hand-routed


def fixed_tracks(board, netfn):
    for a, c in zip(AC_LF_PATH, AC_LF_PATH[1:]):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(P(*a)); tr.SetEnd(P(*c)); tr.SetWidth(FromMM(1.0)); tr.SetLayer(pcbnew.B_Cu)
        tr.SetNet(netfn("AC_LF")); tr.SetLocked(True); board.Add(tr)


def do_import():
    import_ses(PCB, SES, lambda b: fixed_tracks(b, b.FindNet))


if __name__ == "__main__":
    {"place": place, "import": do_import}[sys.argv[1]]()

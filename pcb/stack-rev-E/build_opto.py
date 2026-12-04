"""Oscar-4G rev E: the OPTO BOARD (top level, beside the 4G board). 35 x 99 mm.

  python build_opto.py place ; freerouting -de opto.dsn -do opto.ses ; python build_opto.py import

Top level, seen from above:   [ opto board ] [ 4G board, battery up ]     (2 mm apart)
Bottom level, underneath both: the power board (IRM-10-5, IRM-02-5).

This board is the only one the installer touches: the field terminal and the fuse are here, on top.
  Top part (y 0..33): LOW VOLTAGE.  J3 5V_IN/GND up from the power board. Ideal diode U3 + Q4 -> VBUS.
      Mains sense R6/R7 on 5V_IN -> IO39. IO21 -> R10 -> U2 LED, R8 pull-down. U1 out -> IO32, R3 pull-up, C1.
      J4 6-pin lead to the 4G board: 1 VBUS 2 GND 3 3V3 4 IO21 5 IO39 6 IO32
  Barrier: 6 mm keep-out across the full width, slot under U1/U2.
  Bottom part: 240 V.  J1 field terminal I N A at the bottom edge. F1 (Schurter OGN, 1 A T).
      Alarm input I -> Q1/Q2 limiter (R1, R2) -> U1 LED -> N, D1 across it.
      Remote test TEST_SRC -> U2 -> TEST_V -> D3 -> R5 -> I, R9 bleed.
      J2 3-way link down to the power board: AC_LF (fused Active), N, TEST_SRC.
"""
import sys, os
import pcbnew
from pcbnew import VECTOR2I, FromMM
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
PCB, DSN, SES = (os.path.join(HERE, "opto." + e) for e in ("kicad_pcb", "dsn", "ses"))
YB, GAP = 36.0, 6.0
SLOT_X = (5.0, 29.0)
TB3 = "TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal"
TB2 = "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"


def place():
    B = Board(PCB)
    fp, padxy = B.fp, B.padxy

    def opto(lib, name, ref, value, x, hv_pins, lv_pins, padnets):
        """A DIP across the barrier: low-voltage row at YB-3.81 (above), 240 V row at YB+3.81 (below)."""
        f = fp(lib, name, ref, value, x, YB + 3.81, 90, padnets)
        if padxy(f, hv_pins[0])[1] < padxy(f, lv_pins[0])[1]:
            f.SetOrientationDegrees(270)
        hx, hy = padxy(f, hv_pins[0])
        f.Move(VECTOR2I(FromMM(x - hx), FromMM((YB + 3.81) - hy)))
        return f

    # ---------- low voltage ----------
    fp("TerminalBlock_Phoenix", TB2, "J3", "5V IN", 6.05, 17.0, 90, {"1": "5V_IN", "2": "GND"})
    fp("Connector_PinHeader_2.54mm", "PinHeader_1x06_P2.54mm_Vertical", "J4", "TO 4G BOARD", 32.5, 8.6, 0,
       {"1": "VBUS", "2": "GND", "3": "3V3", "4": "IO21", "5": "IO39", "6": "IO32"})
    fp("Package_TO_SOT_SMD", "TSOT-23-6", "U3", "LTC4412", 15.5, 8.5, 0,
       {"1": "5V_IN", "2": "GND", "3": "GND", "5": "GATE", "6": "VBUS"})
    fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "DMG2305UX", 21.0, 8.5, 0, {"1": "GATE", "2": "VBUS", "3": "5V_IN"})
    fp("Capacitor_THT", "CP_Radial_D5.0mm_P2.00mm", "C2", "10u 16V", 13.5, 15.5, 0, {"1": "5V_IN", "2": "GND"})
    fp("Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", "C3", "470u 10V", 21.0, 16.0, 0, {"1": "VBUS", "2": "GND"})
    for ref, val, x, nets in [("R6", "10k", 2.2, ("5V_IN", "IO39")), ("R7", "10k", 7.6, ("IO39", "GND")),
                              ("R8", "10k", 13.0, ("IO21", "GND")), ("R10", "470R", 18.4, ("IO21", "LED_T")),
                              ("R3", "10k", 23.8, ("IO32", "3V3"))]:
        fp("Resistor_THT", RES_V, ref, val, x, 26.0, 0, {"1": nets[0], "2": nets[1]})
    fp("Capacitor_THT", "C_Disc_D3.0mm_W1.6mm_P2.50mm", "C1", "100n", 29.2, 26.0, 0, {"1": "IO32", "2": "GND"})

    # ---------- across the barrier ----------
    opto("Package_DIP", "DIP-6_W7.62mm", "U1", "4N25", 8.0, ["1"], ["4"],
         {"1": "LED_A", "2": "N", "5": "IO32", "4": "GND"})
    opto("Package_DIP", "DIP-4_W7.62mm", "U2", "AQY212EH", 23.0, ["4"], ["1"],
         {"1": "LED_T", "2": "GND", "3": "TEST_V", "4": "TEST_SRC"})

    # ---------- 240 V ----------
    fp("Resistor_THT", RES, "R1", "10k", 2.0, 45.0, 0, {"1": "I", "2": "Q1B"})
    fp("Resistor_THT", RES, "R2", "220R", 2.0, 49.5, 0, {"1": "Q1E", "2": "LED_A"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D1", "1N4004", 2.0, 54.0, 0, {"1": "LED_A", "2": "N"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q1", "BC548", 14.8, 46.0, 0, {"1": "I", "2": "Q1B", "3": "Q1E"})
    fp("Package_TO_SOT_THT", "TO-92_Inline_Wide", "Q2", "BC548", 14.8, 53.0, 0, {"1": "Q1B", "2": "Q1E", "3": "LED_A"})
    fp("Resistor_THT", RES, "R5", "220R", 22.6, 45.0, 0, {"1": "TEST_D", "2": "I"})
    fp("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", "D3", "1N5819", 22.6, 49.5, 0, {"1": "TEST_D", "2": "TEST_V"})
    fp("Resistor_THT", RES, "R9", "10k", 22.6, 54.0, 0, {"1": "TEST_V", "2": "N"})
    # J1 field terminal at the bottom edge, wires in from below; reads I N A left to right
    j1 = fp("TerminalBlock_Phoenix", TB3, "J1", "I N A", 22.6, 93.0, 180, {"1": "AC_L", "2": "N", "3": "I"})
    # F1 up the right edge: pad 1 (from J1's A) at the bottom, pad 2 (fused) at the top
    f1 = fp("Fuse", "Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open",
            "F1", "OGN 1A T", 29.5, 85.5, 90, {"1": "AC_L", "2": "AC_LF"})
    # J2 link down to the power board, left edge, wires in from the side
    fp("TerminalBlock_Phoenix", TB3, "J2", "TO POWER BOARD", 6.05, 80.0, 90,
       {"1": "TEST_SRC", "2": "N", "3": "AC_LF"})

    for i, (x, y) in enumerate(OPTO_HOLES):
        B.hole(i + 1, x, y)

    B.edge_poly([(0, 0), (W_O, 0), (W_O, H_O), (0, H_O)])
    B.edge_poly([(SLOT_X[0], YB - 0.75), (SLOT_X[1], YB - 0.75), (SLOT_X[1], YB + 0.75), (SLOT_X[0], YB + 0.75)])
    B.keepout(0, YB - GAP / 2, W_O, YB + GAP / 2, "ISOLATION BARRIER")
    for x1, y1, x2, y2 in [(0, 0, W_O, 0.7), (0, H_O - 0.7, W_O, H_O), (0, 0, 0.7, H_O), (W_O - 0.7, 0, W_O, H_O)]:
        B.keepout(x1, y1, x2, y2)             # no tracks hugging the edge

    t = B.text
    t("LOW VOLTAGE", 17.5, 1.3, 0.9, bold=True)
    t("5V IN (+ LOWER)", 6.4, 21.2, 0.8, bold=True)
    for i, lab in enumerate(["VBUS", "GND", "3V3", "IO21", "IO39", "IO32"]):
        t(lab, 28.4, 8.6 + i * 2.54, 0.8)
    t("ISOLATION", 32.6, YB, 0.8, angle=90)
    t("DANGER 240V", 17.5, 58.2, 1.1, bold=True)
    t("TO POWER BOARD", 7.6, 65.2, 0.8, bold=True)
    for lab, y in zip(["TEST", "N", "A (FUSED)"], [80.0, 74.92, 69.84]):
        t(lab, 15.0, y, 0.8)
    t("F1 1A T", 25.4, 74.2, 0.8, angle=90)
    for lab, n in zip("INA", "321"):
        t(lab, padxy(j1, n)[0], 86.6, 1.2, bold=True)
    t("OSCAR-4G OPTO rev E", 17.0, 60.3, 0.9, bold=True)
    for i, line in enumerate(["Oscar-4G opto board", "rev E  Nov 2026"]):
        t(line, 17.5, 64 + i * 1.6, 0.9, layer=pcbnew.B_SilkS, mirrored=True)
    for f in B.b.GetFootprints():
        r = f.GetReference()
        if r in ("J1", "J2", "J3", "J4", "F1"):
            f.Reference().SetVisible(False)
        if r in ("R1", "R2", "D1", "R5", "D3", "R9"):     # label on the body, not on the part above
            c = f.GetBoundingBox(False, False).GetCenter()
            f.Reference().SetPosition(c); f.Reference().SetTextSize(VECTOR2I(FromMM(0.8), FromMM(0.8)))
            f.Reference().SetTextThickness(FromMM(0.12))
    B.save(DSN)


if __name__ == "__main__":
    {"place": place, "import": lambda: import_ses(PCB, SES)}[sys.argv[1]]()

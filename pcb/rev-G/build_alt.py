"""OSCAR-4G rev G: PLACEMENT drawing (not routed). One board, parts both sides, modules on board (no LILYGO).

  "C:\\Users\\ssuka\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" build.py

Status 3 Dec 2026: concept placement for review. Every real footprint is from the KiCad 10 library. Parts with
no confirmed footprint yet are PLACEHOLDER outlines (F.Fab/F.CrtYd, labelled), sized from their datasheet body:
  A7670SA 24 x 24 (SIMCom Hardware Design V1.00 p.10; pad pattern Fig 4 still to transcribe)
  MDS01L-05N 19.7 x 7.1 (Mean Well MDS01/02-N announcement; pin drawing not yet obtained)
  charger, 3V3 regulator, bulk capacitors: parts not chosen
  battery holder Keystone 1050 52.4 x 18.3 (Keystone catalogue p.27; no KiCad footprint)
Board 67.5 x 55.5 (v2, 3 Dec 2026; v1 was 79 x 58, kept as build-v1-79x58.py.bak). Size is still an ASSUMPTION
(box measured outside only). Nets are assigned only where the pin mapping is documented (J1, F1, PS2 from the
Mean Well IRM-03 spec SMD pin table, U1, U3/Q4 as rev F). Not for ordering.

Seen from above:
  x 0..13      240 V column: J1 tail pads, F1, PS2 input pins in one row across the top (A -> F1 -> PS2 pin 1),
               then the alarm detector and test-output parts down the column
  x 13..19     6 mm barrier (copper keep-out). It runs UNDER PS2, between its input row (pins 1, 3) and output row
               (14, 16), and under U1 and PS1 (milled slots) below it
  x 19..67.5   low voltage: PS2 output side, SIM, A7670SA, ESP32-S3-WROOM-1U, ideal diode, charger, 3V3
  bottom       battery holder under PS2's output half and the SIM; bulk caps under the A7670SA; nothing under 240 V
Routing note: N leaves the J1 hole on the bottom layer and comes up at PS2 pin 3 (crosses the F1 -> PS2 run).
"""
import sys, os
import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rev-F"))
from common import Board, P

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "rev-g-alt.kicad_pcb")
W, H = 67.5, 55.5               # v2 (3 Dec 2026): was 79 x 58
PS2X = 10.3                     # PS2 courtyard left edge
BX1, BX2 = 13.0, 19.0           # barrier: just right of PS2 input-row pads, 6 mm wide, under the module


def bbox(f):
    """Courtyard box of a placed footprint (falls back to the pad box)."""
    xs, ys = [], []
    for it in f.GraphicalItems():
        if it.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            b = it.GetBoundingBox(); xs += [b.GetLeft(), b.GetRight()]; ys += [b.GetTop(), b.GetBottom()]
    if not xs:
        b = f.GetBoundingBox(False); xs = [b.GetLeft(), b.GetRight()]; ys = [b.GetTop(), b.GetBottom()]
    return ToMM(min(xs)), ToMM(min(ys)), ToMM(max(xs)), ToMM(max(ys))


def at(f, x0, y0):
    """Move a footprint so its courtyard's top-left corner sits at (x0, y0)."""
    x1, y1, _, _ = bbox(f)
    p = f.GetPosition()
    f.SetPosition(VECTOR2I(p.x + FromMM(x0 - x1), p.y + FromMM(y0 - y1)))
    return f


def rect(b, layer, x1, y1, x2, y2, w=0.12, parent=None):
    s = pcbnew.PCB_SHAPE(parent or b.b); s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(layer); s.SetWidth(FromMM(w))
    (parent or b.b).Add(s)
    return s


def placeholder(b, ref, value, x, y, w, h, bottom=False):
    f = pcbnew.FOOTPRINT(b.b)
    f.SetReference(ref); f.SetValue(value); f.SetPosition(P(x + w / 2, y + h / 2))
    fab, crt = pcbnew.F_Fab, pcbnew.F_CrtYd          # drawn on top, then flipped as a whole if bottom
    for layer, wd in [(fab, 0.15), (crt, 0.05)]:
        s = pcbnew.PCB_SHAPE(f); s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(P(x, y)); s.SetEnd(P(x + w, y + h)); s.SetLayer(layer); s.SetWidth(FromMM(wd)); f.Add(s)
    b.b.Add(f)
    if bottom:
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    b.text(f"{ref} PLACEHOLDER", x + 0.8, y + 1.6, 0.9, pcbnew.B_Fab if bottom else pcbnew.F_Fab)
    b.text(value, x + 0.8, y + 3.0, 0.8, pcbnew.B_Fab if bottom else pcbnew.F_Fab)
    return f


def build():
    B = Board(PCB)
    fp = B.fp
    # ---------- 240 V: tail -> F1 -> PS2 input, one row across the top left (Steven, 3 Dec 2026) ----------
    # J1: field tail soldered to the board, 3-core 0.75 mm2 flex, gland in the box wall is the strain relief (no tie-down).
    at(fp("Connector_Wire", "SolderWire-0.75sqmm_1x03_P7mm_D1.25mm_OD3.5mm", "J1", "tail I N A",
          0, 0, 90, {"1": "I", "2": "N", "3": "AC_L"}), 0.6, 0.6)
    # F1 (Steven, 3 Dec 2026): no fuse holder. Schurter UMT 250 footprint kept: fit the fuse (250 VAC, 200 A breaking,
    # UL E41599) or a 0 ohm link, per the safety review. Fitted as LINK.
    at(fp("Fuse", "Fuse_Schurter_UMT250", "F1", "LINK (or UMT 250 per safety review)",
          0, 0, 270, {"1": "AC_L", "2": "AC_LF"}), 5.5, 0.6)
    # PS2 IRM-03-5S SMD. Pinout from Mean Well IRM-03 spec (SMD pin table): 1 AC/L, 3 AC/N, 14 -Vo, 16 +Vo, others NC.
    # Input pins (1,3) and output pins (14,16) are on opposite rows 28.7 mm apart, so the 6 mm barrier runs UNDER the
    # module between the rows: the module is the isolation, like U1 and PS1.
    ps2 = at(fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-03-xx_SMD", "PS2", "IRM-03-5S", 0, 0, 0,
                {"1": "AC_LF", "3": "N", "14": "GND", "16": "5V_IN"}), PS2X, 0.6)
    # alarm detector (rev C circuit in SMD; part numbers TBC) and remote-test output parts, in the 240 V column
    for ref, val, lib, name, rot, x, y in [
        ("R1", "10k", "Resistor_SMD", "R_0805_2012Metric", 90, 5.6, 12.6),
        ("R2", "220R", "Resistor_SMD", "R_0805_2012Metric", 90, 7.8, 12.6),
        ("R5", "220R", "Resistor_SMD", "R_0805_2012Metric", 90, 5.6, 16.2),
        ("R9", "10k", "Resistor_SMD", "R_0805_2012Metric", 90, 7.8, 16.2),
        ("D1", "1A 400V (SMD of 1N4004, TBC)", "Diode_SMD", "D_SMA", 90, 0.6, 20.4),
        ("D3", "Schottky (SMD of 1N5819, TBC)", "Diode_SMD", "D_SMA", 90, 0.6, 28.0),
        ("Q1", "BC548 family SMD (TBC)", "Package_TO_SOT_SMD", "SOT-23", 0, 4.8, 20.4),
        ("Q2", "BC548 family SMD (TBC)", "Package_TO_SOT_SMD", "SOT-23", 0, 4.8, 24.4),
        ]:
        at(fp(lib, name, ref, val, 0, 0, rot), x, y)
    # ---------- across the barrier, below PS2 ----------
    cx = (BX1 + BX2) / 2
    u1 = fp("Package_DIP", "SMDIP-6_W9.53mm", "U1", "4N25SR2M", 0, 0, 0, {"1": "LED_A", "2": "N", "4": "GND", "5": "IO32"})
    x1, y1, x2, y2 = bbox(u1); at(u1, cx - (x2 - x1) / 2, 38.8)
    placeholder(B, "PS1", "MDS01L-05N 19.7x7.1 (pins TBC)", cx - 9.85, 47.6, 19.7, 7.1)
    at(fp("Package_TO_SOT_SMD", "SOT-23", "Q3", "test switch (TBC)", 0, 0, 90), 22.5, 39.0)
    # ---------- low voltage ----------
    placeholder(B, "U4", "A7670SA-LASC 24x24 (pads: SIMCom Fig 4)", 42.6, 21.2, 24.0, 24.0)
    at(fp("Connector_Coaxial", "U.FL_Hirose_U.FL-R-SMT-1_Vertical", "J4", "U.FL 4G", 0, 0, 0), 62.5, 45.8)
    at(fp("RF_Module", "ESP32-S3-WROOM-1U", "U5", "ESP32-S3-WROOM-1U-N8", 0, 0, 0), 42.5, 0.6)
    at(fp("Connector_Card", "nanoSIM_GCT_SIM8060-6-0-14-00", "J5", "nano SIM (or 1NCE MFF2, TBC)", 0, 0, 0), 26.4, 38.8)
    # installer aids: power LED (from 3V3), status LED (ESP32 blink codes), reset button, programming pads
    at(fp("LED_SMD", "LED_0805_2012Metric", "D4", "PWR green", 0, 0, 90), 62.5, 0.6)
    at(fp("LED_SMD", "LED_0805_2012Metric", "D5", "STATUS", 0, 0, 90), 64.8, 0.6)
    at(fp("Resistor_SMD", "R_0805_2012Metric", "R11", "1k (TBC)", 0, 0, 90), 62.5, 4.4)
    at(fp("Resistor_SMD", "R_0805_2012Metric", "R12", "1k (TBC)", 0, 0, 90), 64.8, 4.4)
    at(fp("Package_TO_SOT_SMD", "TSOT-23-6", "U3", "LTC4412", 0, 0, 0,
          {"1": "5V_IN", "2": "GND", "3": "GND", "5": "GATE", "6": "VBUS"}), 62.5, 8.4)
    at(fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "DMG2305UX", 0, 0, 0, {"1": "GATE", "2": "VBUS", "3": "5V_IN"}), 62.5, 12.2)
    placeholder(B, "U6", "Li-ion charger (TBD)", 41.2, 45.8, 7.0, 5.0)
    placeholder(B, "U7", "3V3 regulator (TBD)", 48.6, 45.8, 6.5, 5.0)
    at(fp("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW1", "RESET / hold 5 s = Wi-Fi setup", 0, 0, 0), 41.2, 51.4)
    at(fp("Connector", "Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical", "J6", "program: 3V3 GND TX RX EN IO0 (TBC)",
          0, 0, 0), 46.4, 51.2)
    for i, (ref, val) in enumerate([("R6", "10k"), ("R7", "10k"), ("R8", "10k"), ("R10", "470R"), ("R3", "10k")]):
        at(fp("Resistor_SMD", "R_0805_2012Metric", ref, val, 0, 0, 0), 53.8 + (i % 3) * 3.8, 51.2 + (i // 3) * 2.2)
    # ---------- bottom: battery and bulk capacitance, low-voltage side only ----------
    placeholder(B, "BT1", "Keystone 1050 (16340/CR123A) 52.4x18.3", BX2 + 0.8, 1.2, 18.3, 52.4, bottom=True)
    placeholder(B, "C10", "bulk >=1000uF total (SIMCom 3.1.1)", 57.5, 21.2, 9.0, 24.0, bottom=True)

    # ---------- outline, barrier, slots ----------
    B.edge_poly([(0, 0), (W, 0), (W, H), (0, H)])
    B.edge_poly([(cx - 0.75, 38.6), (cx + 0.75, 38.6), (cx + 0.75, 46.9), (cx - 0.75, 46.9)])    # under U1
    B.edge_poly([(cx - 0.75, 47.6), (cx + 0.75, 47.6), (cx + 0.75, 54.7), (cx - 0.75, 54.7)])    # under PS1
    B.keepout(BX1, 0, BX2, H, "barrier")
    B.text("240 V", 5.0, 37.0, 1.0, pcbnew.F_SilkS, bold=True)
    B.text("LV", 58.6, 48.6, 1.0, pcbnew.F_SilkS, bold=True)
    B.text("OSCAR-4G rev G  PLACEMENT ONLY", 40.0, 54.0, 0.9, pcbnew.B_SilkS)
    B.b.Save(PCB)
    print("saved", PCB)


if __name__ == "__main__":
    build()

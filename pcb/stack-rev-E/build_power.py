"""Oscar-4G rev E: the POWER BOARD (bottom level). The footprint of the whole set: 70.13 x 110.54 mm.

  python build_power.py place ; freerouting -de power.dsn -do power.ses ; python build_power.py import

Underneath both top-level boards, on 25 mm nylon standoffs through every top-level hole:
  PS2 IRM-10-5 under the opto board (taller, ~21 mm; only solder joints above it).
  PS3 IRM-02-5 under the 4G board (~15 mm; clears the 4G board's modules hanging below it).
Nothing here is touched after assembly: the field wiring and fuse are on the opto board.
Wires up to the opto board, all soldered here, screwed into the opto board's terminals:
  W1-W3 (0.75 mm2, 240 V-rated, double-insulated) to J2: AC_LF (fused Active), N, TEST_SRC (PS3 +Vo).
  W4-W5 to J3: 5V_IN (PS2 +Vo), GND (PS2 -Vo).
Barrier: 6 mm copper keep-out across the board between the 5 V corner and everything else.
"""
import sys, os
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
PCB, DSN, SES = (os.path.join(HERE, "power." + e) for e in ("kicad_pcb", "dsn", "ses"))
WIRE = "SolderWire-0.75sqmm_1x01_D1.25mm_OD2.3mm"
YB = 30.0                                 # barrier centre: 5 V above, 240 V below


def place():
    B = Board(PCB)
    fp = B.fp
    # PS2 rotated: DC pins (3 GND, 4 +Vo) at the top, AC pins (1 N, 2 L) below
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-10-xx_THT", "PS2", "IRM-10-5", 16.0, 57.0, 90,
       {"1": "N", "2": "AC_LF", "3": "GND", "4": "5V_IN"})
    fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-02-xx_THT", "PS3", "IRM-02-5", LX + 16.57 - 7.6, 96.85, 90,
       {"1": "N", "2": "AC_LF", "3": "N", "4": "TEST_SRC"})
    # wire pads under the opto board's left edge: J3 (5 V) and J2 (240 V) sit directly above
    for ref, n, y in [("W5", "GND", 8.0), ("W4", "5V_IN", 12.5),
                      ("W3", "AC_LF", 66.0), ("W2", "N", 72.5), ("W1", "TEST_SRC", 79.0)]:
        f = fp("Connector_Wire", WIRE, ref, n, 2.6, y, 0, {"1": n})
        f.Reference().SetVisible(False); f.Value().SetVisible(False)
    for i, (x, y) in enumerate(OPTO_HOLES + LILY_HOLES):
        B.hole(i + 1, x, y)
    B.edge_poly([(0, 0), (W_B, 0), (W_B, H_B), (0, H_B)])
    B.keepout(0, YB - 3, W_B, YB + 3, "ISOLATION BARRIER")

    t = B.text
    t("5V", 6.6, 10.25, 1.0, bold=True); t("-", 5.2, 6.4, 1.0, bold=True); t("+", 2.6, 15.0, 1.0, bold=True)
    t("W5 GND", 10.2, 7.0, 0.8); t("W4 5V", 10.2, 13.6, 0.8)
    t("LOW VOLTAGE", 52, 12, 1.0, bold=True)
    t("ISOLATION", 52, YB, 0.9)
    t("DANGER 240V", 52, 40, 1.2, bold=True)
    for lab, y in zip(["W3 A (FUSED)", "W2 N", "W1 TEST"], [66.0, 72.5, 79.0]):
        t(lab, 10.4, y, 0.8)
    t("WIRES UP TO OPTO BOARD J2", 13.5, 85.0, 0.8)
    t("CLASS II - NO EARTH", 52, 46, 0.8)
    t("OPTO BOARD ABOVE", 17.5, 104, 0.9, bold=True)
    t("4G BOARD ABOVE", LX + 16.57, 58, 0.9, bold=True)
    t("OSCAR-4G POWER rev E", 17.5, 107, 0.9, bold=True)
    for i, line in enumerate(["Oscar-4G power board", "rev E  Nov 2026"]):
        t(line, 52, 50 + i * 1.6, 0.9, layer=pcbnew.B_SilkS, mirrored=True)
    for f in B.b.GetFootprints():
        if f.GetReference() == "PS2": f.Reference().SetPosition(P(16.0, 40.0))
    B.save(DSN)


if __name__ == "__main__":
    {"place": place, "import": lambda: import_ses(PCB, SES)}[sys.argv[1]]()

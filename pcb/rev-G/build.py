"""OSCAR-4G rev G: PLACEMENT drawing (not routed). One board, parts both sides, modules on board (no LILYGO).

  "C:\\Users\\ssuka\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" build.py

Status 4 Dec 2026 (mason, round 15): concept placement for review. r15: microphone removed (IO11-13 free); TS on a
10k NTC (TH1); U6 /CHG -> IO2, /PGOOD -> IO8, TMR resistor; modem VBAT moved off the cell onto MDM_VBAT (U9 regulator
placeholder from VSYS, EN IO18); modem level shifter U8 + PWRKEY/RESET NPNs Q5/Q6 placed (Remy section 9); C14-C16,
U7 / U5 decoupling parts chosen; RILIM 5.62k (pending Steven).
r16 (4 Dec 2026, Steven's decisions via Otto): cell = Tadiran TLI-1530A as a sealed PACK (protection, 10k NTC inside,
keyed 3-pin lead), no holder on the board: BT1 REMOVED, J7 JST XH 3-pin side-entry SMT header (1 BAT+, 2 BAT-,
3 NTC) on the bottom; TH1 not fitted (DNP); U6 /CE on IO11 (CHG_CE, R28 100k pull-down = charging by default; the S3
pauses charging during a remote test); RILIM 5.62k APPROVED. The charger IC is still the BQ24079, set to 180-221 mA (RISET
4.42k, SLUS810N p.13), over the TLI-1530A's 50 mA limit: swap pending Remy's parts section 10. NO PACK ON THIS BOARD.
Real footprints are from the KiCad 10 library, except two built here from the maker's drawings:
  U4 A7670SA: SIMCom A7672X/A7670X Series Hardware Design V1.03 (2022-11-02) Fig 4 p.24 + Fig 2 p.14, 124 pads
     (was a 24 x 24 placeholder citing V1.00, whose 88-pin pattern is superseded). Now on the BOTTOM: see U4 below.
  PS1 MDS01L-05N: Mean Well MDS01-N spec 2024-08-12 p.4 (pins 1, 2, 5, 7; 2.54 grid; 0.8 holes)
  U6 BQ24079: TI RGT0016C, SLUS810N p.52-54 (4222419/E); U7 TLV75733P: KiCad SOT-23-5. PROPOSED parts (4 Dec
     2026); passives placed r14 / r15
  (r16: BT1 Keystone 1050 holder removed; keystone1050() is kept below for reference only, not placed)
  F2 Littelfuse 0468.500NR: 468 Series datasheet rev 05/22/15 p.3 (IR-reflow pads 1.14 x 2.03, 3.81 over both)
  L1 Bourns SRN5040-470M: SRN5040 datasheet REV. 08/17 p.1 (pads 1.5 x 4.0, 5.1 over both); C11 Murata
     GRM21BR61E106KA73L on KiCad C_0805_2012Metric. F2 / C11 / L1 carry BOM fields (Manufacturer, MPN, DigiKey)
Still PLACEHOLDER outlines (F.Fab/F.CrtYd, labelled), sized from their datasheet body:
  C10 VBAT bulk capacitance (>= 600 uF, SIMCom V1.03 p.27), parts not chosen
Board 67.5 x 55.5 (v2, 3 Dec 2026; v1 was 79 x 58, kept as build-v1-79x58.py.bak). Size is still an ASSUMPTION
(box measured outside only). Nets are assigned only where the pin mapping is documented (J1, F1, PS2 from the
Mean Well IRM-03 spec SMD pin table, U1, U3/Q4 as rev F). r14 (4 Dec 2026): U5 netted from the S3 pin map S3_PINS
(datasheet v1.8 Table 3-1), U6 BQ24079 + its passives, U7, U4 power / control / UART pins, J4, BT1, LEDs, SW1, J6,
sense dividers; tamper footprints reserved DNP. r15: modem level shifter U8 + PWRKEY/RESET NPNs placed. Not for ordering.

Seen from above:
  x 0..13      240 V column: J1 tail pads and PS2 input pins at the top, F1 below J1 (r6, Cora S14 option 2),
               the alarm detector and test-output parts around and below it
  x 13..19     6 mm barrier (copper keep-out). It runs UNDER PS2, between its input row (pins 1, 3) and output row
               (14, 16), and under U1 and PS1 (one milled cut x 15..17, y 37.6 to the bottom edge) below it
  x 19..67.5   low voltage: PS2 output side, SIM, A7670SA, ESP32-S3-WROOM-1U, ideal diode, charger, 3V3
  bottom       battery holder under PS2's output half and the SIM; A7670SA (x 39..67, y 0.5..28.5 incl. keep-out)
               with its U.FL and bulk caps just below it; nothing under 240 V
Routing (r6, 4 Dec 2026): ONLY the mains L path and N are routed, to prove the L-N / L-I spacing (Cora S14):
  AC_L  J1.3 -> bottom track right and down x 8.0 -> via -> top track left into F1.1
  AC_LF F1.2 -> top stub -> via (6.8, F1.2 y) -> bottom track right and up x 11.7 -> via (11.7, 1.6) -> PS2.1
  N     J1.2 -> top track -> PS2.3 (crosses the AC_L bottom track through the board, solid insulation)
Everything else is unrouted (placement drawing).
Release gate (Cora S18(4)): see RELEASE.md in this folder (DRC with --all-track-errors, check_creepage.py --release,
check_place, check_isolation, fab notes). Mains-connected nets: ONE list, rev-F/common.py HV -> netclass MainsSide.
"""
import sys, os, math
import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rev-F"))
from common import Board, P, HV

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "rev-g.kicad_pcb")
W, H = 67.5, 55.5               # v2 (3 Dec 2026): was 79 x 58
PS2X = 10.3                     # PS2 courtyard left edge
BX1, BX2 = 13.0, 19.0           # barrier: just right of PS2 input-row pads, 6 mm wide, under the module
CUT_TOP = 37.6                  # top of the single barrier cut (Cora S13: <= 37.6)
CUT_W = 2.0                     # barrier cut width, nominal (Cora S16: x 15.0..17.0; finished 2.0, min 1.8)
FAB_NOTES = [                   # fabrication notes, printed on the board (Cmts.User) by build()
    "FAB NOTES (rev G):",
    "1. barrier slot: non-plated routed cut, finished 2.0 mm, min 1.8 mm, no copper or plating on the walls",
    "2. no panel tabs or mouse-bites on the 240 V block (x 0..15, y 37.6..55.5); keep the router end radius",
    "3. outer copper 1 oz (35 um) finished minimum (the PS1 supply drop budget assumes it)",
    "4. U6, U8: 0.5 mm pitch QFN, pads 0.24 wide (gap 0.26): solder-mask web between pads required; mask expansion",
    "   <= 0.07 mm per side (TI NSMD) leaves a 0.12 mm web: confirm the fab holds it, else tell us before building",
]
U4X, U4Y = 41.0, 2.5            # A7670SA body top-left (bottom side, seen from above); keep-out box 39..67 x 0.5..28.5
J4XY = (53.2, 29.0)             # U.FL courtyard top-left, bottom side, next to RF_ANT (pad 60), clear of U5's EP vias
C10BOX = (58.0, 29.0, 9.0, 20.0)  # bulk VBAT capacitors, bottom side, next to VBAT pads 55-57
J7XY = (31.6, 47.5)             # r16: battery-pack header J7 origin (bottom side); courtyard x 24.5..38.7, y 41.5..53.5


# ESP32-S3-WROOM-1U PIN MAP (r14, Tess r13 / Otto item 2). Source: Espressif ESP32-S3-WROOM-1/1U datasheet v1.8,
# Table 3-1 p.11-12 (pin numbers, ADC channels), Table 4-1 p.13 (strapping pins IO0/3/45/46), Fig 9-1 p.41 (EN RC
# 10k / 1 uF, 3V3 22 uF + 0.1 uF), Table 6-3 p.27 (VIH 0.75 x VDD = 2.48 V: the modem's 1.8 V outputs need
# translating). U5 = -N8 (8 MB quad flash, no PSRAM, Table 1-2 p.3), so IO35-37 are free, but they stay unused so an
# R8 (octal PSRAM) module can be fitted without a change. IO19/20 (USB D-/D+) unused (programming is UART0 on J6).
# Batt/mains sense on ADC1 only (IO1-IO10). Rows: module pin, GPIO, net, function. Unused pins are not netted.
S3_PINS = [
    (1, "GND", "GND", "ground"), (40, "GND", "GND", "ground"), (41, "EPAD", "GND", "ground (exposed pad)"),
    (2, "3V3", "3V3", "supply from U7 TLV75733P"),
    (3, "EN", "ESP_EN", "chip enable: R15 10k to 3V3 + C12 1 uF to GND (Fig 9-1); J6 pin 5 pulls it low to reset"),
    (4, "IO4", "UART1_TX_3V3", "modem UART TX -> U8 A1 -> B1 -> U4.10 RXD (1.8 V)"),
    (5, "IO5", "UART1_RX_3V3", "modem UART RX <- U8 A3 <- B3 <- U4.9 TXD (1.8 V)"),
    (6, "IO6", "MDM_DTR_3V3", "modem DTR -> U8 A2 -> B2 -> U4.3 (LOW = keep awake, as the prototype)"),
    (7, "IO7", "MDM_STATUS_3V3", "modem STATUS in <- U8 A4 <- B4 <- U4.66 (HIGH = powered up, Table 10 p.30)"),
    (11, "IO18", "MDM_PWR_EN", "modem supply enable: HIGH = U9 (modem VBAT regulator, part TBC) on; R27 100k pull-up "
                               "so the modem is powered by default (SIMCom V1.03 p.27-28: MCU-controlled VBAT cut, r15)"),
    (12, "IO8", "PGOOD_STAT", "U6 /PGOOD (open drain, LOW = valid input), R25 100k to 3V3 (SLUS810N p.8, r15)"),
    (8, "IO15", "MDM_PWRKEY_CTL", "modem PWRKEY: HIGH turns on Q5 MMBT3904 (R20 4.7k base, R21 47k B-E) that pulls U4.1 low (p.18/p.29 Fig 10)"),
    (9, "IO16", "MDM_RESET_CTL", "modem RESET: HIGH turns on Q6 MMBT3904 (R22 4.7k base, R23 47k B-E) that pulls U4.16 low (p.18, Fig 13 p.32)"),
    (10, "IO17", "ALARM_IN", "alarm opto U1.5, R3 10k pull-up to 3V3, LOW = alarm"),
    (17, "IO9", "BATT_SENSE", "battery ADC1_CH8: VBAT -> R8 100k -> IO9 -> R10 100k -> GND (x2, as the prototype)"),
    (19, "IO11", "CHG_CE", "U6 /CE (r16, Steven 4 Dec 2026): LOW = charging enabled, HIGH = charging off (OUT and "
                           "supplement stay on, SLUS810N p.8); R28 100k pull-down so charging is on while the S3 is in "
                           "reset; firmware drives it HIGH for the length of a remote test"),
    (18, "IO10", "MAINS_SENSE", "mains ADC1_CH9: 5V_IN -> R6 10k -> IO10 -> R7 10k -> GND (as rev F / opto board)"),
    (22, "IO14", "BTN_SETUP", "SW1 to GND, internal pull-up; short press = restart, hold 5 s = Wi-Fi setup (firmware)"),
    (23, "IO21", "IO21", "TEST_EN: R14 100R -> Q3 gate, R13 100k pull-down (kept from r9)"),
    (27, "IO0", "IO0_BOOT", "strapping: programming only, J6 pin 6 (internal weak pull-up = SPI boot, Table 4-1)"),
    (35, "IO42", "LED_STATUS", "D5 STATUS LED anode, D5 cathode -> R12 -> GND"),
    (36, "RXD0", "U0RXD", "programming UART0 RX (GPIO44), J6 pin 4"),
    (37, "TXD0", "U0TXD", "programming UART0 TX (GPIO43), J6 pin 3"),
    (38, "IO2", "CHG_STAT", "U6 /CHG (open drain, LOW = charging, 2 Hz = safety-timer fault), R24 100k to 3V3 "
                            "(SLUS810N p.8, Table 9-2 p.28, r15)"),
    (39, "IO1", "TAMPER", "RESERVED tamper switch SW2 (DNP), R16 10k pull-up + C13 100 nF (DNP)"),
]
S3_UNUSED = ("20-21 IO12-13 (freed r15: microphone removed, Steven 4 Dec 2026; IO11 = CHG_CE since r16), 24 IO47, 25 IO48, 31 IO38, "
             "32-34 IO39-41 (JTAG pads, free while JTAG is on USB); not used on purpose: 13/14 IO19/20 (USB), 15 IO3, 16 IO46, 26 IO45 (strapping, "
             "left at their internal defaults), 28-30 IO35-37 (octal PSRAM on R8 modules)")
# A7670SA side (SIMCom A7672X/A7670X Hardware Design V1.03 Table 3 p.15, Table 7 p.18-22). UART/DTR/STATUS are 1.8 V
# (p.19, p.22); PWRKEY/RESET are VBAT-domain inputs with 50k internal pull-ups, drive with an open-collector NPN
# (SIMCom recommends MMBT3904 for its transistor level shifters, p.33). The interface parts between U5 and U4 are NOT
# placed (parts via Remy): so the 3V3-side and 1V8-side nets below end at their own pins for now.
# r15: the interface parts ARE placed (U8 SN74AXC4T774BQBR, Q5/Q6 MMBT3904 + R20-R23; Remy parts section 9) and the
# modem VBAT pins 55-57 are on their own rail MDM_VBAT (U9 regulator from VSYS), NO LONGER on the cell (Tess r14:
# a load on the BQ24079 BAT pin is counted as charge current, SLUS810N p.25/p.28; see U6 below).
A7670_NETS = {"1": "MDM_PWRKEY", "16": "MDM_RESET", "9": "MDM_TXD_1V8", "10": "MDM_RXD_1V8", "3": "MDM_DTR_1V8",
              "66": "MDM_STATUS_1V8", "15": "MDM_1V8", "55": "MDM_VBAT", "56": "MDM_VBAT", "57": "MDM_VBAT", "60": "RF_ANT"}
A7670_GND = [2, 17, 18, 29, 39, 45, 46, 54, 58, 59, 61, 62, 63, 64, 65] + list(range(69, 93)) + [94]   # Table 7 p.18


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


def _pad(f, num, x, y, w, h, shape, layers, attrib=None, drill=None):
    """Add a pad at footprint-relative (x, y) mm. The footprint must still sit at (0, 0), orientation 0."""
    p = pcbnew.PAD(f); p.SetNumber(str(num)); p.SetShape(shape)
    p.SetAttribute(attrib if attrib is not None else pcbnew.PAD_ATTRIB_SMD)
    p.SetSize(VECTOR2I(FromMM(w), FromMM(h))); p.SetLayerSet(layers)
    if drill: p.SetDrillSize(VECTOR2I(FromMM(drill), FromMM(drill)))
    p.SetPosition(P(x, y)); f.Add(p)
    return p


def _poly(f, layer, pts, w):
    s = pcbnew.PCB_SHAPE(f); s.SetShape(pcbnew.SHAPE_T_POLY)
    s.SetPolyPoints([P(x, y) for x, y in pts]); s.SetLayer(layer); s.SetWidth(FromMM(w)); s.SetFilled(False)
    f.Add(s)


def a7670sa(b, ref, value):
    """SIMCom A7670SA land pattern, transcribed 4 Dec 2026 (mason) from
    A7672X/A7670X Series Hardware Design V1.03 (2022-11-02):
      Fig 4 p.24 "Footprint recommendation" (pad sizes, pitches, datum dimensions, Forbidden Areas, Keep out Area),
      Fig 2 p.14 "Pin assignment overview" (pin numbers, top view), Fig 3 p.23 (24.00 +/-0.15 body, 2.40 high),
      Fig 5 p.25 (stencil: 0.12-0.15 mm thick; 2.10 pads printed as 4 x 0.80 windows, 0.20 web).
    Copy used: https://files.waveshare.com/wiki/A7670E-Cat-1-GNSS-HAT/A7672X_A7670X_Series_Hardware_Design_V1.03.pdf
    (saved oscar/research/downloads/pcb-rev-g/). Fig 4 is a raster picture: positions are its dimensioned values
    (2.20, 4.00, 4.40, 8.50, 14.50, 15.10, 1.00/1.40/3.80 pitch, 0.60x2.00, 2.10, 1.10x0.90, 2.05) and were checked
    against pixel measurements of the figure (all within 0.05 mm). Origin = body centre, top view, pin 1 top-left.
    124 pads: 80 LCC (23 top, 23 bottom, 17 each side) + 44 LGA (20 x 2.10 sq + 24 x 1.10x0.90)."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("SIMCom A7670SA LCC+LGA 124, 24x24 mm, Hardware Design V1.03 Fig 4 p.24")
    cu = pcbnew.LSET(); [cu.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask)]
    cu_np = pcbnew.LSET(); [cu_np.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Mask)]
    paste = pcbnew.LSET(); paste.AddLayer(pcbnew.F_Paste)
    OV, RC = pcbnew.PAD_SHAPE_OVAL, pcbnew.PAD_SHAPE_RECT
    c = 12.0                                               # Fig 4 datums are from the body's top-left corner
    # outer ring: 0.60 x 2.00 obround, 1.00 pitch, centred on the body edge (1.00 outside, 1.00 inside)
    for i, n in enumerate(range(1, 18)):                                   # left, top to bottom, y = 4.00 .. 20.00
        _pad(f, n, 0 - c, 4.0 + i - c, 2.0, 0.6, OV, cu)
    for i, n in enumerate([89, 90, 91] + list(range(18, 35)) + [92, 93, 94]):   # bottom, left to right
        _pad(f, n, 1.0 + i - c, 24.0 - c, 0.6, 2.0, OV, cu)
    for i, n in enumerate(range(35, 52)):                                  # right, bottom to top
        _pad(f, n, 24.0 - c, 20.0 - i - c, 2.0, 0.6, OV, cu)
    for i, n in enumerate([100, 99, 98] + list(range(68, 51, -1)) + [97, 96, 95]):  # top, left to right
        _pad(f, n, 1.0 + i - c, 0 - c, 0.6, 2.0, OV, cu)
    # inner small LGA pads, 1.40 pitch from 8.50, rows/columns 2.20 in from the body edge
    for i in range(6):
        k = 8.5 + 1.4 * i
        _pad(f, 101 + i, 2.2 - c, k - c, 1.1, 0.9, RC, cu)                  # left 101..106
        _pad(f, 107 + i, k - c, 21.8 - c, 0.9, 1.1, RC, cu)                 # bottom 107..112
        _pad(f, 118 - i, 21.8 - c, k - c, 1.1, 0.9, RC, cu)                 # right 118..113 (top to bottom)
        _pad(f, 124 - i, k - c, 2.2 - c, 0.9, 1.1, RC, cu)                  # top 124..119
    # inner 2.10 sq pads on a 3.80 grid from 4.40; stencil 4 x 0.80 windows per pad (Fig 5 detail B)
    G = [4.4, 8.2, 12.0, 15.8, 19.6]
    big = {(0, 0): 69, (1, 0): 84, (2, 0): 83, (3, 0): 82, (4, 0): 81,
           (0, 1): 70, (2, 1): 88, (4, 1): 80,
           (0, 2): 71, (1, 2): 85, (3, 2): 87, (4, 2): 79,
           (0, 3): 72, (2, 3): 86, (4, 3): 78,
           (0, 4): 73, (1, 4): 74, (2, 4): 75, (3, 4): 76, (4, 4): 77}
    for (ix, iy), n in big.items():
        x, y = G[ix] - c, G[iy] - c
        _pad(f, n, x, y, 2.1, 2.1, RC, cu_np)
        for dx in (-0.5, 0.5):
            for dy in (-0.5, 0.5):
                _pad(f, "", x + dx, y + dy, 0.8, 0.8, RC, paste)
    # Forbidden Areas (Fig 4): no copper, no paste. A: 2.05 sq centred (14.50, 15.10) = the module's 1.30 test pad
    # (Fig 3); B: pin-1 corner, x 1.10..3.15, y 2.80..5.20 (2.05 x 2.40)
    for x1, y1, x2, y2, nm in [(14.5 - 1.025, 15.1 - 1.025, 14.5 + 1.025, 15.1 + 1.025, "A7670 forbidden A"),
                               (1.10, 2.80, 3.15, 5.20, "A7670 forbidden B (pin 1)")]:
        z = pcbnew.ZONE(f); z.SetIsRuleArea(True); z.SetZoneName(nm)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(True); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
            o.Append(FromMM(x - c), FromMM(y - c))
        f.Add(z)
        _poly(f, pcbnew.F_Fab, [(x1 - c, y1 - c), (x2 - c, y1 - c), (x2 - c, y2 - c), (x1 - c, y2 - c)], 0.1)
    # body (Mold Area 24.00) on F.Fab; SIMCom "Keep out Area" used as the courtyard: 25.00 wide (0.50 past the body)
    # with 28.00 bands (2.00 past the body, 1.00 past the pad ends) over the 17.60 mm side-pad band and the full top
    # and bottom edges
    _poly(f, pcbnew.F_Fab, [(-12, -12), (12, -12), (12, 12), (-12, 12)], 0.1)
    _poly(f, pcbnew.F_Fab, [(-12, -9.5), (-9.5, -12), (-12, -12)], 0.1)                 # pin-1 corner mark
    ko = [(-12.5, -14), (12.5, -14), (12.5, -8.8), (14, -8.8), (14, 8.8), (12.5, 8.8), (12.5, 14), (-12.5, 14),
          (-12.5, 8.8), (-14, 8.8), (-14, -8.8), (-12.5, -8.8)]
    _poly(f, pcbnew.F_CrtYd, ko, 0.05)
    dot = pcbnew.PCB_SHAPE(f); dot.SetShape(pcbnew.SHAPE_T_CIRCLE); dot.SetLayer(pcbnew.F_SilkS)
    dot.SetCenter(P(-14.6, -8.0)); dot.SetEnd(P(-14.3, -8.0)); dot.SetWidth(FromMM(0.3)); dot.SetFilled(True); f.Add(dot)
    b.b.Add(f)
    return f


def mds01_n(b, ref, value, padnets):
    """Mean Well MDS01-N (MDS01L-05N) SIP-7, 1 W isolated DC-DC. From the Mean Well spec
    "MDS01-N,MDD01-N-SPEC 2024-08-12" p.4 (https://www.meanwell.com/upload/pdf/MDS01-N/MDS01-N,MDD01-N-spec.pdf):
    pins 1 +Vin, 2 -Vin, 5 -Vout, 7 +Vout (3, 4 absent; 6 "No pin" on MDS01-N); one row, 2.54 grid, pin n at
    (n-1) x 2.54 (pin 1 to 7 = 15.24); body 19.7 x 7.1, pin 1 is 2 +/-0.5 from the body end, pin row 1.3 from one
    long face; recommended hole 0.8; keep-out 20.15 min x 7.55 min. Pads 1.3 round (annular ring 0.25) are mason's choice
    (not in the spec): pin 2 to pin 5 copper gap = 7.62 - 1.3 = 6.32 mm, against 6.12 with 1.5 round pads.
    Origin = centre of the pin-2 / pin-5 gap (the isolation gap), so the footprint can be centred on the barrier."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("Mean Well MDS01-N SIP-7 (pins 1,2,5,7), spec 2024-08-12 p.4")
    g = 6.35                                                       # pin 1 -> gap centre = (2.54 + 10.16) / 2
    for n in (1, 2, 5, 7):
        p = _pad(f, n, (n - 1) * 2.54 - g, 0, 1.3, 1.3,
                 pcbnew.PAD_SHAPE_RECT if n == 1 else pcbnew.PAD_SHAPE_CIRCLE,
                 pcbnew.PAD.PTHMask(), pcbnew.PAD_ATTRIB_PTH, 0.8)
        if padnets.get(str(n)): p.SetNet(b.net(padnets[str(n)]))
    e1 = -g - 2.0                                                  # body end on the pin-1 side (nominal 2.0)
    yb = (-1.3, 7.1 - 1.3)                                         # pin row 1.3 from one long face
    _poly(f, pcbnew.F_Fab, [(e1, yb[0]), (e1 + 19.7, yb[0]), (e1 + 19.7, yb[1]), (e1, yb[1])], 0.1)
    k1, k2 = e1 - 0.225, e1 + 19.7 + 0.225                         # 20.15 keep-out, centred on the body
    _poly(f, pcbnew.F_CrtYd, [(k1, yb[0] - 0.225), (k2, yb[0] - 0.225), (k2, yb[1] + 0.225), (k1, yb[1] + 0.225)], 0.05)
    _poly(f, pcbnew.F_SilkS, [(e1 - 0.3, yb[0] - 0.3), (e1 + 19.7 + 0.3, yb[0] - 0.3),
                              (e1 + 19.7 + 0.3, yb[1] + 0.3), (e1 - 0.3, yb[1] + 0.3)], 0.12)
    b.b.Add(f)
    return f


def rgt0016c(b, ref, value):
    """TI RGT0016C VQFN-16 3x3 land pattern, transcribed 4 Dec 2026 (mason) from SLUS810N (BQ2407x, rev N, Oct 2021)
    p.52 package outline, p.53 land pattern example, p.54 solder paste example, drawing 4222419/E 07/2025
    (https://www.ti.com/lit/ds/symlink/bq24072.pdf, saved oscar/research/downloads/pcb-rev-g/bq24072.pdf):
    16 x (0.24 x 0.6) pads, R0.05 corners, 0.5 pitch, pad-row centres 2.8 apart; exposed pad 17 (1.68 sq), paste
    1.55 sq (85 %); signal paste = pad. Thermal vias (5 x 0.2, 0.58 pitch) left for routing. NSMD, mask 0.07 max.
    Package: C confirmed by TI table (SLUS810N p.6 lists RGT0016C for BQ24079; TI part page image "RGT0016C");
    Fig 7-3 p.8 still says RGT0016B (stale). Reel suffix unverified. A B part (EP 1.6 +/-0.05, TUSB1105 SCAS818E
    p.25-27, 4219033/A) fits this land (remy, pcb-rev-g-parts.md 5a)."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("TI RGT0016C VQFN-16 3x3 P0.5, SLUS810N p.52-54 (4222419/E)")
    cu = pcbnew.LSET(); [cu.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask)]
    cu_np = pcbnew.LSET(); [cu_np.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Mask)]
    paste = pcbnew.LSET(); paste.AddLayer(pcbnew.F_Paste)
    RR = pcbnew.PAD_SHAPE_ROUNDRECT
    k = [-0.75, -0.25, 0.25, 0.75]
    pads = ([(n, -1.4, k[i], 0.6, 0.24) for i, n in enumerate(range(1, 5))] +          # left, top to bottom
            [(n, k[i], 1.4, 0.24, 0.6) for i, n in enumerate(range(5, 9))] +           # bottom, left to right
            [(n, 1.4, -k[i], 0.6, 0.24) for i, n in enumerate(range(9, 13))] +         # right, bottom to top
            [(n, -k[i], -1.4, 0.24, 0.6) for i, n in enumerate(range(13, 17))])        # top, right to left
    for n, x, y, w, h in pads:
        pd = _pad(f, n, x, y, w, h, RR, cu)
        pd.SetRoundRectRadiusRatio(pcbnew.F_Cu, 0.05 / 0.24)
    _pad(f, 17, 0, 0, 1.68, 1.68, pcbnew.PAD_SHAPE_RECT, cu_np)
    _pad(f, "", 0, 0, 1.55, 1.55, pcbnew.PAD_SHAPE_RECT, paste)
    _poly(f, pcbnew.F_Fab, [(-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)], 0.1)
    _poly(f, pcbnew.F_Fab, [(-1.5, -0.9), (-0.9, -1.5), (-1.5, -1.5)], 0.1)
    _poly(f, pcbnew.F_CrtYd, [(-1.95, -1.95), (1.95, -1.95), (1.95, 1.95), (-1.95, 1.95)], 0.05)
    dot = pcbnew.PCB_SHAPE(f); dot.SetShape(pcbnew.SHAPE_T_CIRCLE); dot.SetLayer(pcbnew.F_SilkS)
    dot.SetCenter(P(-1.65, -1.65)); dot.SetEnd(P(-1.6, -1.65)); dot.SetWidth(FromMM(0.2)); dot.SetFilled(True); f.Add(dot)
    b.b.Add(f)
    return f


def axc4t774_bqb(b, ref, value, padnets):
    """TI BQB0016A WQFN-16 2.5 x 3.5, P0.5 land (r15, 4 Dec 2026, mason) for the SN74AXC4T774BQBR, from TI SCES898C
    (SN74AXC4T774, rev C May 2022; https://www.ti.com/lit/ds/symlink/sn74axc4t774.pdf, saved
    oscar/research/downloads/pcb-rev-g/TI_sn74axc4t774.pdf): package outline p.33 and EXAMPLE BOARD LAYOUT p.34
    (drawing 4224640/B 01/2026): 16 x (0.6 x 0.24) pads, R0.05, 0.5 pitch; side-pad centres 2.3 apart, end-pad
    centres 3.3 apart (pins 1/16 and 8/9 at x -/+0.25); exposed pad 1.0 x 2.0 (17); paste p.35: EP 0.95 x 1.79 (85 %),
    signal paste = pad. NSMD, mask 0.07 max all round (p.34). Pixel-checked against the dimensions (99 px/mm at 120 dpi).
    Pin numbers: Table 4-1 p.3, BQB column (1 DIR1, 2 DIR2, 3-6 A1-A4, 7 DIR3, 8 DIR4, 9 OE, 10 GND, 11-14 B4-B1,
    15 VCCB, 16 VCCA). Top view, pins 1 / 16 at the top (-y), 2-7 down the left, 10-15 up the right."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("TI BQB0016A WQFN-16 2.5x3.5 P0.5, SCES898C p.33-35 (4224640/B)")
    cu = pcbnew.LSET(); [cu.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask)]
    cu_np = pcbnew.LSET(); [cu_np.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Mask)]
    paste = pcbnew.LSET(); paste.AddLayer(pcbnew.F_Paste)
    pads = ([(1, -0.25, -1.65, 0.24, 0.6), (16, 0.25, -1.65, 0.24, 0.6), (8, -0.25, 1.65, 0.24, 0.6),
             (9, 0.25, 1.65, 0.24, 0.6)] +
            [(n, -1.15, -1.25 + 0.5 * (n - 2), 0.6, 0.24) for n in range(2, 8)] +
            [(n, 1.15, 1.25 - 0.5 * (n - 10), 0.6, 0.24) for n in range(10, 16)])
    for n, x, y, w, h in pads:
        pd = _pad(f, n, x, y, w, h, pcbnew.PAD_SHAPE_ROUNDRECT, cu)
        pd.SetRoundRectRadiusRatio(pcbnew.F_Cu, 0.05 / 0.24)
    _pad(f, 17, 0, 0, 1.0, 2.0, pcbnew.PAD_SHAPE_RECT, cu_np)
    _pad(f, "", 0, 0, 0.95, 1.79, pcbnew.PAD_SHAPE_RECT, paste)
    for pd in f.Pads():
        if pd.GetNumber() in padnets: pd.SetNet(b.net(padnets[pd.GetNumber()]))
    _poly(f, pcbnew.F_Fab, [(-1.25, -1.75), (1.25, -1.75), (1.25, 1.75), (-1.25, 1.75)], 0.1)
    _poly(f, pcbnew.F_Fab, [(-1.25, -1.25), (-0.75, -1.75), (-1.25, -1.75)], 0.1)
    _poly(f, pcbnew.F_CrtYd, [(-1.7, -2.2), (1.7, -2.2), (1.7, 2.2), (-1.7, 2.2)], 0.05)
    dot = pcbnew.PCB_SHAPE(f); dot.SetShape(pcbnew.SHAPE_T_CIRCLE); dot.SetLayer(pcbnew.F_SilkS)
    dot.SetCenter(P(-0.85, -2.0)); dot.SetEnd(P(-0.8, -2.0)); dot.SetWidth(FromMM(0.2)); dot.SetFilled(True); f.Add(dot)
    b.b.Add(f)
    assert all(pd.GetNumber() == "" or pd.GetNumber() in padnets for pd in f.Pads()), f"{ref} pin without a net"
    return f


def bom(f, mfr, mpn, digikey, datasheet):
    """BOM fields (r11, 4 Dec 2026): hidden footprint fields, exported with the board. DigiKey = DigiKey Australia
    part number as read by Remy on 4 Dec 2026 (oscar/research/pcb-rev-g-parts.md section 8)."""
    for k, v in (("Manufacturer", mfr), ("MPN", mpn), ("DigiKey", digikey), ("Datasheet", datasheet)):
        f.SetField(k, v); f.GetField(k).SetVisible(False)
    return f


def fuse_0468(b, ref, value, padnets):
    """Littelfuse 468 Series 1206 thin-film Slo-Blo fuse (F2 = 0468.500NR). Datasheet "468 Series", Revised 05/22/15,
    p.3 (https://www.farnell.com/datasheets/1936662.pdf, saved oscar/research/downloads/pcb-rev-g/
    Littelfuse_468_rev2015-05-22.pdf): body 3.18 +/-0.127 x 1.52 +/-0.127, 0.66 +/-0.127 thick; recommended pads for
    INFRARED (reflow) solder: 2 x 1.14 (along the body) x 2.03, 1.52 gap, 3.81 over both -> centres +/-1.33.
    Courtyard (mason): larger of pad / max body, + 0.25. Origin = body centre."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("Littelfuse 468 Series 1206 fuse, IR-reflow land, datasheet rev 05/22/15 p.3")
    for n, x in ((1, -1.33), (2, 1.33)):
        p = _pad(f, n, x, 0, 1.14, 2.03, pcbnew.PAD_SHAPE_RECT, pcbnew.PAD.SMDMask())
        if padnets.get(str(n)): p.SetNet(b.net(padnets[str(n)]))
    _poly(f, pcbnew.F_Fab, [(-1.59, -0.76), (1.59, -0.76), (1.59, 0.76), (-1.59, 0.76)], 0.1)
    _poly(f, pcbnew.F_CrtYd, [(-2.15, -1.30), (2.15, -1.30), (2.15, 1.30), (-2.15, 1.30)], 0.05)
    for y in (-0.9, 0.9):
        s = pcbnew.PCB_SHAPE(f); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(-0.3, y)); s.SetEnd(P(0.3, y))
        s.SetLayer(pcbnew.F_SilkS); s.SetWidth(FromMM(0.12)); f.Add(s)
    b.b.Add(f)
    return f


def srn5040(b, ref, value, padnets):
    """Bourns SRN5040 semi-shielded power inductor (L1 = SRN5040-470M). Datasheet REV. 08/17 p.1
    (https://www.bourns.com/docs/Product-Datasheets/SRN5040.pdf, saved oscar/research/downloads/pcb-rev-g/
    Bourns_SRN5040.pdf): body 5.0 +/-0.2 x 5.0 +/-0.2, 4.0 max high; recommended layout 2 pads 1.5 x 4.0, 5.1 over
    both (2.1 gap) -> centres +/-1.8. Courtyard (mason): max body 5.2 + 0.25 a side = 5.7 square (the old 5.0 x 5.0
    placeholder had no tolerance or margin). Origin = body centre."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("Bourns SRN5040, recommended layout, datasheet REV. 08/17 p.1")
    for n, x in ((1, -1.8), (2, 1.8)):
        p = _pad(f, n, x, 0, 1.5, 4.0, pcbnew.PAD_SHAPE_RECT, pcbnew.PAD.SMDMask())
        if padnets.get(str(n)): p.SetNet(b.net(padnets[str(n)]))
    _poly(f, pcbnew.F_Fab, [(-2.5, -2.5), (2.5, -2.5), (2.5, 2.5), (-2.5, 2.5)], 0.1)
    _poly(f, pcbnew.F_CrtYd, [(-2.85, -2.85), (2.85, -2.85), (2.85, 2.85), (-2.85, 2.85)], 0.05)
    for y in (-2.65, 2.65):
        s = pcbnew.PCB_SHAPE(f); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(-0.8, y)); s.SetEnd(P(0.8, y))
        s.SetLayer(pcbnew.F_SilkS); s.SetWidth(FromMM(0.12)); f.Add(s)
    b.b.Add(f)
    return f


def keystone1050(b, ref, value):
    """Keystone 1050 SMT CR123A/16340 holder, from Keystone DWG NO. 1050 "SM Polarized Holder, CR123A" rev B
    (ECN 13-090, 10.08.13), https://www.keyelco.com/product-pdf.cfm?p=5204 (saved Keystone_1050_drawing_revB.pdf),
    read 4 Dec 2026 (mason): MOUNTING PAD LAYOUT 2 x 7.34 MIN (along axis) x 6.35 MIN, 52.37 MIN over the pads;
    locating hole 1.98 dia, 8.10 off the pad axis, on the inner-edge line of the pad at the + end (the side view
    shows the 1.27 dia x 1.27 peg at the + end); body 42.93 MAX x 18.29; tabs 6.35 wide, centred.
    Pads drawn at the minimum size. Height: drawing 15.23, catalogue p.27 says 18.1 (use 18.1 for the enclosure).
    Origin = holder centre, top view (component side), long axis along y, + end towards +y."""
    f = pcbnew.FOOTPRINT(b.b); f.SetReference(ref); f.SetValue(value)
    f.SetLibDescription("Keystone 1050 SMT CR123A holder, DWG 1050 rev B")
    cu = pcbnew.LSET(); [cu.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask)]
    L, PL, PW, BL, BW = 52.37, 7.34, 6.35, 42.93, 18.29
    pc = L / 2 - PL / 2                                         # pad centre from holder centre: 22.515
    _pad(f, 1, 0, pc, PW, PL, pcbnew.PAD_SHAPE_RECT, cu)        # + end
    _pad(f, 2, 0, -pc, PW, PL, pcbnew.PAD_SHAPE_RECT, cu)       # - end
    h = pcbnew.PAD(f); h.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); h.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    h.SetSize(VECTOR2I(FromMM(1.98), FromMM(1.98))); h.SetDrillSize(VECTOR2I(FromMM(1.98), FromMM(1.98)))
    h.SetLayerSet(pcbnew.PAD.UnplatedHoleMask()); h.SetNumber("")
    h.SetPosition(P(-8.10, L / 2 - PL)); f.Add(h)               # peg hole: 8.10 off axis, + pad inner-edge line
    m = 0.25                                                    # courtyard margin (mason's choice)
    bx, by = BW / 2 + m, BL / 2 + m
    tx, ty = PW / 2 + m, L / 2 + m
    _poly(f, pcbnew.F_Fab, [(-BW / 2, -BL / 2), (BW / 2, -BL / 2), (BW / 2, BL / 2), (-BW / 2, BL / 2)], 0.1)
    _poly(f, pcbnew.F_CrtYd, [(-bx, -by), (-tx, -by), (-tx, -ty), (tx, -ty), (tx, -by), (bx, -by), (bx, by), (tx, by),
                              (tx, ty), (-tx, ty), (-tx, by), (-bx, by)], 0.05)
    for sx, sy, txt in ((0, BL / 2 - 4.0, "+"), (0, -BL / 2 + 4.0, "-")):
        t = pcbnew.PCB_TEXT(f); t.SetText(txt); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(P(sx + 5.0, sy))
        t.SetTextSize(VECTOR2I(FromMM(2.0), FromMM(2.0))); t.SetTextThickness(FromMM(0.3)); f.Add(t)
    b.b.Add(f)
    return f


# Custom DRC rules (rev-g.kicad_dru). NOTE (Tess, r6): in KiCad 10 a custom clearance rule REPLACES the netclass
# clearance for the items it matches (it does not add to it), so the L-N / L-I rule must itself carry the Mains
# netclass value 2.4 mm. Rule A guards the barrier; rules B/C are Cora S14 (functional, L to N and L to I).
# KiCad's creepage check reports only the worst pair per net pair; check_creepage.py stays the authority for the
# barrier (it lists every pad pair).
# Round 7 (Cora S18(1)): every mains-connected net (rev-F/common.py HV, the ONE list) is in netclass MAINS_SIDE, on
# top of its own class (KiCad 10 composite netclasses: N is "MainsSide,Power", AC_L "Mains,MainsSide"; clearances
# and widths still come from Power / Mains because MainsSide sets no values). Rules test hasNetclass(), never
# NetClass == (that would miss composite names). KiCad no-connect nets (unconnected-*) are not LV: they float.
MAINS_SIDE = "MainsSide"
_MS = lambda s: f"{s}.hasNetclass('{MAINS_SIDE}')"
_LV = lambda s: f"({s}.NetName != '' && !{_MS(s)} && !({s}.NetName == 'unconnected-*'))"
_LN = ("(A.hasNetclass('Mains') && (B.NetName == 'N' || B.NetName == 'I')) || "
       "(B.hasNetclass('Mains') && (A.NetName == 'N' || A.NetName == 'I'))")
DRU = f"""(version 1)
# Generated by build.py (mason, 4 Dec 2026, round 7). Do not edit by hand.
# A. Barrier guard (Cora, register S9/S16/S18): netclass MainsSide (all mains-connected nets) to any named LV net.
(rule "barrier HV-LV clearance 3.0 mm (S9)"
  (constraint clearance (min 3.0mm))
  (condition "({_MS('A')} && {_LV('B')}) || ({_MS('B')} && {_LV('A')})"))
(rule "barrier HV-LV creepage 8.0 mm (S9)"
  (constraint creepage (min 8.0mm))
  (condition "({_MS('A')} && {_LV('B')}) || ({_MS('B')} && {_LV('A')})"))
# B/C. L (netclass Mains: AC_L, AC_LF) to N and to I (Cora, register S14). Clearance 2.4 mm = the Mains netclass value
# (a custom rule replaces it, so it must be restated); S14 needs >= 1.5. Creepage >= 2.5 mm (PD3 would be 4.0).
(rule "L-N/L-I clearance 2.4 mm (Mains netclass, S14 >= 1.5)"
  (constraint clearance (min 2.4mm))
  (condition "{_LN}"))
(rule "L-N/L-I creepage 2.5 mm (S14)"
  (constraint creepage (min 2.5mm))
  (condition "{_LN}"))
# D. Fine-pitch QFN lands (r15, Otto item 5): TI's own lands put 0.24 pads at 0.5 pitch = 0.26 mm gaps (U6 RGT0016C,
# SLUS810N p.53; U8 BQB0016A, SCES898C p.34), under the 0.3 default netclass. Pad-to-pad inside the SAME part only:
# 0.20 mm (fab minimum not known: no fab chosen; confirm >= its figure, typical 2-layer service quotes 0.1-0.15).
(rule "QFN pad-to-pad inside U6 / U8 0.20 mm (TI land 0.26)"
  (constraint clearance (min 0.2mm))
  (condition "A.Type == 'Pad' && B.Type == 'Pad' && ((A.memberOfFootprint('U6') && B.memberOfFootprint('U6')) || (A.memberOfFootprint('U8') && B.memberOfFootprint('U8')))"))
"""


def _track(B, net, pts, layer, w=1.0):
    for p1, p2 in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(B.b); t.SetStart(P(*p1)); t.SetEnd(P(*p2)); t.SetWidth(FromMM(w))
        t.SetLayer(layer); t.SetNet(B.net(net)); B.b.Add(t)


def _via(B, net, x, y, d=1.4, drill=0.7):                      # Mains netclass via 1.4 / 0.7
    v = pcbnew.PCB_VIA(B.b); v.SetPosition(P(x, y)); v.SetWidth(FromMM(d)); v.SetDrill(FromMM(drill))
    v.SetNet(B.net(net))
    v.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED); v.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)  # r14 (Tess):
    B.b.Add(v)                                   # tented both sides: the PS1_RTN / GND vias sit under BT1's metal holder


def route_mains(B):
    """Round 6 (Cora S14 option 2): the only routed copper. Positions come from the placed pads.
    PS2's input column has NC pads (5, 10-13) at x 10.71-12.74 down to y 35.4, so L runs on the BOTTOM there.
    Spacing worked out from the pad boxes (and checked by DRC with rev-g.kicad_dru and by check_isolation):
      bottom AC_L x 8.0 (edge 7.5) vs J1.1 / J1.2 pads (x <= 4.62): 2.88 mm
      AC_L via (8.0, F1.1 y; edge 8.7) vs bottom AC_LF x 11.7 (edge 11.2): 2.5 mm (Mains 2.4)
      top AC_L at F1.1 y (edge 22.48) vs J1.1 (I, bottom edge 18.88): 3.6 mm
      AC_LF via (6.8, F1.2 y) vs PS2.12 (x 10.71): 3.2 mm; vs D3.2 / D1.2 (y 34.88): 2.7 / 2.9 mm
      N track vs PS2.1 (AC_LF, bottom edge 4.89): about 3.9 mm"""
    def pad(ref, num):
        return B.padxy(B.b.FindFootprintByReference(ref), num)
    j13, j12, f11, f12 = pad("J1", "3"), pad("J1", "2"), pad("F1", "1"), pad("F1", "2")
    ps21, ps23 = pad("PS2", "1"), pad("PS2", "3")
    xl, xv, xlf, yv = 8.0, 6.8, 11.7, 1.6
    _track(B, "AC_L", [j13, (xl, j13[1]), (xl, f11[1])], pcbnew.B_Cu)
    _via(B, "AC_L", xl, f11[1])
    _track(B, "AC_L", [(xl, f11[1]), f11], pcbnew.F_Cu)
    _track(B, "AC_LF", [f12, (xv, f12[1])], pcbnew.F_Cu)
    _via(B, "AC_LF", xv, f12[1])
    _track(B, "AC_LF", [(xv, f12[1]), (xlf, f12[1]), (xlf, yv)], pcbnew.B_Cu)
    _via(B, "AC_LF", xlf, yv)
    _track(B, "AC_LF", [(xlf, yv), ps21], pcbnew.F_Cu)
    _track(B, "N", [j12, ps23], pcbnew.F_Cu, 0.8)                 # Power netclass width


PS1_LOOP_W = 0.5                    # track width of the whole PS1 supply loop (mm)
CU_T = 0.035                        # outer copper, 1 oz = 35 um finished minimum (FAB_NOTES 3)
RHO20, ALPHA = 1.7241e-8, 0.00393   # annealed copper (IACS, IEC 60028): 1/58 ohm.mm2/m at 20 C, 0.393 %/C


def route_ps1(B):
    """Round 13 (Tess r12): the PS1 supply loop, routed so the routing rule is proven by DRC, not assumed.
    Current path in a remote test: PS2.16 (5V_IN) -> F2 -> C11 / L1 -> PS1_VIN -> PS1.1 ... PS1.2 -> PS1_RTN ->
    Q3 (drain 3, source 2) -> GND -> C11.2 / PS2.14. All tracks PS1_LOOP_W wide; vias 0.6 / 0.3.
    ROUTING RULE (replaces r11's, which could not be routed):
      1. 5V_IN leaves PS2 by one via V5 in the PS2-U5 channel (x 41.44..42.78) beside PS2.16. r14 (Tess r13): GND now
         leaves PS2.14 WESTWARD to via VG at x 38.9 under PS2's body (GND = GND, so no clearance to PS2.14 is needed;
         0.27 mm clear of BT1's courtyard), not into the channel. No vias in x 39..67, y 0.5..28.5 (U4).
      1a. U5 LEFT-PIN ESCAPE CORRIDOR (r14, Tess r13: the r13 bottom tracks 5V_IN x 43.8 / y 30 and GND y 34.6 walled
         it off): bottom x 42.45..45.7, y 28.5..42.3 carries NO PS1-loop copper. It is for U5 pins 4-12 escape vias
         (inner via sites x 45.1, 0.6/0.3) and the bottom tracks from U4's pin column x 40..42 down to them. 5V_IN runs
         west of it (x 40.6) and enters F2.1 from below the corridor (y 42.6); build.py asserts the corridor is clear.
      2. The PS1 loop is not shared with any other load apart from the two pad-to-via stubs: the charger, U3 and
         every other 5V_IN / GND load take their own copper from V5 / VG (or a later bottom GND pour).
      3. PS1_VIN runs beside its return the whole way: bottom y 54.55 with GND at y 53.70 (0.35 mm gap) from x 24.6
         to 38.9; PS1_RTN (x 23.4) beside GND (x 24.6) from y 38.6 to 53.7; GND (x 38.9) beside 5V_IN (x 40.6, 1.2 mm
         gap) and the F2 / C11 / L1 column (x 43.8). Loop area = gap x length, not a ring round U5.
      4. Clearances worked from the pad boxes (DRC checks them): V5 ring to U5 pads 0.37; L1.2 pad to J6's NPTH peg
         1.09 (Tess r13 measured; courtyard 0.22: bench check in RELEASE.md that the Tag-Connect pin clears L1); PS1_VIN to the edge 0.70 and to BT1's - tab (bottom edge 52.97) 1.33; GND y 53.70 to that tab 0.48;
         PS1_RTN y 51.80 to PS1.1 0.70; new LV copper stays right of PS1.2 (x >= 19.56) and below / right of U1.6,
         so no mains-to-LV path gets shorter (check_creepage / check_isolation re-run).
    Returns the loop copper length (mm) for the drop budget."""
    def pad(ref, num):
        return B.padxy(B.b.FindFootprintByReference(ref), num)
    w, F, Bk = PS1_LOOP_W, pcbnew.F_Cu, pcbnew.B_Cu
    v5, vg = (42.1, 30.0), (38.9, 34.62)                 # r14: V5 in the channel; VG west of PS2.14, under PS2's body
    vr, vq = (23.4, 38.6), (24.6, 43.15)                  # PS1_RTN via above Q3.3; GND via between Q3.2 and R13.2
    xg, yg, yv = 38.9, 53.70, 54.55                       # GND column / GND run / PS1_VIN run (bottom)
    x5, y5 = 40.6, 42.6                                   # r14: 5V_IN column (bottom) and its turn into F2.1
    segs = []
    def run(net, pts, layer, loop=True):              # loop=False: stub off the PS1 current path (not in the drop)
        _track(B, net, pts, layer, w)
        if loop: segs.append((net, pts))
    ps216, ps214 = pad("PS2", "16"), pad("PS2", "14")
    run("5V_IN", [(ps216[0], v5[1]), v5], F)                                   # PS2.16 -> V5
    f21 = pad("F2", "1")
    run("5V_IN", [v5, (x5, v5[1]), (x5, y5), (f21[0], y5), f21], Bk)          # V5 -> west, down, under the corridor -> F2.1
    run("PS1_F", [pad("F2", "2"), pad("C11", "1"), pad("L1", "1")], Bk)
    l12, ps11, ps12 = pad("L1", "2"), pad("PS1", "1"), pad("PS1", "2")
    run("PS1_VIN", [l12, (l12[0], yv), (ps11[0], yv), ps11], Bk)               # L1.2 -> PS1.1, bottom edge run
    run("PS1_RTN", [ps12, (ps12[0], 51.8), (vr[0], 51.8), vr], Bk)             # PS1.2 -> via above Q3
    run("PS1_RTN", [vr, pad("Q3", "3")], F)
    run("GND", [pad("Q3", "2"), vq], F)                                         # Q3 source -> GND via
    run("GND", [vq, pad("R13", "2")], F, loop=False)                            # R13 gate pull-down
    run("GND", [vq, (vq[0], yg), (xg, yg), (xg, vg[1]), vg], Bk)                             # return beside PS1_RTN / PS1_VIN
    run("GND", [pad("C11", "2"), (xg, pad("C11", "2")[1])], Bk, loop=False)     # C11.2 onto the GND column (below y5)
    run("GND", [vg, (ps214[0], vg[1])], F)                                      # VG -> PS2.14 (top, under PS2's body)
    for net, (x, y) in (("5V_IN", v5), ("GND", vg), ("PS1_RTN", vr), ("GND", vq)):
        _via(B, net, x, y, 0.6, 0.3)
    # r14 corridor check (rule 1a): no PS1-loop track or via may touch bottom x 42.45..45.7, y 28.5..42.3
    cx1, cy1, cx2, cy2 = 42.45, 28.5, 45.7, 42.3
    for net, pts in segs:
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            lo_x, hi_x, lo_y, hi_y = min(ax, bx) - w / 2, max(ax, bx) + w / 2, min(ay, by) - w / 2, max(ay, by) + w / 2
            assert hi_x <= cx1 or lo_x >= cx2 or hi_y <= cy1 or lo_y >= cy2, f"{net} track in U5 escape corridor"
    for x, y in (v5, vg, vr, vq):
        assert x + 0.3 <= cx1 or x - 0.3 >= cx2 or y + 0.3 <= cy1 or y - 0.3 >= cy2, "via in U5 escape corridor"
    length = {}
    for net, pts in segs:
        length[net] = length.get(net, 0.0) + sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    return length


def ps1_drop(length):
    """PS2 -> PS1 input drop budget with the routed copper length (r13; r14 wording and margins per Tess r13).
    Supply: IRM-03-5 5 V -2.5 % (tolerance = set-up + line + load, IRM-03-SPEC 2025-08-08 p.2) = 4.875 V, and the
    tempco +/-0.03 %/C (0-50 C, same table; values are at 25 C, note 1) adds -0.75 % at 50 C -> 4.8375 V. Above 50 C
    the tempco is not specified: UNCONFIRMED (bench item). Need: MDS01L-05N input 4.5 V min (MDS01-N spec 2024-08-12
    p.3, L: 4.5 ~ 5.5 Vdc).
    Series parts: F2 0.3135 ohm (Littelfuse 468 p.1, NOMINAL cold resistance, so +20 % margin is added here),
    L1 DCR 0.324 MAX (SRN5040 p.1, no margin), Q3 RDS(on) 0.075 max at VGS 2.5 V and 25 C (Si2302CDS p.1; +20 % for
    temperature, mason's margin, not a Vishay figure; IO21 drives 3.3 V).
    Copper at 50 C: length x rho / (w x t), w PS1_LOOP_W, t CU_T; 4 vias, 0.3 drill, 1.6 mm board, 20 um wall
    plating ASSUMED (IPC class 2 typical; fab's figure UNCONFIRMED).
    Load: (a) BOUND: MDS01L-05N full-load input 248 mA at 5 V nominal (spec p.2) treated as CONSTANT POWER (1.24 W),
    so it draws more at the lower input: solved with the drop. Only reachable with R5 and D3 failed short and I shorted
    to N (R5 220R limits the output to about 21 mA). (b) ESTIMATE ~54 mA at 5 V (no-load 30 mA + (248-30) x 21.5/200,
    linear between the p.2 no-load and full-load input currents), also constant power. Neither is a "worst case" in
    the datasheet sense: (a) is a fault bound, (b) an estimate until the bench item in RELEASE.md measures it.
    Returns (vin_bound, iin_bound, vin_est, iin_est)."""
    k = 1 + ALPHA * (50 - 20)
    r_cu = sum(length.values()) * 1e-3 * RHO20 * k / (PS1_LOOP_W * 1e-3 * CU_T * 1e-3)
    r_via = 4 * RHO20 * k * 1.6e-3 / (math.pi * 0.3e-3 * 20e-6)
    r_parts = 1.2 * 0.3135 + 0.324 + 1.2 * 0.075
    r = r_parts + r_cu + r_via
    vmin = 5.0 * (1 - 0.025) - 5.0 * 0.0003 * 25
    print("PS1 loop copper (mm): " + ", ".join(f"{n} {v:.1f}" for n, v in length.items())
          + f"; total {sum(length.values()):.1f}")
    print(f"PS1 drop: parts {r_parts:.4f} (F2, Q3 +20 %) + copper {r_cu:.4f} + vias {r_via:.4f} = {r:.4f} ohm (50 C)")
    out = []
    for i5, what in ((0.248, "fault bound (constant power 1.24 W)"), (0.054, "estimate (constant power 0.27 W)")):
        pw = 5.0 * i5                                     # V = vmin - r * pw / V  ->  V^2 - vmin V + r pw = 0
        v = (vmin + math.sqrt(vmin * vmin - 4 * r * pw)) / 2
        out += [v, pw / v]
        print(f"  {what}: PS1 input {v:.3f} V at {pw / v * 1000:.0f} mA (need 4.500, margin {(v - 4.5) * 1000:.0f} mV)")
    assert out[0] >= 4.5, "PS1 input below 4.5 V at the fault bound"
    return tuple(out)


# r14 (Otto item 1, Tess r13): BQ24079 input current limit. ILIM resistor mode (EN2 = HI, EN1 = LO, SLUS810N Table 7-2
# p.9); KILIM 1330 / 1525 / 1720 A.ohm for ILIM 200-500 mA (p.12). RILIM range 1.1k-8k (p.10).
RILIM = 5620.0                       # ohm, 1 %: 581 mA at the PS1 fault bound. APPROVED by Steven 4 Dec 2026 (r16; r15 default)
                                     # r14 was 4.99k (620 mA, over 600). YAGEO RC0402FR-075K62L (Remy 9e).
RISET = 4420.0                       # ohm, 1 %: ICHG = KISET / RISET = 797 / 890 / 975 -> 180 / 201 / 221 mA (p.13); cell TBC


def ps2_budget(i_ps1_bound, i_ps1_est):
    """PS2 IRM-03-5 load in a remote test (r14). Rated 600 mA, 100 % to 70 C, 60 % at 85 C (IRM-03-SPEC p.2/p.3);
    overload trips at 105-260 % of rated POWER (p.2). Loads on 5V_IN: U6 IN at most IINmax = KILIM_max /
    (RILIM x 0.99) (every downstream load: ESP32, LDO, modem, LEDs, charging, sits behind it; the modem's 2 A peaks come
    from the cell in battery supplement mode, p.12 VBSUP1) + U6 ICC 1.5 mA max (p.12) + PS1 input + U3 LTC4412
    quiescent (UNCONFIRMED, datasheet not held: Remy)."""
    imax = 1720.0 / (RILIM * 0.99) * 1000
    imin = 1330.0 / (RILIM * 1.01) * 1000
    print(f"U6 IINmax with RILIM {RILIM / 1000:.2f}k 1 %: {imin:.0f}..{imax:.0f} mA")
    res = {}
    for i, what in ((i_ps1_bound, "PS1 at the fault bound"), (i_ps1_est, "PS1 at the R5-limited estimate")):
        tot = imax + 1.5 + i * 1000
        res[what] = tot
        print(f"  PS2 load, charger at its max limit + {what} ({i * 1000:.0f} mA): {tot:.0f} mA "
              f"({'OVER' if tot > 600 else 'within'} 600 mA, {tot / 6:.0f} %) + U3 Iq (unconfirmed)")
    # r15 (Otto item 4): IRM-03 derating, 100 % to 70 C, 60 % = 360 mA at 85 C (IRM-03-SPEC p.3 curve). Steady state
    # (no test running) the 5V_IN load is at most the charger limit + ICC: every other load sits behind U6.
    steady = imax + 1.5
    print(f"  85 C (360 mA): steady, no test: <= {steady:.0f} mA ({'within' if steady <= 360 else 'OVER'}); in a test "
          f"{imax + 1.5 + i_ps1_est * 1000:.0f} mA (estimate) / {imax + 1.5 + i_ps1_bound * 1000:.0f} mA (fault bound)")
    res["steady"] = steady
    need = 1720.0 / ((600 - 1.5 - i_ps1_bound * 1000) * 0.99)
    print(f"  to hold 600 mA even at the fault bound: RILIM >= {need * 1000:.0f} ohm; E96 5.36k -> "
          f"{1720 / 5.36 / 0.99 + 1.5 + i_ps1_bound * 1000:.0f} mA, 5.62k -> {1720 / 5.62 / 0.99 + 1.5 + i_ps1_bound * 1000:.0f}"
          f" mA total (5.62k: charger limit {1330 / 5.62 / 1.01:.0f}..{1720 / 5.62 / 0.99:.0f} mA)")
    return res


def build():
    B = Board(PCB)
    ns = B.b.GetDesignSettings().m_NetSettings                     # Cora S18(1): one mains-side class, all HV nets
    ns.SetNetclass(MAINS_SIDE, pcbnew.NETCLASS(MAINS_SIDE, False))  # False: sets no values, Power/Mains keep theirs
    for n in sorted(HV):
        ns.SetNetclassPatternAssignment(n, MAINS_SIDE)
    fp = B.fp
    # ---------- 240 V: tail -> F1 -> PS2 input, one row across the top left (Steven, 3 Dec 2026) ----------
    # J1: field tail soldered to the board, 3-core 0.75 mm2 flex, gland in the box wall is the strain relief (no tie-down).
    at(fp("Connector_Wire", "SolderWire-0.75sqmm_1x03_P7mm_D1.25mm_OD3.5mm", "J1", "tail I N A",
          0, 0, 90, {"1": "I", "2": "N", "3": "AC_L"}), 0.6, 0.6)
    # F1 (Steven, 3 Dec 2026): no fuse holder. Schurter UMT 250 footprint kept: fit the fuse (250 VAC, 200 A breaking,
    # UL E41599) or a 0 ohm link, per the safety review. Fitted as LINK.
    # L-N / L-I spacing (Cora, register S14, option 2, round 6): F1 moved from between J1 and PS2 (where its 3.75 mm
    # pads left only 1.16-1.18 mm to N) to BELOW J1: courtyard top y 21.5, so F1.1 (AC_L) is about 3 mm under J1.1 (I).
    # The L path is routed below (route_mains) so every L copper item keeps >= 2.5 mm creepage and >= 2.4 mm clearance
    # (Mains netclass value, kept by the custom rule) from N and I. rev-g.kicad_dru checks it (DRC).
    at(fp("Fuse", "Fuse_Schurter_UMT250", "F1", "LINK (or UMT 250 per safety review)",
          0, 0, 270, {"1": "AC_L", "2": "AC_LF"}), 0.6, 21.5)
    # PS2 IRM-03-5S SMD. Pinout from Mean Well IRM-03 spec (SMD pin table): 1 AC/L, 3 AC/N, 14 -Vo, 16 +Vo, others NC.
    # Input pins (1,3) and output pins (14,16) are on opposite rows 28.7 mm apart, so the 6 mm barrier runs UNDER the
    # module between the rows: the module is the isolation, like U1 and PS1.
    ps2 = at(fp("Converter_ACDC", "Converter_ACDC_MeanWell_IRM-03-xx_SMD", "PS2", "IRM-03-5S", 0, 0, 0,
                {"1": "AC_LF", "3": "N", "14": "GND", "16": "5V_IN"}), PS2X, 0.6)
    # alarm detector (rev C circuit in SMD; part numbers TBC) and remote-test output parts, in the 240 V column
    # Nets (r7): as rev F (rev-F/build.py lines 47-54). R and D pad numbers are package-independent (KiCad diode pad 1 =
    # cathode in both D_DO-41 and D_SMA). Q1/Q2: rev F used TO-92 (1 C, 2 B, 3 E); here SOT-23 is netted by FUNCTION
    # with the usual SOT-23 bipolar pinout 1 B, 2 E, 3 C. UNCONFIRMED until the part is chosen (Remy: datasheet).
    # Spacing (Tess r6 note, Cora S14): every pad that is N or I is >= 2.5 mm (the creepage figure, not the 2.4 mm
    # clearance) from L copper; r7 moved D1/D3/Q1/Q2 down 0.4 mm (F1.2 to D1.2 was 2.40 mm, D1.2 is N).
    for ref, val, lib, name, rot, x, y, nets in [
        ("R1", "10k", "Resistor_SMD", "R_0805_2012Metric", 90, 5.6, 12.6, {"1": "I", "2": "Q1B"}),
        ("R2", "220R", "Resistor_SMD", "R_0805_2012Metric", 90, 7.8, 12.6, {"1": "Q1E", "2": "LED_A"}),
        ("R5", "220R", "Resistor_SMD", "R_0805_2012Metric", 90, 5.6, 16.2, {"1": "TEST_D", "2": "I"}),
        ("R9", "10k", "Resistor_SMD", "R_0805_2012Metric", 90, 7.8, 16.2, {"1": "TEST_V", "2": "N"}),
        # r6: D1, D3, Q1, Q2 moved below F1 (F1 took their place); >= 2.4 mm from F1.2 and the AC_LF track
        ("D1", "1A 400V (SMD of 1N4004, TBC)", "Diode_SMD", "D_SMA", 90, 0.6, 35.0, {"1": "LED_A", "2": "N"}),
        ("D3", "Schottky (SMD of 1N5819, TBC)", "Diode_SMD", "D_SMA", 90, 4.6, 35.0, {"1": "TEST_D", "2": "TEST_V"}),
        ("Q1", "BC548 family SMD (TBC)", "Package_TO_SOT_SMD", "SOT-23", 0, 0.6, 42.9, {"1": "Q1B", "2": "Q1E", "3": "I"}),
        ("Q2", "BC548 family SMD (TBC)", "Package_TO_SOT_SMD", "SOT-23", 0, 4.6, 42.9, {"1": "Q1E", "2": "LED_A", "3": "Q1B"}),
        ]:
        at(fp(lib, name, ref, val, 0, 0, rot, nets), x, y)
    for ref, x, y, sz in (("D1", 2.4, 33.9, 1.0), ("D3", 6.4, 33.9, 1.0), ("Q1", 2.4, 46.85, 0.8), ("Q2", 9.3, 44.6, 0.8)):
        t = B.b.FindFootprintByReference(ref).Reference(); t.SetPosition(P(x, y))   # r6 labels, clear of other silk
        t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
        t.SetTextSize(VECTOR2I(FromMM(sz), FromMM(sz))); t.SetTextThickness(FromMM(0.15 * sz))
    B.b.FindFootprintByReference("Q2").Reference().SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))  # beside Q2, off PS1
    route_mains(B)
    # ---------- across the barrier, below PS2 ----------
    cx = (BX1 + BX2) / 2
    # U1 4N25SR2VM (r6, Remy): the V (DIN EN/IEC 60747-5-5) option is the one on onsemi's VDE certificate 102497;
    # plain 4N25SR2M is NOT. Ordering table: onsemi 4N25M/D (4N37M-D.PDF) p.8, "SMT 6-Pin (Lead Bend)" = case 646BY.
    # Land check vs onsemi 646BY (98AON13450G, recommended mounting footprint): pads 1.52 x 1.78, 7.49 between inner
    # edges, 10.54 outer. KiCad SMDIP-6_W9.53mm: pads 2.0 (across) x 1.78, 7.53 between inner edges, 11.53 outer:
    # inner gap >= onsemi's 7.49 and >= the certified 7.0 package creepage. Kept (larger toe; not onsemi-exact).
    u1 = fp("Package_DIP", "SMDIP-6_W9.53mm", "U1", "4N25SR2VM", 0, 0, 0, {"1": "LED_A", "2": "N", "4": "GND", "5": "ALARM_IN"})
    x1, y1, x2, y2 = bbox(u1); at(u1, cx - (x2 - x1) / 2, 38.8)
    u1.Reference().SetPosition(P(9.3, 40.6)); u1.Reference().SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    # PS1 MDS01L-05N (Mean Well spec p.4). Turned 180 deg so the input pins 1, 2 sit on the LV side and the output
    # pins 5, 7 on the 240 V side. Placed so the pin-2 / pin-5 gap centre is on the barrier centre cx, where the slot
    # is (4 Dec 2026: the old placeholder was centred on the body, 1.50 mm off the gap: 9.85 - 8.35). Body y 47.6..54.7.
    # Nets (r8, Cora S19 option b): PS1 IS the remote-test switch. Q3 (LV side) switches PS1's INPUT return, so PS1's
    # output only exists during a test and drives the mains side directly: PS1.7 (+) -> TEST_V -> D3 -> TEST_D -> R5 ->
    # I, PS1.5 (-) = N, R9 bleeds TEST_V to N. Rev F's opto between TEST_SRC and TEST_V is gone, so TEST_SRC is merged
    # into TEST_V (the name stays in common.HV, unused). Input rail 5V_IN (DESIGN: "fed from the 5 V") is OPEN: VBUS
    # instead would keep the remote test alive on battery only if VBUS is held up in a blackout.
    ps1 = mds01_n(B, "PS1", "MDS01L-05N", {"1": "PS1_VIN", "2": "PS1_RTN", "5": "N", "7": "TEST_V"})
    # PS1 input fuse + filter (r10; APPROVED by Steven 4 Dec 2026, via Otto): Mean Well MDS01-N spec 2024-08-12 p.3 "Fuse
    # recommended. 500mA Slow-Blow Type", p.4 EMC suggestion for 5 V input: C1 10 uF across Vin-GND, then LDM 47 uH to
    # +Vin. Circuit: 5V_IN -> F2 -> PS1_F (C11 to GND) -> L1 -> PS1_VIN -> PS1.1. (r13: the three parts moved to the
    # BOTTOM under U5; see the F2/C11/L1 block and route_ps1().) C11 goes to GND (upstream of Q3, which switches PS1.2), NOT to PS1_RTN, so it stays charged and
    # Q3 does not charge it at each test. PARTS (r11, 4 Dec 2026, Remy section 8, Otto's brief): F2 Littelfuse 0468.500NR,
    # L1 Bourns SRN5040-470M, C11 Murata GRM21BR61E106KA73L. See the F2/C11/L1 block below.
    ps1.SetPosition(P(cx, 53.4)); ps1.SetOrientationDegrees(180)
    ps1.Reference().SetPosition(P(20.6, 49.6)); ps1.Reference().SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
    # (r6, Tess) U1 / PS1 references moved off the barrier cut (they sat on cx, over the slot)
    # Across-barrier capacitor (Mean Well's 470 pF / 6 kVDC EMC suggestion): NOT FITTED (Cora, register S11). Only a
    # Y1-rated cap (IEC 60384-14), only if an EMC pre-scan needs it, pads outside the barrier, same S9 spacings.
    # Barrier cut under U1 and PS1 (Cora, register S9/S13): one cut from y 37.6 out through the bottom edge (see the
    # outline section), so every surface path between the mains and LV pins of U1 and PS1 goes round its top end.
    # Targets: reinforced creepage >= 8.0 mm (PD3) / 5.0 mm (PD2), clearance >= 3.0 mm. Clearance (straight line,
    # check_isolation.py) is 6.32 mm at PS1.5-PS1.2. Creepage (check_creepage.py, r6, PD3 X 1.5): shortest 8.47 mm
    # drawn / 8.28 mm with the cut at its 1.8 mm fab minimum, U1.1 (LED_A) to U1.6 (floating, takes ALARM_IN from U1.5).
    # Q3 remote-test switch (r8, Cora S19 option b, mason's choice). Why b, not a certified isolator across the cut:
    #   1. PS1 is already the certified reinforced barrier on this path; an isolator would add a second barrier part,
    #      a second certificate to hold and two more cross-cut creepage paths to keep >= 8 mm.
    #   2. Q3 and its drive stay wholly LV, so its part choice is free and cheap; no new barrier part to buy or prove.
    # (3. In standby PS1 is unpowered: no test voltage on the interconnect and no idle draw from the 5 V rail.)
    # Low-side N-MOSFET in PS1's input return. Gate drive (r9, Tess safety note): U5 IO21 (module pin 23, Espressif
    # ESP32-S3-WROOM-1/1U datasheet v1.8 Table 3-1 p.11; not a strapping pin) -> R14 gate resistor -> TEST_EN = gate,
    # R13 100k gate pull-down to GND AT THE GATE, so the MOSFET stays OFF while IO21 floats (reset, boot, the current
    # prototype firmware's INPUT idle). Values: R14 100R (limits the gate charge current from the GPIO), R13 100k
    # (mason's choice; gate-off time constant 100k x Ciss < 400 pF (Si2302CDS p.3 Capacitance plot, axis 0-400 pF)
    # = under 40 us, far below any test: ALARMTEST holds
    # 3 s by default and up to 30 s, SmokeAlert.ino:26 and TEST_PRESS_MAX_MS :92; r13, Tess: not "3 s"). REQUIREMENT for Q3 (asked of Remy
    # via Otto, 4 Dec 2026): N-MOSFET, SOT-23, logic-level, RDS(on) specified at VGS = 2.5 V or lower (fully on at
    # 3.3 V from the GPIO), ID >= 1 A continuous, VDS >= 20 V; plus PS1's start-up (inrush) current from Mean Well,
    # which sets the ID rating.
    # PART (r10, Remy section 7b): Vishay Si2302CDS-T1-GE3, https://www.vishay.com/docs/68645/si2302cds.pdf (doc 68645
    # Rev. D, 01-Oct-12) p.1: SOT-23 (TO-236), pins numbered 1 G / 2 S / 3 D (top view) = the netting below, CONFIRMED;
    # VDS 20 V, VGS +/-8 V max (3.3 V gate drive is inside it), RDS(on) max 75 mOhm at VGS 2.5 V, ID 2.6 A steady /
    # 10 A pulsed. PS1's inrush is NOT published by Mean Well (spec 2024-08-12, test report): bench-measure it
    # (RELEASE.md bench items).
    at(fp("Package_TO_SOT_SMD", "SOT-23", "Q3", "Si2302CDS-T1-GE3", 0, 0, 90,
          {"1": "TEST_EN", "2": "GND", "3": "PS1_RTN"}), 22.5, 39.0)
    for ref, val, x, nets in (("R14", "100R gate", 22.2, {"1": "IO21", "2": "TEST_EN"}),
                              ("R13", "100k gate pull-down", 24.3, {"1": "TEST_EN", "2": "GND"})):
        r = at(fp("Resistor_SMD", "R_0805_2012Metric", ref, val, 0, 0, 90, nets), x, 43.4)
        t = r.Reference(); t.SetLayer(pcbnew.F_Fab)   # no room on silk between Q3, U1, J5 and PS1: label on F.Fab
        t.SetPosition(P(x + 0.95, 45.1)); t.SetTextSize(VECTOR2I(FromMM(0.5), FromMM(0.5))); t.SetTextThickness(FromMM(0.08))
    # PS1 input fuse + filter block (see the PS1 note above)
    # r13 (4 Dec 2026, Tess r12): MOVED TO THE BOTTOM, under U5, in one column x 45 (F2 top, C11, L1 at the bottom
    # edge; x 43.8 keeps L1.2 0.89 mm clear of J6's NPTH peg at x 46.89). Why: on top they sat in a pocket closed by PS2 (left), U5 (below) and U4 (bottom side, no vias in
    # x 39..67, y 0.5..28.5). Its only exits were the PS2.16-U5 channel (1.33 mm copper gap = one track) and U5's
    # right side (1.0 mm copper gap between U5's pads and D4/R11/U3/Q4, and C10 blocks vias on the bottom), but
    # three nets had to pass (5V_IN in, PS1_VIN out, GND in): not routable. Now the channel holds just two small
    # vias (5V_IN by PS2.16, GND by PS2.14) and everything else is on the free bottom area x 38.4..53, y 29..55.
    # Courtyards: F2 y 42.85..47.15, C11 47.28..49.33, L1 49.40..55.10 (gaps 0.13 / 0.07); U4 / J4 / C10 / BT1 clear.
    # Datasheets, figures and DigiKey AU part numbers: oscar/research/pcb-rev-g-parts.md section 8 (remy, 4 Dec 2026).
    def bottom(f, x, y, deg):              # turn, flip to the bottom, then put the origin (body centre) at (x, y)
        f.SetOrientationDegrees(deg); f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); f.SetPosition(P(x, y))
        return f
    f2 = bottom(fuse_0468(B, "F2", "0.5A Slo-Blo 63V", {"1": "5V_IN", "2": "PS1_F"}), 43.8, 45.0, 270)  # pad 1 up
    f2.Reference().SetPosition(P(46.4, 45.0))
    bom(f2, "Littelfuse", "0468.500NR", "F3156CT-ND", "https://www.farnell.com/datasheets/1936662.pdf")
    c11 = bottom(fp("Capacitor_SMD", "C_0805_2012Metric", "C11", "10uF 25V X5R 0805", 0, 0, 0,
                    {"1": "PS1_F", "2": "GND"}), 42.6, 48.3, 0)   # flipped: pad 1 (PS1_F) right, pad 2 (GND) left
    c11.Reference().SetPosition(P(46.2, 48.3))  # KiCad IPC-7351 nominal 0805 land, kept; body 2.0 x 1.25 (Murata C02E-23 p.108)
    bom(c11, "Murata", "GRM21BR61E106KA73L", "490-5523-1-ND",
        "https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8942/490_Chip_Multilayer_CAT2021_MLCC.pdf")
    l1 = bottom(srn5040(B, "L1", "47uH 0.9A", {"1": "PS1_F", "2": "PS1_VIN"}), 43.8, 52.25, 270)  # pad 1 up
    l1.Reference().SetPosition(P(48.0, 50.4))
    bom(l1, "Bourns", "SRN5040-470M", "SRN5040-470MCT-ND", "https://www.bourns.com/docs/Product-Datasheets/SRN5040.pdf")
    # ROUTING RULE and copper drop: see route_ps1() (the PS1 loop is now routed copper, so DRC checks it).
    # ---------- low voltage ----------
    # U4 A7670SA, V1.03 land pattern. 4 Dec 2026: on the BOTTOM, turned 180 deg. Its pads span 26.0 mm and SIMCom's
    # keep-out 28.0 mm; beside PS2 on top there is only 67.5 - 41.9 = 25.6 mm, so it no longer fits there. Bottom,
    # x 39..67 is free (BT1 ends at 38.1). Turned so the RF_ANT pad (60) and VBAT pads (55-57) face into the board,
    # towards J4 and the bulk capacitors (both on the bottom too). Needs Steven's OK (two-sided assembly).
    u4 = a7670sa(B, "U4", "A7670SA-LASC")
    u4.SetPosition(P(U4X + 12.0, U4Y + 12.0)); u4.SetOrientationDegrees(180)
    u4.Flip(u4.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for pd in u4.Pads():                                    # r14: A7670_NETS / A7670_GND (top of this file)
        n = pd.GetNumber()
        if n in A7670_NETS: pd.SetNet(B.net(A7670_NETS[n]))
        elif n and int(n) in A7670_GND: pd.SetNet(B.net("GND"))
    # NOTE: KiCad saves U4 as "(at 53 14.5 0)" on B.Cu: 180 deg and then a left-right flip net out to 0 deg in the
    # file. Seen from above, pin 1 is at the lower left (41.0, 22.5) and RF_ANT (60) at (53.0, 26.5).
    j4 = at(fp("Connector_Coaxial", "U.FL_Hirose_U.FL-R-SMT-1_Vertical", "J4", "U.FL 4G", 0, 0, 0,
               {"1": "RF_ANT", "2": "GND"}), *J4XY)
    j4.Flip(j4.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); at(j4, *J4XY)
    # U5 nets from S3_PINS (r14; was only pin 23). The old ESP32 names (IO32 / IO39 / IO35) are gone.
    at(fp("RF_Module", "ESP32-S3-WROOM-1U", "U5", "ESP32-S3-WROOM-1U-N8", 0, 0, 0,
          {str(n): net for n, _, net, _ in S3_PINS}), 42.5, 25.0)
    at(fp("Connector_Card", "nanoSIM_GCT_SIM8060-6-0-14-00", "J5", "nano SIM (or 1NCE MFF2, TBC)", 0, 0, 0), 26.4, 38.8)
    # installer aids: power LED (from 3V3), status LED (IO42), setup button (IO14), programming pads. KiCad LED pad 1 = K.
    at(fp("LED_SMD", "LED_0805_2012Metric", "D4", "PWR green", 0, 0, 90, {"2": "3V3", "1": "D4_K"}), 62.5, 30.6)
    at(fp("LED_SMD", "LED_0805_2012Metric", "D5", "STATUS", 0, 0, 90, {"2": "LED_STATUS", "1": "D5_K"}), 64.8, 30.6)
    at(fp("Resistor_SMD", "R_0805_2012Metric", "R11", "1k (TBC)", 0, 0, 90, {"2": "D4_K", "1": "GND"}), 62.5, 34.6)
    at(fp("Resistor_SMD", "R_0805_2012Metric", "R12", "1k (TBC)", 0, 0, 90, {"2": "D5_K", "1": "GND"}), 64.8, 34.6)
    at(fp("Package_TO_SOT_SMD", "TSOT-23-6", "U3", "LTC4412", 0, 0, 0,
          {"1": "5V_IN", "2": "GND", "3": "GND", "5": "GATE", "6": "VBUS"}), 62.5, 38.6)
    at(fp("Package_TO_SOT_SMD", "SOT-23", "Q4", "DMG2305UX", 0, 0, 0, {"1": "GATE", "2": "VBUS", "3": "5V_IN"}), 62.5, 42.4)
    # U6 BQ24079 (PROPOSED, needs Steven's OK) on TI RGT0016C (SLUS810N p.52-54, 4222419/E), built by rgt0016c(). The
    # BQ24079 stays (not BQ24072): BAT at most 4.141 V (p.13). OUT with mains present = 5.4/5.5/5.6 V (p.12), clamped
    # by the input: OUT <= VIN <= 5.125 V (IRM-03 spec p.2). U7 TLV75733P runs from OUT (VIN 5.5 V max rec., 6.0 V
    # abs max, SBVS322C p.4).
    # r15 TOPOLOGY (Tess r14, Otto item 3): the A7670SA is NO LONGER on BAT. The charger regulates and terminates on
    # the current it sources from BAT ("current sourced from BAT", p.25; termination when "the battery current reaches
    # ITERM", p.25; ITERM = 0.09-0.11 x ICHG = 16-24 mA at RISET 4.42k, p.13), so a modem on the BAT node is counted as
    # charge current: whenever it draws more than ITERM (SIMCom gives no idle figure: V1.03 Table 46 p.59 "TBD") the
    # charge never terminates, the fast-charge timer runs out, the charger latches a fault (p.28: cleared only by
    # toggling CE or input power) and the modem then drains the cell WITH MAINS PRESENT. The timers are slowed only for
    # DPPM / VIN-DPM / thermal regulation (p.28), not for a load on BAT. Fix: modem VBAT = MDM_VBAT from U9 (below),
    # fed from OUT (VSYS), enable from the S3 (SIMCom V1.03 p.27: "LDO or DC-DC chip with an enable pin ... controlled
    # by the MCU"). BAT now carries only the cell, C16, the R8/R10 sense divider (~21 uA) and nothing else.
    # NETS (SLUS810N Table 7-1 p.8-9, '75/'79 column, RGT pin numbers; Fig 7-3 p.8 pin layout):
    #   13 IN = VBUS (after the U3/Q4 ideal diode), C14 1 uF to GND ("1 uF to 10 uF", p.8)
    #   10, 11 OUT = VSYS (system rail: U7, U9, LEDs), C15 22 uF ("4.7 uF to 47 uF", p.8)
    #   2, 3 BAT = VBAT (J7.1 pack BAT+ since r16, battery sense), C16 22 uF ("4.7 uF to 47 uF", p.8)
    #   5 EN2 = VBUS, tied HIGH, 6 EN1 = GND, tied LOW -> ILIM resistor mode (Table 7-2 p.9). FIXED LEVELS, never a GPIO.
    #     EN2 on IN (not OUT): high exactly when an input exists, no start-up pass through USB100. EN pins abs max 7 V
    #     (p.10); IN can reach at most IRM-03-5 over-voltage 6.8 V (IRM-03-SPEC p.2, 5.2-6.8 V) before the IRM shuts.
    #   12 ILIM: R17 RILIM to GND (value: RILIM above; see ps2_budget())
    #   16 ISET: R18 RISET to GND (value: RISET above; cell not chosen, 200 mA nominal is <= 0.5 C for any >= 400 mAh cell)
    #   1 TS: TH1 10k NTC (103AT curve) to GND, r15 (Tess r14 safety FAIL on the fixed 10k): INTC 72/75/78 uA, VHOT
    #     270/300/330 mV, VCOLD 2000/2100/2200 mV (p.13) = charging only between 0 C and 50 C, 3 C hysteresis (p.14
    #     note 1; "allowed temperature range for 103AT-2 type thermistor is 0 C to 50 C", p.30). r16: the NTC is IN THE
    #     PACK (Steven 4 Dec 2026): TS -> J7.3, the NTC's other end on J7.2 BAT- = GND. TH1 kept as a DNP footprint.
    #   4 /CE = CHG_CE -> IO11 (r16, Steven 4 Dec 2026), R28 100k to GND: LOW = charging enabled (p.8), so charging runs
    #     while the S3 is in reset or unprogrammed; HIGH stops charging only (OUT and supplement stay on, p.8).
    #     Toggling CE also clears a latched safety-timer fault (p.28).
    #   15 SYSOFF = GND ("low for normal operation, do not leave unconnected", p.8)
    #   9 /CHG = CHG_STAT -> IO2, R24 100k to 3V3 ("1k-100k", p.8): LOW charging, 2 Hz safety-timer fault (Table 9-2)
    #   7 /PGOOD = PGOOD_STAT -> IO8, R25 100k to 3V3 ("1-k to 100-k", p.8): LOW = valid input (Table 9-1)
    #   14 TMR: R26 to GND (p.9: "18-k to 72-k ... to program the timers"; TMR to VSS would DISABLE them, never).
    #     tPRECHG = KTMR x RTMR, tMAXCHG = 10 x KTMR x RTMR, KTMR 36/48/60 s/kohm (p.13, p.27). R26 = 69.8k -> fast
    #     charge 7.0 / 9.3 / 11.6 h (min/typ/max), pre-charge 0.70 / 0.93 / 1.16 h. Sized so a 1000 mAh cell at the
    #     minimum ICHG 180 mA (5.6 h CC + taper) finishes inside the MINIMUM timer; re-size when the cell is chosen.
    #   8 VSS and 17 thermal pad = GND (p.9).
    u6 = rgt0016c(B, "U6", "BQ24079RGT (proposed)"); at(u6, 41.2, 45.8)
    U6_NETS = {"1": "U6_TS", "2": "VBAT", "3": "VBAT", "4": "CHG_CE", "5": "VBUS", "6": "GND", "7": "PGOOD_STAT",
               "8": "GND", "9": "CHG_STAT", "10": "VSYS", "11": "VSYS", "12": "U6_ILIM", "13": "VBUS", "14": "U6_TMR",
               "15": "GND", "16": "U6_ISET", "17": "GND"}
    for pd in u6.Pads():
        if pd.GetNumber() in U6_NETS: pd.SetNet(B.net(U6_NETS[pd.GetNumber()]))
    assert all(pd.GetNumber() == "" or pd.GetNumber() in U6_NETS for pd in u6.Pads()), "U6 pin without a net"
    # U7 TLV75733PDBV: 1 IN, 2 GND, 3 EN, 4 NC, 5 OUT (SBVS322C Pin Functions p.3). EN tied to IN (always on).
    # r15: its 1 uF in / out capacitors (C19, C20) and U5's 22 uF + 0.1 uF (C21, C22) are placed (Remy 9d).
    u7 = at(fp("Package_TO_SOT_SMD", "SOT-23-5", "U7", "TLV75733PDBV (proposed)", 0, 0, 0,
               {"1": "VSYS", "2": "GND", "3": "VSYS", "5": "3V3"}), 48.6, 45.8)
    for f, x, y in ((u6, 44.0, 45.2), (u7, 50.7, 45.2)):          # references on F.Fab (no silk room)
        f.Reference().SetPosition(P(x, y)); f.Reference().SetLayer(pcbnew.F_Fab)
        f.Reference().SetTextSize(VECTOR2I(FromMM(0.5), FromMM(0.5))); f.Reference().SetTextThickness(FromMM(0.08))
    # PASSIVES (r15). Parts: Remy, research/pcb-rev-g-parts.md section 9 (9c-9e), DigiKey AU 4 Dec 2026; DigiKey part
    # numbers were not given in section 9, so the DigiKey field says so. 1 uF = Samsung CL10B105KO8VPNC 16 V X7R 0603
    # (0.72 uF worst case at 5 V); 22 uF = Samsung CL21A226MOCLRNC 16 V X5R 0805 (6.7 uF worst at 5 V, >= 4.7 uF);
    # 0.1 uF = Samsung CL05B104KO5NNWC 16 V X7R 0402. DC-bias: Samsung part pages, typical 25 C (Remy 9d, unconfirmed
    # 26). TOP side, around U6 / U7 (C15 / C16 / C14 moved from 0603 / 0402 to the 0805 / 0603 parts; SW1 moved to the
    # right to make room). Each entry: ref, value, footprint, rotation, centre x, y, nets, (mfr, mpn), datasheet.
    SAM = "https://product.samsungsem.com/mlcc/{}.do"
    C1U = ("Samsung Electro-Mechanics", "CL10B105KO8VPNC", SAM.format("CL10B105KO8VPN"))
    C22U = ("Samsung Electro-Mechanics", "CL21A226MOCLRNC", SAM.format("CL21A226MOCLRN"))
    C100N = ("Samsung Electro-Mechanics", "CL05B104KO5NNWC", SAM.format("CL05B104KO5NNW"))
    LIB = {"R0402": ("Resistor_SMD", "R_0402_1005Metric"), "C0402": ("Capacitor_SMD", "C_0402_1005Metric"),
           "C0603": ("Capacitor_SMD", "C_0603_1608Metric"), "R0603": ("Resistor_SMD", "R_0603_1608Metric"), "C0805": ("Capacitor_SMD", "C_0805_2012Metric")}
    def passive(ref, val, kind, rot, x, y, nets, part=None, bottom=False):
        lib, name = LIB[kind]
        f = fp(lib, name, ref, val, x, y, rot, nets)
        if bottom:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); f.SetPosition(P(x, y))
        f.Reference().SetLayer(pcbnew.B_Fab if bottom else pcbnew.F_Fab)
        f.Reference().SetTextSize(VECTOR2I(FromMM(0.4), FromMM(0.4)))
        f.Reference().SetTextThickness(FromMM(0.06)); f.Reference().SetPosition(P(x, y))
        if part:
            bom(f, part[0], part[1], "not in parts section 9 (Remy)", part[2])
        return f
    for ref, val, kind, rot, x, y, nets, part in [
            ("R17", f"{RILIM / 1000:.2f}k 1% RILIM", "R0402", 90, 45.9, 46.95, {"1": "U6_ILIM", "2": "GND"},
             ("YAGEO", "RC0402FR-075K62L", "")),
            ("R18", f"{RISET / 1000:.2f}k 1% RISET", "R0402", 90, 45.9, 48.95, {"1": "U6_ISET", "2": "GND"},
             ("YAGEO", "RC0402FR-074K42L", "")),
            ("C15", "22uF 16V X5R OUT", "C0805", 90, 47.52, 47.5, {"1": "VSYS", "2": "GND"}, C22U),
            ("C16", "22uF 16V X5R BAT", "C0805", 0, 42.9, 50.85, {"1": "VBAT", "2": "GND"}, C22U),
            ("C14", "1uF 16V X7R IN", "C0603", 0, 42.7, 52.75, {"1": "VBUS", "2": "GND"}, C1U),
            ("R26", "69.8k 1% TMR (TBC with cell)", "R0402", 90, 45.21, 50.92, {"1": "U6_TMR", "2": "GND"}, None),
            ("R24", "100k CHG pull-up", "R0402", 0, 42.1, 54.25, {"1": "CHG_STAT", "2": "3V3"}, None),
            ("R25", "100k PGOOD pull-up", "R0402", 0, 44.1, 54.25, {"1": "PGOOD_STAT", "2": "3V3"}, None),
            # U7 in / out (SBVS322C p.3: >= 1 uF each, > 0.47 uF effective)
            ("C19", "1uF 16V X7R U7 IN", "C0603", 0, 50.1, 50.2, {"1": "VSYS", "2": "GND"}, C1U),
            ("C20", "1uF 16V X7R U7 OUT", "C0603", 90, 53.58, 47.3, {"1": "3V3", "2": "GND"}, C1U),
            # U5 EN RC (Espressif Fig 9-1 p.41: R 10k, C 1 uF), right of U7; C12 now the same 1 uF part (Remy 9d)
            ("R15", "10k EN pull-up", "R0402", 0, 55.4, 46.2, {"1": "ESP_EN", "2": "3V3"}, None),
            ("C12", "1uF 16V X7R EN", "C0603", 0, 55.9, 47.75, {"1": "ESP_EN", "2": "GND"}, C1U),
            ]:
        passive(ref, val, kind, rot, x, y, nets, part)
    # SW1 (r14): IO14 to GND (was unnetted). Not EN: a hold must be readable by firmware; not IO0: holding it at
    # power-up would boot the ROM downloader and the unit would not monitor (Otto: avoid strapping pins).
    # r15: moved right (top, x 57.5..62.4, y 45.6..49.0) so C16 / C14 / R24 / R25 fit under U6.
    at(fp("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW1", "SETUP: press = restart, hold 5 s = Wi-Fi setup", 0, 0, 0,
          {"1": "BTN_SETUP", "2": "GND"}), 57.5, 45.6)
    # J6 Tag-Connect TC2030-IDC-NL, UART0 programming. Pad order is OURS (TC2030 has no fixed signal pinout): the
    # programming adapter must be wired to match (bench item). 1 3V3, 2 GND, 3 U0TXD, 4 U0RXD, 5 ESP_EN, 6 IO0_BOOT.
    at(fp("Connector", "Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical", "J6", "program: 1 3V3 2 GND 3 TX 4 RX 5 EN 6 IO0",
          0, 0, 0, {"1": "3V3", "2": "GND", "3": "U0TXD", "4": "U0RXD", "5": "ESP_EN", "6": "IO0_BOOT"}), 46.4, 51.2)
    # Sense dividers and the alarm pull-up (r14 nets; rev F roles where they still exist, rev-F/build.py:70-72):
    #   R6/R7 mains sense 5V_IN / 2 -> IO10 (rev F R6/R7 on IO39); R8/R10 battery VBAT / 2 -> IO9 (were rev F's IO21
    #   pull-down and LED resistor, both gone: R13 and Q3 replaced them), 100k each so the cell sees ~21 uA, not 210;
    #   R3 ALARM_IN pull-up to 3V3 (rev F R3 on IO32).
    for i, (ref, val, nets) in enumerate([("R6", "10k", {"1": "5V_IN", "2": "MAINS_SENSE"}),
                                          ("R7", "10k", {"1": "MAINS_SENSE", "2": "GND"}),
                                          ("R8", "100k", {"1": "VBAT", "2": "BATT_SENSE"}),
                                          ("R10", "100k", {"1": "BATT_SENSE", "2": "GND"}),
                                          ("R3", "10k", {"1": "ALARM_IN", "2": "3V3"})]):
        at(fp("Resistor_SMD", "R_0805_2012Metric", ref, val, 0, 0, 0, nets), 53.8 + (i % 3) * 3.8, 50.2 + (i // 3) * 2.2)   # r7: up 1.0 (R3/R10 pads were 0.425 from the edge)
    # TAMPER (r14, Otto item 5): footprints RESERVED in the free top-right area (top side, over U4: top copper only, no
    # vias here), all DNP (Steven has not decided). IO1 (U5 pin 39) is the nearest pin. SW2 footprint is a stand-in
    # (B3U, same as SW1) until the switch is chosen with the enclosure dimensions.
    for f in (fp("Button_Switch_SMD", "SW_SPST_B3U-1000P", "SW2", "TAMPER (DNP, part TBC)", 61.0, 20.2, 0,
                 {"1": "TAMPER", "2": "GND"}),
              fp("Resistor_SMD", "R_0402_1005Metric", "R16", "10k (DNP)", 65.2, 23.6, 0, {"1": "TAMPER", "2": "3V3"}),
              fp("Capacitor_SMD", "C_0402_1005Metric", "C13", "100nF (DNP)", 65.2, 22.0, 0, {"1": "TAMPER", "2": "GND"})):
        f.SetDNP(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
        f.Reference().SetLayer(pcbnew.F_Fab)                       # DNP: label on F.Fab, off the pads
    B.b.FindFootprintByReference("SW1").Reference().SetLayer(pcbnew.F_Fab)   # r14/r15: label on F.Fab
    # ---------- bottom: battery and bulk capacitance, low-voltage side only ----------
    # (BT1 Keystone 1050 holder, r4-r15, removed r16; its history is in build.py.bak-2026-12-04-otto-16.)
    # r16 (Steven 4 Dec 2026): BT1 and its holder REMOVED. The cell is a Tadiran TLI-1530A sealed pack (protection, 10k
    # NTC inside, keyed 3-pin lead) on J7. J7 = JST XH 3-pin, 2.5 mm pitch, side-entry SMT header S3B-XH-SM4-TB on the
    # BOTTOM, opening towards the board's bottom edge (+y), pads at the back. Footprint: KiCad 10 library
    # JST_XH_S3B-XH-SM4-TB_1x03-1MP_P2.50mm_Horizontal (descr cites https://www.jst-mfg.com/product/pdf/eng/eXH.pdf);
    # its land is NOT yet re-checked against JST's drawing (the PDF's text layer is not machine-readable here): UNCONFIRMED.
    # XH ratings (JST XH product page https://www.jst-mfg.com/product/detail_e.php?series=277, read 4 Dec 2026):
    # 3 A AC/DC with AWG #22, 250 V AC/DC, -25 to +85 C including temperature rise, wire AWG #30-#22. Keyed housing.
    # Pins: 1 BAT+ (VBAT), 2 BAT- (GND), 3 NTC (U6_TS; the NTC's other end on BAT- inside the pack). Mounting pads MP =
    # GND (no floating copper). Placed between the PS1_RTN column (x 23.4) and the GND column (x 38.9), above the PS1
    # loop runs (y 53.70 / 54.55); its narrow back clears the GND via at (24.6, 43.15). Height: unconfirmed (BT1 was 18.1).
    j7 = fp("Connector_JST", "JST_XH_S3B-XH-SM4-TB_1x03-1MP_P2.50mm_Horizontal", "J7",
            "battery pack: 1 BAT+ 2 BAT- 3 NTC", J7XY[0], J7XY[1], 0, {"1": "VBAT", "2": "GND", "3": "U6_TS", "MP": "GND"})
    j7.Flip(j7.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); j7.SetPosition(P(*J7XY))
    j7.Reference().SetLayer(pcbnew.B_Fab)
    bom(j7, "JST", "S3B-XH-SM4-TB", "not checked (Remy)", "https://www.jst-mfg.com/product/pdf/eng/eXH.pdf")
    placeholder(B, "C10", "MDM_VBAT bulk >=300uF (U9 2 A) else >=600uF + 33p/10p/100n/1u (V1.03 p.27)", *C10BOX,
                bottom=True)
    # ---------- r15: battery NTC, modem interface, modem supply, U5 decoupling (all BOTTOM) ----------
    # TH1 (r15, Tess r14 safety FAIL): a board NTC beside BT1's - tab. r16: the NTC is in the pack (J7.3), so TH1 is
    # NOT FITTED (DNP). Never fit it with a pack: in parallel with the pack's NTC it halves the TS resistance and shifts
    # both trip points, so charging would stop well below 50 C. Footprint kept beside J7 for a bare-cell fallback only.
    th1 = passive("TH1", "DNP (NTC in pack, J7.3)", "R0603", 0, 31.6, 40.0, {"1": "U6_TS", "2": "GND"}, bottom=True)
    th1.SetLibDescription("NTC thermistor on the KiCad R_0603 land, DNP: the pack carries the NTC (r16)")
    th1.SetDNP(True); th1.SetExcludedFromBOM(True); th1.SetExcludedFromPosFiles(True)
    # U8 SN74AXC4T774BQBR level shifter (Remy 9b pick, Otto r15 brief). TI SCES898C: pins Table 4-1 p.3 (BQB column),
    # land BQB0016A p.34 (4224640/B), built by axc4t774_bqb(). A port = 3V3 (S3), B port = MDM_1V8 (U4.15 VDD_1V8),
    # OE = GND (enabled, Table 7-1), DIR1/DIR2 = 3V3 (A->B: TX, DTR), DIR3/DIR4 = GND (B->A: RX, STATUS). Either supply
    # < 100 mV puts both ports in high-Z (p.1), so the S3 cannot back-feed a switched-off modem (pin abs max 2.0 V,
    # SIMCom V1.03 Table 41 p.56). Bypass 0.1 uF on each supply, "as close to the device as possible" (p.25 8.4.1):
    # C17 (VCCA), C18 (VCCB). Thermal pad: GND (TI does not state its potential; UNCONFIRMED, GND is the usual choice).
    u8 = axc4t774_bqb(B, "U8", "SN74AXC4T774BQBR", {
        "1": "3V3", "2": "3V3", "3": "UART1_TX_3V3", "4": "MDM_DTR_3V3", "5": "UART1_RX_3V3", "6": "MDM_STATUS_3V3",
        "7": "GND", "8": "GND", "9": "GND", "10": "GND", "11": "MDM_STATUS_1V8", "12": "MDM_TXD_1V8",
        "13": "MDM_DTR_1V8", "14": "MDM_RXD_1V8", "15": "MDM_1V8", "16": "3V3", "17": "GND"})
    u8.Flip(u8.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); u8.SetPosition(P(47.5, 38.4))
    bom(u8, "Texas Instruments", "SN74AXC4T774BQBR", "not in parts section 9 (Remy)",
        "https://www.ti.com/lit/ds/symlink/sn74axc4t774.pdf")
    u8.Reference().SetLayer(pcbnew.B_Fab)
    for ref, val, kind, rot, x, y, nets, part in [
            ("C17", "100nF 16V X7R VCCA", "C0402", 0, 46.8, 35.15, {"1": "3V3", "2": "GND"}, C100N),
            ("C18", "100nF 16V X7R VCCB", "C0402", 0, 46.8, 34.05, {"1": "MDM_1V8", "2": "GND"}, C100N),
            # U5 3V3: 22 uF + 0.1 uF (Espressif Fig 9-1 p.41), under U5 pins 1-2 (3V3 = pin 2 at 43.5, 27.7, top)
            ("C21", "22uF 16V X5R U5 3V3", "C0805", 90, 46.78, 30.4, {"1": "3V3", "2": "GND"}, C22U),
            ("C22", "100nF 16V X7R U5 3V3", "C0402", 90, 48.4, 29.6, {"1": "3V3", "2": "GND"}, C100N),
            # PWRKEY / RESET drivers (SIMCom V1.03 Fig 10 p.29, Fig 13 p.32): GPIO -> 4.7k -> base, 47k base-emitter
            ("R20", "4.7k PWRKEY base", "R0402", 0, 51.5, 40.95, {"1": "MDM_PWRKEY_CTL", "2": "Q5_B"},
             ("YAGEO", "RC0402FR-074K7L", "")),
            ("R21", "47k PWRKEY B-E", "R0402", 0, 51.5, 41.95, {"1": "Q5_B", "2": "GND"},
             ("Stackpole", "RMCF0402FT47K0", "")),
            ("R22", "4.7k RESET base", "R0402", 0, 55.3, 40.95, {"1": "MDM_RESET_CTL", "2": "Q6_B"},
             ("YAGEO", "RC0402FR-074K7L", "")),
            ("R23", "47k RESET B-E", "R0402", 0, 55.3, 41.95, {"1": "Q6_B", "2": "GND"},
             ("Stackpole", "RMCF0402FT47K0", "")),
            ("R27", "100k MDM_PWR_EN pull-up", "R0402", 0, 46.8, 41.5, {"1": "MDM_PWR_EN", "2": "3V3"}, None),
            # r16: U6 /CE pull-down (charging on by default). BOTTOM under U6 pin 4 (no room on top: J5 ends x 41.0),
            # in the free pocket between the GND column (x 38.9) and C11 / F2 (x >= 40.9), below the 5V_IN turn (y 42.6)
            ("R28", "100k CHG_CE pull-down", "R0402", 90, 40.0, 45.0, {"1": "CHG_CE", "2": "GND"}, None),
            ]:
        passive(ref, val, kind, rot, x, y, nets, part, bottom=True)
    # Q5 / Q6 onsemi MMBT3904LT1G, SOT-23 pins 1 B, 2 E, 3 C (datasheet Rev. 15 p.1, "SOT-23 (TO-236) CASE 318 STYLE 6")
    for ref, x, base, coll in (("Q5", 52.35, "Q5_B", "MDM_PWRKEY"), ("Q6", 56.1, "Q6_B", "MDM_RESET")):
        q = fp("Package_TO_SOT_SMD", "SOT-23", ref, "MMBT3904LT1G", x, 38.45, 90, {"1": base, "2": "GND", "3": coll})
        q.Flip(q.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); q.SetPosition(P(x, 38.45))
        q.Reference().SetLayer(pcbnew.B_Fab)
        bom(q, "onsemi", "MMBT3904LT1G", "not in parts section 9 (Remy)",
            "https://www.onsemi.com/pdf/datasheet/mmbt3904lt1-d.pdf")
    # U9 MODEM SUPPLY (r15 topology, Otto item 3): PLACEHOLDER, part TBC (Remy). Needs: VIN = VSYS 3.0..5.6 V (OUT =
    # VBAT - Q2 drop on battery; VO(REG) max 5.6 V, SLUS810N p.12), abs max >= 6 V; VOUT 3.8 V (SIMCom 3.4-4.2 V, typ
    # 3.8, Table 42 p.56); 2 A peak (p.26); EN pin = MDM_PWR_EN (p.27). A buck-boost, because on battery VIN falls below
    # 3.8 V. Watch: peaks drawn through the charger's BAT FET in supplement mode (VDO(BAT-OUT) 100 mV max at 1 A, short
    # circuit trip VO(SC2) 200 mV min after 250 us, p.12): above ~2 A from the cell the BQ24079 can cut OUT. The
    # MDM_VBAT bulk (C10) must carry the peaks; bench check in RELEASE.md.
    placeholder(B, "U9", "modem VBAT 3.8V >=2A pk buck-boost, EN=IO18 (TBC)", 47.0, 43.0, 10.8, 7.6, bottom=True)
    v_b, i_b, v_e, i_e = ps1_drop(route_ps1(B))
    ps2_budget(i_b, i_e)

    # ---------- outline, barrier, slots ----------
    # Outer outline with ONE barrier cut (Cora, register S13 option a, and S16 width, 4 Dec 2026): nominal 2.0 mm wide
    # (x 15.0..17.0, centred on cx, inside the 13..19 barrier), from a rounded router end at the top (topmost point
    # y CUT_TOP = 37.6, 0.34 mm under PS2's body edge 37.935, inside the barrier, no copper) straight down under U1
    # and PS1 and out through the bottom edge. It replaces the separate U1 slot and PS1 notch. The 240 V block
    # x 0..15.0 below y 37.6 stays joined to the board along its full 15.0 mm top edge.
    # FAB NOTE (Cora S16; the same text is put on the board, layer Cmts.User, from FAB_NOTES at the top of this file):
    #   "barrier slot: non-plated routed cut, finished 2.0 mm, min 1.8 mm, no copper or plating on the walls"
    # MANUFACTURE / ASSEMBLY: no panel tabs or mouse-bites on the 240 V block (x 0..15.0, y 37.6..55.5); keep the
    # router's end radius at the top of the cut; support the board in the box so this block is not left overhanging
    # (Tess to hand-flex check the first boards).
    r = CUT_W / 2
    pts = [(0, 0), (W, 0), (W, H), (cx + r, H), (cx + r, CUT_TOP + r)]
    for p1, p2 in zip(pts, pts[1:]):
        sg = pcbnew.PCB_SHAPE(B.b); sg.SetShape(pcbnew.SHAPE_T_SEGMENT); sg.SetStart(P(*p1)); sg.SetEnd(P(*p2))
        sg.SetLayer(pcbnew.Edge_Cuts); sg.SetWidth(FromMM(0.1)); B.b.Add(sg)
    arc = pcbnew.PCB_SHAPE(B.b); arc.SetShape(pcbnew.SHAPE_T_ARC)
    arc.SetArcGeometry(P(cx + r, CUT_TOP + r), P(cx, CUT_TOP), P(cx - r, CUT_TOP + r))
    arc.SetLayer(pcbnew.Edge_Cuts); arc.SetWidth(FromMM(0.1)); B.b.Add(arc)
    pts = [(cx - r, CUT_TOP + r), (cx - r, H), (0, H), (0, 0)]
    for p1, p2 in zip(pts, pts[1:]):
        sg = pcbnew.PCB_SHAPE(B.b); sg.SetShape(pcbnew.SHAPE_T_SEGMENT); sg.SetStart(P(*p1)); sg.SetEnd(P(*p2))
        sg.SetLayer(pcbnew.Edge_Cuts); sg.SetWidth(FromMM(0.1)); B.b.Add(sg)
    B.keepout(BX1, 0, BX2, H, "barrier")
    B.text("240 V", 2.2, 51.2, 1.0, pcbnew.F_SilkS, bold=True, angle=90)      # r6: free strip left of PS1
    for k, line in enumerate(FAB_NOTES):                             # fab notes, below the board outline
        t = B.text(line, 0.0, H + 2.5 + 1.6 * k, 1.0, pcbnew.Cmts_User)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    B.text("LV", 65.6, 47.4, 1.0, pcbnew.F_SilkS, bold=True)                  # r15: SW1 took its old place
    B.text("OSCAR-4G rev G  PLACEMENT ONLY", 24.5, 27.0, 0.9, pcbnew.B_SilkS, angle=90)   # r15: over BT1 (U8/Q5 took y 39)
    B.b.Save(PCB)
    print("saved", PCB)
    if "--pinmap" in sys.argv:                                     # the DESIGN.md table, printed from S3_PINS
        print("| Module pin | GPIO | Net | Function |\n|---|---|---|---|")
        for n, g, net, fn in sorted(S3_PINS, key=lambda r: r[0]):
            print(f"| {n} | {g} | `{net}` | {fn} |")
        print("Unused: " + S3_UNUSED)
    # Custom DRC rules (see DRU above). Written here so the rules stay reproducible from build.py.
    with open(os.path.join(HERE, "rev-g.kicad_dru"), "w", encoding="utf-8", newline="") as fh:
        fh.write(DRU)
    print("saved rev-g.kicad_dru")


if __name__ == "__main__":
    build()

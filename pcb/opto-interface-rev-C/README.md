# Oscar-4G opto board, rev C

Same job as rev B: powers the 4G board, reads the alarm's interconnect, does the remote test, all over one RJ45 lead.
Still a **test board** (bench, own sites, demos), hand-soldered, built big. Not for customers' homes.

![top](finished-top.png)

**Rev C (24 Nov 2026), changed from rev B:**

| Change | Rev B | Rev C | Why |
|---|---|---|---|
| Fuse holder | Two open Littelfuse clips | **Schurter OGN 0031.8201** + clear cover **0853.0551** | No exposed Active |
| D2 | 1N5820 diode (0.4 V drop at 2 A) | **Ideal diode:** U3 LTC4412 + Q4 DMG2305UX P-FET (~0.1 V drop) | Full voltage to the modem, still blocks USB back-feed |
| Remote test | $27 isolated RECOM REM1 (PS1) + Q3/R4 | **PS3 Mean Well IRM-02-5** (5 V, referenced to N) switched by **U2 AQY212EH** photoMOS (5 kV), R10 470R | About a third of the cost, easy to buy |
| Board | 100 × 74 mm | **100 × 100 mm** | Room for PS3. Still JLC's cheapest size |
| Name | "MR SPARKY OSCAR-4G" | **"OSCAR-4G OPTO rev C"** | Product name only |

**The one trade-off:** the remote test now needs mains on, because PS3 runs off 240 V. Rev B's RECOM ran from the
4G board's battery, so it could test during a blackout. Alarm detection and mains-loss reporting don't change and
still work in a blackout.

**Firmware:** no changes. IO21 HIGH = remote test on (same as rev B), IO32 alarm, IO39 mains sense,
`MAINS_SENSE_FITTED = true`, `MAINS_ON_MV = 1500`.

## Checks done on this layout

- Fully routed: 0 unconnected, 0 clearance errors (KiCad DRC). The only warnings are cosmetic: the two opto
  outlines are printed across the slot (as on rev B) and two reference labels touch.
- **Isolation: 6.02 mm PASS** (`check_isolation.py`, needs ≥ 6 mm), the closest point being across the opto's own pins.
- Pin assignments for U3, Q4 and PS3 taken from KiCad's own symbol library (LTC4412: 1 VIN, 2 GND, 3 CTL,
  4 STAT, 5 GATE, 6 SENSE; DMG2305UX: 1 G, 2 S, 3 D; IRM-02: 1 AC/N, 2 AC/L, 3 −Vo, 4 +Vo).
- **Not yet proven on a real board:** the AQY212EH output driving your alarms' interconnect (it should behave
  like rev B's RECOM: 5 V through D3 and 220 Ω), and the fuse holder's fit. Prove remote test on rev B first.

## Parts per board

| Ref | Part | Element14 | Notes |
|---|---|---|---|
| PS2 | Mean Well IRM-10-5 | 2815498 (Mouser 709-IRM10-5 is cheaper) | Fits one way |
| PS3 | **Mean Well IRM-02-5** | 2815481 | Remote-test supply, all on the 240 V side |
| U1 | 4N25 | 1612453 | Dot to the square pad |
| U2 | **Panasonic AQY212EH** photoMOS | 3588727 | Dot to the square pad (low-voltage side) |
| U3 | **LTC4412IS6** (SOT-23-6, SMD) | 402605101 | Pin 1 dot to the marked corner |
| Q4 | **DMG2305UX-7** P-FET (SOT-23, SMD) | 2543533 | |
| Q1 Q2 | BC548 | 2453793 | Flat face as printed |
| R1 R3 R6 R7 R8 R9 | 10k | 9341110 | |
| R2 R5 | 220R | 9341528 | |
| R10 | **470R** | 9341943 | U2 LED, ~4.5 mA from IO21 |
| D1 | 1N4004 | 2335181 | Band to K |
| D3 | 1N5819 | 1336533 | Band to K |
| C1 | 100n ceramic | 2860097 | |
| C2 | 10u 16 V | 9451056 | Now on 5V_IN, beside U3 |
| C3 | 470u 10 V | 2217559 | |
| F1 | **Schurter 0031.8201** holder + **0853.0551** cover + 1 A T 5×20 fuse | 1162740, 1176774, 1271682 | |
| J1 | 3-way 5.08 mm terminal | 3041530 | |
| J3 | Amphenol 54602-908LF RJ45 | (Mouser 649-54602-908LF) | Or a cut Cat6 lead into J4 |
| – | Nylon M3 standoffs + screws | | 8 holes |

Gone from rev B: PS1 (RECOM), Q3 (BC337), R4 (1k), D2.

**The two SMD parts (U3, Q4)** are SOT-23 size: fine with a fine tip, flux and tweezers. Do them first, while the
board is flat.

## To order

Upload **`oscar-4g-opto-rev-C-gerbers.zip`** to JLCPCB. It should read **100 × 100 mm**, 2 layers.
The same settings as rev B: confirm the slot, remove the order number, bare boards only.

## Rebuilding after a change

```
python build.py place
java -jar freerouting.jar --gui.enabled=false -de opto-interface.dsn -do opto-interface.ses --router.autorouter.max_passes=30
python build.py import
kicad-cli pcb drc opto-interface.kicad_pcb
python check_isolation.py
```

Run `python` and `kicad-cli` from KiCad 10, `java` from Temurin 25. Freerouting needs `--gui.enabled=false` or
it sits waiting for a window (cost 15 minutes on 24 Nov 2026).

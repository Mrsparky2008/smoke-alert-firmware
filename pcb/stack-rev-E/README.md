# Oscar-4G set, rev E (two levels)

The off-the-shelf 4G board (T-A7670) is used as it is. Two boards of our own:

```
TOP LEVEL      [ OPTO BOARD 35 x 99 ]  [ 4G board 33 x 110.5, battery up ]   (2 mm apart)
                        |  25 mm nylon M3 standoffs through every top-level hole
BOTTOM LEVEL   [ POWER BOARD 70 x 110.5: IRM-10-5 under the opto board, IRM-02-5 under the 4G board ]
```

Footprint **70 x 110.5 mm, about 48 mm tall** without feet (the 18650 holder height is assumed at 20 mm).
Rev D was 84 x 120 mm and about 51 mm.

![opto](opto-top.png) ![power](power-top.png)

## Why it's laid out like this

- **Everything the installer touches is on top:** the field terminal J1 (I N A) and the fuse are on the opto
  board. The power board is never touched after assembly.
- **The power board is just the two supplies.** The fused Active, N and the remote-test supply go up to the
  opto board's J2 on three 0.75 mm² 240 V double-insulated wires, soldered at the bottom (W1–W3) and screwed in
  at the top. 5 V and GND go up the same way to J3 (W4, W5).
- **The 4G board connects by a 6-way jumper lead** from J4 to its own header pins:
  `J4-1 VBUS -> PX16`, `J4-2 GND -> PX15`, `J4-3 3V3 -> PX3`, `J4-4 IO21 -> PX6`, `J4-5 IO39 -> PX11`,
  `J4-6 IO32 -> PY14`. Solder its headers **pins up on the battery side** so the lead plugs in from above.
  Mounted flipped, its PX row is the one next to the opto board.
- **The tall IRM-10 (about 21.5 mm) is under the opto board**, which has only solder joints underneath. The IRM-02
  (15 mm) is under the 4G board, whose modules hang about 3.5 mm below it.

## Circuit

Rev C/D's, unchanged (rev D's mains sense on 5V_IN before the ideal diode). Firmware: no change
(IO32 alarm, IO39 mains sense, IO21 HIGH = remote test, `MAINS_ON_MV = 1500`).

## Checks done

| | Opto board | Power board |
|---|---|---|
| Routing | complete, 0 unconnected | complete, 0 unconnected |
| DRC | clean (only: opto outlines printed over the slot, as on rev B/C/D) | clean |
| Isolation (`check_isolation.py`, needs ≥ 6 mm) | **6.02 mm PASS** (across U2's own pins) | **> 20 mm PASS** |

## Parts per set

As rev C (`../opto-interface-rev-C/README.md`) minus J3 (RJ45), with these changes:

| Ref | Part | Notes |
|---|---|---|
| J2 | 3-way 5.08 mm terminal (same as J1, Element14 3041530) | 240 V link from the power board |
| J3 | 2-way 5.08 mm terminal | 5 V from the power board |
| J4 | 1×6 male header 2.54 mm | plus a 6-way female–female jumper lead, ~10 cm |
| W1–W3 | 0.75 mm² 240 V double-insulated (or sleeved) wire, ~10 cm each | brown A (fused), blue N, white TEST |
| W4–W5 | 0.5 mm² wire, ~10 cm each | red 5V, black GND |
| R3 R6 R7 R8 R10 | same values, mounted standing up (2.54 mm pitch) | |
| – | 8 nylon M3 standoffs 25 mm + 8 short ones for feet | |

## To order

Upload `oscar-4g-rev-E-opto-gerbers.zip` (35 x 99 mm, JLC's cheapest size band) and
`oscar-4g-rev-E-power-gerbers.zip` (70.13 x 110.54 mm, just over 100 mm) to JLCPCB as two designs.
Confirm the slot on the opto board.

**Before ordering:** check the 4G board's hole pattern with calipers (the drawing is V1.x, yours is an R2), and
measure the IRM-10's height. The 25 mm standoffs assume about 21.5 mm.

## Rebuilding

```
python build_opto.py place  ; java -jar freerouting.jar --gui.enabled=false -de opto.dsn  -do opto.ses  --router.autorouter.max_passes=30 ; python build_opto.py import
python build_power.py place ; java -jar freerouting.jar --gui.enabled=false -de power.dsn -do power.ses --router.autorouter.max_passes=30 ; python build_power.py import
python check_isolation.py opto.kicad_pcb ; python check_isolation.py power.kicad_pcb
```

# Oscar-4G rev F (one board, 4G board on top)

One board of our own. All the 240 V is on it. The off-the-shelf 4G board (T-A7670) plugs straight on top,
battery up, through its own header pins. No wires anywhere, and no 240 V between boards.

**83.6 x 110.5 mm, about 34 mm tall** without feet (18650 holder assumed 20 mm).

![top](rev-f-top.png)

## Layout

- **Left column: 240 V.** Nothing sits above it, so the fuse can be changed with the 4G board in place and the
  IRM-10 (21.5 mm) stands beside the 4G board instead of under it.
- **J1, the field connection, is an upright pluggable header along the short edge, bottom-left corner**
  (Phoenix MSTBVA 2,5/3-G-5,08), reading I, N, A left to right, with the fuse right beside it.
  The field tail comes in through a **compression gland high in the short end wall**, above the connector, and the
  cores drop straight down into a **straight-entry push-in plug** (5.08 mm, wires enter from the top, pushers on
  top). Everything is terminated, released and the fuse changed from above with the lid off, nothing taken out.
  - Tail: **0.5 m of 3-core flex with no green/yellow core** (brown A, blue N, black or grey I), ferrules on the
    plug end. Joined to the alarm wiring at the far end with push-in or lever connectors. Need it longer? Unplug,
    loosen the gland and fit a longer tail.
  - The gland grips the sheath, so a pull on the tail never reaches the header. Nothing live is in the wall.
- **Right column: low voltage only, under the 4G board.** Two 16-way sockets (8.5 mm) take the 4G board's own
  headers, soldered **pins down** with the board flipped (battery up). 11 mm nylon standoffs through its four holes.
  Pins used: PX3 3V3, PX4/PX15 GND, PX6 IO21, PX11 IO39, PX16 VBUS, PY14 IO32. The rest are there to hold it square.
- **Top-left strip: low voltage.** The IRM-10's 5 V out, ideal diode U3 + Q4, C2, C3.
- **Barrier:** 6 mm copper keep-out, L-shaped (across the left column, then down between the columns). U1 and U2
  straddle it over a milled slot.

## Circuit

Rev C/D/E's, unchanged. Firmware: no change (IO32 alarm, IO39 mains sense, IO21 HIGH = remote test,
`MAINS_ON_MV = 1500`).

## Checks done

- Routing: complete, 0 unconnected. The fused Active to the IRM-02 is hand-routed on the back (`AC_LF_PATH`).
- DRC: no errors. Warnings only: silk clipped by the slot, a label on C2, and the 4G board's corner holes touching
  the socket outlines (its own geometry; a 5.5 mm nylon hex clears).
- Isolation: **6.02 mm PASS** (`check_isolation.py rev-f.kicad_pcb`, needs ≥ 6 mm).

## Parts

As rev C (`../opto-interface-rev-C/README.md`) minus J3 (RJ45), plus:

| Ref | Part |
|---|---|
| J1 | Phoenix MSTBVA 2,5/3-G-5,08 upright header + a matching 3-way push-in plug (replaces the screw terminal) |
| – | Nylon compression gland (M16 or M20 to suit the flex), IP68 |
| – | 0.5 m 3-core flex 0.75 mm², no earth core, ferrules on the board end |
| J2, J3 | 1×16 female socket 2.54 mm, 8.5 mm tall |
| – | 4 nylon M3 standoffs 11 mm (board to 4G board) + feet |

## To order

Upload `oscar-4g-rev-F-gerbers.zip` to JLCPCB: 83.63 x 110.54 mm, 2 layers, confirm the slot.

**Before ordering:** caliper the 4G board's holes and header rows (drawing is V1.x, yours is R2), and prove the
remote test on rev B.

## Rebuilding

```
python build.py place
java -jar freerouting.jar --gui.enabled=false -de rev-f.dsn -do rev-f.ses --router.autorouter.max_passes=30
python build.py import
python check_isolation.py rev-f.kicad_pcb
```

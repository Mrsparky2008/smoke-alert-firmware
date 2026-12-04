# Oscar-4G opto board, rev B

The mains-box board for the Smoke Alert trial units (DESIGN.md section 8e). It powers the 4G board,
reads the alarm's interconnect, and does the remote test, all through one RJ45 lead.
It is for the bench, Steven's own sites and demo units, **not customers' homes**.

![top](finished-top.png)

**Rev B (15 Nov 2026), changed from rev A:**
- The milled slot is now only under the opto (y 7–20 mm). Rev A's full-length slot left the board joined by two 5 mm bridges, so it could flex along the slot and stress the opto and Mean Well joints. The 6 mm copper keep-out still runs the full height, and the isolation check still reads 6.02 mm.
- Four more mounting holes (8 in all): one in the middle of the barrier, one each side of the Mean Well, one on the right edge.
- Silkscreen labelled for the product name **Oscar-4G**: "240V AC IN" over the terminal, the fuse rating (F1 1A T 250V, along the fuse's outer edge), "TO 4G BOARD (CAT6 T568A)" under the jack, "J4 = J3 PINS  T568A" along the header, with each J4 pin labelled with its signal and T568A wire colour (1 VBUS WH/GN … 8 IO21 BR); the old two-line legend under J3 is gone, "CLASS II - NO EARTH" (under the supply, a note for whoever builds it), a white **S/N** patch to write the serial on or stick a label over, and the name and date on the back.
- Rev A's files are kept in `rev-A/`. Don't order them.

**Plan after rev B (15 Nov 2026):** rev B is a test board, built big on purpose so fixes can be bodged on. Once the circuit is proven, the production version is a small machine-assembled (SMD) board, about 60 × 42 mm, made to fit an **HPM405 "Giant" rectangular junction box** (89 × 68 × 44 mm, no connectors), so it can go into a roof space through a downlight hole.

## To order

1. Go to jlcpcb.com → **Order now** → upload **`oscar-4g-opto-rev-B-gerbers.zip`**.
2. The size should read **100 × 74 mm**, 2 layers.
3. Settings to change:
   - **PCB qty:** 10
   - **Colour:** your choice. Black or blue looks the most "product".
   - **Remove order number:** "Specify a location" or "Remove". Otherwise JLC prints a code on the board.
   - Leave everything else at the default (1.6 mm, HASL, 1 oz).
4. **The slot:** JLC sees the milled slot in the outline file and cuts it. If it asks about "slots", confirm yes. Check the slot shows in the preview, running down the middle.
5. Bare boards only: don't tick PCB assembly.

## Parts per board

| Ref | Part | Qty | Notes / where |
|---|---|---|---|
| PS2 | **Mean Well IRM-10-5** (5 V 2 A, PCB mount) | 1 | Element14, Mouser, Digikey |
| PS1 | **RECOM REM1-3.305S** (3.3 V to 5 V, reinforced isolation) | 1 | Element14, Mouser, Digikey. Pins 3–5 are absent, but the gap is centred so it CAN go in backwards: pin 1 (marked on the part) to the square pad, on the low-voltage side |
| U1 | 4N25 opto | 1 | Jaycar ZD1928. Pin 1 dot to the I/N side |
| Q1, Q2 | BC548 | 2 | Jaycar ZT2154. Flat face as printed |
| Q3 | BC337 | 1 | Flat face as printed |
| R1, R3, R6, R7, R8, R9 | 10 kΩ ¼ W | 6 | Jaycar RR0596 |
| R2, R5 | 220 Ω ¼ W | 2 | Jaycar RR0556 |
| R4 | 1 kΩ ¼ W | 1 | |
| D1 | 1N4004 | 1 | Jaycar ZR1004. Band to the K mark |
| D2 | **1N5820** Schottky 3 A 20 V (Element14 2547234) | 1 | Band to the K mark. Same DO-201AD footprint as the 1N5822; lower drop |
| D3 | 1N5819 | 1 | Band to the K mark |
| C1 | 100 nF ceramic, 5 mm pitch | 1 | |
| C2 | 10 µF 16 V electrolytic, 5 mm dia, 2 mm pitch | 1 | + to the + mark |
| C3 | 470 µF 10 V+ electrolytic, 8 mm dia, 3.5 mm pitch | 1 | + to the + mark |
| F1 | **1 A slow-blow 5×20 fuse with axial leads**, Multicomp Pro MP005709 (Element14 3549049) | 1 | Solder one lead into a hole of the top pair and the other into a hole of the bottom pair (never both into one pair: that bypasses the fuse), body held 3–4 mm off the board, then clear heatshrink over the whole fuse. **Don't buy Littelfuse 01110501Z:** that 111/501 clip has its legs *across* the fuse; this footprint is the *inline* 111 (legs along the fuse at 0/5/15/20 mm). Next board: Schurter OGN 0031.8201 + cover 0853.0571 (22.5 mm pins, no exposed metal). |
| J1 | 3-way screw terminal, 5.08 mm pitch | 1 | Jaycar or Element14 |
| J3 | RJ45 PCB jack, **unshielded, no magnetics**, Amphenol 54602-908 pattern | 1 | Element14/Digikey. A "MagJack" with built-in transformers will **not** work |
| J4 | Optional: solder a cut Cat6 lead here instead of fitting J3 | – | Same pin order as J3 |
| – | **Nylon** M3 standoffs + nylon screws | 8 | Nylon, not brass: three of the holes sit on or beside the 240 V side |

**D2: fit a 1N5820 diode, not a wire link (decided 24 Nov 2026).**
- It stops USB on the 4G board (or the 4G board itself) back-feeding the Mean Well.
- It drops about 0.4 V at the modem's 2 A transmit peaks, leaving the 4G board on about 4.6 V. The 1N5822 dropped ~0.5 V; the 20 V-rated 1N5820 drops less.
- If the modem resets during sends, D2 is the first suspect. Rev C replaces it with an ideal diode (~0.1 V drop).

## Known issue (rev B)

PS1's pins sit along one face of the RECOM body, not down its middle. The footprint drew the outline centred on the pins, so the body overhangs one side and fouls R9. Found on the first build, 2 Dec 2026, and worked around by hand. Any later board using a SIP part must draw the outline from the datasheet's body drawing, pins offset to one face, and keep neighbours clear of the side the body overhangs. Rev F does not use the RECOM (the remote test is the AQY212EH PhotoMOS), so it is not affected.

## Wiring

| Terminal | Goes to |
|---|---|
| J1 **A** | Active from the smoke alarm circuit (via the box's isolator if fitted) |
| J1 **N** | Neutral from the same circuit, the alarm's N |
| J1 **I** | The alarm's interconnect (I) |
| E | **Not on this board.** The supply has no earth pin (Class II). Terminate E in the box as usual. |
| J3 | RJ45 lead to the 4G board box |

**RJ45 / Cat6 pins, wired T568A (the Australian standard; printed beside J4):**

| Pin | T568A colour | Signal |
|---|---|---|
| 1 | white/green | 5 V → 4G board VBUS |
| 2 | green | 5 V → 4G board VBUS |
| 3 | white/orange | GND |
| 4 | blue | Alarm → IO32 |
| 5 | white/blue | 3V3 ← 4G board (powers the pull-up and the remote test) |
| 6 | orange | GND |
| 7 | white/brown | Mains sense → IO39 |
| 8 | brown | IO21 → remote test |

The signal is set by the **pin**, so any straight-through patch lead works on J3, A or B. The colours only matter when soldering a cut lead into J4 (and the 4G box end): crimp or wire both ends T568A. A shop-bought lead may be T568B, where pins 1/2 are white-orange/orange and 3/6 white-green/green, so check the colours at the plug before cutting one.

## Checks before mains

1. **Insulation test:** with nothing on the RJ45, and A, N and I joined, megger to the RJ45 pins joined together. **≥ 1 MΩ at 500 V.**
2. **No path:** continuity from N to every RJ45 pin should read open.
3. **5 V:** power up with nothing on the RJ45. Pins 1/2 to 3 should read about 4.6–5.0 V (D2 drops a little).
4. Then the DESIGN.md 8e per-unit checks: TEST press → IO32 low, `ALARMTEST` sounds the alarm, mains off → "mains lost".

## Firmware

- **No pin changes:** IO32 (alarm), IO39 (mains sense) and IO21 (remote test, HIGH = on) are as before.
- **`MAINS_ON_MV`:** set to 1500 for this board's divider.
- **When the board is fitted:** set `MAINS_SENSE_FITTED = true`.

## Files

| File | What |
|---|---|
| `build.py` | Builds the board from scratch. `place` puts the parts down; `import` reads the routed tracks back in. Everything about the circuit is written at the top of it. |
| `check_isolation.py` | Measures the closest 240 V-side to low-voltage copper. **Must say PASS (≥ 6 mm).** Rev A and B: 6.02 mm, across the 4N25's own pins. |
| `opto-interface.kicad_pcb` | The board. Opens in KiCad 10. |
| `oscar-4g-opto-rev-B-gerbers.zip` | **What you upload to JLC.** |
| `routed-top.png`, `routed-bottom.png`, `assembly-top.pdf` | Pictures, and a print to build from |

**Rebuilding after a change:**

```
python build.py place
java -jar freerouting.jar -de opto-interface.dsn -do opto-interface.ses -mp 30
python build.py import
kicad-cli pcb drc ...
python check_isolation.py
```

Run `python` and `kicad-cli` from KiCad 10, and `java` from Temurin 25.

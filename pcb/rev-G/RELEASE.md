# Rev G release gate (fab release and lab pack)

Cora, compliance/register.md S18(4); written by mason, 4 Dec 2026 (round 7). Owner of the gate: Tess.
Run on the COMPLETED netlist (schematic-driven board), never on the placement drawing. Every step must pass;
record the outputs (date, board file, results) in Tess's test log.

KiCad 10: `K="C:/Users/ssuka/AppData/Local/Programs/KiCad/10.0/bin"`, run from `pcb/rev-G`.

1. Every pin has a net. NC pins carry the schematic's no-connect net (`unconnected-*`); no copper pad without a
   net (unplated mechanical NPTH holes excepted). Checked by step 3 (`--release`).
2. DRC, all track errors reported (a plain run stops at the first error per track):
   `"$K/kicad-cli.exe" pcb drc --all-track-errors --exit-code-violations -o drc-release.txt rev-g.kicad_pcb`
   Zero errors, or every remaining one listed with a written reason accepted by Cora. The custom rules in
   `rev-g.kicad_dru` (written by build.py) must be present beside the board: barrier MainsSide-to-LV clearance
   3.0 / creepage 8.0, L-N and L-I clearance 2.4 / creepage 2.5. KiCad reports only the worst creepage pair per
   net pair, so step 3 is the authority for the barrier. Once the schematic exists, add `--schematic-parity`.
3. Barrier creepage, release mode:
   `"$K/python.exe" check_creepage.py rev-g.kicad_pcb --release` -> exit code 0, RESULT: PASS. This covers:
   pads with no net (FAIL), every mains-to-LV pad pair on each side (drawn outline and the cut at its 1.8 mm
   minimum), floating-copper bridges, and paths over any board edge. Mains nets come from netclass MainsSide;
   with --release the script FAILS if that class is missing or disagrees with rev-F/common.py HV.
4. Placement: `"$K/python.exe" check_place.py rev-g.kicad_pcb` -> exit code 0 (0 problems).
5. Straight-line isolation: from `pcb/rev-F`: `"$K/python.exe" check_isolation.py ../rev-G/rev-g.kicad_pcb` -> PASS
   (>= 6.0 mm).
6. Fab notes on the board (layer Cmts.User, from `FAB_NOTES` in build.py) and in the order: barrier slot
   non-plated routed cut, finished 2.0 mm, min 1.8 mm, no copper or plating on the walls; no panel tabs or
   mouse-bites on the 240 V block; keep the router end radius.
7. Cora signs off the figures before anything goes to the fab or the lab. Steven places the order.

## Bench items (first boards, before fab release of the production run)

- **Q3 turn-on current (PS1 inrush):** Mean Well does not publish it (MDS01-N spec 2024-08-12 and test report;
  Remy, research/pcb-rev-g-parts.md section 7a). Put a 0.1 ohm shunt in PS1_RTN (between PS1.2 and Q3 drain), scope it
  across a remote test with the real 5V_IN source and the real interconnect load; record peak and duration. Check
  against Q3 Si2302CDS (10 A pulsed, 2.6 A steady, Vishay doc 68645 p.1) and F2 (500 mA slow-blow, its I2t curve).
- **Remote-test timing:** the "sounded after N s" figure in the ALARMTEST reply now includes PS1's cold start
  (DESIGN.md 8c). Measure it.
- **PS1 run time:** PS1 runs for the whole ALARMTEST hold: 3 s by default, up to 30 s (`ALARMTEST <s>`,
  SmokeAlert.ino:26, `TEST_PRESS_MAX_MS` :92). Every bench item below that runs a test uses `ALARMTEST 30`.
- **PS1 output and the voltage on I (mason r13, Otto item 4):** during `ALARMTEST 30`, measure TEST_V (PS1.7) to N,
  I to N, and PS1's input current (the PS1_RTN shunt above), three ways: (a) no alarm, R9 10k the only load
  (about 0.5 mA, below the MDS01L-05N 20 mA minimum: its +/-10 % load regulation holds only from 10 % to 100 % load,
  spec 2024-08-12 p.3 note 4; no-load running itself is allowed, the no-load input current is specified, p.2);
  (b) an Emerald alarm on I/N; (c) a Brooks alarm on I/N. Record whether each alarm sounds and the ALARMTEST reply.
  Decision rule for R9 (mason): keep 10k unless (a) to (c) show I above 9 V (the highest level measured on a real
  interconnect, Brooks, DESIGN.md 8b) or an alarm that does not sound reliably. Lowering R9 to guarantee 20 mA means
  about 250 R: 100 mW in R9 (a 1206 / 0.25 W part), about 25 mA more PS1 input and PS2 load in every test, and it
  does nothing for triggering; so it is only worth it if the unloaded voltage is a problem.
- **EMC pre-scan with a test running (condition for the far-away PS1 filter):** conducted emissions on the mains
  leads and a radiated sniff, with `ALARMTEST 30` running (PS1 switching, about 30 kHz, MDS01-N spec p.3) and idle
  for comparison. Mean Well puts C1 / LDM at PS1's input (spec p.4); on rev G, L1 is about 23 mm of track from
  PS1.1, and PS1_VIN runs beside its GND return the whole way (build.py route_ps1). If the scan shows PS1's
  harmonics, move L1 / C11 nearer PS1 (needs room by PS1) and re-scan. The Y-cap across the barrier stays out unless
  this scan needs it (Cora S11).
- **PS2 load and 5V_IN in a test (mason r13, Otto item 3):** with a flat cell (charger at its input limit), the modem
  registered and sending the ALARMTEST reply, run `ALARMTEST 30`: scope 5V_IN at PS2.16 (no IRM hiccup: overload
  protection trips at 105-260 % of 600 mA, IRM-03-SPEC p.2) and measure the total 5V_IN current, which must stay
  <= 600 mA (<= 360 mA if the box can reach 85 C: derating curve p.3, 100 % to 70 C, 60 % at 85 C). Also measure
  5V_IN at PS2.16 hot (IRM tempco is specified only for 0-50 C, p.2).
- **PS1 input voltage:** measure PS1.1 to PS1.2 during `ALARMTEST 30` with the PS2 load above: must stay >= 4.5 V
  (MDS01-N p.3). Calc (build.py ps1_drop, r14: routed copper 114.2 mm, +20 % on F2 and Q3, PS1 as constant power):
  4.588 V at 270 mA for the fault bound (MDS01L-05N full load, only with R5 and D3 shorted and I shorted to N),
  4.785 V at 56 mA for the R5-limited estimate.
- **PS2 total in a test (r14 calc, build.py ps2_budget):** charger at its max input limit (RILIM 4.99k: 348 mA) +
  PS1: 620 mA at the fault bound (OVER 600 by 3 %), 406 mA at the estimate. RILIM 5.62k would make it 581 mA at the
  fault bound (decision with Otto / Steven). Measure the real total with the item above.
- **Tag-Connect vs L1 (r14, Tess r13):** J6's NPTH peg hole is 1.09 mm from L1.2's pad (courtyards 0.22 mm apart;
  L1 is 4.0 mm tall on the bottom). On the first board, seat the TC2030-IDC-NL cable in J6 and check its legs clear
  L1's body and pads with no rocking; if not, move L1 / J6 before the production run.
- **Programming adapter (r14):** J6 pad order is ours (1 3V3, 2 GND, 3 U0TXD, 4 U0RXD, 5 ESP_EN, 6 IO0_BOOT;
  build.py J6). Wire the TC2030 adapter to match and ring it out before connecting a board.

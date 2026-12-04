# Mr Sparky Smoke Alert 4G — design and roadmap

Status: draft, 5 Nov 2026. Decisions agreed with Steven are marked **Decided**; everything else is open.

## 1. What it is

A sealed unit installed by a licensed electrician next to a hardwired smoke alarm. When the alarm sounds, the unit reports it over 4G data to AWS. AWS sends the texts and calls from one central Twilio number. Customers manage their unit in the Mr Sparky portal.

## 2. Build stages

| Stage | Hardware | Purpose |
|---|---|---|
| Bench / trial (now) | LILYGO T-A7670SA R2 + Clipsal/PSA isolation relay + 5V plug pack + 18650 | Prove the hardware, the portal and the reporting. **Never sold or certified.** |
| Production | Custom Mr Sparky PCB, pre-certified parts only | The product. Quote requested from EMC Technologies on 3 Nov 2026 |

Fallback if the certification numbers don't stack up: wait until sales justify it. Selling any unit needs RCM compliance first, including a LILYGO-based one.

**Never name LILYGO** in anything sent outside the business.

## 3. Hardware

### Bench unit (decided)
- Alarm input: **own opto board (section 8b)**, 4N25 pin 5 → GPIO32 with a 10k pull-up to 3V3, pin 4 → GND. LOW = alarm. This is the input being developed for approval; the PSA relay was only the early proof of concept.
- 5V sense: VBUS → 10k → GPIO39 → 20k → GND. Detects mains loss.
- Battery: on-board divider on GPIO35.
- Test output (remote test): optocoupler across the Emerald controller's TEST button, on GPIO21. **Required**, because the isolation relay can't trigger the alarm. Bench build (7 Nov 2026) uses the spare 4N25: GPIO21 → 220Ω → pin 1, pin 2 → GND; pin 5 → button +, pin 4 → button −. Measure the button first: DC, known polarity, under ~10mA, or the 4N25 won't suit it (use an AQY212EH or a small relay). Firmware: SMS `ALARMTEST` (admin only) holds GPIO21 for 3s, replies PASS with the time to sound or FAIL after 15s, and holds back the "SMOKE ALARM ACTIVATED" texts during the test (released if it is still sounding a minute later).
- Spare outputs on the LILYGO: GPIO18, 19, 22, 23.

### Production board (spec to design)
- Pre-certified SIMCom A7670SA (4G) + Espressif module (consider **ESP32-S3** over ESP32-WROVER-E: stronger security, similar cost, also pre-certified).
- Certified 230V→5V module (Mean Well IRM-05-5 or equivalent), fuse, MOV. 230V and low-voltage sections separated by a barrier (≥ 6 mm).
- Alarm input from the interconnect (isolated) and/or a dry-contact input.
- **2 outputs** (relay or opto, dry contact) and **3–4 spare inputs**, fitted but switched off until enabled from the portal.
- Test output for remote smoke alarm testing.
- **Wi-Fi and Bluetooth included in certification testing** (follow-up question to EMC Technologies), switched off by default.

## 4. Communications (decided)

- **Data, not SMS.** IoT SIM. The unit never sends texts itself; AWS sends them via Twilio from one central number. Twilio can also **phone** people, which removes the dependence on the board's VoLTE calling.
- **AWS IoT Core**, MQTT over TLS. Each unit has its own certificate tied to its serial number.
- **Always connected.** A small keep-alive every few minutes, so **"Test now"** and other commands act within seconds. This is needed for live tests with a tenant filming on site.
- **Events are sent instantly:** alarm, cleared, mains lost/restored, battery low, test result.
- **Status report every 6 hours** (battery, mains, signal) for the dashboard. The portal can change the interval.
- **Offline alert:** from AWS connection-lost events, after about a 15-minute grace period.
- **On battery** (mains lost): may drop to check-in-only mode to save the 18650. Configurable.
- **SMS wake-up** as a backup if the live link drops. Needs an IoT SIM with SMS included.
- **Wi-Fi = second link, dual connection (Steven, 13 Nov 2026).** 4G is always the main path. When Wi-Fi is configured, both links are up **at the same time**: two MQTT clients (`<unit>-4g`, `<unit>-wifi`; one shared ID would make AWS drop one, `DUPLICATE_CLIENTID`). Every event carries an ID and goes out on both; the Lambda drops the duplicate. Commands go down both; the unit acts once. No switch-over gap. Presence per path: Wi-Fi down = info, 4G down = warning, **both down = offline alert**. On battery (mains lost) the unit turns Wi-Fi off, since the router is dead anyway, to save the cell. Wi-Fi alone is never relied on, because the customer's router dies in a power cut, exactly when the unit matters most. (Detail: set or changed **in the portal**, pushed over 4G.) No access to the unit and no reboot needed. 4G stays the guaranteed path; Wi-Fi only adds (saves SIM data, carries the garage features).

### SIM shopping list
- Works on Telstra, including B28
- About **100–150 MB a year** (check-ins + keep-alive ≈ 25–35 MB a year, which keeps them at about 25% of the allowance)
- SMS included (for the wake-up backup)
- IMEI lock
- Multi-year plans

## 5. Portal (decided: phone-friendly web first, native app later)

- **The unit only reports. The portal decides who is told.** All routing rules live in portal settings and can change at any time without touching units.
- **v1 routing:** alerts go to the contacts saved on the unit; offline alerts go to Mr Sparky.
- **Later:** roles (installer, tenant, landlord, owner), subscriptions, fault reporting, escalation, texts versus calls.
- **Customer:** log in, scan the QR on the unit, claim it, add the address, contacts and alarm locations, set Wi-Fi, see history, "Test now".
- **Mr Sparky dashboard:** every unit with online/offline status, last report, signal, battery, mains, events, owner, remote test, and certificate revoke.
- **Native app later** (developer account already held): full-screen red alarm through silent mode (Apple Critical Alerts), reliable push, Bluetooth setup on site, garage controls.

## 6. Security (decided)

- **Flash encryption:** the firmware can't be read off the chip.
- **Secure boot:** only firmware signed with the Mr Sparky key runs.
- Debug port and plain USB upload mode disabled.
- Signed over-the-air updates. Each unit's certificate can be revoked from the dashboard.
- IMEI-locked SIM.
- Board potted or coated, part markings removed, sealed case.
- **The locks are permanent eFuses.** Apply them only to production units, never to test boards. **Back up the signing key in two safe places.** Losing it means the units can never be updated again.

## 7. Production line

One script per unit:
1. Flash the firmware.
2. Load the serial number and certificate.
3. Enable encryption and secure boot.
4. Register the unit in AWS.
5. Print the QR sticker (serial number + one-off claim code).

## 8. Feature roadmap (planned for, not built; switched on per unit from the portal)

- **Remote and scheduled smoke alarm tests**, with a PASS log for compliance records.
- **Alarm panel zone output:** an output that follows the smoke alarm, for redundancy with a home security system.
- **Siren or strobe output.** ⚠ A common-area siren in strata buildings may affect the building's fire safety system; check AS 1670 / NCC and get strata approval first.
- **Garage door:** an output pulsing the opener's wall-button input, controlled from the app over Wi-Fi or 4G. Needs strong login, confirmation in the app, an access log, and the opener's own safety features left in charge.
- **Lights, pumps and gates** at remote sites.
- Water leak, door and temperature inputs (cold chain).
- Wi-Fi as a second link.

**Approach:** prove there's demand for the smoke alarm product first, then roll features out one at a time over the air.

## 8a. Bench test: lost neutral (6 Nov 2026, Steven)

Emerald hybrid alarm base, PSA LIFSAIR relay on I/N (S input, SM latching).

| Condition | N–E | I–E | I–N quiet | I–N TEST |
|---|---|---|---|---|
| All connected, lamp on | 1.3V | 1.3V | 0V | 3.2V DC |
| Supply neutral removed, lamp on | 240V | 240V | 0.1V | 3.2V DC (relay still switches) |
| Supply neutral removed, alarm only (no lamp) | 240V | 240V | ~1V | ~2.7–3V (interconnect still drives; value to re-confirm) |

Findings:
- I–N never sees 240V; the signal stays 3.2V.
- With a lost neutral the whole I/N pair sits at **240V to earth**, backfed through any load (including the alarm's own supply).
- **Emerald hybrid, blackout (A + N off, battery only), TEST: I–N 3.2V.** The interconnect works normally on battery.
- **Emerald hybrid, lost neutral (Active still present), TEST: I–N 1.4V. Too weak to drive the relay or a self-powered input.** The floating neutral drags the alarm's internal reference through its own supply.
- **Coverage decision:** the self-powered input covers normal and blackout. A lost neutral is covered by (1) the "mains lost" alert, with the unit powered from the same circuit as the smoke alarms, and (2) the microphone backup. No powered comparator needed. **Superseded 4 Dec 2026: the microphone is removed from rev G, so an alarm during a lost neutral is NOT detected; see 8h.**
- Still to check: do linked alarms respond at 1.4V in a lost neutral (sheet row 12)? Does a 9V-backup alarm behave differently?
- **Design rule:** anything connected to I/N is a 240V circuit relative to earth. Isolate it (relay or opto with ~6mm clearance), and never connect earthed or USB equipment to the I/N side. To confirm: repeat the no-lamp N–E reading with a LoZ meter.

## 8b. Own interconnect input (opto), covering 3–12V

Superseded: the 1000V depletion-MOSFET version. It needs 2–4V of headroom and won't trigger on Emerald's 3.2V.

**Recommended: self-powered PhotoMOS input. Two-transistor limiter at ~2.7mA, works from ~2.5V to 30V**
- I → Q1 (BC547) collector. I → R1 10kΩ → Q1 base, with Q2 collector also on Q1 base.
- Q1 emitter → R2 220Ω → AQY212EH pin 1 (LED +). Q2 (BC547): base on Q1 emitter, emitter on the pin-1 side of R2.
- AQY212EH pin 2 (LED −) → N. 1N4148: cathode to pin 1, anode to pin 2.
- Output (dry contact, no polarity, 60V/0.5A): pin 3 → GPIO32 (10k pull-up to 3V3), pin 4 → GND.
- No power supply needed: the interconnect powers it in normal operation and in a blackout (Emerald 3.2V, Brooks 9V measured). A lost neutral (Emerald 1.4V) won't trigger it; that case was covered by the mains-lost alert and the mic (mic removed from rev G 4 Dec 2026: open, see 8h).
- NC contact: don't put a second PhotoMOS LED in series. It adds ~1.2V and fails at Emerald's 3.2V. If a panel needs NC, swap to an AQY412 (normally closed) in place of the AQY212, or generate it from the LILYGO output side.

**Bench build, 7 Nov 2026 (Steven):** breadboard version with the 4N25 (ZD1928) in place of the AQY212EH, 1N4004 guard, BC548s, on 3.3V from the PB8819 module. Output (pin 5, 10k pull-up to 3.3V) read **0.118V with the input powered and 3.3V with it removed**. 5V input: 0.136V (output side was also on 5V for that reading). 12V input (plug pack straight onto I/N): 0.106V. The limiter and opto work as designed across 3.3–12V. Next: GPIO32 on the board.

**End-to-end on the LILYGO, 12 Nov 2026 (Steven):** stripboard opto board (two 3-way terminals in place of the 2-way and IDC: input middle = I via the red link, outer = N; output right = pin 5 → IO32, middle = pin 4 → GND, third unused) on the new T-A7670SA (COM5), IO32 on the ESP32's internal pull-up, no external 3V3. Emerald hybrid on battery only (mains off). Idle 3.28V on IO32. Firmware logged ACTIVATED/cleared for the physical TEST button (holds of 4–21 s) and for the SafeLink app Test (21:46:16 → 21:46:32). App Test drives the interconnect the same as the button. Leads as wired: output white = IO32, black = GND; input black = N. The first stripboard attempt didn't switch (alarm I/N pulled to ~0.16V); Steven puts it down to the stripboard build, not lead polarity, and it worked once reworked. A polarity check is still to come.

**First real alerts, 12 Nov 2026, 22:07–22:11:** prepaid SIM +61 450 221 772 in the board (signal 23–26/31; the network reports CREG stat 6, "registered, SMS only", which the firmware now accepts). Bench admin number = Frankie's Twilio +61 482 088 976, because an unknown sender there is logged and posted to the Mr Sparky – Contractors Telegram (2 members) and never replied to. Received: "Unit started", then two TEST presses each giving "SMOKE ALARM ACTIVATED (relay)" and "Smoke alarm has cleared". Firmware now never replies to free text it doesn't recognise (no bot-to-bot loops) and caps texts at 12 an hour, except alarm activations, which are never held. Not for production: customer alerts must not come from or go to the recruiting number.

**Remote sound by text, 12 Nov 2026, 22:38–22:41 (bench only):** IO21 → 220Ω → the alarm's I, with alarm N bridged to LILYGO GND (alarm on battery, no mains). ALARMTEST from Frankie made the alarm sound, and the board replied "PASS, sounded after 0.3s". `ALARMTEST <s>` now holds for s seconds (max 30); the 10 s press sounded the alarm for the full 10 s. IO21 now floats when idle, because a LOW pin would clamp the interconnect. Two caveats: (1) the direct I/N wiring has no isolation, so it must never go near mains; the product version switches an isolated source onto I through a 4N25/PhotoMOS. (2) Driving I makes the opto input see the board's own voltage, so with this wiring PASS proves the press, not the siren. A real PASS needs the TEST-button route or the mic.

## 8c. Bench build: still to wire onto the LILYGO (before the final design)

Tracked here so nothing is forgotten between the breadboard and the production PCB. Tick each one only when it is wired and its reading has been checked.

| # | Section | Wiring | Check before connecting | Firmware switch | Status |
|---|---|---|---|---|---|
| 1 | **Opto input** (alarm → IO32) | Opto board OUT → IO32 (left pin 3), GND → GND (left pin 2). 10k pull-up to 3V3 optional (firmware uses the internal one) | IO32 ≈ 3.3 V quiet, ≈ 0.1 V while the alarm sounds | none | Working on the breadboard, 12 Nov. Stripboard version doesn't switch yet (suspect a dry joint or R2 = 10k instead of 220 Ω) |
| 2 | **Mains / power-loss sense** (IO39) | VBUS (right pin 16) → 10k → IO39 (right pin 11) → 20k (or 2 × 10k) → GND. **Never VBUS straight to IO39** | Junction reads 3.2–3.4 V on USB, 0 V with USB unplugged | `MAINS_SENSE_FITTED = true` | Not wired. Board reports "mains not wired" |
| 3 | **Backup battery** | 18650 in the holder, polarity per the holder marking, slide switch on | Battery voltage on a meter matches the reported one | `BATTERY_FITTED = true` | No cell yet. Board reports "battery none fitted" |
| 4 | **Remote test, isolated** (IO21) | IO21 → 220 Ω → 2nd 4N25 pin 1, pin 2 → GND; pin 5 → + of an isolated 3–9 V source, pin 4 → alarm I; source − → alarm N. The source must be electrically separate from the LILYGO: bench = bench supply or 2×AA; **product = isolated DC-DC module (e.g. B0505S, 5 V → isolated 5 V) fed from the LILYGO's 5 V**, so no batteries. The alternative, no source at all, is wiring the 4N25 across the alarm's TEST button (needs the head opened) | Alarm sounds on `ALARMTEST` with no wire between LILYGO GND and alarm N | none | Bench uses a **direct** IO21 → 220 Ω → I with N bridged to GND (no isolation, never near mains). Replace with this |
| 5 | **Reporting** (AWS IoT) | n/a, firmware + cloud | Event appears in Telegram "(via 4G data)" | `USE_MQTT 1`, `SMS_ALERTS 0` | Working, 12 Nov (section 9) |

When 1–4 are wired, move them from the breadboard onto one carrier board (`lilygo-stripboard.html` / `combined-stripboard.html`) and redo every check in this table on the carrier before the production PCB spec is written.

## 8e. Trial build: two boxes, 10 units (decided with Steven, 15 Nov 2026; to build)

**Purpose:** 10 units for the **bench, Steven's own sites, and demo units**. Not installed in customers' homes: this uses the test board and a self-built mains interface, which stay out of homes until the production board and the safety review (8a) are done.

**Demo units** (for showing agents, landlords and customers) are built as a **self-contained demo board**:
- **Mounted on one board:** a hardwired alarm (e.g. Emerald) and Box 1 + Box 2.
- **Powered:** from a 3-pin plug lead through a portable RCD. There's no connection to the site's wiring.
- **What it demonstrates:**
  - press TEST → the alert arrives on a phone
  - a remote test
  - unplug → "mains lost"
- **What to make sure of:**
  - The plug-in lead is mains wiring, so it's tested and tagged like any other portable appliance (AS/NZS 3760).
  - All live parts stay inside the closed boxes; nothing live is exposed on the board.
- **Its own unit name** (e.g. `smoke-alert-demo-01`). Its alerts can go to the demonstrator's phone and never get mixed up with real units.

> **Built as a PCB, 15 Nov 2026:** see `pcb/opto-interface/` (`README.md` has the order steps, parts list, wiring and checks). It changes the plan below in four ways:
> 1. **The 5 V supply is on the board:** a Mean Well IRM-10-5 replaces the separate RS-15-5 and its loose wiring. J1 is **A, N, I**, with a 1 A slow-blow fuse on A. E is not on the board, because the supply is Class II; it's terminated in the box.
> 2. **Remote test:**
>    - **Part:** a RECOM REM1-3.305S, with reinforced isolation for 250 VAC.
>    - **Power:** the 4G board's **3V3**, down the cable, so remote test also works in a blackout on the battery.
>    - **Switching:** IO21 switches it with a BC337. It's off except during a test.
>    - **Output:** 1N5819 → 220 Ω → I.
>    - This replaces the "isolated 5 V module ≥ 3 kV" idea.
> 3. **The link uses the 10 Nov Cat6 pinout** (`trial-schematic.html`), not the table below: 1–2 VBUS, 3 GND, 4 IO32, 5 3V3, 6 GND, 7 IO39, 8 IO21. The IO32 pull-up and the IO39 divider are on this board.
> 4. **D2 is fitted as a wire link** for the trial. A Schottky drops ~0.5 V at modem peaks. `MAINS_ON_MV` is now 1500 to suit.
>
> **Isolation, measured (`check_isolation.py`):** 6.02 mm closest copper, plus the milled slot.

### Layout

```
 SMOKE ALARM CIRCUIT        BOX 1: MAINS BOX (rated, plastic, glands)            BOX 2: BOARD BOX (all ≤ 5 V)
 A, N, E ─────────────────► fuse ─► Mean Well IRM-10-5 ─ 5V / GND ─┐
 I (+ same N) ────────────► opto input  ║ 6 mm gap ║ opto output ──┼── RJ45 link ──► board: 5V, GND, IO32
                            test opto output ║ gap ║ test opto LED ◄┘   (≤ 1 m)       IO21 (remote test)
                            isolated 5V module (≥ 3 kV) feeds the test opto
```

- **Everything that touches A, N, E or I is in Box 1.** In a lost neutral I/N sit at 240 V to earth (8a), so the opto *input* is effectively a mains part and lives with the supply.
- **Only extra-low voltage leaves Box 1.** Box 2 can be opened on site, and the IO0 hotspot button can be reached safely.

### Box 1, the mains box
- **Enclosure:** plastic (IP-rated junction box), cable glands with strain relief, every terminal shrouded.
- **Earth:** E terminated on its own terminal for continuity. The IRM is double-insulated, so nothing else needs earthing in a plastic box.
- **Fuse:** in-line, on A, around 1 A slow-blow, ahead of the supply. The Mean Well's input current is about 0.2 A.
- **Supply:** **Mean Well IRM-10-5 (5 V 2 A) or IRM-15-5.** Not the IRM-05-5 (1 A): the modem's transmit peaks are about 2 A, and an undersized supply browns out and restarts it.
- **Opto board** (8b circuit: BC548 limiter, 4N25, 1N4004 guard), straddling the barrier:
  - **Mains side:** I → limiter → 4N25 LED → N.
  - **Low-voltage side:** 4N25 output → link.
  - **Between them:** ≥ 6 mm, ideally a milled slot on a PCB.
- **Remote test (8c item 4), built on the same board now:**
  - A second 4N25. Its LED side is low voltage, driven by IO21 through the link.
  - Its output switches an **isolated 5 V module** onto I/N.
  - **The module's isolation must be ≥ 3 kV** (e.g. Mornsun B0505XT-1WR3 class), because it bridges the mains side to low voltage. A plain B0505S is only rated 1 kV, which isn't enough here.
  - This replaces the bench-only direct IO21 wire on every unit.
  - **Rev G PCB (4 Dec 2026, Cora S19 option b, replaces the second 4N25 + B0505 module):** IO21 → 100 Ω → gate of Q3, a logic-level N-MOSFET with a **100 kΩ pull-down at the gate**. Q3 switches the input return of **PS1 (Mean Well MDS01L-05N, the reinforced barrier part)**. PS1's output drives the interconnect: + → D3 → R5 220 Ω → I, − → N. PS1 is unpowered between tests and runs for the whole ALARMTEST hold: 3 s by default, up to 30 s (`ALARMTEST <s>`). Q3 = Vishay Si2302CDS-T1-GE3. PS1 input: F2 500 mA slow-blow, C11 10 µF, L1 47 µH (Mean Well spec p.3/p.4), on the bottom under U5 (round 13). Bench items (PS1 output and the voltage on I with and without an alarm, EMC pre-scan with a test running, PS2 load in a test): pcb/rev-G/RELEASE.md.
  - **Firmware for rev G (not the prototype: Steven's live test runs on the current board):** drive IO21 **LOW** at boot and to end a test, never INPUT. A floating IO21 could turn Q3 on; the 100 kΩ pull-down is the backstop. TODOs are at SmokeAlert.ino lines 15, 28, 550 and 764.
  - **Bench item:** the "sounded after N s" time in the ALARMTEST reply now includes PS1's cold start. Measure it on the first rev G board.
  - **Blackout:** remote test works in a blackout only if PS1's input rail stays up. It is on 5V_IN (the mains supply) now; VBUS is the open alternative (build.py, PS1 note).

### The link: RJ45, low voltage only, ≤ 1 m, labelled "Smoke Alert, not network" at both ends

| RJ45 pin (T568B colour) | Signal | Note |
|---|---|---|
| 1 (white-orange), 2 (orange) | +5 V | Two wires share the 2 A peaks |
| 3 (white-green), 6 (green) | GND | Two wires, same reason |
| 4 (blue) | Opto output → IO32 | Alarm = LOW |
| 5 (white-blue) | GND (signal return) | Twisted with pin 4 |
| 7 (white-brown) | IO21 → test opto LED | 220 Ω on the board side |
| 8 (brown) | GND | Twisted with pin 7 |

Pins and colours are a proposal. **Superseded 15 Nov 2026:** the PCB uses the 10 Nov pinout (1–2 VBUS, 3/6 GND, 4 IO32, 5 3V3, 7 IO39, 8 IO21) wired **T568A**, printed beside J4. See `pcb/opto-interface/README.md`.

### Box 2, the board box
- **5 V in through the header, not USB-C:** +5 V → **VBUS (right header pin 16)**, GND → a GND pin.
  - **Before soldering, check the pin against the board's schematic (T-A7670X V1.4).** It must be the same VBUS that feeds the battery charger, so charging and mains sense still work.
- **Don't plug in USB and the 5 V harness at the same time.** USB VBUS and the header VBUS are the same net, so the supply would back-feed the PC's USB port. For a serial log with the harness powered, use a **data-only USB cable** (the 5 V wire cut).
- **IO32:** add a **10 kΩ pull-up to 3V3** at the board, plus 100 nF to GND. The firmware's internal pull-up is too weak for a 1 m cable.
- **Mains sense (8c item 2):**
  - Wiring: VBUS → 10 kΩ → IO39 → 20 kΩ → GND.
  - When it works: with the supply in Box 1, losing 240 V drops VBUS, so a mains-lost alert comes for free.
  - Firmware: set `MAINS_SENSE_FITTED = true` once it's fitted.
- **Battery:** an 18650 (Jaycar SB2630) for blackout ride-through. Set `BATTERY_FITTED = true` after a meter check.

### Build: PCB rather than stripboard
- **Why a PCB:** 10 hand-built stripboards means 10 hand-made 6 mm gaps and many chances for one bad joint (the first stripboard didn't switch until reworked). A small 2-layer PCB with a milled slot gives the same isolation on every board. It's cheap, takes about a week, and is a step towards our own production board.
- **What goes on it:** both optos, the limiter, the isolated test module, screw terminals for A/N/E/I, the RJ45 socket, and pads for the Mean Well.

### Checks per unit (before power, then powered)
1. **Isolation:** insulation resistance from the mains side (A/N/I joined) to the RJ45 pins: **≥ 1 MΩ at 500 V**, nothing connected to the board.
2. **No direct path:** continuity from N to any RJ45 pin should read open circuit.
3. **Supply:** 5 V on the RJ45 at no load, and at the board while the modem transmits (≥ 4.7 V).
4. **Alarm input:** TEST press reads IO32 ≈ 0.1 V; otherwise ≈ 3.3 V.
5. **Remote test:** `ALARMTEST` sounds the alarm with **no wire between board GND and the alarm's N**.
6. **Mains sense:** turn the circuit off and get "mains lost", with the unit staying up on the battery. Turn it back on and get "restored".
7. **The SETUP.md part A checks.**

## 8d. Compliance test by web link (decided with Steven, 13 Nov 2026; to build)

A recorded smoke alarm test, done by whoever the customer nominates, with a report kept on record. Web page only: **no app**.

**Who and when**
- The customer who orders the service sets a **test contact** per unit in the portal: tenant, agent, landlord or Mr Sparky. It is separate from the **alarm contacts** (who are told when it really goes off).
- **NSW:** annual check by landlord/agent, so the link goes out on a yearly schedule.
- **QLD:** test and clean within 30 days before a tenancy starts or renews, so the agent presses "send test link" in the portal. (The tenant also tests and cleans yearly during the tenancy.)
- Sources checked 13 Nov 2026: NSW Gov "Smoke alarms in a rental property", Fire and Rescue NSW, QLD Fire Department, RTA QLD. **Neither state requires smoke spray**: "test" means the TEST button, per the manufacturer's instructions, and QLD "clean" means vacuum or soft brush. Smoke/decibel testing is a commercial-provider upsell (AS 1851 is for commercial systems). Spray residue is a reason not to use it. **Steven to confirm the regulation wording before the report is called a certificate**; until then it is a "test record".

**The flow**
1. AWS texts the test contact a link (Twilio, from a dedicated alert number), with a one-time code in the link and no login.
2. The page asks for the microphone and starts **recording on the phone**.
3. **Quick check (remote):** "Start". AWS sends ALARMTEST to the unit; the interconnected alarms sound. That proves the unit, the interconnect and every siren.
4. **Compliance check:** the quick check, then **each alarm in turn**: "Stand at the hallway alarm and press TEST (a broom handle is fine)". Each press is recorded on the phone and **confirmed by the unit** through the opto input (time to sound, how long). Interconnected alarms all sound together, so the press is matched to the alarm by **sequence**. RF may later identify the actual alarm.
5. QLD adds "Clean the alarm (vacuum or soft brush)" as a tick box.
6. Optional per alarm: **photo of the date label**. Better: the electrician records each alarm's make, model and manufacture date at install, and the portal tracks the 10-year replacement date and sends reminders.
7. The server checks each recording contains the alarm tone (AS ISO 8201 3-pulse pattern, about 3 kHz) and lines it up with the unit's own timing.

**The report**
- A **web page** (printable, saveable as PDF) texted to the person who did the test, and **kept on record** in the portal.
- It contains: property, unit, who tested, date and time, each alarm with pass/fail, the unit's confirmation and timing, the recordings, photos and expiry dates, a QLD cleaning tick, and "Call Mr Sparky" on any failure.

**Build order:** (1) this spec; (2) back end: test record, one-time link, Twilio text from a dedicated number; (3) test page: steps, mic recording, photo upload; (4) tone check on the recording; (5) report page. Needs the portal side of section 5 (units and contacts) first.

## 9. Data link (AWS IoT Core), first working 12 Nov 2026, 23:42–23:48

The unit now reports over 4G data with no SMS (`USE_MQTT 1`, `SMS_ALERTS 0`), which is how it behaves on a data-only IoT SIM. Same board, prepaid SIM's data.

- **AWS (us-east-1):** thing `smoke-alert-bench-01`, X.509 certificate (files in `certs/`, gitignored; firmware copy in `SmokeAlert/secrets.h`, gitignored), policy `smoke-alert-unit` (v2) limiting the unit to `smokealert/<its name>/*`, its own `cmd` topic and its own shadow. Fleet indexing with connectivity is on.
- **Firmware:** the A7670 does TLS itself. Certificates are written with `AT+CCERTDOWN`, then `CSSLCFG` (TLS 1.2, mutual auth, SNI, `ignorelocaltime`), then `CMQTT*` to the ATS endpoint on 8883, keepalive 60 s. Events (JSON: unit, site, type, text, alarm, mains, batteryV, signal, uptime_s) go to `smokealert/<unit>/events` and the reported shadow. Commands arrive as plain text on `smokealert/<unit>/cmd` and run as admin. If the link is down, alerts fall back to SMS. The link retries every 60 s.
- **Proven:** connected first try; "started"/"status" events in the shadow; STATUS over data answered in about 1 s; `ALARMTEST 5` over data sounded the alarm and returned PASS (0.3 s); `OFFLINE 2` (radio off) showed as offline in AWS after 115 s (`MQTT_KEEP_ALIVE_TIMEOUT`); it reconnected by itself 24 s after the radio came back. 0 SMS sent.
- **Deployed 23:49:** `cloud/ingest/deploy.ps1` (role `smoke-alert-ingest-role`: logs + read `mr-sparky/portal` only; Lambda `smoke-alert-ingest`; IoT rules `smoke_alert_events`, `smoke_alert_presence`). Confirmed in the Contractors Telegram, all marked "(via 4G data)": TEST alert, ALARM TEST PASS, went offline, back online. The Lambda ignores `DUPLICATE_CLIENTID` disconnects (a reconnect, not an outage). Re-run the script to redeploy after editing `index.mjs`. Firmware now reports "mains not wired" / "battery none fitted" (`MAINS_SENSE_FITTED`, `BATTERY_FITTED`) until those parts are added. Twilio texts stay off until a dedicated alert number exists (`ALERT_FROM`, `ALERT_NUMBERS`), because customer alerts mustn't come from Henri, Charlie or Frankie.
- **13 Nov, 00:43–01:05: keepalive 300 s.** After 20.5 min with the link completely idle, a STATUS over data was answered in 1 s, so the carrier (prepaid SIM) kept the link open. Repeat on the Simbase SIM. Data ≈ 18 MB/yr. `MQTT_KEEPALIVE_S` is a setting.
- **Link self-check** (`LINKCHECK_MS`, 30 min): a confirmed QoS 1 round trip to the shadow; no ack marks the link down and rebuilds it. This replaces the SMS wake-up, which data-only SIMs (Simbase: no SMS, no voice) can't do. The board never needs a phone number.
- **Wi-Fi link (built, not yet joined to a network):** `wifi_link.h`. A second thing `smoke-alert-bench-01-wifi` is on the same certificate; the ESP32's own esp-mqtt client makes a TLS connection, keepalive the same. `WIFISETUP` turns on a 10-min hotspot `SmokeAlert-Setup` (bench password `mrsparky1`) with a page to pick the network and type its password, so the password never passes through chat or the cloud. `WIFIFORGET` clears it. Status shows "wifi …". The Lambda labels events "(via Wi-Fi)" and treats a Wi-Fi drop as a note and a 4G drop as offline. Not done yet: sending every event on both links with an event ID plus de-duplication; Wi-Fi off when on battery.
- **Compliance test page prototype (section 8d):** `cloud/test-page/` contains `index.html` (guided steps, mic recording, optional photo, QLD clean tick, report), `t3.mjs` (temporal-three tone detector, band 2.7–3.7 kHz) and `t3.test.mjs` (6 tests passing). `?demo=1` plays a generated 3.1 kHz alarm instead of using the mic; it was checked end to end in the browser (remote PASS 0.5 s, Hallway PASS 3.6 s cleaned, Bedroom NOT HEARD → report says call Mr Sparky). Note: the timer uses setInterval, not rAF, because rAF stops when the screen dims. Back end not built: one-time link, trigger, upload, record, texting.
- **13 Nov morning: dual connection proven.** Joined TP-Link_D91C via the hotspot (-39 dBm). Every event carries an id (`<boot tag>-<n>`); the Lambda claims it in DynamoDB `smoke-alert-seen` (1-day TTL) and drops the second copy. Duplicate-check failure sends anyway. Presence "connected" is no longer posted (the unit announces itself). **Routing:** urgent events (alarm, cleared, mains, battery, started) go on both links; routine ones (test results, replies, status) go on Wi-Fi alone when it's up, so a site with Wi-Fi costs ~0 B of 4G. Wi-Fi switches off when mains sense says battery (only once `MAINS_SENSE_FITTED`). **Proof:** with 4G off (`OFFLINE 5`), Emerald TEST → "SMOKE ALARM ACTIVATED (via Wi-Fi)" in Telegram at 07:59.
- **New bench commands:** `WIFIOFF <min>` (clean disconnect, back by itself), `TESTMODE <min>` (inspection on: alarm sounding is published as `heard`, never as an alarm alert), `USAGE` (bytes per link since the last USAGE, then reset; 4G wire estimate adds ~230 B per message for TLS/TCP/PUBACK).
- **4G command loss, found and fixed 13 Nov:** a command arriving while the modem was mid-exchange (publishing a reply) landed in that AT response and was discarded, so a remote test sent a second after TESTMODE never ran. Every AT response is now scanned for `+CMQTTRXPAYLOAD` and queued (`scanUrcs`). Proven: two commands 0.4 s apart over 4G-only, the second logged "Queued command caught mid-exchange" and was answered.
- **Inspection link, live (section 8d):** `cloud/inspect/` (Lambda `smoke-alert-inspect` + public function URL; DynamoDB `smoke-alert-tests`; private S3 `smoke-alert-tests-<acct>`; shares the ingest role). `newtest.ps1` makes a one-time link (128-bit code, ≤5 remote triggers, one record). The page: unit's links shown, `TESTMODE 20` on start, remote step = `ALARMTEST 5` routed Wi-Fi first, each step shows the unit's own report beside what the mic heard; record page `/r/<id>` with recording, photos and per-step trace; 📋 to Telegram. Recordings go to S3 by presigned PUT (hand-rolled SigV4; the function URL caps bodies at 6 MB and an 8-min iPhone recording exceeded it).
- **What the phone taught us (iPhone, Safari):** open the mic *before* creating the AudioContext (otherwise ~-94 dB, silence); never stop/restart MediaRecorder between steps (it kills the mic: one recording per session); Telegram's in-app browser is unreliable, use Safari; keep the screen awake (Wake Lock) and say so when the page goes to the background or the track ends/mutes, with a "turn the microphone back on" button. **The Emerald gives one steady ~3 s tone on a test press, not T3**, so `t3.mjs` now passes "tone heard" (≥1.5 s steady, or ≥1 s in 2+ bursts) as well as "T3 confirmed", and the record says which. 11 detector tests pass.
- **Test 1 (Wi-Fi on), 08:33–08:35:** remote PASS (unit 0.3 s, phone 4.7 s), Bench alarm PASS (T3 confirmed, 3.9 s), record saved. **Unit data for the whole inspection: 4G 0 B; Wi-Fi 3 commands in (147 B) + 5 messages out (1,403 B).** Test 2 (4G only) hit the command-loss bug and a phone that stopped hearing; both fixed, rerun pending.
- **Watchdog, 13 Nov 15:46:** `cloud/watch/` (Lambda `smoke-alert-watch`, EventBridge `rate(1 hour)`, no PC needed). Reads fleet-index connectivity for both links, and the shadow's `reported.uptime_s` (written by the unit's own loop every 30 min, so a unit frozen while the modem holds the link open shows as "connected but silent"; uptime going down = restart). Speaks to Telegram only when a problem starts (4G or Wi-Fi offline > 10 min, no check-in for 75 min), every 12 h while it lasts, and when it clears; plus a 📊 daily summary at 8am Sydney. Ingest now also logs every event to `LOG#<unit>` (30-day TTL) for the day's counts. State at `WATCH#<unit>/STATE`. 7 tests.
- **Later (Steven, 13 Nov):** geolocation on the test page to show it was done at the unit's address; compliance wording.
- **Fleet page link, 16 Nov (built, not yet deployed):** ingest now hands every kept message to the Smoke Alert cloud (`smoke-alert-api`, Sydney), and the board's events appear on https://smoke.mrsparky.com.au/admin under the unit it's linked to. That page shows both links live from the fleet index and has a **Test now** button. The offline grace that was asked for is built: a 4G drop only counts once it has lasted `iot.offlineGraceSeconds` (**10 s for testing; 900 before homes**). Before that, ingest posted "went offline" the moment AWS saw the drop. Details in `smoke-alert-cloud/CLAUDE.md`, "The real board".
- **Bench caveats:** connect/reconnect blocks the loop for up to ~30 s (product firmware should run the modem link in its own task so the alarm input is never delayed); the presence "offline" fires immediately on disconnect, while DESIGN wants a ~15 min grace in the Lambda; `OFFLINE <min>` is a bench drill command.

**Simplest alternative:** I → 1.5kΩ → PC817C LED → N (≈1.4mA at 3.2V, ≈7mA at 12V).

Layout: about 6mm clearance between the I/N side and the ELV side, bridged only by the opto. This interface connects to I/N, so it falls under electrical safety (see 8a). The sealed relay modules (PSA LIFSAIR, Clipsal 756, brand relay bases) avoid that.

## 8c. Sound detection (firmware `mic.h`): prototype only, removed from rev G (Steven, 4 Dec 2026)

INMP441 I2S microphone: SCK GPIO18, WS GPIO19, SD GPIO23, L/R → GND. The firmware detects the temporal-3 pattern (3–3.6kHz horn, three ~0.5s beeps, ~1.5s pause) and needs two cycles before it alerts. It clears after 15s with no horn. Alerts say whether the alarm was detected by relay, sound, or both. `USE_MIC 0` disables it. Thresholds still need tuning on the bench.

## 8f. Rev B bench test and the alert design (3 Dec 2026, Steven)

**Proven on rev B (board 0003, MS0004):** opto alarm sense within about 1 s; mains sense (IO39), battery and signal
reported; alarms over Wi-Fi and over 4G alone; Wi-Fi rejoins by itself; the remote test (IO21 onto the interlink)
sounds the alarm over both links; alarm text delivered in about 2 s; escalation call rang; pressing 1 acknowledged it;
the "I'm on it" link works. A phone contact with **Emergency Bypass** on (ringtone AND text tone) sounds through
silent and Do Not Disturb, so no native app is needed for that. The call (continuous ring, full screen) is the
alert that can't be missed; a text tone plays once.

**Alert design, decided (built in smoke-alert-cloud):**
- Alarm -> text AND call every confirmed contact at once, immediately. Call everyone again every 75 s until a person
  acknowledges (link, app, press 1; a text reply once OSCAR has its own number), up to 6 rounds, then Mr Sparky.
- The siren stopping never ends it: a burnt alarm, cable, or OSCAR itself goes quiet too.
- Alarm followed within 15 min by OSCAR going silent or losing mains = URGENT text at once, no grace delay.
- A restart within 60 s is the same alarm (one bounced press sent two texts). Acknowledged alarms are not re-texted.
- A voicemail can never acknowledge: only a key press can.
- Running cost: about A$0.28 per person per alarm (Twilio, Nov 2026); the number about A$12.50/month.
  Idea for plans: base plan one contact, extra contacts about $3–4 per person per month.

**Still to do before customers:** a dedicated OSCAR number (Frankie's number answers replies as recruiting, and
customer alerts must not come from Henri, Charlie or Frankie); its replies to the cloud ("1" acknowledges, STOP
handled and shown to the owner); the witnessed test link (§8d) in place of an unwitnessed "Test now"; a Twilio
spend cap. 1NCE can't text ordinary phones (A2P only, no voice), so the unit can't text contacts directly; 1NCE
texts could only be a second path to the cloud.

**Next phase:** one small SMD board for the HPM405 junction box: 240 V supply, alarm input (opto), remote test
output (AQY212EH), antennas, mounting, rating, and whether a spare relay output is wanted.

## 8g. Rev G (ESP32-S3) pin map and firmware port plan (mason, 4 Dec 2026, round 15)

Rev G uses the **ESP32-S3-WROOM-1U-N8**, not the old ESP32 of the bench board: GPIO 23, 25, 26, 27, 32, 35 (as ADC)
and 39 (as ADC) either don't exist on the S3 module or aren't analogue there. Source for every pin: Espressif
ESP32-S3-WROOM-1/1U datasheet v1.8 (saved `oscar/research/downloads/pcb-rev-g/esp32-s3-wroom-1_datasheet_en.pdf`),
Table 3-1 p.11-12, strapping pins Table 4-1 p.13, EN RC and decoupling Fig 9-1 p.41, logic levels Table 6-3 p.27.
Rules: ADC only on ADC1 (IO1-IO10); no strapping pins (IO0/3/45/46) except IO0 for programming; IO19/20 (USB)
unused; IO35-37 unused (octal PSRAM on R8 modules). The table is printed from `S3_PINS` in `pcb/rev-G/build.py`
(`build.py --pinmap`), and every net in it is on the board.
**Round 15 (4 Dec 2026):** the microphone is removed from rev G completely (Steven): no footprint, IO11-13 free.
**Round 16 (4 Dec 2026, Steven):** cell = Tadiran TLI-1530A sealed pack (protection, 10k NTC, keyed 3-pin lead) on J7 (JST XH, 1 BAT+ 2 BAT- 3 NTC); BT1 holder removed, TH1 DNP; U6 /CE on IO11 (`CHG_CE`); RILIM 5.62k approved. Firmware TODO (rev G port, not the prototype): IO11 HIGH for the length of every remote test, LOW otherwise; on boot leave it LOW. Charger swap pending (BQ24079 charges at ~200 mA, cell limit 50 mA).
New pins: IO2 `CHG_STAT` (charger /CHG), IO8 `PGOOD_STAT` (charger /PGOOD), IO18 `MDM_PWR_EN` (modem supply enable).

| Module pin | GPIO | Net | Function |
|---|---|---|---|
| 1 | GND | `GND` | ground |
| 2 | 3V3 | `3V3` | supply from U7 TLV75733P |
| 3 | EN | `ESP_EN` | chip enable: R15 10k to 3V3 + C12 1 uF to GND (Fig 9-1); J6 pin 5 pulls it low to reset |
| 4 | IO4 | `UART1_TX_3V3` | modem UART TX -> U8 A1 -> B1 -> U4.10 RXD (1.8 V) |
| 5 | IO5 | `UART1_RX_3V3` | modem UART RX <- U8 A3 <- B3 <- U4.9 TXD (1.8 V) |
| 6 | IO6 | `MDM_DTR_3V3` | modem DTR -> U8 A2 -> B2 -> U4.3 (LOW = keep awake, as the prototype) |
| 7 | IO7 | `MDM_STATUS_3V3` | modem STATUS in <- U8 A4 <- B4 <- U4.66 (HIGH = powered up, Table 10 p.30) |
| 8 | IO15 | `MDM_PWRKEY_CTL` | modem PWRKEY: HIGH turns on Q5 MMBT3904 (R20 4.7k base, R21 47k B-E) that pulls U4.1 low (p.18/p.29 Fig 10) |
| 9 | IO16 | `MDM_RESET_CTL` | modem RESET: HIGH turns on Q6 MMBT3904 (R22 4.7k base, R23 47k B-E) that pulls U4.16 low (p.18, Fig 13 p.32) |
| 10 | IO17 | `ALARM_IN` | alarm opto U1.5, R3 10k pull-up to 3V3, LOW = alarm |
| 11 | IO18 | `MDM_PWR_EN` | modem supply enable: HIGH = U9 (modem VBAT regulator, part TBC) on; R27 100k pull-up so the modem is powered by default (SIMCom V1.03 p.27-28: MCU-controlled VBAT cut, r15) |
| 12 | IO8 | `PGOOD_STAT` | U6 /PGOOD (open drain, LOW = valid input), R25 100k to 3V3 (SLUS810N p.8, r15) |
| 17 | IO9 | `BATT_SENSE` | battery ADC1_CH8: VBAT -> R8 100k -> IO9 -> R10 100k -> GND (x2, as the prototype) |
| 18 | IO10 | `MAINS_SENSE` | mains ADC1_CH9: 5V_IN -> R6 10k -> IO10 -> R7 10k -> GND (as rev F / opto board) |
| 19 | IO11 | `CHG_CE` | U6 /CE (r16, Steven 4 Dec 2026): LOW = charging enabled, HIGH = charging off (OUT and supplement stay on, SLUS810N p.8); R28 100k pull-down so charging is on while the S3 is in reset; firmware drives it HIGH for the length of a remote test |
| 22 | IO14 | `BTN_SETUP` | SW1 to GND, internal pull-up; short press = restart, hold 5 s = Wi-Fi setup (firmware) |
| 23 | IO21 | `IO21` | TEST_EN: R14 100R -> Q3 gate, R13 100k pull-down (kept from r9) |
| 27 | IO0 | `IO0_BOOT` | strapping: programming only, J6 pin 6 (internal weak pull-up = SPI boot, Table 4-1) |
| 35 | IO42 | `LED_STATUS` | D5 STATUS LED anode, D5 cathode -> R12 -> GND |
| 36 | RXD0 | `U0RXD` | programming UART0 RX (GPIO44), J6 pin 4 |
| 37 | TXD0 | `U0TXD` | programming UART0 TX (GPIO43), J6 pin 3 |
| 38 | IO2 | `CHG_STAT` | U6 /CHG (open drain, LOW = charging, 2 Hz = safety-timer fault), R24 100k to 3V3 (SLUS810N p.8, Table 9-2 p.28, r15) |
| 39 | IO1 | `TAMPER` | RESERVED tamper switch SW2 (DNP), R16 10k pull-up + C13 100 nF (DNP) |
| 40 | GND | `GND` | ground |
| 41 | EPAD | `GND` | ground (exposed pad) |
Unused: 20-21 IO12-13 (freed r15: microphone removed, Steven 4 Dec 2026; IO11 = CHG_CE since r16), 24 IO47, 25 IO48, 31 IO38, 32-34 IO39-41 (JTAG pads, free while JTAG is on USB); not used on purpose: 13/14 IO19/20 (USB), 15 IO3, 16 IO46, 26 IO45 (strapping, left at their internal defaults), 28-30 IO35-37 (octal PSRAM on R8 modules)

**Modem side (A7670SA, SIMCom Hardware Design V1.03 Table 3 p.15, Table 7 p.18-22):** U4.9 TXD, U4.10 RXD, U4.3 DTR
and U4.66 STATUS are **1.8 V** (p.19, p.22); the S3 needs 2.48 V for a HIGH (Table 6-3), so they go through a
**level shifter**: U8 SN74AXC4T774BQBR (r15, Remy parts section 9b), A port 3V3, B port U4.15 VDD_1V8, OE to GND,
DIR1/2 high (TX, DTR A->B), DIR3/4 low (RX, STATUS B->A), 0.1 uF on each supply (TI SCES898C p.25); both ports go
high-Z if either supply is below 100 mV (p.1), so the S3 cannot back-feed a switched-off modem (pin abs max 2.0 V).
U4.1 PWRKEY and U4.16 RESET are VBAT-domain inputs with 50 k pull-ups: each is pulled low by an **NPN**, Q5 / Q6
MMBT3904 with 4.7k base and 47k base-emitter (SIMCom Fig 10 p.29, Fig 13 p.32). **Modem supply (r15):** U4.55-57
are on `MDM_VBAT`, from U9 (3.8 V, >= 2 A peak regulator from VSYS, enable = IO18; part TBC, placeholder), no longer
on the cell: a load on the BQ24079 BAT pin is counted as charge current and stops termination (SLUS810N p.25, p.28).
Still not placed: the SIM (J5) wiring, the SIMCom test points (USB_BOOT, UART_LOG_TX, USB VBUS/DP/DM, p.22 note), the
TVS on VBAT (p.27) and on PWRKEY/RESET (Fig 10/13; no part named, bench item in RELEASE.md).

**Firmware port plan (rev G only).** The prototype MS0004 keeps its current firmware and can't be reflashed; nothing
below is changed in `SmokeAlert/` yet. For the rev G build:

| Where (prototype) | Now | Rev G | Note |
|---|---|---|---|
| `SmokeAlert.ino:3` board comment, Arduino "ESP32 Wrover Module" | ESP32 | "ESP32S3 Dev Module", 8 MB flash, PSRAM off, USB CDC on boot off | UART0 on J6 is the programming/log port |
| `:98` `MODEM_TX_PIN 26` | 26 | **4** (`UART1_TX_3V3`) | through the level shifter; `modem.begin(115200, SERIAL_8N1, RX, TX)` :779 unchanged in form |
| `:99` `MODEM_RX_PIN 27` | 27 | **5** (`UART1_RX_3V3`) | through the level shifter |
| `:100` `MODEM_DTR_PIN 25` | 25 | **6** (`MDM_DTR_3V3`) | LOW = awake (:217) holds if the shifter does not invert |
| `:101` `BOARD_PWRKEY_PIN 4` | 4 | **15** (`MDM_PWRKEY_CTL`) | HIGH = key pressed (NPN). Rest LOW. Press 50 ms typ to turn on (Table 10 p.30); check :219-222 timing against p.29-30 |
| `:102` `BOARD_POWERON_PIN 12` | 12 | **18** (`MDM_PWR_EN`) | HIGH = modem supply (U9) on; R27 100k pull-up keeps it on through reset. Cut it only to recover a modem that will not shut down normally (SIMCom V1.03 p.28) |
| `:103` `MODEM_RESET_PIN 5`, `:104` `MODEM_RESET_LEVEL HIGH` | 5 | **16** (`MDM_RESET_CTL`), level HIGH | NPN pulls RESET low; never assert RESET and PWRKEY together (p.30 note) |
| `:105` `BOARD_BAT_ADC_PIN 35` | 35 | **9** (`BATT_SENSE`) | same x2 divider (R8/R10 100k), :495 unchanged |
| `:107` `ALARM_PIN 32` | 32 | **17** (`ALARM_IN`) | R3 10k external pull-up; `INPUT_PULLUP` :768 harmless |
| `:108` `MAINS_PIN 39` | 39 | **10** (`MAINS_SENSE`) | same /2 divider (R6/R7 10k on 5V_IN), `MAINS_ON_MV 1500` holds |
| `:109` `TEST_PIN 21` | 21 | **21** | OUTPUT LOW at boot and to end a test, never INPUT (TODOs at :15, :28, :550, :764) |
| `:770-771` `analogSetPinAttenuation(..., ADC_11db)` | | same pins as above | S3 attenuation name in the Arduino core in use: check (UNCONFIRMED) |
| new | | `MDM_STATUS` **7** input | read before pressing PWRKEY (HIGH = already on) |
| new | | `LED_STATUS` **42** output | blink codes (D5) |
| new | | `BTN_SETUP` **14** `INPUT_PULLUP` | press = restart, hold 5 s = Wi-Fi setup (was the IO0 / SMS `WIFISETUP` route) |
| new | | `TAMPER` **1** | only if SW2 is fitted (DNP now) |
| `mic.h`, `USE_MIC` | 18/19/23 | **removed** | no microphone on rev G (Steven, 4 Dec 2026): build with `USE_MIC 0` / drop `mic.h`; alerts no longer say "sound" |
| new | | `CHG_STAT` **2** input | LOW = charging, 2 Hz blink = charger safety-timer fault (SLUS810N Table 9-2 p.28): report it |
| new | | `PGOOD_STAT` **8** input | LOW = charger sees a valid input (second mains-present signal beside IO10) |

## 8h. Lost neutral: alarm detection and telling it from a blackout (mason, 4 Dec 2026, round 15; analysis only)

Why it is open now: during a lost N the Emerald's interconnect reads only **1.4 V I-N** (8a), below the opto input's
~2.5 V working range (8b), and the microphone that covered it is gone from rev G. No earth reference may be used
(Steven: many alarm circuits have no earth at the alarm). Nothing below is on the board yet.

**What the physics allows (no earth).** With the supply N open, every load on the circuit (alarms, lamps, our own
PS2) ties the house-side N to A, and no current flows, so N rises to A: **A-N ≈ 0 and both sit at 240 V to earth**
(8a: "neutral removed, lamp on: N-E 240 V"). That supports Steven's hypothesis ("N becomes live"). But anything
galvanic on our mains side can only measure **between** A, N and I; with no earth there is no third reference, and
A-N ≈ 0 is exactly what a blackout looks like too (A and N both 0 V). So a resistor-into-opto from A or from N has
nowhere to return except the other conductor: it measures A-N again. **A and N cannot be sensed separately by any
galvanic path.** The only reference left is the surroundings, through stray capacitance: the volt-stick principle.

**(a) Field pickup ("is the mains side live?").** A copper plate on the LV side, read by a high-impedance input
(tens of MΩ, clamp diodes, 50 Hz filter in firmware). Our LV side floats (battery-backed, plastic box) and couples to
the mains side through the barrier parts (PS2, PS1, U1) and to the room through its own stray capacitance, so the
plate sees a 50 Hz signal whose size depends on how far the whole mains side is from the room's potential:
healthy = A live, N ≈ 0 (some signal); **lost N = A and N both live (about twice the healthy signal)**; blackout or
a tripped circuit = both dead (none). Combined with PS2 (A-N present or not), one plate gives the truth table:
PS2 up = healthy; PS2 down + plate signal = lost N; PS2 down + no signal = blackout / tripped. Separate A and N plates
add nothing: when A-N ≈ 0 the two are at the same potential. Cost: a plate (~50-100 mm²) plus 3-5 small parts and
one input; no mains-side parts. Isolation: the plate is LV copper, so it keeps the same barrier rules as all LV
copper (>= 3.0 mm clearance / 8.0 mm creepage to mains copper, check_creepage); it adds well under 1 pF towards the
mains side; reinforced isolation is unchanged. **Risks (why it needs a bench test before any layout):** the reading
depends on the installation (earthed metal, foil sarking, cable runs near the box); a de-energised circuit whose A
AND N are both open (2-pole RCD trip) floats and picks up "ghost" voltage capacitively from live cables in the same
run, which can look like a lost N; an A-only breaker trip does not (N stays on the neutral bar and the loads hold A
to it). Mitigation to try: compare with the unit's own healthy-state reading (learned per installation), and a
threshold well above the ghost level. The modem's RF and the ESP32's Wi-Fi must be filtered out of the input.

**(b) Waveform in the last ~500 ms.** We cannot see the mains waveform: PS2's output (5V_IN, IO10) is DC and holds up
for its hold-up time. A single-circuit N break collapses A-N within a cycle, like a breaker trip, and a supply-side
N break on a multi-phase street can show over- or under-voltage first, which a DC sense cannot resolve. Not
recommended (new mains-side sensing across the barrier for an unreliable signature).

**(c) What we already have.** PS2 dropping (IO10 and now /PGOOD on IO8) says "A-N lost": the same for a lost N and a
blackout. The opto (IO17) sees I-N, which stays near 0 when quiet in both. Neither tells them apart.

**Alarm detection during a lost N (lower-threshold isolated input).** The difficulty is margin, not just the
threshold: 8a lists a lost-N "quiet" I-N of ~1 V (alarm only, value to re-confirm) against 1.4 V in alarm, so a
simple lower threshold would sit 0.4 V from a false alarm. And at 1.4 V the input cannot power itself (an opto LED
needs about 1.0-1.2 V plus limiter headroom), and it must not load the interconnect (unknown source impedance in a
lost N; a milliamp could stop linked alarms sounding). That points to a **powered, high-impedance (>= 1 MΩ), DC-
filtered comparator on the mains side**, with its output across the barrier through the opto, powered from the LV
side through a reinforced isolated supply. PS1 cannot do it as wired: its input is 5V_IN, which is gone in a lost N
(PS2 down) and on the cell (3.0-4.1 V) it is below PS1's 4.5 V minimum. Options to price (Remy): an isolated DC-DC
that runs from the cell, or an isolator with integrated isolated power. Battery cost: it runs only while PS2 is
down. Decide only after the bench numbers (is the 1.4 V DC or AC? what is the quiet level, DC and AC? source
impedance?). Note: a hand-held DMM reading I-N while both sit at 240 V to earth can be wrong (common-mode); the
bench must use a differential probe.

**Our own unit's N connection during a lost N.** Our PS2 is one of the A-N loads that pull N up to A, so it is part of
the back-feed, but it does not change I-N directly. The opto input draws nothing below its threshold; the test
output (PS1 via R5 / D3) is off and D3 blocks reverse current (bench-check that nothing of ours loads I in a lost N).
The bench plan therefore runs every case with and without our unit connected.

**Bench test plan (Emerald now, Brooks later; Steven, licensed, RCD-protected bench supply WITH an earth, never an
isolation transformer, which would remove the condition being tested).**
1. Set-up: supply A and N through a switch in N upstream of everything (lost N) and a separate A switch (blackout);
   instruments: isolated differential probe on I-N and A-N, scope (battery or isolated), DMM only for N-E.
2. Cases: alarm only; alarm + our unit (rev B now, rev G later); alarm + a lamp; two linked alarms; each with N open,
   A open, and both open (2-pole trip). Ten repeats each, quiet and TEST pressed, plus a 10 min quiet log.
3. Record per case: I-N DC and AC (quiet / alarm), A-N, N-E; whether every linked alarm sounds; I-N with 1 MΩ, 100 k
   and 10 k loads (source impedance); our IO10 / IO17 readings.
4. Field pickup experiment: a 10 x 10 mm copper plate on a battery-only test board in the box, scope on the plate
   (10 MΩ probe) relative to the board's GND: healthy / lost N / A-only trip / 2-pole trip / blackout; then the same
   with a dead cable run taped alongside a live one (ghost voltage), and the box near earthed metal.
5. Pass criteria to design from: alarm level >= 2 x the highest quiet level (DC, after filtering) in every lost-N
   case; field signal for lost N >= 2 x the highest ghost / blackout level. If either fails, the gap stays open and
   goes to Steven and Cora (customer wording is Cora's: what the "mains lost" message may claim).
**Recommendation:** run the bench plan first (one session). If the numbers pass, rev H adds (1) the field plate (cheap,
LV only) to tell a lost N from a blackout, and (2) the powered high-impedance comparator for alarm detection in a
lost N. Until then the "mains lost" alert is the only lost-N cover and must not be described as detecting alarms.

## 9. Open items
- [ ] EMC Technologies quote → follow up asking them to include Wi-Fi/BT in testing
- [x] ESP32-S3 (WROOM-1U-N8) on rev G: pin map and port plan in 8g
- [ ] Compare IoT SIMs against the list in section 4
- [ ] Antenna selection and gain
- [x] Ask LILYGO for the T-A7670SA RCM certificate: replied 6 Nov 2026 that they hold certification for the **T-A7670E only**. The attachment is a RoHS certificate (hazardous substances), not radio or EMC. Nothing for the SA, and nothing usable towards RCM.
- [ ] Choose the repo for the docs and firmware (watch the auto-push script on mr-sparky-network)
- [ ] Bench test when the board arrives (firmware in `SmokeAlert/`: SMS-based, for the hardware check only)

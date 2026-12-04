# Smoke Alert: serial numbers, QR commissioning, recovery and factory reset

Design decisions agreed with Steven, 15 Nov 2026.

| | |
|---|---|
| **Status** | Agreed design. **Nothing in this document is built yet.** |
| **What exists today** | `SETUP.md` (bench procedure and scripts). |
| **What this replaces** | When built, it replaces SETUP.md part B steps 4–5 (office runs commands) and part C (new user). |

Contents:
1. Decisions at a glance
2. Serial numbers and the register
3. The sticker and the QR code
4. Factory defaults
5. Getting a unit back, and factory reset
6. Settings live in the cloud
7. The installer's commissioning checklist
8. Floor plans (Domain)
9. Life of a unit
10. Manuals to write
11. What has to be built, in order
12. Still to decide

**Which board is this for?** Both. It's developed and tested on the bench test board, and it ships on our own production board. The test board is **never installed in a home**.

| Part | Test board (bench) | Our production board |
|---|---|---|
| Serials, register, QR page, sign-in, claim code, commissioning checklist, floor plans | ✅ develop and test | ✅ |
| Cloud settings, factory defaults, remote `FACTORYRESET` (with 4G check), reset reporting | ✅ same firmware | ✅ |
| On-site hotspot / reset | **IO0 button**: 3 s hold = hotspot, 10 s hold = reset (section 5) | **Jumper**: opens the hotspot; reset from the jumper is optional (section 5) |
| Sticker, owner card, installing in a home | ❌ never | ✅ |

**The test board's buttons (from the maker's documentation):**

| Button | What it does | For us |
|---|---|---|
| **IO0** (near the ESP32) | Held at power-up: firmware download mode. Otherwise a free button. | **Bench recovery button, holds made while the unit is running: 3 s opens the setup hotspot, 10 s factory resets** (section 5). Holds don't count at power-up, so they can't clash with download mode. |
| **RST** | Restarts the board | A plain restart. Wipes nothing. |
| **BOT** (near the modem) | Held at power-up: modem firmware update mode | Don't touch it. |

The test board has **no light the firmware can control.** Its LEDs are the modem's and the charger's own, and the modem ones can't be turned off. On the bench, reset confirmation comes through Telegram and the serial log, not a flash pattern.

Moving the firmware to the production board means changing three things: the pin numbers, the jumper position and light patterns, and the board's power and mains-sensing code. The cloud, portal and commissioning work stay the same.

---

## 1. Decisions at a glance

| # | Decision | Why |
|---|---|---|
| 1 | **The serial is the unit name.** `smoke-alert-0002` is printed as **SA-0002**. | One ID everywhere: AWS, Telegram, watchdog, register, sticker. Nothing to keep in sync. |
| 2 | **QR and serial go on the unit. The claim code goes only on the owner's card.** | The unit is on a wall where anyone can see it. Whoever enters the claim code first becomes the owner, so it must not be readable by a visitor or tenant. |
| 3 | **A unit with no settings still alerts Mr Sparky.** This covers a new unit, or one after a reset. | A smoke alarm monitor must never go silent because it was reset or not yet set up. Forgotten is not the same as silent. |
| 4 | **On site, a jumper inside the box opens the setup hotspot. Factory reset is mainly a remote office command, with a 4G check. A jumper reset is an option to decide later.** There's no external button. | On site, people need to get the unit back online, which a reset doesn't do. The 4G check stops a remote reset cutting off a unit that relies on Wi-Fi. (Revised 15 Nov; section 5.) |
| 5 | **The cloud holds the master copy of settings.** The unit keeps a local copy so it works offline. | Every unit ships with identical firmware. Commissioning configures it, not flashing. |
| 6 | **Installers sign in.** Mr Sparky's own electricians first; any licensed electrician later. | The QR is public. Signing in is what stops a stranger running tests on a unit. |
| 7 | **Floor plans are optional.** Domain is tried automatically. A manual save from realestate.com.au is the fallback. Otherwise sketch on site, or skip. | Useful when found. Never a reason to hold up an install. |

---

## 2. Serial numbers and the register

- **Format:**
  - The unit name is `smoke-alert-NNNN`, four digits, sequential from 0002. The bench unit stays `smoke-alert-bench-01`.
  - Printed as **SA-NNNN**.
- **Never reused.** A retired serial stays retired, because its history (tests, alarms, compliance records) belongs to that number forever.
- **The register is one record per serial, created by `newunit.ps1`:**

| Field | Set when |
|---|---|
| Serial, built date, firmware version, certificate ID | Built (bench setup) |
| Bench test result (SETUP.md part A checks) | Bench tested |
| Status: `built` → `in stock` → `allocated` → `installed` → `claimed` → `retired` | Each step |
| ServiceM8 job number | Allocated to a job |
| Address, installer name and licence, commissioning record | Installed |
| Owner and contacts | Claimed |
| Retired date and reason | `removeunit.ps1` |

- **Lives in:** a DynamoDB table alongside `smoke-alert-tests`, keyed by serial. A CSV export covers stock takes.

---

## 3. The sticker and the QR code

**On the unit (permanent label):**
- Mr Sparky logo
- **SA-0002** in large print
- A QR code linking to `https://<smoke site>/u/SA-0002`
- A support phone number

There's **no** claim code on the unit.

**On the owner's card**, left at handover with a duplicate kept in the office:
- the serial
- the **claim code**: one-off, short, e.g. `K7F-29Q`. Spent once used.
- how to claim, plus a support number

The QR code shows each person something different:

| Who scans | What they see |
|---|---|
| **An installer, signed in** | The commissioning checklist for that unit (section 7) |
| **The owner, with the claim code** | Claim the unit, add address details and contacts |
| **The owner, already claimed and signed in** | The unit's page: status, history, "Test now" |
| **Anyone else** | "This is a Mr Sparky Smoke Alert monitor", plus the support number. No data and no controls. |

Printing: `newunit.ps1` generates the QR label and the owner card at build time, as a PDF to print on label stock.

---

## 4. Factory defaults

What a unit does fresh out of the box, or after a factory reset:

| Setting | Default |
|---|---|
| Site name | blank. Alerts read "SA-0002: …" |
| Wi-Fi | none. 4G only |
| Customer contacts | none |
| **Alarm detection** | **On** |
| **Where alerts go** | **Mr Sparky monitoring only** (decision 3) |
| Admin SMS number | none. Commands go over data |
| Hotspot password | per-unit, printed on the owner card (replaces the shared bench password, which is held in Secrets Manager `smoke-alert/firmware/wifi-setup-pass`, never written in files) |

The office treats an alarm from an unconfigured unit as real. They look up the serial in the register and phone whoever is on file for that address.

---

## 5. Getting a unit back, and factory reset

*Revised 15 Nov 2026.* When someone stands at a unit, they usually need to **get it back online**, not to wipe it. A reset doesn't restore a lost link. So the on-site action opens the **setup hotspot**, and the full wipe is mainly an office command.

### When each is used

| Situation | What to do |
|---|---|
| The customer changed their Wi-Fi, or the unit is offline and someone is on site | **Open the setup hotspot** (jumper, or IO0 on the bench) and enter the new Wi-Fi from a phone |
| The unit is online and its Wi-Fi needs changing | Remote `WIFISETUP`. Nobody needs to visit. |
| Settings look wrong or the unit misbehaves | Re-send the settings from the portal first, then restart |
| **A unit is reused:** moved to another property or returned to stock | **Factory reset**, which wipes the last home's Wi-Fi and contact numbers (privacy). Or re-flash it in the workshop, which wipes everything. |
| Settings are corrupted and re-sending didn't fix it | Factory reset, as a last resort |
| Bench testing | IO0 long hold. Quick return to a known state. |

### What a factory reset does

| Wipes | Keeps |
|---|---|
| Wi-Fi networks and passwords | The unit's identity (certificate) and SIM settings, so 4G comes back by itself |
| Local settings and saved numbers | Its owner link in the portal. Unlinking is a portal action only. |
| | Its history and compliance records |

**Communication during and after a reset:**
- **During:** the unit restarts and is off both links for about a minute. An alarm in that minute isn't reported (the same as any restart).
- **After:** 4G reconnects by itself. **Wi-Fi stays off** until someone sets it up again.
- **Reporting:** every reset reports in, e.g. `🔄 SA-0002 factory reset (remote)`, to Mr Sparky and, once alerts are routed to owners, to the owner. A reset never goes unnoticed.
- **Watchdog:** it knows about resets and reports "Wi-Fi not set up since reset" instead of "Wi-Fi offline".

### Remote factory reset (office)
The office sends `FACTORYRESET`. **First the unit checks it will still be reachable afterwards:**
- If 4G isn't connected, or the signal is below 10/31, it **refuses** and replies `4G too weak, reset would lose contact`. Without this, a site that relies on Wi-Fi could be cut off completely, needing a visit.
- `FACTORYRESET FORCE` overrides the check. Use it knowingly, e.g. when an electrician is on site.

### On site: the jumper (production board)
Electricians only. **The box has to be opened, so mains isolation rules apply.**

**Opens the setup hotspot (the normal use):**
1. **Power off.** Isolate the circuit and wait 5 seconds.
2. **Fit the jumper** on the SETUP pins.
3. **Power on.** The light shows the **"setup"** pattern and the unit opens its hotspot, `SmokeAlert-SA-0002`. The password is on the owner card and the inside of the lid.
4. **Remove the jumper.** The hotspot stays open for 10 minutes.
5. Join the hotspot from a phone and pick the Wi-Fi network. Telegram shows `Wi-Fi link up`.

**Option: factory reset from the jumper.** Decide this when the production board is designed. It's only needed if a wipe must be possible without the office.
- At step 4, **leave the jumper in** instead of removing it.
- After 30 seconds the light changes to the **"reset armed"** pattern.
- **Remove the jumper within the next 30 seconds**, and the unit factory resets, then opens the hotspot.

What stops this happening by accident:

| If… | Then… |
|---|---|
| The jumper is removed at step 4 as normal | Hotspot only. Nothing is wiped. |
| The jumper is left in and forgotten | Nothing more happens after the reset window closes. It never loops or resets repeatedly. |
| The jumper is fitted while the unit is running | Ignored. It only counts at power-up. |

If this option is **not** adopted, the jumper only ever opens the hotspot. Factory reset is then office-only (remote, or re-flash in the workshop).

### On site: the IO0 button (bench test board only)
The test board has a free **IO0** button. All holds are made *while the unit is running*. Holding IO0 at power-up is the board's firmware-download mode, and that's left alone.

| Hold | Does |
|---|---|
| **3 seconds** | Opens the setup hotspot for 10 minutes |
| **10 seconds** | Factory reset (no 4G check, because someone is at the bench) |

The test board has no light the firmware controls, so the result shows in Telegram and the serial log.

Pin position, light patterns and timings get fixed with the production board. The jumper steps and light patterns go on the inside of the lid.

---

## 6. Settings live in the cloud

- **Master copy:** the portal holds each unit's settings (site name, contacts, Wi-Fi, test schedule).
- **Sending changes:** they go to the unit over its data link. The unit confirms, and keeps a copy in its own memory so it works through an outage.
- **Nobody touches a unit to reconfigure it.** The installer's checklist and the owner's portal both just change the master copy.
- **After a factory reset:** the unit only gets its settings back if someone re-sends them from the portal. The reset really is a fresh start.
- **This replaces today's build-time settings:** at the moment `SITE_NAME` and `ADMIN_NUMBER` are compiled into each unit by `newunit.ps1`.

---

## 7. The installer's commissioning checklist

The installer scans the QR on site, signed in, and the checklist opens for that unit.

| Step | What the installer does | What the page shows |
|---|---|---|
| 1. Job | Confirms the address (pre-filled from the ServiceM8 job) | The floor plan, if one was found (section 8) |
| 2. Online | Powers the unit | Live: "SA-0002 online via 4G" |
| 3. Signal | Nothing; it's read automatically | Signal and a pass/warn. **Pass ≥ 15/31, warn 10–14, fail < 10** (to confirm in the field) |
| 4. Wi-Fi | Enters the site's Wi-Fi, or skips it | "Wi-Fi link up, -NN dBm" |
| 5. Alarms | For each alarm: **tap its spot on the plan** (or pick level and room), **press TEST on it**, take a photo | Each alarm ticks off live when its press arrives |
| 6. Remote test | Taps "Run remote test" | "PASS, sounded after N s" |
| 7. Location check | Reviews any flags | e.g. "No alarm recorded on Level 2", "Bedroom hallway missing" (rules per state) |
| 8. Sign off | Name and licence number. Confirms the bench-only wiring is not present | Commissioning record saved; unit status becomes `installed` |

**The record is the compliance document:**
- the floor plan with numbered pins
- each alarm's location, photo and test result
- signal, Wi-Fi and remote test time
- the installer and their licence

The software **flags** gaps. The **electrician signs off.** The software never certifies compliance by itself.

**Handover:** the owner card goes to the owner (or the agent). The first test record becomes the start of the property's history.

---

## 8. Floor plans (Domain)

**Looking for a plan when a job is booked:**

1. **Domain API (automatic):** address → Domain property → floor plan from a past listing.
2. **No result:** a "Find plan" button opens a realestate.com.au search with the address pre-filled. Someone saves the image to the job. *This step is manual only. Never automate lookups on realestate.com.au: they block bots, and it would break when needed most.*
3. **Nothing found:** "No plan, sketch on site". Plans are never mandatory.

**Where the plan can appear:**

| Use | Plan shown? |
|---|---|
| Job record and the installer's checklist (internal) | Yes |
| Compliance report sent to an agent, landlord or owner | No. It gets the alarm list, photos and results, plus our own simple sketch with pins, unless the agent supplied the plan themselves. |

Every record that uses a Domain plan shows **"Floor plan by Domain"** with a link to the property's Domain page. We promised Domain this in the application.

**Domain account (set up 15 Nov 2026):**

| | |
|---|---|
| Sign-in | developer.domain.com.au, as steven.sukar@mrsparky.com.au |
| Team | "Oscar 4G" |
| Project | "Oscar 4G – floor plan lookup" |
| Credentials | OAuth client-credentials. Stored in AWS Secrets Manager as `smoke-alert/domain-api` (us-east-1) and in Steven's Passwords app. **Never in chat, code or files.** Checked 15 Nov: Domain issues tokens. |
| Approved now | Listings Management – Sandbox (test data, 500 calls/day) |
| Waiting on Domain | **Properties & Locations** and **Agents & Listings**. Until approved, address lookups return 403 "Operation not permitted on project". The same credentials will work once approved; nothing to redo. |
| Endpoints we'll use | Address Suggestions (`/v1/properties/_suggest`): address → property ID. Then `/v1/properties/{id}`: property details and photos, including any floor plan. |

What we promised Domain in the application:
- one lookup per booked job
- no bulk downloading
- no republishing
- attribution and link

A **"Smoke alarm monitored"** listing badge is offered as a partnership idea, **only with the owner's consent**. The pet-owner angle is "tenants get an instant alert if an alarm sounds while their pet is home alone". **Wording rule:** say "alerts you instantly", never "keeps your pet safe".

---

## 9. Life of a unit

```
built ─ bench tested ─ in stock ─ allocated to job ─ installed ─ claimed by owner
                                                          │
                                   moved / replaced ──────┤ (office unlinks in portal)
                                                          │
                                                       retired (removeunit.ps1, serial never reused)
```

**Linking each install to a ServiceM8 job** means the install is booked, billed and tracked like any other job. The commissioning record attaches to that job.

---

## 10. Manuals to write

| Manual | For | Contents | When |
|---|---|---|---|
| **Bench setup** | Mr Sparky office/workshop | Exists: `SETUP.md` part A. Add sticker printing and the register once built. | Update when built |
| **Installer manual** | Electricians | Compatible alarms, choosing the spot, fitting (needs production design + safety review), scan-and-commission walkthrough with screenshots, jumper reset, troubleshooting (no signal, offline, alarm not detected) | Draft after the checklist page exists. The fitting section after the safety review. |
| **Office manual** | Office staff | Register and stock, allocating units to jobs, remote commands, responding to an alarm from an unconfigured unit, moves and replacements, unlinking owners, retiring units, Domain plan lookup and manual fallback | With the register and portal screens |
| **Owner guide** | Customer, landlord, agent | Leaflet plus a web page: what the unit does, claiming with the card, adding contacts, what alerts look like, "Test now", what to do on an alarm, support | With customer sign-in. Needs the product name first. |
| **Inside-lid label** | Anyone who opens the box | Jumper steps (hotspot, plus reset if that option is adopted), the hotspot password, light patterns, a "isolate before opening" warning, the serial | With the production board |

---

## 11. What has to be built, in order

1. **Register table**, with `newunit.ps1` and `removeunit.ps1` writing to it.
2. **Firmware:**
   - factory defaults (decision 3)
   - settings from the cloud instead of compiled in
   - `FACTORYRESET` with the 4G check and `FORCE`; the jumper / IO0 hotspot; IO0 bench reset
   - reset reporting, and the watchdog knowing about resets ("Wi-Fi not set up since reset")
   - a per-unit hotspot password
3. **Sticker and owner card PDF** from `newunit.ps1`, including the claim code.
4. **QR landing page** with the four views (section 3), on the smoke site, not the live portal.
5. **Installer sign-in** (Mr Sparky staff first) and the **commissioning checklist** (section 7).
6. **Floor plan lookup:** Domain once approved, the manual fallback before that.
7. **Owner claim and contacts**, plus per-unit alert routing in `cloud/ingest` (needs the dedicated alert number).
8. **The manuals** (section 10), written as each piece lands.

---

## 12. Still to decide

- **Product name and brand.** The owner card, sticker and owner guide wait on it.
- **Signal thresholds.** 15/10 are suggested. Confirm them from real installs.
- **Location rules per state.** NSW first. Have them checked by someone who knows AS 3786 / the state regulations before the software flags anything.
- **Opening to outside installers** (licence check, approval). Later.
- **Who can unlink an owner.** Office only, or the owner too?
- **Jumper pins, flash patterns and timings.** Fixed with the production board.
- **Whether the jumper can also factory reset** (the option in section 5). Only needed if a wipe must be possible without the office.

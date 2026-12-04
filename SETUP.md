# Smoke Alert: setting up, installing and handing over a unit

Three procedures, in the order a unit goes through them:

| Part | Who | Status |
|---|---|---|
| **A. Set up a new board** | Mr Sparky, at the bench | **Ready to use.** Scripted and tested 13 Nov 2026 |
| **B. Install on site** | Licensed electrician | **DRAFT.** The fitting steps are not written yet. Do not install in a home until they are |
| **C. Hand over to a new user** | Office plus the customer | **Outline only.** The portal side isn't built yet |

**Where this is heading:** `COMMISSIONING.md` covers serial numbers, the QR sticker, the installer's scan-and-commission checklist, factory defaults and the jumper reset. It was agreed 15 Nov 2026, isn't built yet, and replaces parts B4–B5 and C once it is.

Test boards only. The production security locks (flash encryption, secure boot, DESIGN.md section 6) are permanent and are **not** part of this procedure.

---

## A. Set up a new board

### You need
- The board, its LTE aerial, and a USB-C cable to the PC.
- A data SIM.
- This PC. It already has the AWS CLI signed in, arduino-cli at `Documents\sniffer-tools\arduino-cli\`, and the ESP32 core installed.
- The board plugged in on a known COM port. The bench unit uses `COM5`, and Device Manager shows yours.

### 1. Pick the unit's name
`smoke-alert-0002`, `smoke-alert-0003` and so on: lower case, digits and dashes.
- **The name is permanent.** It's how AWS, the watchdog, test records and Telegram identify the unit.
- **Never reuse a retired name.**

### 2. Run the setup script
From `Documents\smoke-alert-firmware`:

```
pwsh -File newunit.ps1 -Unit smoke-alert-0002 -Site "Bench test" -Port COM5 -Flash
```

| Option | Meaning |
|---|---|
| `-Site` | Starts every message from the unit. Up to 40 characters. Default "Bench test". |
| `-Admin +61...` | A phone that receives the unit's texts and can text it commands. Leave it out for none, which is normal: commands go over data (step 6). Frankie's line is refused unless the site is "Bench test". |
| `-Flash` | Compile, **erase** the board, then upload. The erase wipes old saved numbers and Wi-Fi, which is intended. |
| `-CompileOnly` | Build without touching a board. |
| `-NoWatch` | Don't add the unit to the hourly watchdog. |

Close any serial monitor on the port before `-Flash`. The erase needs the port.

**What the script does:**
1. **Registers the unit in AWS IoT.** It creates two things, `<unit>` for the 4G link and `<unit>-wifi` for the Wi-Fi link, and one new certificate for both, with the `smoke-alert-unit` policy attached.
2. **Saves the unit's keys in AWS Secrets Manager** (`smoke-alert/device/<unit>/key` and `.../cert`, us-east-1), the master copy, the moment the certificate is made. `certs\<unit>.*` is the local working copy. If the two ever disagree the script stops. On a new PC it rebuilds `certs\` from Secrets Manager. (OSC-010)
3. **Builds a copy of the firmware for this unit only.** It goes in `certs\builds\<unit>\` with this unit's `secrets.h` (key, certificate and the Wi-Fi setup hotspot password, all from Secrets Manager), site and admin number. `SmokeAlert\` itself, and the bench unit's settings, are never changed. The one exception: `-Unit smoke-alert-bench-01 -SketchSecrets` rewrites the bench sketch's own `SmokeAlert\secrets.h`. `SmokeAlert\secrets.example.h` shows its shape with placeholders.
4. **Adds the unit to the watchdog**, which posts to Telegram if it goes offline, freezes or restarts, plus an 8am summary.

The script is safe to run again for the same unit. It reuses what exists and never issues a second certificate.

> `certs\` holds private keys. Never email, upload, commit or paste anything from it.

### 3. Fit the SIM and aerial, then power up
SIM in (power off), LTE aerial on, then USB power.

### 4. Check it's online (allow about 1 minute)
- **Telegram (Contractors group):** `🔌 smoke-alert-0002: Unit started …`.
- **No message after 3 minutes:** check the SIM is seated, the aerial is on and the SIM has data. Watch the serial output for `MQTT connected to AWS IoT as smoke-alert-0002`.

### 5. Check the signal
```
pwsh -File sendcmd.ps1 -Unit smoke-alert-0002 -Cmd STATUS
```
- The reply arrives in Telegram with `signal NN/31`.
- The bench gets 23–26.
- Write the reading down (step 8).

### 6. Join Wi-Fi (if the site has it)
```
pwsh -File sendcmd.ps1 -Unit smoke-alert-0002 -Cmd WIFISETUP
```
1. On a phone, join **SmokeAlert-Setup** (password `mrsparky1`) within 10 minutes.
2. Pick the network and enter its password. **Check the password field isn't blank**, because a blank save happened once on the bench.
3. Telegram shows `Wi-Fi link up (network, -NN dBm)`.

### 7. End-to-end checks
Do these with an alarm wired to the board, on the bench rig.

| # | Do | Pass when Telegram shows |
|---|---|---|
| 1 | Press TEST on the alarm | `🔥 SMOKE ALARM ACTIVATED`, then `✅ cleared`. Each appears **once**, not once per link. |
| 2 | `sendcmd.ps1 -Cmd ALARMTEST` | `🧪 ALARM TEST PASS, sounded after N s` |
| 3 | `sendcmd.ps1 -Cmd "WIFIOFF 3"`, then press TEST within 3 min | The alarm arrives `(via 4G data)` |
| 4 | Wait 3 min | `Wi-Fi link up` again, by itself |
| 5 | `sendcmd.ps1 -Cmd PING` | `PONG` |

Commands go over 4G by default. Add `-Wifi` to send one over Wi-Fi. Full command list: top of `sendcmd.ps1`.

### 8. Record it

| Unit | Date | By | Signal /31 | Wi-Fi network / dBm | Checks 1–5 | Notes |
|---|---|---|---|---|---|---|
| | | | | | | |

### Retiring a unit
```
pwsh -File removeunit.ps1 -Unit smoke-alert-0002
```
- **Revokes and deletes its certificate.** The unit can never connect again.
- **Deletes both things** and takes the unit off the watchdog.
- **Moves its keys and build to `certs\retired\`.** Nothing is deleted.
- It asks before retiring the bench unit.

### Known gaps (bench stage)
- **Every alert goes to the Contractors Telegram**, whichever unit sent it. Customer texts are off until there's a dedicated alert number (part C).
- **Every unit uses the same setup hotspot password** (`mrsparky1`). It needs to be per-unit before customers have them.
- **No QR or claim code is printed yet.** The agreed design is in `COMMISSIONING.md` section 3.
- **The admin number is built into the firmware.** Changing it means re-running with `-Flash`.
- **Bench-only wiring:** the direct IO21 test wire and the N–GND bridge exist on the bench rig only. A board that leaves the bench must have neither.

---

## B. Install on site — DRAFT

> **Not for use in a home yet.** Section 3 is a placeholder until the production interface board and the electrical safety review (DESIGN.md section 8a) are done. A unit built from the bench wiring must not be installed.

### 1. Before the job
- The unit has passed part A and is booked to this address.
- **Check the alarms are compatible:** hardwired, 240 V, interconnected. Emerald hybrid is proven so far. Note the brand and model of every alarm.
- Count the alarms and note where each one is. They become the customer's alarm list.
- Bring a phone to check signal, plus the customer's Wi-Fi details if they have Wi-Fi.

### 2. Choose the spot
- Close to an alarm on the interconnect, away from metal enclosures, with the best 4G signal you can find. Check signal before fixing anything.

### 3. Fit — PLACEHOLDER
*To be written from the approved production design. It will cover:*
- isolation and proving dead
- connection to the interconnect
- mounting and clearances
- labelling
- restoring power

### 4. Commission
For now the office runs these commands. Call them and they'll watch the Contractors Telegram.
1. **Online:** `Unit started` appears in Telegram.
2. **Signal:** `STATUS`. Record it. Aim for 15/31 or better, and talk to the office before leaving if it's below 10. *(Thresholds to confirm.)*
3. **Wi-Fi**, if available: `WIFISETUP`, then join from the customer's phone or yours (part A, step 6).
4. **Every alarm detected:** press TEST on **each** alarm in turn. Each press gives one `🔥` then one `✅`.
5. **Remote test:** `ALARMTEST` gives `PASS, sounded after N s`. Record N.
6. **Power loss:** *(once mains sensing is fitted)* switch the circuit off. `⚡ mains lost` appears, then `restored` when it's back on.

### 5. Hand over
- Show the customer the unit and explain what it does. Leave the hotspot and support details. *(Leaflet to be written.)*
- Office: send the customer their first test link (`cloud\inspect\newtest.ps1`). The record it saves is the first entry in their history.

### Commissioning record

| Address | Unit | Date | Electrician / licence | Alarms (brand, model, location) | Signal | Wi-Fi | Each alarm detected | Remote test s |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

---

## C. Hand over to a new user — OUTLINE (not built)

### Today
A unit has no owner. Its alerts go to the Contractors Telegram, and the only per-unit settings are its site name and admin number, both built into the firmware.

### Target (DESIGN.md section 5)
1. Part A prints a sticker: a QR code with the unit's name and a one-off claim code.
2. The customer, or the installer with them, scans it and signs in or creates an account.
3. They claim the unit, then enter the address, alarm locations (from part B, step 1) and contacts: who gets texts, in what order.
4. They set Wi-Fi from the portal instead of the hotspot. *(Later: Bluetooth from the app.)*
5. They get a confirmation test and see it in their history.
6. They can see history, "Test now" and test records. The landlord or agent can see compliance records.

### What has to be built first
- [ ] A **dedicated Twilio alert number.** Alerts must never come from Henri, Charlie or Frankie.
- [ ] **Unit and contact records** in the portal (owner, address, alarms, contacts, roles).
- [ ] **Per-unit routing** in `cloud/ingest`: alerts go to that unit's contacts, not one group.
- [ ] **A claim code** generated in part A, plus the sticker.
- [ ] **Customer sign-in** and the claim screens.
- [ ] **Remote Wi-Fi setup**, and a per-unit hotspot password.
- [ ] **Test links** issued from the portal instead of `newtest.ps1`.

Roles to decide: installer, tenant, landlord, agent, owner. Who can see, who gets alerted, who can run a test.

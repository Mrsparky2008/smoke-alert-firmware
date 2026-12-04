# RF status path: bench characterisation

Status: rig ready, no frames captured yet (12 Nov 2026).

## Where RF sits (decided)

- **The alarm trigger stays wired**: the own opto board on I/N into GPIO32 (DESIGN.md 8b). RF never sends the alarm alert.
- **RF is status only, on a best-effort basis**: which head fired, test presses, low battery, fault/end-of-life and tamper, for whatever each brand actually transmits. If a frame is missed, the status is a bit stale. A fire is never missed.
- **It detects events, not link health.** Alarms send no heartbeat, so silence on RF means nothing. Say this wherever the feature is described.
- **It is a convenience tier.** Never sell it with the same reliability promise as the wired input.
- If a brand turns out to use real encryption or true rolling codes, that brand stays wired-only.

## Two corrections to the handoff

1. **868 MHz is unlikely on AU-market alarms.** 868 is the European band. Australian low-power devices use **433.05–434.79 MHz** or **915–928 MHz**. Find the band with the SDR++ waterfall before assuming anything. The CC1101 covers both 433 and 915 MHz.
2. **Pin budget on the LILYGO.** The CC1101 needs SPI (SCK, MISO, MOSI, CS) plus GDO0, and ideally GDO2: 5–6 pins. The mic already uses 18/19/23, so only GPIO22 is free. Options:
   - share the SD-card pins if no card is fitted (check LilyGO's utilities.h first)
   - set `USE_MIC 0` on an RF bench build
   - give the RF receiver its own small ESP32 that reports to the main board over UART

   For the custom production board, add the CC1101 pins to the spec.

## Rig

- RTL-SDR on the WinUSB driver (`sniffer-tools/zadig-2.9.exe`, once per dongle). It was not plugged in on 12 Nov.
- `sniffer-tools/sdrpp`: waterfall, used to find the frequency.
- `sniffer-tools/rtl_433`: capture and pulse analysis.
- SR-201 relay channel 1 on the Emerald I line, through `bench-relay.mjs`, so the interconnect trigger is repeatable and timestamped.
- Later: Universal Radio Hacker (URH) for lining up bits across captures.

## Procedure

**1. Find the band (SDR++).** Tune 433.92 MHz with about 2 MHz span and press TEST. Nothing there? Try 915–928. Write the centre frequency and the modulation's look (OOK = on/off bursts, FSK = two tones) in the log below.

**2. Capture each event, at least 3 times per unit.**

```bash
node rf/capture.mjs --label emerald-A-test --freq 433.92M --seconds 40
```

```bash
node rf/capture.mjs --label emerald-A-interconnect --trigger relay --relay-seconds 5
```

| Event | How to cause it | Capture label |
|---|---|---|
| Test button | press TEST on head A, then head B | `<brand>-<unit>-test` |
| Smoke / activation | smoke spray if the brand allows; otherwise the interconnect via relay | `<brand>-<unit>-alarm`, `-interconnect` |
| Hush / silence | press during an alarm | `<brand>-<unit>-hush` |
| Low battery | bench supply on the battery terminals, wound down slowly | `<brand>-<unit>-lowbat` |
| Tamper / removed from base | twist off the base | `<brand>-<unit>-tamper` |
| Pairing / learn | the brand's pairing procedure | `<brand>-<unit>-pair` |
| Idle | 10 minutes, nothing touched | `<brand>-idle` (confirms there is no heartbeat) |

Some events may never be transmitted (some alarms only chirp low battery locally). A clean idle capture alongside a silent low-battery capture is the evidence for that.

**3. Map the frame.** For each brand, line up `*.analysis.txt` bits across captures:

- bits that differ between head A and head B but stay fixed per head → **unit ID**
- bits that differ between test, alarm and low battery on the same head → **event type**
- bits that change on every send → counter, rolling code or checksum. Check whether a simple CRC or XOR explains them before treating them as a rolling code.
- repeats per burst and the gap between bursts. Firmware uses the repeats for confidence (act on 2+ matching frames, not 1).

Record the result in a table per brand here: band, modulation, bit timing, preamble/sync word, field layout.

**4. Then firmware:** CC1101 configured from those numbers (frequency, OOK/2-FSK, data rate, sync word). Receive, check the frame, identify the head by its ID, classify the event, update status. This goes in a task separate from the wired ISR, so a stuck radio can never delay the alarm input.

## Emerald RF module hardware (12 Nov 2026)

The removable RF module in the Emerald base is a **radio only**. It carries a **Holtek BC3602** sub-GHz FSK transceiver (315/433/470/868/915 MHz, ≤250 kbit/s), crystal Y1, RF matching and the ATT1 spring antenna. There is no MCU on the module, so the alarm's main MCU drives the BC3602 over 3-wire SPI (CSN, SCK, SDIO) plus GIO interrupt lines, through **CON1 (2×4 header)**. A row of 9 pads beside CON1 carries the same nets. Plan: put a Lonely Binary 8ch/24 MHz logic analyzer (PulseView, fx2lafw) on CON1 to read the register setup and every TX/RX FIFO byte. **Only with 240 V disconnected**, because the base board is a non-isolated capacitor-dropper supply.

## Capture log

| Date | Brand / model | Band | Modulation | Notes |
|---|---|---|---|---|
| 12 Nov 2026 | Emerald 240 V (PCB CSS693 V1.0, removable RF module), paired to SafeLink | **~433.30 MHz** (not 433.92) | **2-FSK, 100 kbit/s** (10 µs bits, NRZ), deviation about ±30 kHz | TEST must be held down. While held, the alarm sends **the same ~1.2 ms packet every 1.8 ms** (~555/s) continuously. Packet = ~38+ bits of 0x55 preamble, then about 9 bytes, identical across thousands of repeats; one bit toggled between two copies in g005. Decode with `-Y minmax -X 'n=emerald,m=FSK_PCM,s=10,l=10,r=1000'`. Capture `captures/2026-11-12T00-01-49-emerald-alarm-test-button`. |
| 12 Nov 2026 | Same alarm, Test pressed in the SafeLink app (the alarm sounded) | 433.30 MHz | same | **First a single short packet from the hub (g001), then the alarm floods its own packet**, identical to the physical-TEST packet. The hub and alarm packets share the sync `0x2927` after the preamble, the next ~16 bits (probably the network ID) and the tail `…47 06 aa 82`, and differ in about one byte (probably the message type or sender). Bit slips in the 10 µs slicing make the exact boundaries tentative; confirm in URH. Capture `captures/2026-11-12T00-08-20-emerald-safelink-app-test`. |
| | Brooks/Ei UK kit (1 gateway + 2 alarms, bought in UK) | 868 MHz expected | | Learning set only. Can't be sold or installed here. Keep powered sessions short: 868 isn't an AU band. Main question: is it two-way, and what does the gateway's status query look like? |

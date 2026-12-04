# Oscar-4G stacked set, rev D

Three boards on one set of nylon M3 standoffs through the 4G board's four holes:

```
   4G board (T-A7670)   battery holder UP, components facing down, its own pin headers pointing down
        |  ~11 mm: its 16-pin headers into the deck's 8.5 mm sockets
   ELV DECK (36 x 110.5)   extra-low voltage only: 2 x 16 sockets, R3, C1, J5
        |  15 mm suggested + insulating sheet: J5 link, 8 ELV pins (stacking pins or a short jumper lead)
   BASE (84 x 120)         everything mains: terminal, fuse, both supplies, alarm input, optos, barrier
```

![base](base-top.png) ![deck](deck-top.png)

## The rules this layout keeps

- **The four stack holes go straight through all three boards** at the same positions (the 4G board's
  27.81 × 105.56 mm pattern, made exactly symmetric because the 4G board is mounted flipped). The standoffs
  carry the weight; nothing sits in a ~7 mm circle around any stack hole.
- **Only ELV crosses between boards.** J5 is the only link: 1 VBUS, 2 VBUS, 3 GND, 4 GND, 5 IO32, 6 IO21,
  7 IO39, 8 GND. On the base it sits in the LV strip, below the barrier.
- **Tall parts stay out from under the stack.** Both Mean Wells and the fuse are on the base's right-hand part,
  so the fuse can be changed without taking the stack apart.
- **The 4G board stays on top, battery up**, so the battery and its switch are reachable. Its SIM holder then
  faces down, about 11 mm above the deck: if it's an edge-loading slot the card goes in from the side;
  otherwise undo the four top screws and lift the board off.

## Checks done

| | Base | Deck |
|---|---|---|
| Routing | complete, 0 unconnected | complete, 0 unconnected, GND poured both sides |
| DRC | clean (only: opto outlines printed over the slot, as on rev B/C) | clean (only: stack-hole zone touches the socket outline at the top corners: the 4G board's own geometry; a 5.5 mm nylon hex clears) |
| Isolation | **6.02 mm PASS** (`check_isolation.py`, needs ≥ 6) | no mains on the board |

4G board data from the maker: outline and holes from `dimensions/esp32/T-A760X-ESP32.dxf`, pin functions from
`schematic/esp32/T-A7670X-V1.4.pdf` (LilyGo-Modem-Series repo). **Check the hole pattern and header rows on
your actual board with calipers before ordering** (the drawing is labelled V1.x; yours is an R2).

## Changes from rev C (same circuit otherwise)

- No RJ45: the deck plugs straight onto the 4G board's own headers.
- Mains sense now reads **5V_IN, before the ideal diode** (rev C read VBUS after it). USB on the 4G board can no
  longer look like mains. Same divider, so `MAINS_ON_MV = 1500` still applies.
- R3 and C1 (the IO32 pull-up) moved to the deck, next to the 4G board's 3V3.

Firmware: no change (IO32 alarm, IO39 mains sense, IO21 HIGH = remote test).

## Parts

Base: as rev C (`../opto-interface-rev-C/README.md`) minus J3, R3, C1, plus **J5: 1×8 female socket 2.54 mm**.
Deck: **2 × 1×16 female socket 2.54 mm** (8.5 mm tall), **R3 10k 1206**, **C1 100n 1206**, **J5: 1×8 male header**.
Hardware: nylon M3 standoffs (deck→4G board ~11 mm to suit the sockets; base→deck 15 mm), an insulating sheet
(polycarbonate or fish paper) between base and deck.

## To order

Upload `oscar-4g-stack-rev-D-base-gerbers.zip` and `oscar-4g-stack-rev-D-deck-gerbers.zip` to JLCPCB as two
designs. Base reads 84 × 120 mm, deck 36.13 × 110.54 mm, both 2 layers. Confirm the slot on the base.
Both are over 100 mm in one direction, so they're above JLC's cheapest size band.

## Rebuilding

```
python build_base.py place   ; java -jar freerouting.jar --gui.enabled=false -de base.dsn -do base.ses --router.autorouter.max_passes=30 ; python build_base.py import
python build_deck.py place   ; java -jar freerouting.jar --gui.enabled=false -de deck.dsn -do deck.ses --router.autorouter.max_passes=30 ; python build_deck.py import
kicad-cli pcb drc --refill-zones --save-board deck.kicad_pcb
python check_isolation.py
```

# LED Court rev A: design review and part-count reduction

Scope: the revision A package in this repository (KiCad sheets, schematic PDF, BOM, pin list, guide and
the `checks/` model inside `LED-Court-5mm-rev-A.zip`).

## Summary

- **No wiring or logic errors found in rev A.** The KiCad sheets, the exported pin list and the circuit
  model in `checks/design.py` agree pin for pin. The game, display and timing behaviour matches the guide.
  The findings are three documentation or drawing issues and three things to check on the bench.
- **Proposed rev B: 66 → 43 DIPs and 658 → 608 placed parts** (274 → 224 if you leave out the 384 matrix
  LEDs). It uses only part types that are already in the rev A BOM. The display, frequencies, currents,
  connectors and game rules are unchanged. Rev B passes the original reference model, and its next-state
  and display logic is identical to rev A over 121.8 million game cases and 1.9 million display cases.
- **Optional further savings**, which have trade-offs or need bench work, are listed in section 4. Fitting
  resistor networks alone would remove about 75 more placements.

Rev B exists as a verified circuit model and BOM (`review/rev-B/`). The KiCad sheets, PDF, pin list and
guide have **not** been regenerated for it yet.

## 1. What was checked

| Check | Result |
|---|---|
| `checks/verify.py` (rev A's own digital model) | Passes: 30,784 game cases, 38,016 display cases, 3,200 master periods |
| `LED-Court-pins.csv` against `checks/design.py` | 2,201 of 2,201 pins match |
| KiCad sheets against `checks/design.py` (new `review/check_kicad_netlist.py`, which reads wires, labels, junctions and pins directly from the `.kicad_sch` files) | 2,201 pins, 413 nets, 0 differences. Every unused pin has a no-connect flag. The only extra symbols are the two power flags. |
| `Court.kicad_sym` pinouts against the TI 74LS, onsemi 2N3906 (E-B-C) and Kingbright SA56-11 / 5 mm LED pinouts | All match, including the 74LS20 NC pins, 74LS283 Σ/A/B order, 74LS85 cascade inputs and the display's common-anode pins 3 and 8 |
| Polarity and footprints (LED pad 1 = K, DO-41 pad 1 = K, electrolytic pad 1 = +, TO-92 1-2-3 = E-B-C) | Correct |
| Hand analysis of the analog parts | See below |

Analog sanity numbers (typical values):

- Oscillator: charges through about 222 Ω toward 3.2 V and discharges through 680 Ω. With typical 74LS14
  thresholds of 0.8 and 1.6 V and the input current included, that gives about 29–32 kHz. The guide says
  28 kHz and already covers trimming C1.
- Row PNP: about 5 mA base drive for at most 34 mA collector current (3 LEDs plus the bleeder). The forced
  β is about 7, so the transistor is well saturated. The 1 kΩ pull-up holds it off when the 74LS145 releases.
- LED peak current is (5.0 − 0.2 − 1.95 − 0.25) / 240 ≈ 10.8 mA. Segment current is about 6 mA.
- Fan-out: the worst cases are GAME_CLK (13 clock inputs, about 5.2 mA of the 74LS161A's 8 mA I_OL) and the
  ROW_ADDR and BY bits, which feed five comparators each. All are within ratings.

## 2. Findings in rev A

### Minor issues

1. **The pin list labels shared ICs by their first job only.** The "Function or location" column gives the
   package title for every pin. For example, U1 pins 8–13 (panel Schmitt inputs) and U2 pins 3–6 (paddle
   column sinks) are all labelled "RC oscillator". This can mislead someone checking connections from the CSV.
2. **The repository README points to folders that are only inside the zip.** It mentions
   `KiCad/LED-Court.kicad_pro` and the `checks` directory, which exist only after unzipping.
3. **Overlapping labels on the Panel controls sheet.** At U13 pins 1 and 3, the RESET_N and BTN_L_UP labels
   overlap. Connectivity is correct.

### Worth checking on the first build (risks, not errors)

1. **Brightness.** Each lit pixel averages 10.8 mA × 1/32 ≈ 0.34 mA. If the court looks dim, there is drive
   headroom: lowering the 240 Ω column resistors raises the peak current. Check the 74LS145 V_OL and the
   2N3906 saturation at the new current first.
2. **No reverse-polarity protection on J2.** A reversed 5 V supply would probably destroy most of the logic.
   A shunt diode with a fuse or PTC is the usual cheap fix. A series Schottky would pull the logic supply
   below 4.75 V.
3. **Oscillator overshoot.** Q1 is driven with about 5 mA of base current and released only by 1 kΩ, so its
   storage time can let C1 overshoot V_T+. That lowers the frequency a little. The C1 trimming step in the
   guide already covers this.

## 3. Rev B: fewer parts, same behaviour

### Package changes

| Part | Rev A | Rev B | | Part | Rev A | Rev B |
|---|---:|---:|---|---|---:|---:|
| 74LS85 | 9 | **1** | | 74LS00 | 5 | 4 |
| 74LS04 | 7 | **1** | | 74LS02 | 1 | 2 |
| 74LS08 | 3 | **0** | | 74LS157 | 1 | 2 |
| 74LS10 | 5 | 2 | | 74LS283 | 2 | 3 |
| 74LS74A | 4 | 2 | | 74LS14, 74LS174, 74LS20 | 2, 2, 3 | 1, 1, 2 |
| 74LS161A, 169B, 145, 47, 32, 06, 86A | 5, 5, 5, 2, 3, 1, 1 | unchanged | | **Total DIPs** | **66** | **43** |

Passive parts: 100 nF bypass capacitors drop from 66 to 43 (one per DIP), 2.2 µF from 5 to 4, 220 Ω from
6 to 5, and 4.7 kΩ from 18 to 16. The full list is in `rev-B/LED-Court-BOM-revB.csv`. Reference designators
are renumbered.

### What changed and why it is safe

1. **Adders replace eight comparators and both "+3" adders.** The paddle counters now store the complement
   of the top row (15 − top), so a 74LS283 with carry-in high computes (A − top) mod 16 directly. Because the
   top row is never above 12, a row is on the four-pixel paddle exactly when bits 2 and 3 of that difference
   are both 0.
   - **Display:** one 74LS283 and a NOR per side replace two 74LS85s, the NOR, and the shared +3 adder.
   - **Contact:** a 74LS157 selects the paddle the ball is moving toward (selected by DX), and one 74LS283
     forms Y − top. From that result:
     - MISS = D2 OR D3.
     - The carry gives Y ≥ top, which sets the solo opponent's direction.
     - The rebound aim is majority(D0, D1, DY): the top end sends the ball up, the bottom end sends it down,
       and the middle keeps its direction.

   This also removes the per-side MISS, aim and point gates.
2. **The top-row limit comes from the 74LS169B's own RCO output.** RCO is gated only by ENT and goes low at
   count 15 while counting up, which is top row 0. The row-12 limit becomes OR(bit 2, bit 3). "Exactly one
   button held" becomes an XOR. Each paddle now needs 4 gates instead of about 13, and PLAY moves to ENT.
3. **The game cadence uses master-divider bits 10 and 11.** These bits already form the same two-bit tick
   counter that PHYS_PHASE and AI_DIV implemented, so two flip-flops, an XOR and an AND are no longer needed.
4. **RUN uses one flip-flop instead of two.** A single GAME_CLK edge with RUN low loads every game register.
   The scores, DX and DY are already held asynchronously by RUN.
5. **The inputs are sampled in one stage, clocked by master bit 0.** The game uses each sample one full
   master period (about 35 µs) later. A 74LS flip-flop resolves metastability in nanoseconds, so one stage is
   enough. This removes one 74LS174 and the MASTER_N inverter.
6. **The five 74LS145 kill OR gates are removed.** With BCD3 high, a 74LS145 can only pull Y8 or Y9, and those
   outputs are not connected.
7. **Range facts remove inverters.** The ball's X position stays within 1–22, so:
   - X4 = 1 implies X3 = 0. Each column bank's kill becomes a single NAND2, with no X3 or X4 inverters.
   - X = 1 means bits 4–1 are all zero, and X = 22 means X4 AND X2 AND X1.
8. **The scores share one POINT signal.** The 74LS161A's two count enables pick the side: DX for the left
   score and DX̄ for the right.
9. **RUN holds SHOW low,** so the row decoders no longer need a RUN input.
10. **Free complements and gate re-mapping.** The 74LS74 Q̄ outputs supply DX̄ and RUN̄, and NAND/NOR forms
    replace inverters. All remaining gates pack into 15 glue packages with 2 spare sections, plus 3 spare
    open-collector inverters in the 74LS06.
11. **The 74LS47 BI/RBO pins are left open.** This removes two 4.7 kΩ pull-ups. TI's datasheet allows BI to be
    "open or high" for normal decoding, and RBI is tied high, so RBO never pulls the pin low. *I could not
    reach ti.com from this session, so please confirm this note in the datasheet.* Keeping the two resistors
    is also fine.
12. **The SOLO switch (a maintained switch) keeps only its 10 kΩ pull-up.** The sampler already handles bounce,
    so its 220 Ω resistor, 2.2 µF capacitor and Schmitt gate are removed. The reset's second stage moves to a
    spare 74LS04 inverter fed by the Schmitt output, so all Schmitt functions fit in one 74LS14.

### Differences you could observe (none of them in the game rules)

- RUN (TP4) rises at the first GAME_CLK edge after reset release, about 18 ms later instead of about 55 ms.
  The first ball step follows one tick later instead of two.
- SHOW (TP3) stays low while RUN is low. Before, it toggled during that time, but RUN held the rows off anyway.
- Unchanged: MASTER, row and refresh rates, GAME_CLK, ball and solo speeds, LED and segment currents, J1 and J2
  pinouts, the matrix and footprints, reset and start positions, and every game rule.

### Verification of rev B (`review/rev-B/`)

| Script | What it does | Result |
|---|---|---|
| `verify.py` | Runs the same reference behaviour (`world_step`, copied unchanged from rev A) on the same 30,784 game cases. Also checks 19,008 display cases and a 4,096-period timing run covering reset, dark rows, start-up loads, the first ball step, input sampling and a paddle move. | Pass |
| `equivalence.py` | Runs rev A and rev B side by side over every X 1–22, Y 0–15, DX, DY and both paddles 0–12, times 16 button combinations × 2 modes × 4 cadence states × 4 score situations. Also checks every display case. | 121,831,424 next-state and 1,903,616 display cases identical (about 1 minute) |
| Mutation check | One gate input in rev B deliberately miswired | Caught by both scripts |

Electrical loading is lighter than in rev A. GAME_CLK drops from 13 to 10 clock inputs, and ROW_ADDR and BY no
longer drive five comparators each. Propagation through the new adder paths (about 150 ns) fits easily inside
the 35 µs blank phase and the 37 ms game tick.

Limits of this verification: it is an ideal digital model with no bench test, and the KiCad files are not yet
updated. Item 2 relies on the 74LS169B's RCO being gated by ENT only, which is how rev A's own model treats the
ball X carry. That datasheet behaviour is worth confirming too.

## 4. Optional further reductions (not implemented)

| Option | Saves | Trade-off |
|---|---|---|
| Resistor networks: 24 × 240 Ω and 16 × 680 Ω isolated; 16 × 1 kΩ (common +5 V) and 16 × 4.7 kΩ (common GND) bussed SIPs; 14 × 470 Ω isolated | 86 resistors become about 11 networks (−75 placements) | Different BOM style and layout. Per-resistor power is a few mW. |
| Leave the 16 row bleeders unpopulated | −16 | Without them, the leftover anode charge (about 1 nF at the LED knee) should give no visible ghosting. Keep the footprints and fit the bleeders only if ghosting shows. |
| Remove the four button RC filters and feed the pull-ups straight into the 74LS174 | −8 (4 × 220 Ω, 4 × 2.2 µF) and 4 Schmitt gates | No filtering on the panel leads. Worst case is a one-tick glitch. Switching to active-low inputs costs no gates. |
| Use the classic one-resistor 74LS14 RC oscillator | −4 (Q1 and three resistors) | The frequency then depends on the 74LS14's output-high level and needs R ≲ 400 Ω to start reliably. C1 would be set on the bench. |
| Use a 74LS393 ripple counter for master bits 4–11 | −1 DIP, −1 capacitor | Adds a part type and about 150 ns of ripple delay before GAME_CLK. The timing is fine, but the divider is no longer fully synchronous. |

## 5. Files

- `review/check_kicad_netlist.py` reads the KiCad sheets and compares them with a circuit model. It needs no
  KiCad install. Run `python3 check_kicad_netlist.py <unzipped>/KiCad <unzipped>/checks`.
- `review/rev-B/design.py` is the rev B circuit definition. `python3 design.py` prints the part counts.
- `review/rev-B/verify.py` and `equivalence.py` are the checks above. `design_rev_a.py` is an unchanged copy of
  rev A's `checks/design.py`, used for the equivalence run.
- `review/rev-B/bom.py` and `LED-Court-BOM-revB.csv` are the rev B BOM, in the rev A layout and wording.

If you adopt rev B, the next steps are:

1. Regenerate the KiCad sheets from `rev-B/design.py` and confirm them with `check_kicad_netlist.py`.
2. Run KiCad ERC and refresh the PDF and pin list.
3. Update the guide's parts table and timing notes.

# Where we stopped (2026-12-23) and what to do next

State: no column, an empty loop; line A is HBS; pump and lamps off. Vial 1 holds about 0.9 mL of 0.2 mg/mL BSA in a flat-bottom vial
(about 0.3-0.4 mL of it cannot be drawn: the needle sits about 4-5 mm above the bottom; unconfirmed for this sampler). Vial 2 is the needle wash (water).

## Done and tested on the instrument
- Link, health, methods written and read back (`make_methods.py --verify`), waits, lamp off/on from the Pi, copy and plot, `figures/`.
- BSA 0.2 mg/mL: excitation maximum 283 nm, emission maximum 343 nm (excitation 280 nm), absorbance maximum 278 nm (EXPERIMENTS.md).
- `PI_FIA_EM280_F08_T10` at 0.8 mL/min: 23 bar, cycle 157 s. `--fetch-at-end` and `copy_all.bat` work.

## Open, in this order
1. **Repeatability:** 5 or more injections in a row from one freshly mixed vial (`--vials 1:x:5 --fetch-at-end`). Fluorescein areas jumped 25 % between
   injections 1 and 2 of the wait test and stayed there; not explained. Without this, a kinetic series cannot be trusted.
2. **A series of 4 or more at 0.8 mL/min with the corrected scheduler** (only one injection of it ran; the 0.4 mL/min series produced one full run).
3. **Column oven:** it reported "Left fan failed" for a few minutes and aborted a start. It clears by itself so far. If it returns, look at the module.
4. The emission scan used 280 nm excitation, the nearest method to the 283 nm maximum; `PI_FIA_EM283` is a valid name if the exact wavelength matters.
5. The emission scan starts at 292-295 nm, so its blue edge is cut. Check the range before using widths.
6. Before fitting the Superdex column: `pressure_test.py before` and `total` (never run), then set the limits. 
7. The watchdog (pump off if the Pi goes silent) is not built. The PC has crashed before.
8. A GdnHCl series: dilute the sample in the running buffer (HBS) or the 260/350 nm traces dip below zero; keep every vial at 0.4 mL or more.
9. Not tested: lamp restart after a long standby inside a series (`course --waits` with 3 min or more); the polling interval could drop from 15 s to 5 s.

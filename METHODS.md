# SEC methods and scheduler

Column: Superdex 200 Increase 10/300 GL (24 mL). Buffer: 20 mM HEPES, 150 mM NaCl on channel A.

## Column limits (Cytiva instruction 29-0272-71 AE)
| Limit | Value |
|---|---|
| Column hardware | 5.0 MPa, 50 bar |
| Pressure drop over the gel bed | below 4.0 MPa, 40 bar; individual for each column and can be much lower |
| Flow | 0.75 mL/min recommended, 1.8 maximum (water, room temperature) |

The HPLC measures pressure at the pump only: tubing + column + detectors. The methods stop the pump at 40 bar and the
scheduler stops at 30 bar. Measure the normal pressure on your system and set `--max-pressure` about 5 bar above it.
**20 % ethanol and cold raise the pressure: use a much lower flow, never the 0.8 mL/min methods.**

## Methods in ChemStation
| Method | Use | Settings |
|---|---|---|
| `PI_SEC_RUN` | normal run | 0.8 mL/min, 40 min (32 mL, 1.3 column volumes), 20 uL; UV 280, 260, 350 nm; fluorescence 280 -> 340 nm |
| `PI_SEC_FLSPEC` | run with protein emission spectra | the same, plus emission spectra 300-450 nm, step 5, across peaks |
| `PI_SEC_PRIME` | 8 mL wash | 0.8 mL/min, 10 min |
| `PI_FIA_FLUOR` | fluorescein, **no column** | 0.8 mL/min, 3 min; UV 490, 260, 350 nm and spectra 220-600 nm; fluorescence 490 -> 515 nm and spectra 500-650 nm; gain 5 |
| `PI_PURGE` | used by `purge.py` only | never run it with a column |

Pump limit 40 bar, flow ramp 1 mL/min per minute, needle wash in vial 2. All were compared with the saved files after
loading a different method first. Change them in `make_methods.py`, then run `python3 make_methods.py --write NAME.M`.
Click OK if ChemStation shows a parameter mismatch box while saving.

## Open problems (2026-12-23)
- **`PI_SEC_PRIME` on the PC is wrong: 5 mL/min.** The first version of `purge.py` changed it in memory and the save box
  stored it. **Do not use it with a column** until it is rewritten with `make_methods.py --write PI_SEC_PRIME.M`.
- **High pressure without a column:** 28 bar at 0.6 mL/min, purge valve closed. Find the restriction before fitting a column.
- **The DAD lamp does not switch on from the Pi.** `LampAll ON` and `PrepRun` are accepted but the lamp stays off;
  `LIDoOperation` does not exist here. The scheduler refuses to inject without the lamp.

## Scheduler
```
python3 hplc_run.py vials  --vials 11:proteinA 12:proteinB:2           # vial:name[:injections]
python3 hplc_run.py course --vial 11 --name mysample                   # 0 0.75 1.5 2.25 4 8 12 16 h
```
Add `--simulate` (no instrument), `--check` (real ChemStation, nothing switched on, no injection) or `--go` (real run).
Start long runs inside `tmux`, so they survive a lost connection.

| Wait before the next injection | What happens |
|---|---|
| none | next injection straight away, 45 min after the last |
| short | pump off, lamps stay on, 8 mL wash, inject |
| long | pump and lamps off, then 45 min lamp warm-up, 8 mL wash, inject |
| end or fault | pump and lamps off |

The default 16 h course needs about 310 mL buffer. The Pi must stay on and connected: if it stops, nothing switches
the pump off.

## Washing the solvent line
Open the purge valve, then `python3 purge.py --valve-open --flow 5 --minutes 5`. It starts at 0.5 mL/min and goes up
only if the pressure stays near zero. Close the valve afterwards. Never do this with the valve closed and a column on.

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
| `PI_FIA_FLUOR` | fluorescein, **no column** | 0.4 mL/min, 5 min; UV 490, 260, 350 nm and spectra 220-600 nm; fluorescence 490 -> 515 nm and spectra 500-650 nm; gain 5 |
| `PI_PURGE` | used by `purge.py` only | never run it with a column |

Pump limit 40 bar, flow ramp 1 mL/min per minute, needle wash in vial 2. All were compared with the saved files after
loading a different method first. Change them in `make_methods.py`, then run `python3 make_methods.py --write NAME.M`.
Click OK if ChemStation shows a parameter mismatch box while saving.

## Problems found on 2026-12-23
- **DAD lamp would not start** ("UV lamp not ready, Lamp tag not ready"), also not from ChemStation. Switching the DAD off
  for about two minutes and on again fixed it. The DAD is the network interface: all modules go offline meanwhile. Lamp
  hours still cannot be read. Use `--keep-lamps` to leave the lamps on at the end of a run.
- **High pressure without a column:** about 45 bar per mL/min with a test loop, purge valve closed. Thin tubing can cause
  this (0.12 mm: about 20 bar per metre at 0.6 mL/min), but it has not been proven. Measure it as described below.
- **`PI_SEC_PRIME` was overwritten with 5 mL/min** by an early `purge.py`. Rewritten and checked. When ChemStation offers
  to save a method, read the name first.

## Pressure on the column
The pump reading includes the tubing. Measure the tubing once **without a column**, and again after changing tubing or buffer:
```
python3 pressure_test.py before     # the tube that feeds the column is open, into a beaker
python3 pressure_test.py total      # that tube joined to the detector side with a zero-volume union
```
The scheduler then calculates column inlet = pump - before, and gel bed = pump - total. It stops at 45 bar inlet
(hardware limit 50) and 25 bar across the bed. Without the measurement it stops at 30 bar at the pump.
Tested in simulation only.

## Scheduler
```
python3 hplc_run.py vials  --vials 11:proteinA 12:proteinB:2           # vial:name[:injections]
python3 hplc_run.py course --vial 11 --name mysample                   # 0 0.75 1.5 2.25 4 8 12 16 h
python3 hplc_run.py course --vial 11 --name mysample --waits 30 60 120  # standby minutes between the runs
```
`--hours` counts from the first injection. `--waits` counts from the end of each run: the pump is off for that time, the lamps
too if the wait is at least `--lamp-off-after` (30 min); then warm-up if the lamps were off, wash, inject.
`--setup column` (SEC methods, next injection when the run is over) or `--setup nocolumn` (short methods, `--every 8` allowed).
`--start 22:30` sets the time of the first injection. The data is copied to the Pi and plotted after each run.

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

## Getting the data and plotting it
ChemStation keeps each run in `C:\Chem32\1\DATA\PI_RUN <date time>\001-0101.D`. To copy the newest one to the Pi, send this
through the link when no run is active (nothing is deleted on the PC):
```
ExecNoWait "cmd /c Z:\macros\copy_data.bat"
venv/bin/python plot_run.py "/srv/hplc/data/PI_RUN .../001-0101.D" --to 1
```
`plot_run.py` draws the UV and fluorescence traces, the absorbance spectrum and the emission spectrum, and saves CSV files.

## First injection from the Pi: fluorescein, 2026-12-23
20 uL from vial 1, 0.4 mL/min, test loop, no column. Pressure 11 bar just before the injection.
Injection, both spectra, saving and pump-off all worked.

![Fluorescein run](examples/fluorescein_plots.png)

- Absorbance maximum 490 nm, emission maximum 516 nm (excitation 490 nm).
- **The sample was much too strong.** 490 nm was flat at about 3230 mAU. The fluorescence detector was overloaded from
  0.10 to about 0.34 min, during which its trace reads 0. Peak heights and areas are therefore not usable.
- Both spectra come from the tail of the peak (about 0.35 min), where neither detector was overloaded.
- Next time dilute about 1:200 in the running buffer.

## Second injection: the same sample diluted, 2026-12-23
Same method, pressure 11 bar. No detector was overloaded: 490 nm peak 84 mAU, fluorescence peak 4.7 LU.

![Diluted fluorescein run](examples/fluorescein_diluted_plots.png)

- Absorbance maximum 490 nm, emission maximum 517 nm.
- The fluorescence peak comes about 0.05 min after the absorbance peak: the detectors are in series.
- 260 and 350 nm swing up and then below zero, and the absorbance spectrum is distorted below about 450 nm. That is
  typical when the sample liquid differs from the running buffer. Dilute in the running buffer to avoid it.

## Wait test, 2026-12-23: four injections of the diluted fluorescein
`hplc_run.py course --waits 1 2 3` was stopped by hand after the third of four injections. Pressure 11 bar every time.

![Four injections compared](examples/fluorescein_wait_test.png)

| Injection | Before it | UV 490 area (mAU s) | FLD area | FLD / UV |
|---|---|---|---|---|
| run 2 (by hand) | pump on for 12 min | 512 | 32.8 | 0.0641 |
| 1 | wash 2 min | 531 | 34.3 | 0.0647 |
| 2 | 1 min standby, pump off | 661 | 41.7 | 0.0631 |
| 3 | 2 min standby, pump off | 663 | 42.8 | 0.0645 |

- **Spectra and timing repeat:** absorbance maximum 490 nm, emission maximum 516-517 nm, UV peak at 7.1 +/- 0.2 s, fluorescence peak
  3.4 s later. Baseline noise 0.016-0.018 mAU (UV) and 0.0003-0.0004 LU (FLD).
- **The area rose by 25 % between injection 1 and 2** and stayed there, in both detectors. FLD / UV stayed within 1.1 %, so the
  detectors agree and the change is in the amount that reached them. Not explained: the vial contents (mixing after dilution), the
  injection, or the first pump restart are possible. Test: five injections in a row from a freshly mixed vial, no waits.
- Both detectors show every 260 and 350 nm dip below zero in every run (about -26 and -15 mAU): the sample liquid is not the
  running buffer.
- `LampAll OFF` from the Pi works (both lamps Off within 8 s). Lamps on again after that was **not** tested here.

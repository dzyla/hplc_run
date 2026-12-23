# HPLC runbook

All commands run on the Pi, in `~/hplc-gate`. The Pi cannot see leaks, empty bottles, a missing column or a wrong vial.

**Emergency (leak, overpressure): use the instrument's own switches, not the Pi.**

## 1. Start the link (at the PC, or by Remote Desktop)
1. Open ChemStation and wait until all modules are online. `Z:` must open in Explorer.
2. ChemStation command line: `macro "Z:\macros\hplc_talk.mac"`, then `HPLCTalk_Run`. "Executing macro" then stays on: normal.
3. On the Pi: `python3 hplc_health.py`. An answer means that the link works.

## 2. Check before a run
- By eye: solvent and waste bottles, no leaks, purge valve closed, right column and flow direction, right vials, needle wash vial 2.
- `python3 hplc_health.py`: no errors, pressure, temperatures.
- `python3 make_methods.py --verify`: read-only; needed once after a method was created or changed.
- After changing solvent: `python3 purge.py --valve-open` with the purge valve **open**; close it afterwards.
- Before a column is fitted, and after changing tubing or buffer: `pressure_test.py` (see METHODS.md).

## 3. Run
Always in this order, with the same options:
```
python3 hplc_run.py vials --vials 11:proteinA 12:proteinB:2 --setup column --simulate     # seconds, no instrument
python3 hplc_run.py ... --check     # real ChemStation, nothing switched on, no injection
python3 hplc_run.py ... --go        # real run
```
Without a column: `--setup nocolumn --every 8` (one injection every 8 min). With a column the next injection follows when the
run is over.

One vial over time, either from the first injection or with waits between runs:
```
python3 hplc_run.py course --vial 11 --name x --hours 0 0.75 1.5 2.25 4 8 12 16
python3 hplc_run.py course --vial 11 --name x --waits 30 60 120
```
Add `--start 22:30` for a set time (Pi clock). For long runs start `tmux` first; leave it with Ctrl + B, then D, and come
back with `tmux attach`.

Do not click in ChemStation during a run, unless a box appears. Never send a run a second time because no answer came.

## 4. Data
After each run the data is copied to `/srv/hplc/data/PI_RUN <date time>/` and plotted (`001-0101_plots.png`, CSV files).
The original stays on the PC in `C:\Chem32\1\DATA\`. The run log is `/srv/hplc/data/run_<date>.csv`.

## 5. Stop
`Ctrl + C` in the scheduler's window (or `pkill -INT -f "hplc_run.py.*--go"`) switches pump and lamps off. An injection that
is already running goes on in ChemStation: stop it there. Not tested on the instrument.

## 6. Finish
The scheduler switches pump and lamps off itself. Wash and store the column as its instructions say; do not leave salt
buffer standing in the system for days.

## 7. End the link
Not tested: `venv/bin/python hplc_gate.py raw 'Exit' --yes`, then `HPLCTalk_Stop` in ChemStation.

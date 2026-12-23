# HPLC control through the Pi: instructions for agents

Agilent 1260 (pump G1311B, 100-vial autosampler, column oven, DAD G4212B, FLD) run by ChemStation C.01.04 on a Windows 7 PC.
This Pi sends commands to ChemStation through two files in a shared folder. You are controlling **real hardware**.

## Safety rules
1. **Before anything that moves liquid** (`--go`, `purge.py`, `pressure_test.py`, `PumpAll ON`, `PrepRun`): the user has asked
   for it, somebody is at the instrument for the first start, and you know whether a column is fitted, the purge valve is closed,
   and which vials and buffer are in place. Ask if you do not know.
2. **One program on the link at a time.** Check first: `pgrep -af "hplc_run|make_methods|purge|pressure_test|hplc_gate"`.
   While a run is active, read its log; send nothing.
3. **Never send `RunSequence` or `RunMethod` twice.** No answer does not mean it failed: look at the status and the PC's screen.
4. **Column: Superdex 200 Increase 10/300.** Hardware limit 50 bar, gel bed below 40 bar and possibly much lower, at most
   0.75 mL/min recommended by Cytiva in water at room temperature (1.8 maximum); much less in 20% ethanol or cold. The pump reads
   tubing + column + detectors. Do not raise `--max-pressure`, `--max-bed` or `--max-inlet` to get past a stop: find the cause.
5. Never save over the user's own methods (anything not starting with `PI_`). Back up before editing.
6. If the Pi or the PC stops, **nothing switches the pump off**. Say so before long unattended runs. The PC is old and has crashed.
7. In an emergency the user uses the instrument's own switches. The link is too slow.
8. The macro runs any command it finds in `cmd`. Treat write access to `/srv/hplc/comm` as control of the instrument.

## Where things are
| Path | What |
|---|---|
| `~/hplc-gate/` | working tools, `venv` (pychemstation, rainbow, matplotlib), local docs |
| `~/hplc_run/` | clone of the **public** GitHub repository: docs, `tools/`, `macros/`, `pi-setup/` |
| `/srv/hplc/` | the share, `Z:\` on the PC: `comm/` (cmd, reply), `macros/`, `data/` |
| PC `C:\Chem32\1\` | `METHODS\`, `SEQUENCE\`, `DATA\PI_RUN <date time>\001-0101.D` |

Edit tools in `~/hplc-gate`, test, copy to `~/hplc_run/tools`, scan for private data, push.

## Everyday commands (in `~/hplc-gate`)
```
python3 hplc_health.py                 # state of all modules, read-only, about 25 s
python3 hplc_health.py --method        # the loaded method
python3 hplc_run.py vials  --vials 11:proteinA 12:proteinB:2 --method PI_SEC_RUN
python3 hplc_run.py course --vial 11 --name x --hours 0 0.75 1.5 2.25 4 8 12 16     # from the first injection
python3 hplc_run.py course --vial 11 --name x --waits 30 60 120                    # standby minutes between runs
python3 hplc_run.py vials  --setup nocolumn --vials 11-20:gdn --every 8   # series, see KINETICS.md
venv/bin/python kinetics.py --name gdn # compare a series
python3 experiment.py --setup nocolumn --vials 11-20:gdn --steps EX340 EM295 --every 14   # see EXPERIMENTS.md
python3 make_methods.py --verify       # read-only: record which PI_ methods on the PC match their definitions
python3 make_methods.py                # list the PI_ methods; --write NAME.M creates or rewrites them
python3 purge.py --valve-open          # wash the solvent line, purge valve OPEN
python3 pressure_test.py before|total  # tubing pressure, NO column
venv/bin/python plot_run.py "/srv/hplc/data/PI_RUN .../001-0101.D" --to 1
```
`experiment.py` needs numpy and rainbow: start it with `venv/bin/python`, not `python3`. `hplc_run.py` only prints the plan without a flag. Always go `--simulate`, then `--check`, then `--go`.
`--setup column` or `--setup nocolumn` says what is fitted: always pass it, and ask the user if unsure. More options: `--start 22:30`, `--keep-lamps`, `--prime`, `--warmup`, `--lamp-off-after`, `--no-fetch`, `--fetch-at-end` (fast series, copy everything afterwards), `--ignore-oven` (skip only the column oven in the module check; ChemStation itself still stops on an oven error). Start long runs in `tmux`; `experiment.py` needs `venv/bin/python`.
Fast series without a column: `python3 hplc_run.py vials --setup nocolumn --vials 1:name:4 --method PI_FIA_EM280_F08_T10 --fetch-at-end` (see KINETICS.md). **Read `NEXT.md` first: it says where the last session stopped.**

Methods: `PI_SEC_RUN` (0.8 mL/min, 40 min, UV 280/260/350, FLD 280/340), `PI_SEC_FLSPEC` (same with emission spectra),
`PI_SEC_PRIME`, `PI_FIA_FLUOR` (fluorescein, no column, 0.4 mL/min, 5 min), `PI_PURGE` (only for purge.py),
`PI_FIA_TRP` (protein fluorescence, no column; check that it exists on the PC first). Vial 2 is the needle wash.

## Talking to ChemStation from Python
```python
import sys; sys.path.insert(0, "/path/to/hplc-gate")
from hplc_health import Link
L = Link()                                                     # one lock, one client
L.ask('response$ = AcqStatus$')                                # ("PRERUN", "0"): text first, number as text second
L.ask('response_num = ObjHdrVal(RCPMP1Status[1], "Pressure")')  # None means ChemStation refused; then read _ErrMsg$
```
A command that never answers calls `sys.exit`: usually a box is open on the PC.

## Tests
`~/hplc-gate/venv/bin/python tests/run_tests.py` (3 s, no instrument): scheduler, experiment builder, pressure and lamp protections,
fits, scan ranges. Run it after every change to `hplc_run.py`, `experiment.py` or `make_methods.py`, and add a case for every new rule.
GitHub runs it on every push. A change that makes a test fail is wrong until proven otherwise: the tests encode safety rules.
Every run writes `run_<date>.json` (options, method settings, injections, events) and `run_<date>_pressure.csv` to `/srv/hplc/data`.

## Before a real run
`hplc_run.py` and `experiment.py` refuse any method that is not recorded in `~/hplc-gate/methods_on_pc.json` (local state, not in
git). Create it with `make_methods.py --write NAME.M` (one OK click on the PC), then `make_methods.py --verify`. Scan methods are
named by wavelength: `PI_FIA_EM295`, `PI_FIA_EX340` (EXPERIMENTS.md).

## Traps that cost time
- **ChemStation accepts any setting name and any value**, even "Nonsense", and invents a field that does not exist (it stays until
  ChemStation restarts). A successful `SetObjHdrText` proves nothing: only reading the saved method back from disk does. The FLD mode
  setting is `MultiWavelengthMode`, not `MultiWavelength_Mode`. `make_methods.py` reads a field first and stops if it does not exist.
- Register names **without quotes**: `RCPMP1Status[1]`. Modules: PMP1, ALS1, THM1, DAD1, FLD1; `...Status`, `...Method`, `...Config`.
- `LoadMethod` does not refresh `RC*Method`: run `UploadRCMethod PMP1` before reading, `DownloadRCMethod PMP1` after editing
  and before `SaveMethod`. To verify a saved method, load **another** method first, then reload it. Otherwise you compare
  your edit with itself.
- `SaveMethod` opens a "parameter mismatch" box: the user must click OK. Do not automate that click: it once stored 5 mL/min
  in a column method. Normal runs open no box.
- The Sample Info table is write-protected. Set the vial in the one-row sequence `PI_RUN.S`, as `hplc_run.py` does.
- The PC's clock and the Pi's differ in time zone and by minutes. Data folders carry the PC's time.
- Macro files need CRLF and a complete line ending after the last `EndMacro`.
- `reply` is UTF-16. The share needs `oplocks = no`, or Windows never sees new commands.
- **A run that ends sooner than its stop time was aborted.** ChemStation's `RUN.LOG` in the `.D` folder says why ("Instrument Error - Method/Sequence stopped"). The scheduler stops on it and never sends a second start. The column oven once reported "Left fan failed" for a few minutes and aborted a start; it cleared by itself.
- DAD "UV lamp not ready, Lamp tag not ready" and the lamp will not light: switch the DAD off for two minutes and on. It is the
  network interface, so all modules go offline meanwhile. Afterwards the macro may need `HPLCTalk_Run`.
- DAD above about 1500 mAU is not linear. An overloaded FLD reports **0**, not a high value; its spectra stop at 12800 LU.
- The FLD comes after the DAD: its peak is later (0.05 min at 0.4 mL/min).
- 260/350 nm dipping below zero usually means the sample liquid is not the running buffer.
- `LampTag_*` fields are empty: lamp hours cannot be read. The degasser has no status of its own.

## Rules for the public repository
- **No private data**: no names, e-mail, Tailscale or campus addresses, PC or user names, serial numbers, sample names of real
  projects, raw `.D` folders (they hold operator and PC names). Scan every commit, look at every picture, and use the GitHub
  no-reply address.
- State what was tested on the instrument and what only in the simulator. Record changes in `CHANGELOG.md`.

Read next: `EXPERIMENTS.md`, `RUNBOOK.md`, `METHODS.md`, `REFERENCE.md`, `REMOTE-DESKTOP.md`.

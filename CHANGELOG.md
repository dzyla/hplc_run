# Changes

## 2026-12-23
- **Macro syntax error fixed.** `hplc_talk.mac` ended with a lone CR after the last `EndMacro`, left by a conversion to
  Windows line endings. ChemStation reported a syntax error on loading. Found by loading the file in 15 pieces.
- **No answers from ChemStation fixed.** Windows cached `cmd`, so changes made on the Pi were not seen. Turned off
  oplocks on the Samba share; the next status request was answered in 0.4 s.
- **Added `tools/hplc_health.py`**: read-only report of module state, errors, maintenance flags and the loaded method.
- **Found:** registers must be written without quotes here, `ObjHdrVal(RCPMP1Status[1], "Pressure")`. The quoted form
  in pychemstation gives error 40989.
- **Added** the runbook, reference and first instrument report.
- `pi-setup/hplc-net.sh` in this repository also writes the oplocks lines and installs the cable hook. This version has
  not been run yet; the running Pi was set up with an earlier one.
- **Added** `make_methods.py`, `hplc_run.py`, `purge.py` and `METHODS.md`; three SEC methods created and checked.
- **Found:** `LoadMethod` does not refresh the readable settings, and `SaveMethod` ignores edits that were not sent with
  `DownloadRCMethod`. A first check compared edits with themselves and passed wrongly; it now loads another method first.
- **Fixed:** the link stopped accepting a new program after more than 255 commands in one session.
- **Fixed:** `purge.py` now has its own method. Before, its 5 mL/min could be saved into `PI_SEC_PRIME`, which happened.
- **Line wash tested** at 5 mL/min with the purge valve open, below about 1 bar.
- The degasser is inside the pump (G1311B, 4 channels). ChemStation shows no vacuum value, only pump errors.
- **Added** `REMOTE-DESKTOP.md` (tested) and `pressure_test.py` (simulated only).
- **DAD lamp fixed** by switching the detector off and on.
- **First injection from the Pi worked** (fluorescein, vial 1): traces, absorbance and emission spectra copied and plotted.
- **Added** `plot_run.py`, `copy_data.bat`, `list_data.bat` and `pc_health.bat`.
- **Fixed:** the scheduler's time and buffer estimate now uses the chosen method, not always the SEC run.
- **Second run** with diluted fluorescein: no overload. `plot_run.py` now takes the emission spectrum at the fluorescence peak.
- **Added** `--waits`, `--start` and automatic copying and plotting to `hplc_run.py`; simulated, first test on the instrument
  started 2026-12-23.
- **Added** `CLAUDE.md` for agents and `APPLICATIONS.md`; `RUNBOOK.md` rewritten around the scheduler.
- **Added** vial ranges, `--every`, `PI_FIA_TRP`, `kinetics.py` and `KINETICS.md`; not yet used with a protein.
- **Added** `--setup column|nocolumn` and the printed guide.
- **Added** `experiment.py` (samples x measurements x timing, `EX340>EM` picks the emission wavelength from an excitation scan),
  scan methods named by wavelength, `make_methods.py --verify`, excitation support in `plot_run.py`. Simulated only.
- **Changed:** `hplc_run.py` takes the method of each injection, refuses methods not verified on the PC, checks the plan's methods first.
- **Added** `tests/run_tests.py` (29 checks, 3 s, simulator only; three deliberate breaks of safety features were caught) and a GitHub
  workflow that runs it. Every run now writes a JSON record (options, method settings, injections, events) and a pressure trace.
- **Tested on the instrument:** waits of 1 and 2 min, automatic copy and plot after each run, lamps off from the Pi. See METHODS.md (wait test).
- **Tested on the instrument:** `make_methods.py --verify` (5 methods match), six new methods written and read back (TRP, PROT, EM280, EM290,
  EM295, EX340), `experiment.py --check` passed. **Fixed:** the setting is `MultiWavelengthMode`; `make_methods.py` stops on a setting that does not exist.
- **Fixed:** any unexpected error now switches the pump and lamps off (the first BSA run left the pump on after a crash caused by starting `experiment.py` without the venv); `plot_run.py` no longer fails on a DAD range that ends at 400 nm. New test. **Tested on the instrument:** excitation and emission scans of BSA.
- After each run `hplc_run.py` copies the plot into `data/figures/<data name>.png` (the original stays in its run folder). Not yet run on the instrument: the simulator skips copying.
- **New, not yet run on the instrument:** `--fetch-at-end` (fast series: nothing is copied between runs, so no 25 s pause; `macros/copy_all.bat` copies every new run folder at the end and `plot_run.py --figures` files the plots by sample name). New methods `PI_FIA_EM280_F04_T15` / `PI_FIA_EM280_F08_T10` (name suffixes `_F` flow in tenths of mL/min, `_T` run time in tenths of min; no column only). `--ignore-oven` skips only the column oven in the module check.
- Measured: the autosampler and detector need about 89 s before the data starts of each run (RUN.LOG), so the shortest cycle is about 90 s plus the run time.
- **Tested on the instrument (no column, BSA):** `--fetch-at-end` and `macros/copy_all.bat` work (three runs copied and plotted at the end); `PI_FIA_EM280_F08_T10` runs at 23 bar at 0.8 mL/min. Measured cycle: 89 s preparation + 61 s run + 7 s saving = 157 s.
- **Fixed after a real failure:** a run that ChemStation aborted at once (column oven fan error, "Instrument Error - Method/Sequence stopped") was taken for a finished run and a second start was sent. The scheduler now stops if a run ends sooner than its stop time. New test.

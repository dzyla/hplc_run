# HPLC runbook

**Tested on the instrument (2026-12-23): reading only** (status, health, method). **No control command has been sent
through the Pi yet.** Steps marked UNTESTED use commands from the pychemstation library; do the first ones with a person
at the instrument. The Pi cannot see leaks, empty bottles, a missing column or a wrong vial.

Shortcuts for this page:
```
cd ~/hplc-gate
gate() { venv/bin/python hplc_gate.py "$@"; }      # about 14 s per call
```

## 1. Start the link (at the PC)
1. Open ChemStation and wait until it has finished starting. Check that `Z:` opens in Explorer.
2. In the ChemStation command line: `macro "Z:\macros\hplc_talk.mac"`, then `HPLCTalk_Run`.
3. On the Pi: `gate status`. Any status word means the link works.

## 2. Check before a run
```
python3 hplc_health.py            # state, errors, maintenance, pressure, temperatures (about 25 s)
python3 hplc_health.py --method   # flow, solvents, pressure limit, wavelengths, injection volume (about 25 s)
```
By eye, at the instrument: solvent and waste bottles, no leaks, right column and flow direction, right vial.
In the method: flow and pressure limit suit the column. Bottle levels read 0 here because they are not set in
ChemStation, so do not rely on them.

## 3. Turn on - UNTESTED
```
gate raw 'LampAll ON' --yes
gate raw 'PumpAll ON' --yes       # flow starts
```
Watch the pressure for a few minutes:
```
gate num 'ObjHdrVal(RCPMP1Status[1], "Pressure")'
```
`PrepRun` switches on everything needed for a run. Wait until no module reports NotReady and `gate status` gives
`PRERUN`.

## 4. Choose a method - UNTESTED
```
gate raw 'LoadMethod "C:\Chem32\1\METHODS\", "DEF_LC.M"' --yes
python3 hplc_health.py --method   # always check what was loaded
```
Loading a method can start applying its settings, and unsaved changes in ChemStation may be lost or open a dialog.

## 5. Run - UNTESTED
Set the vial and sample name in ChemStation first (Run Control > Sample Info).
```
gate raw 'RunMethod "C:\Chem32\1\DATA\",, "my_sample_01"' --yes
gate status                       # expect PREPARING, INJECTING, RUN, then POSTRUN or RAWDATA
```
- **Send it once.** If there is no answer, check the status and the screen before sending again: a second command can
  start a second injection.
- Use a new name for every run, so earlier data is not overwritten.
- `RunSequence` runs the sequence that is loaded. Check the table on the screen first.

## 6. Get the data
Data stays on the PC, in `C:\Chem32\1\DATA\`. Copy the finished `.D` folder to `Z:\data\` in Explorer; it is then in
`/srv/hplc/data/` on the Pi. The `rainbow` package in `venv` is made to read `.D` folders (not tried on this data).

## 7. Stop a run - UNTESTED
`gate raw 'StopMethod' --yes`. It may open a dialog on the PC that someone has to answer.

**In an emergency (leak, overpressure) use the instrument's own controls, not the Pi.** The link takes seconds and may
be busy.

## 8. Shut down - UNTESTED
Flush the column and system as your method requires first, especially after buffers.
```
gate raw 'PumpAll OFF' --yes
gate raw 'LampAll OFF' --yes
```
`Standby` does both.

## 9. Stop the link - UNTESTED
`gate raw 'Exit' --yes`, then `HPLCTalk_Stop` in ChemStation. `HPLCTalk_Run` starts it again.

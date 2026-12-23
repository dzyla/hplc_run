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

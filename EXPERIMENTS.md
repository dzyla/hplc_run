# Experiments: samples x measurements x timing

**Status (2026-12-23):** `hplc_run.py` (waits, `--every`, copying and plotting) has run on the instrument. On the PC, created and read
back from disk: `PI_FIA_TRP`, `PI_FIA_PROT`, `PI_FIA_EM280`, `EM290`, `EM295`, `PI_FIA_EX340` (the excitation setting
`MultiWavelengthMode = MultiExcitation` took). `experiment.py --check` passed on the real ChemStation (methods load and match, vial set,
nothing switched on). **First real scans (BSA, 0.2 mg/mL in HBS, no column):** excitation spectra are stored like emission spectra
(`FLD1.UV`, wavelengths in the columns), so `plot_run.py` and the `>EM` step work on them.

![BSA excitation and emission spectra](examples/bsa_spectra.png)

| Spectrum | Maximum |
|---|---|
| Fluorescence excitation, emission 340 nm | 283 nm |
| Fluorescence emission, excitation 280 nm | 343 nm, 68 nm wide |
| Absorbance | 278 nm |

One injection each, 11 bar. The emission scan starts at 295 nm, so its short edge is cut. The `>EM` step has only run for real up to the
excitation maximum; the emission scan was started by hand with `--steps EM280`.

## Building blocks (methods)
Any scan can be named by its wavelength; `make_methods.py --write NAME.M` then creates it on the PC (one OK click each).

| Name | Does | Range |
|---|---|---|
| `PI_FIA_EM295` | emission scan, excited at 295 nm | from excitation + 12 nm, 160 nm wide, step 5 |
| `PI_FIA_EX340` | excitation scan, emission fixed at 340 nm | from emission/2 + 20 nm to emission - 20 nm, step 5 |
| `..._G8` | the same with PMT gain 8 (default 10, up to 18) | |
| `PI_SEC_EM295`, `PI_SEC_EX340` | the same with a column: 40 min at 0.8 mL/min | |

`FIA` = no column (3 min at 0.4 mL/min), `SEC` = with a column. Every method also records UV spectra and the fixed-wavelength
signals. The ranges keep away from scattered excitation light (first and second order). Fixed methods: `PI_FIA_TRP`
(295 nm, Trp), `PI_FIA_PROT` (280 nm, Trp + Tyr), `PI_FIA_FLUOR`, `PI_SEC_RUN`, `PI_SEC_FLSPEC`.

After writing, `make_methods.py --verify` loads each method on the PC, compares every setting and records the match in
`methods_on_pc.json`. `hplc_run.py` and `experiment.py` refuse a method that is not recorded there.

## experiment.py
```
experiment.py --setup nocolumn --vials 11-20:gdn --steps EX340 EM295 --every 14 --check
experiment.py --setup nocolumn --vials 11:protein --steps "EX340>EM" --candidates 280 290 295 --check
experiment.py --file my_experiment.json --go
```
| Option | Meaning |
|---|---|
| `--setup column\|nocolumn` | required: what is fitted. It is not detected |
| `--vials 11-20:name[:repeats]` | samples; vial 2 is the needle wash |
| `--steps` | measurements in order: `EM295`, `EX340`, `TRP`, `PROT`, `FLUOR`, `SEC`, `FLSPEC` or any `PI_` name |
| `--order sample` (default) | all steps of one sample, then the next sample |
| `--order step` | step 1 for every sample, then step 2 for every sample |
| `--every n` | minutes from the start of one sample (order step: one injection) to the next; no column only |
| `EX340>EM` | scan excitation, read the maximum, then measure emission excited there. The maximum is snapped to the nearest of `--candidates` (default 280 290 295), which must be within 10 nm and all exist on the PC. Stops if the detector is overloaded |
| `--file x.json` | the same options with underscores, e.g. `{"setup": "nocolumn", "vials": ["11-12:g"], "steps": ["EM295"]}` |

Everything else (`--simulate`, `--check`, `--go`, `--start`, `--keep-lamps`, `--prime`, `--warmup`) works as in `hplc_run.py`.
Sample names become `<name>_<step>`, so `kinetics.py --name gdn` still finds a series.

Always: `--simulate` (plan and logic), `--check` (real ChemStation, nothing switched on), then `--go`.

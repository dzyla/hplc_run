# Refolding, unfolding and aggregation series

**Status:** scheduler options and fits tested in simulation and on made-up data. `PI_FIA_TRP` is defined in `make_methods.py`
but not yet created in ChemStation, and no protein has been measured.

## Vials
Vial 2 is the needle wash (water), so samples cannot be 1 to 10. Use 11 to 20.

## Three designs
| Question | Prepare | Command |
|---|---|---|
| Unfolding curve, all samples at the same age | start sample 1, then the next one every 8 min | `vials --setup nocolumn --vials 11-20:gdn --every 8` |
| Refolding kinetics, slow (minutes to hours) | start refolding in one vial | `course --setup nocolumn --vial 11 --name refold --hours 0 0.1 0.2 0.4 0.8 1.6 3.2` |
| With and without antibody, aggregation | one vial per condition | `vials --setup column --vials 11-14:agg`, repeat later |

`--every` works only without a column. With a column the next injection follows when the run before it is over (about 43 min),
so prepare the samples 43 min apart if they must have the same age.

`--every` is the time from one injection to the next, so preparing at the same interval gives every sample the same age.
Without it the injections follow each other as fast as possible (about 5 min with the 3 min method).
Always write down the mixing times: the log has the injection times.

## Fast series without a column (tested 2026-12-23)
Scan methods take a flow and a run time in their name: `PI_FIA_EM280_F08_T10` = 0.8 mL/min, 1.0 min (`_F` tenths of mL/min, 0.2 to 0.8; `_T` tenths of min, 0.5 to 3; no column only).
`PI_FIA_EM280_F04_T15` is 0.4 mL/min, 1.5 min. Make them with `make_methods.py --write NAME.M` (one OK click).

```
python3 hplc_run.py vials --setup nocolumn --vials 1:name:4 --method PI_FIA_EM280_F08_T10 --fetch-at-end --go
```
- Measured cycle, injection to injection: **157 s** = 89 s sampler and detector preparation (draw, needle wash, inject) + 61 s run + 7 s saving.
  The scheduler adds about 20 s (15 s polling, setup). The preparation cannot overlap the previous run.
- The peak at 0.4 mL/min is back to 1 % after 34 s and 0.1 % after 54 s (fluorescence); the absorbance tail is longer (80 s). 23 bar at 0.8 mL/min.
- `--fetch-at-end` copies nothing between runs; `macros/copy_all.bat` copies every new run folder afterwards and plots each into `data/figures/<sample>.png`.
- Needle wash (vial 2) is on in every method. A separate port flush was not found for this sampler.
- A single injection gives one spectrum from a 6 s peak; the repeatability of a series from one vial is **not yet measured** (see NEXT.md).

## Limits
- **Fast phases are missed.** The first point is minutes after mixing. Milliseconds to seconds need stopped flow.
- **The sample is diluted on the way.** With 20 uL at 0.4 mL/min the top of the peak held about half the vial's concentration
  (peak width of the fluorescein runs: about 40 uL). So the denaturant also drops to about half, for a few seconds, before the
  detector, and a fast protein may start to refold. Try 100 uL, or put the same GdnHCl concentration in the running buffer.
- SEC in plain buffer removes the denaturant during the run: it shows what the sample becomes, not the state in the vial.
- GdnHCl changes the refractive index and absorbs below about 230 nm. Inject a blank for each concentration.
- An antibody has many tryptophans of its own and can hide the antigen. Measure antibody alone and antigen alone, or label
  the antigen with a dye. SEC separates antigen, antibody and complex by size.
- Spin or filter aggregating samples before SEC: particles block the column. That also removes the largest aggregates, so
  compare the total peak area with the starting sample. Without a column, A350/A280 shows turbidity.
- Flush GdnHCl and salt out of the system with water after the series.

`experiment.py` (EXPERIMENTS.md) combines several measurements per sample, for example `--steps EM280 EM295`.

## Analysis
```
venv/bin/python kinetics.py --name refold --x 5 13 21 29 --unit min --fit exp
venv/bin/python kinetics.py --name gdn --x 0 0.5 1 1.5 2 2.5 3 4 5 6 --unit "M GdnHCl" --fit unfold
```
Gives the emission centre, F350/F330, areas and A350/A280 for every sample, overlaid spectra and an optional fit. The emission
centre is easy to compare but not strictly proportional to the unfolded fraction; confirm fitted values with `--signal fl`.

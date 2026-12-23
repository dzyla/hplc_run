# What this HPLC can do for protein work

Gradient pump (4 solvents), 100-vial autosampler, absorbance spectra (DAD), fluorescence emission spectra (FLD), automation.
**Tested here:** fluorescein without a column. Everything else is a plan.

## With the Superdex 200 Increase
| Experiment | What you learn | How |
|---|---|---|
| Quality check | monomer, aggregates, fragments in % | `PI_SEC_RUN`, areas at 280 nm |
| Size | apparent molecular weight | first run a set of standards and blue dextran |
| Stability over time | loss of monomer, aggregation | `course` |
| Buffer, salt, additive or detergent screen | best condition | one vial per condition, `vials` |
| Complex formation | shift to earlier elution | A, B, and A + B |
| FSEC | behaviour of GFP or Trp proteins from very little, even crude, sample | GFP needs its own method (about 488/509 nm) |
| FSEC-TS | apparent melting temperature | heat aliquots at different temperatures, spin, inject, plot peak height |
| Nucleic acid contamination | 260/280 ratio across the peak | signals already recorded |
| Labelling | dye per protein, free dye | dye and 280 nm together |

## Without a column (flow injection, minutes per sample)
Needs a protein version of the fluorescein method (excitation 280 or 295 nm).
- **Unfolding curve:** one vial per urea or guanidine concentration; Trp emission moves to longer wavelength on unfolding.
- **Ligand binding:** titration followed by Trp quenching or FRET. Correct for ligand absorbance (inner filter effect).
- **Concentration** from the 280 nm area with a standard.
- **Enzyme reactions** over time if substrate and product differ in absorbance or fluorescence; otherwise separate them on a column.

## With other columns
- Reversed phase C4/C8/C18: purity, peptide maps, small-molecule or cofactor content. Gradient methods and other solvents.
- Ion exchange: charge variants. HIC: hydrophobic variants, drug-antibody ratio.

## Limits
- SEC gives an apparent size: shape and detergent micelles matter. Absolute mass needs light scattering (SEC-MALS).
- DDM hardly absorbs at 280 nm, so it is not seen by these detectors.
- No fraction collector, mass spectrometer or refractive index detector was found.
- Sample cooling was not seen in ChemStation: check the autosampler before leaving a sensitive protein in it for 16 h.
- Allow 20 uL per injection plus the volume the needle cannot reach.

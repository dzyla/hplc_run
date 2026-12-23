#!/usr/bin/env python3
"""Plot one ChemStation run: UV and fluorescence traces, absorbance and emission spectrum. Saves PNG and CSV files.

  venv/bin/python plot_run.py "/srv/hplc/data/<run folder>/001-0101.D" [--to MINUTES] [--at MINUTES]

--to  end of the time axis (default: whole run)    --at  time of both spectra (default: the strongest point without overload)
Overload: DAD above 1500 mAU is treated as not linear, FLD emission spectra at 12800 LU are at their ceiling.
"""
import argparse, os, re
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, rainbow
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("run"); ap.add_argument("--to", type=float); ap.add_argument("--at", type=float)
ap.add_argument("--figures", help="also copy the plot into this folder, named after the sample"); a = ap.parse_args()
F = {f.name: f for f in rainbow.read(a.run).datafiles}
INK, GREY, COL = "#191919", "#666666", ["#257de0", "#f47230", "#00b894"]
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#c8c8c8", "axes.labelcolor": GREY, "xtick.color": GREY, "ytick.color": GREY,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ececec", "axes.axisbelow": True, "text.color": INK})
acq = open(os.path.join(a.run, "acq.txt"), "rb").read()
EXC = bool(re.search(r"Multi\s*Excitation", acq.decode("utf-16" if acq[:2] in (b"\xff\xfe", b"\xfe\xff") else "latin1", "replace")))
KIND = "excitation" if EXC else "emission"
D, E, X = F.get("DAD1.UV"), F.get("FLD1.UV"), F.get("FLD1A.ch")
out = os.path.join(os.path.dirname(os.path.abspath(a.run)), os.path.basename(a.run)[:-2])
fig, ax = plt.subplots(2, 2, figsize=(12, 8), dpi=130); ax = ax.ravel()


def spans(t, bad):
    """[(start, end)] of consecutive True values"""
    r = []; s = None
    for i, b in enumerate(bad):
        if b and s is None: s = t[i]
        if s is not None and (not b or i == len(bad) - 1): r.append((s, t[i])); s = None
    return r


def shade(x, r, text):
    for s, e in r: x.axvspan(s, e, color="#efefef", lw=0)
    if r: x.text(0.99, 0.97, text, transform=x.transAxes, va="top", ha="right", color=GREY)


end = a.to or max(f.xlabels[-1] for f in F.values())
sig = [F[n] for n in ("DAD1A.ch", "DAD1B.ch", "DAD1C.ch") if n in F]
over = []
for f, c in zip(sig, COL):
    ax[0].plot(f.xlabels, f.data[:, 0], color=c, lw=2, label=f"{f.ylabels[0]:.0f} nm")
    np.savetxt(f"{out}_uv{f.ylabels[0]:.0f}.csv", np.c_[f.xlabels, f.data[:, 0]], "%.4f", ",", header="min,mAU", comments="")
if sig:
    over = spans(sig[0].xlabels, np.max([f.data[:, 0] for f in sig], 0) > 1500)
    shade(ax[0], over, "shaded: above 1500 mAU, not linear"); ax[0].legend(frameon=False, loc="center right")
clip = spans(E.xlabels, E.data.max(1) > 12000) if E else []
if X:
    y = X.data[:, 0].astype(float).copy()
    np.savetxt(f"{out}_fluorescence.csv", np.c_[X.xlabels, y], "%.4f", ",", header="min,LU (0 while overloaded)", comments="")
    for s, e in clip:                                # the trace reads 0 until the detector has recovered
        back = X.xlabels[(X.xlabels > e) & (y > 0.5)]; e = back[0] if len(back) else e
        y[(X.xlabels >= s - 0.02) & (X.xlabels < e)] = np.nan
    ax[1].plot(X.xlabels, y, color=COL[0], lw=2); shade(ax[1], clip, "shaded: detector overloaded, no signal")
ex, em = (X.metadata["signal"].split("Ex=")[1].split(", Em=") if X else ("", ""))

at = {}
if D:
    w = D.ylabels.astype(float); use = w >= 250; base = D.data[(D.xlabels < 0.04)].mean(0)
    m = np.where(D.data[:, use].max(1) < 1000, D.data[:, use].max(1), -1)
    if clip: m = np.where(D.xlabels > clip[-1][1] + 0.02, m, -1)
    i = np.argmin(abs(D.xlabels - a.at)) if a.at else int(m.argmax()); t0 = D.xlabels[i]; y = D.data[i] - base
    k = use & (w > 400) if (w > 400).any() and y[w > 400].max() > 0.2 * y[use].max() else use
    at["abs"] = (t0, w[k][y[k].argmax()], y[k].max())
    ax[2].plot(w, y, color=COL[0], lw=2); np.savetxt(f"{out}_absorbance_spectrum.csv", np.c_[w, y], "%.4f", ",", header="nm,mAU", comments="")
    ax[2].annotate(f"{at['abs'][1]:.0f} nm", at["abs"][1:], xytext=(6, 4), textcoords="offset points")
if E:
    m = np.where(E.xlabels > clip[-1][1] if clip else True, E.data.max(1), -1)     # the FLD peak comes after the DAD peak
    i = np.argmin(abs(E.xlabels - a.at)) if a.at else int(m.argmax()); w = E.ylabels.astype(float); y = E.data[i]
    at["em"] = (E.xlabels[i], w[y.argmax()], y.max())
    ax[3].plot(w, y, color=COL[0], lw=2); np.savetxt(f"{out}_{KIND}_spectrum.csv", np.c_[w, y], "%.4f", ",", header="nm,LU", comments="")
    ax[3].annotate(f"{at['em'][1]:.0f} nm", at["em"][1:], xytext=(6, 4), textcoords="offset points")
T = ["Absorbance", f"Fluorescence, excitation {ex} nm, emission {em} nm", f"Absorbance spectrum at {at['abs'][0]:.2f} min" if D else "", (f"Excitation spectrum at {at['em'][0]:.2f} min, emission {em} nm" if EXC else f"Emission spectrum at {at['em'][0]:.2f} min, excitation {ex} nm") if E else ""]
for x, title, xl, yl in zip(ax, T, ("time (min)",) * 2 + ("wavelength (nm)",) * 2, ("mAU", "LU", "mAU", "LU")):
    x.set_title(title, loc="left", fontsize=11, color=INK); x.set_xlabel(xl); x.set_ylabel(yl)
    if xl[0] == "t": x.set_xlim(0, end)
    x.margins(y=0.09)
    if not x.lines: x.set_visible(False)
name = next(iter(F.values())).metadata.get("notebook", "")
fig.suptitle(name, x=0.01, ha="left", fontsize=13); fig.tight_layout(); fig.savefig(out + "_plots.png")
if a.figures and name:
    import shutil; os.makedirs(a.figures, exist_ok=True); shutil.copy(out + "_plots.png", os.path.join(a.figures, re.sub(r"[^\w.-]", "_", name) + ".png"))
print("overload DAD", [(round(float(s), 3), round(float(e), 3)) for s, e in over], "FLD", [(round(float(s), 3), round(float(e), 3)) for s, e in clip])
print({k: tuple(round(float(q), 2) for q in v) for k, v in at.items()}); print("saved", out + "_plots.png")

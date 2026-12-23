#!/usr/bin/env python3
"""Compare a series of injections: refolding kinetics, unfolding curves, aggregation. Reads finished runs, sends nothing.

  venv/bin/python kinetics.py --name refold                               x = minutes since the first injection
  venv/bin/python kinetics.py --name refold --x 0 5 10 20 40 --unit min --fit exp      x = your own ages
  venv/bin/python kinetics.py --name gdn --x 0 0.5 1 1.5 2 3 4 5 6 --unit "M GdnHCl" --fit unfold

--name is the start of the sample name. Per injection it gives: emission centre (nm, moves up on unfolding), emission peak,
F350/F330, fluorescence area, UV area, and A350/A280 (rises with turbidity, so with aggregation; no dye may absorb there).
--fit exp: one exponential.   --fit unfold: two states, flat baselines, 25 C.   --signal picks the fitted column.
Writes <name>_series.csv and <name>_series.png to /srv/hplc/data.
"""
import argparse, glob, os, re, sys, time
import numpy as np
RT = 0.0019872 * 298.15        # kcal/mol


def area(t, y): return float(np.trapezoid(y, t * 60))


def centre(w, y): return float((w * y).sum() / y.sum())


def expo(x, a, b, k): return a + b * np.exp(-k * x)


def unfold(x, n, u, m, cm):
    return n + (u - n) / (1 + np.exp(np.clip(-m * (x - cm) / RT, -50, 50)))


def fit(kind, x, y):
    from scipy.optimize import curve_fit
    span = max(x.max() - x.min(), 1e-9)
    if len(x) < (5 if kind == "exp" else 6): raise ValueError("too few points for this fit")
    if kind == "exp":
        best = None
        for k0 in (1 / span, 3 / span, 10 / span):
            try: p, c = curve_fit(expo, x, y, p0=(y[x.argmax()], y[x.argmin()] - y[x.argmax()], k0), maxfev=20000)
            except RuntimeError: continue
            r = ((expo(x, *p) - y) ** 2).sum()
            if best is None or r < best[0]: best = (r, p, c)
        if best is None: raise ValueError("the fit did not converge")
        _, p, c = best; f, names = expo, ("end value", "amplitude", "k")
    else:
        try: p, c = curve_fit(unfold, x, y, p0=(y[x.argmin()], y[x.argmax()], 2, x.min() + span / 2), maxfev=20000)
        except RuntimeError: raise ValueError("the fit did not converge")
        f, names = unfold, ("folded", "unfolded", "m (kcal/mol/M)", "midpoint (M)")
    return f, p, dict(zip(names, zip(p, np.sqrt(np.diag(c)))))


def load(path):
    import rainbow
    F = {f.name: f for f in rainbow.read(path).datafiles}
    E, D, X = F["FLD1.UV"], F["DAD1.UV"], F["FLD1A.ch"]; meta = E.metadata
    r = {"name": meta.get("notebook", ""), "when": time.mktime(time.strptime(meta["date"], "%d-%b-%y, %H:%M:%S")), "warn": ""}
    w, y = E.ylabels.astype(float), E.data - E.data[E.xlabels < 0.08].mean(0)
    if E.data.max() > 12000: r["warn"] += "FLD overloaded; "
    if D.data[:, D.ylabels.astype(float) >= 250].max() > 1500: r["warn"] += "UV above 1500 mAU; "
    s = y[:, w > w[0] + 5].sum(1); top = s > 0.8 * s.max(); spec = y[top].mean(0)              # mean over the top of the peak
    near = lambda v: spec[np.argmin(abs(w - v))]
    r["w"], r["spec"] = w, spec; use = spec > 0.05 * spec.max()
    r["centre"], r["peak"] = centre(w[use], spec[use]), float(w[spec.argmax()])
    r["ratio"] = float(near(350) / near(330)) if w[0] <= 330 and near(330) > 0 else float("nan")
    fl = X.data[:, 0] - X.data[X.xlabels < 0.08, 0].mean(); r["fl"] = area(X.xlabels, fl)
    uv = {round(float(F[n].ylabels[0])): (F[n].xlabels, F[n].data[:, 0] - F[n].data[F[n].xlabels < 0.04, 0].mean()) for n in ("DAD1A.ch", "DAD1C.ch") if n in F}
    first = next(iter(uv)); r["uvnm"] = first; k = uv[first][0] < 1.5; r["uv"] = area(uv[first][0][k], uv[first][1][k])
    r["turb"] = area(uv[350][0][k], uv[350][1][k]) / r["uv"] if 350 in uv and first == 280 and r["uv"] > 0 else float("nan")
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True); ap.add_argument("--data", default="/srv/hplc/data")
    ap.add_argument("--x", nargs="+", type=float); ap.add_argument("--unit", default="min"); ap.add_argument("--fit", choices=["exp", "unfold"])
    ap.add_argument("--signal", default="centre", choices=["centre", "ratio", "fl", "uv", "turb"]); a = ap.parse_args()
    runs = [r for p in sorted(glob.glob(a.data + "/PI_RUN*/*.D")) for r in [load(p)] if r["name"].startswith(a.name)]
    if not runs: sys.exit("no runs with that name")
    runs.sort(key=lambda r: r["when"])
    if a.x and len(a.x) != len(runs): sys.exit(f"{len(runs)} runs found, but {len(a.x)} values in --x: " + ", ".join(r["name"] for r in runs))
    x = np.array(a.x or [(r["when"] - runs[0]["when"]) / 60 for r in runs])
    cols = ("centre", "peak", "ratio", "fl", "uv", "turb"); out = f"{a.data}/{re.sub('[^A-Za-z0-9-]+', '-', a.name)}_series"
    with open(out + ".csv", "w") as h:
        h.write(f"sample,{a.unit},emission_centre_nm,emission_peak_nm,F350_F330,fluorescence_area,UV{runs[0]['uvnm']}_area,A350_A280,warning\n")
        for v, r in zip(x, runs): h.write(",".join([r["name"], f"{v:.3f}", *(f"{r[c]:.4g}" if c != "centre" else f"{r[c]:.2f}" for c in cols), r["warn"]]) + "\n")
    print(open(out + ".csv").read())
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ececec", "axes.axisbelow": True, "axes.edgecolor": "#c8c8c8"})
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), dpi=130)
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    cm = LinearSegmentedColormap.from_list("b", ["#84b9f3", "#257de0", "#0e3d7e"]); norm = Normalize(x.min(), x.max() if x.max() > x.min() else x.min() + 1)
    for v, r in zip(x, runs): ax[0].plot(r["w"], r["spec"] / r["spec"].max(), color=cm(norm(v)), lw=2)
    fig.colorbar(plt.cm.ScalarMappable(norm, cm), ax=ax[0], label=a.unit)
    ax[0].set(title="Emission spectra, scaled to 1", xlabel="wavelength (nm)", ylabel="relative fluorescence")
    lab = {"centre": "emission centre (nm)", "ratio": "F350 / F330", "fl": "fluorescence area", "uv": f"UV {runs[0]['uvnm']} nm area", "turb": "A350 / A280"}
    for q, c in ((ax[1], a.signal), (ax[2], "fl" if a.signal != "fl" else "uv")):
        y = np.array([r[c] for r in runs]); q.plot(x, y, "o", ms=8, color="#257de0"); q.set(title=lab[c], xlabel=a.unit, ylabel=lab[c]); q.margins(y=0.25)
        if a.fit and c == a.signal:
            try:
                f, p, res = fit(a.fit, x, y); g = np.linspace(x.min(), x.max(), 300); q.plot(g, f(g, *p), color="#666666", lw=1.5)
                for n, (v, e) in res.items(): print(f"{n}: {v:.4g} +/- {e:.2g}")
                if a.fit == "exp" and p[2] > 0: print(f"half-life: {np.log(2) / p[2]:.4g} {a.unit}")
                if a.fit == "unfold": print(f"stability without denaturant: {p[2] * p[3]:.3g} kcal/mol")
            except ValueError as e: print("FIT:", e)
    fig.tight_layout(); fig.savefig(out + ".png"); print("saved", out + ".png")


if __name__ == "__main__":
    main()

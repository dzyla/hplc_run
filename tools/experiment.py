#!/usr/bin/env python3
"""Samples x measurements x timing in one experiment. Uses the scheduler of hplc_run.py.

  experiment.py --setup nocolumn --vials 11-20:gdn --steps EX340 EM295 --every 14
  experiment.py --setup nocolumn --vials 11:protein --steps "EX340>EM" --candidates 280 290 295
  experiment.py --file my_experiment.json --check

--setup  column or nocolumn: what is fitted. Always say it.
--vials  vial[-vial]:name[:repeats]   (vial 2 is the needle wash)
--steps  the measurements, in this order. A step is
           EM295 or EX340            scan emission (excited at 295 nm) or excitation (emitting at 340 nm); EM295_G8 = PMT gain 8
           TRP, PROT, FLUOR, SEC, FLSPEC     short names of PI_FIA_TRP, PI_FIA_PROT, PI_FIA_FLUOR, PI_SEC_RUN, PI_SEC_FLSPEC
           PI_...                    any method name
           EX340>EM                  scan excitation, then measure emission at the excitation maximum, snapped to --candidates
--order  sample (default): all steps of one sample, then the next sample.   step: step 1 for all samples, then step 2 ...
--every  minutes between the start of one sample (order sample) or injection (order step) and the next. Without a column only.
         Without it the injections follow each other as fast as possible.
--file   the same options as JSON, with underscores, for example {"setup": "nocolumn", "vials": ["11-20:gdn"], "steps": ["EM295"]}
All options of hplc_run.py apply (--simulate, --check, --go, --start, --keep-lamps, ...).

Every method must exist on the PC and match its definition: the plan lists the ones that do not (make_methods.py --write NAME.M,
then --verify). The pressure and lamp protections are the same as in hplc_run.py.
"""
import argparse, json
import hplc_run as H
from make_methods import settings

ALIAS = {"TRP": "FIA_TRP", "PROT": "FIA_PROT", "FLUOR": "FIA_FLUOR", "SEC": "SEC_RUN", "FLSPEC": "SEC_FLSPEC"}


def method_name(tok, setup):
    kind = "FIA" if setup == "nocolumn" else "SEC"
    n = tok if tok.startswith("PI_") else "PI_" + (ALIAS.get(tok) or f"{kind}_{tok}")
    try: settings(n + ".M")
    except KeyError: raise ValueError(f"unknown measurement {tok}")
    return n


def find_peak(cands, kind):
    """After an excitation scan: read the maximum and give the emission job at the nearest candidate."""
    def then(r, path, job):
        if r.a.simulate: peak = cands[len(cands) // 2]
        else:
            if not path: raise H.Fault("no data to choose the excitation wavelength from")
            import numpy as np, rainbow
            f = {x.name: x for x in rainbow.read(path).datafiles}.get("FLD1.UV")
            if f is None: raise H.Fault("the data holds no fluorescence spectrum")
            if f.data.max() >= 12000: raise H.Fault("fluorescence detector overloaded: dilute the sample")
            spec = f.data[int(np.argmax(f.data.sum(1)))] - f.data[:3].mean(0)
            peak = float(f.ylabels[int(np.argmax(spec))])
        c = min(cands, key=lambda x: abs(x - peak))
        if abs(c - peak) > 10: raise H.Fault(f"excitation maximum at {peak:.0f} nm is more than 10 nm from every candidate {cands}")
        r.say(f"excitation maximum {peak:.0f} nm, measuring emission with excitation {c} nm")
        return [{"vial": job["vial"], "sample": job["sample"], "name": f'{job["sample"]}_EM{c}', "method": f"PI_{kind}_EM{c}", "at": None}]
    return then


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file"); ap.add_argument("--setup", choices=["column", "nocolumn"])
    ap.add_argument("--vials", nargs="+"); ap.add_argument("--steps", nargs="+")
    ap.add_argument("--order", choices=["sample", "step"], default="sample"); ap.add_argument("--every", type=float)
    ap.add_argument("--candidates", nargs="+", type=int, default=[280, 290, 295])
    H.options(ap)
    pre, _ = ap.parse_known_args()
    if pre.file:
        d = json.load(open(pre.file)); ok = {x.dest for x in ap._actions}
        bad = [k for k in d if k not in ok]
        if bad: ap.error("unknown keys in the file: " + ", ".join(bad))
        ap.set_defaults(**d)
    a = ap.parse_args()
    if not (a.setup and a.vials and a.steps): ap.error("--setup, --vials and --steps are required")
    if a.every and a.setup == "column": ap.error("--every is for runs without a column; with one, the next injection follows when the run is over")
    kind = "FIA" if a.setup == "nocolumn" else "SEC"
    steps = []
    for t in a.steps:
        find = t.endswith(">EM"); tok = t[:-3] if find else t
        if find and not tok.startswith("EX"): ap.error(f"{t}: only an excitation scan (EX...) can be followed by >EM")
        try: steps.append((tok, method_name(tok, a.setup), find))
        except ValueError as e: ap.error(str(e))
    if any(f for *_, f in steps) and a.order != "sample": ap.error(">EM needs --order sample")
    extra = []
    if any(f for *_, f in steps):
        extra = [f"PI_{kind}_EM{c}" for c in a.candidates]
        for m in extra:
            try: settings(m + ".M")
            except KeyError: ap.error(f"candidate {m} is not a valid method")
    samples = []
    for v in a.vials:
        x = v.split(":")
        if len(x) not in (2, 3): ap.error(f"use vial[-vial]:name[:repeats], not {v}")
        lo, _, hi = x[0].partition("-")
        for vial in range(int(lo), int(hi or lo) + 1):
            for i in range(int(x[2]) if len(x) == 3 else 1): samples.append((vial, H.clean(x[1]) + (f"-{i + 1}" if len(x) == 3 else "")))
    def job(vial, name, tok, method, find, grp):
        j = {"vial": vial, "sample": name, "name": f"{name}_{tok}", "method": method, "at": None, "grp": grp}
        if find: j["then"] = find_peak(a.candidates, kind)
        return j
    if a.order == "sample": jobs = [job(v, n, t, m, f, k == 0) for v, n in samples for k, (t, m, f) in enumerate(steps)]
    else: jobs = [job(v, n, t, m, False, True) for t, m, _ in steps for v, n in samples]
    if a.every:
        run = lambda m: settings(m + ".M")[("PMP", "StopTime_Time")] + H.TURNAROUND
        need = sum(run(m) + (run(extra[0]) if f else 0) for _, m, f in steps) if a.order == "sample" else max(run(m) for _, m, _ in steps)
        if a.every < need: ap.error(f"--every must be at least {need:g} min for these steps")
        for j in jobs[1:]:
            if j["grp"]: j["every"] = a.every
    if not jobs or any(not 1 <= j["vial"] <= 100 for j in jobs): ap.error("vials must be 1 to 100")
    a.method = None; a.extra_methods = extra
    H.execute(a, jobs, ap)


if __name__ == "__main__":
    main()

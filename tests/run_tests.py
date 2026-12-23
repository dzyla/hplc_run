#!/usr/bin/env python3
"""Tests of the scheduler, the experiment builder and the helpers. No instrument needed: everything runs in the simulator.

  python3 tests/run_tests.py            (use the venv python if numpy and scipy are not installed)

Each case is a command line with the exit code and the text that must (or must not) appear. Takes about 20 s.
"""
import concurrent.futures as cf, glob, json, os, shlex, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools") if os.path.isdir(os.path.join(ROOT, "tools")) else ROOT
sys.path.insert(0, TOOLS)
TMP = tempfile.mkdtemp()
JSON = os.path.join(TMP, "e.json"); json.dump({"setup": "nocolumn", "vials": ["11-12:g"], "steps": ["EX340", "EM295"], "every": 14}, open(JSON, "w"))
BAD = os.path.join(TMP, "bad.json"); json.dump({"setpu": 1}, open(BAD, "w"))
H, X = "hplc_run.py", "experiment.py"
S = "--simulate"
CASES = [  # name, script, args, exit code, must contain, must not contain
    ("column: back to back", H, f"vials --vials 11-13:p --setup column {S}", 0, ["simulated: 3 injections", "pump on: False", "(PI_SEC_RUN)"], []),
    ("no column: every n min", H, f"vials --vials 11-13:p --setup nocolumn --every 8 {S}", 0, ["simulated: 3 injections", "(t = 16."], []),
    ("course: hours", H, f"course --vial 11 --name x {S}", 0, ["simulated: 8 injections", "308 mL"], []),
    ("course: waits, lamps off and on again", H, f"course --vial 1 --name f --waits 1 2 3 --method PI_FIA_FLUOR --prime 2 --warmup 3 --lamp-off-after 3 {S}",
     0, ["simulated: 4 injections", "standby 3 min: pump and lamps off", "lamp state (UV|fluorescence): Off|Off", "lamp state (UV|fluorescence): On|On"], ["STOPPED"]),
    ("keep lamps on", H, f"vials --vials 11:p --setup nocolumn --keep-lamps {S}", 0, ["lamp on: True", "lamps left on"], []),
    ("start time tomorrow", H, f"vials --vials 11:p --start 03:30 {S}", 0, ["first injection planned at"], []),
    ("pump pressure fault stops everything", H, f"vials --vials 11-13:p --setup nocolumn {S} --sim-fault pressure", 1, ["STOPPED: pressure 49", "pump on: False", "lamp on: False"], ["injecting vial 13"]),
    ("unexpected error still switches everything off", H, f"vials --vials 11-12:p {S} --sim-fault crash", 1, ["STOPPED: unexpected ZeroDivisionError", "pump on: False", "lamp on: False"], ["injecting vial 12"]),
    ("oven option is announced", H, f"vials --vials 11-12:p --setup nocolumn {S} --ignore-oven", 0, ["column oven errors are IGNORED"], []),
    ("fetch at the end is accepted and runs the series", H, f"vials --vials 11-14:p --setup nocolumn {S} --fetch-at-end", 0, ["simulated: 4 injections"], []),
    ("an aborted run stops the series, no second start", H, f"vials --vials 11-13:p --setup nocolumn {S} --sim-fault abort", 1, ["ChemStation aborted it", "pump on: False", "lamp on: False"], ["injecting vial 12"]),
    ("gel bed limit", H, f"vials --vials 11-13:p {S} --sim-fault bed", 1, ["gel bed at", "pump on: False"], []),
    ("column inlet limit", H, f"vials --vials 11-13:p {S} --sim-fault bed --max-bed 40 --max-inlet 35", 1, ["column inlet at"], []),
    ("refuse --every with a column", H, "vials --vials 11:p --setup column --every 45", 2, ["--every is for runs without a column"], []),
    ("refuse the wash vial", H, "vials --vials 2:p --setup nocolumn", 2, ["needle wash"], []),
    ("refuse a method that does not fit the setup", H, "vials --vials 11:p --setup column --method PI_FIA_TRP", 2, ["does not fit --setup"], []),
    ("refuse an unknown method", H, "vials --vials 11:p --method PI_NOPE", 2, ["unknown method"], []),
    ("refuse vial 101", H, "vials --vials 100-101:p --setup column", 2, ["vials must be 1 to 100"], []),
    ("refuse --every shorter than the run", H, "vials --vials 11-12:p --setup nocolumn --every 4", 2, ["at least"], []),
    ("plan only, nothing sent", H, "vials --vials 11:p --setup nocolumn", 0, ["Plan only"], []),
    ("experiment: sample order", X, f"--setup nocolumn --vials 11-13:g --steps EX340 EM295 --every 14 {S}", 0, ["simulated: 6 injections", "g_EX340"], []),
    ("experiment: step order", X, f"--setup nocolumn --vials 11-12:g --steps EX340 EM295 --order step {S}", 0, ["simulated: 4 injections"], []),
    ("experiment: excitation scan, then emission at the maximum", X, f'--setup nocolumn --vials 11:p --steps "EX340>EM" {S}', 0, ["excitation maximum", "simulated: 2 injections", "p_EM290"], []),
    ("experiment: from a file", X, f"--file {JSON} {S}", 0, ["simulated: 4 injections"], []),
    ("experiment: with a column", X, f"--setup column --vials 11:p --steps SEC FLSPEC {S}", 0, ["simulated: 2 injections"], []),
    ("experiment: refuse --every too short", X, "--setup nocolumn --vials 11:p --steps EX340 EM295 --every 5", 2, ["at least"], []),
    ("experiment: refuse unknown step", X, "--setup nocolumn --vials 11:p --steps EM999", 2, ["unknown measurement"], []),
    ("experiment: refuse >EM after an emission scan", X, '--setup nocolumn --vials 11:p --steps "EM295>EM"', 2, ["only an excitation scan"], []),
    ("experiment: refuse >EM in step order", X, '--setup nocolumn --vials 11:p --steps "EX340>EM" --order step', 2, [">EM needs --order sample"], []),
    ("experiment: setup is required", X, "--vials 11:p --steps EM295", 2, ["required"], []),
    ("experiment: unknown key in the file", X, f"--file {BAD}", 2, ["unknown keys"], []),
    ("make_methods lists the definitions", "make_methods.py", "", 0, ["PI_SEC_RUN.M", "PI_FIA_TRP.M"], []),
]


def run(c):
    name, script, args, rc, has, lacks = c
    p = subprocess.run([sys.executable, script, *shlex.split(args)], cwd=TOOLS, capture_output=True, text=True, timeout=120)
    out = p.stdout + p.stderr; why = []
    if p.returncode != rc: why.append(f"exit code {p.returncode}, wanted {rc}")
    why += [f"missing: {t}" for t in has if t not in out] + [f"found but must not be there: {t}" for t in lacks if t in out]
    return name, why, out


def units():
    import make_methods as mm
    bad = []
    for nm in range(230, 601):                      # emission scans: stay clear of scattered light, never empty
        s = mm.scan(f"PI_FIA_EM{nm}.M")
        if s is None: bad.append(f"EM{nm} refused"); continue
        lo, hi = s["FLD"]["Spectra_Emission_From"], s["FLD"]["Spectra_Emission_To"]
        if not (nm + 12 <= lo < hi <= min(700, 2 * nm - 20)): bad.append(f"EM{nm} range {lo}-{hi}")
    for nm in range(290, 701):
        f = mm.scan(f"PI_FIA_EX{nm}.M")["FLD"]
        if not (230 <= f["Spectra_Excitation_From"] < f["Spectra_Excitation_To"] <= nm - 15): bad.append(f"EX{nm} range {f['Spectra_Excitation_From']}-{f['Spectra_Excitation_To']}")
    for nm in (280, 295, 340):                     # the mode setting has one real name; a made-up name is silently accepted by ChemStation
        for n, mode in ((f"PI_FIA_EM{nm}.M", "MultiEmission"), (f"PI_FIA_EX{nm}.M", "MultiExcitation")):
            if nm == 280 and n.startswith("PI_FIA_EX") : continue
            f = mm.settings(n)
            if f.get(("FLD", "MultiWavelengthMode")) != mode: bad.append(f"{n} must set MultiWavelengthMode = {mode}")
            if any(k[1] == "MultiWavelength_Mode" for k in f): bad.append(f"{n} uses the invented name MultiWavelength_Mode")
    f = mm.settings("PI_FIA_EM280_F08_T10.M")                                  # fast kinetics: flow and run time from the name
    if (f[("PMP", "Flow")], f[("PMP", "StopTime_Time")]) != (0.8, 1.0): bad.append("EM280_F08_T10 must be 0.8 mL/min, 1.0 min")
    for n in ("PI_FIA_EM280_F09.M", "PI_FIA_EM280_F01.M", "PI_FIA_EM280_T04.M", "PI_FIA_EM280_T40.M", "PI_SEC_EM280_F08.M"):
        if mm.scan(n) is not None: bad.append(f"{n} must be refused")
    for n in ("PI_FIA_EM229.M", "PI_FIA_EM601.M", "PI_FIA_EX289.M", "PI_FIA_EM295_G19.M", "PI_XYZ_EM295.M", "PI_FIA_EM29.M"):
        if mm.scan(n) is not None: bad.append(f"{n} should be refused")
    for n in mm.METHODS:                           # fixed methods: pump limit and flow stay inside the column limits
        s = mm.settings(n)
        if s[("PMP", "HighPressureLimit")] > 40: bad.append(f"{n} pressure limit above 40 bar")
        if "SEC" in n and s[("PMP", "Flow")] > 0.8: bad.append(f"{n} flow above 0.8 mL/min")
    try:
        import numpy as np, kinetics as K
        g = np.random.default_rng(1); x = np.arange(1, 80, 8.0)
        _, p, _ = K.fit("exp", x, K.expo(x, 335, 18, .05) + g.normal(0, .2, len(x)))
        if abs(p[2] - .05) > .006: bad.append(f"exponential fit gave k = {p[2]:.4f}, true 0.05")
        c = np.array([0, .5, 1, 1.5, 2, 2.5, 3, 4, 5, 6.]); _, p, _ = K.fit("unfold", c, K.unfold(c, 335, 355, 3, 2.2) + g.normal(0, .2, len(c)))
        if abs(p[3] - 2.2) > .1: bad.append(f"unfolding fit gave midpoint {p[3]:.2f}, true 2.2")
        try: K.fit("unfold", c[:4], c[:4]); bad.append("a fit with 4 points was not refused")
        except ValueError: pass
    except ImportError as e: print("skipped (needs numpy and scipy):", e)
    return bad


def main():
    with cf.ThreadPoolExecutor(6) as ex: res = list(ex.map(run, CASES))
    fails = [(n, w, o) for n, w, o in res if w]
    for n, w, _ in res: print(("FAIL " if w else "ok   ") + n + ("" if not w else ": " + "; ".join(w)))
    u = units(); print(("FAIL " if u else "ok   ") + "unit checks" + ("" if not u else ": " + "; ".join(u[:6])))
    for n, w, o in fails[:2]: print(f"\n--- output of '{n}':\n{o[-1500:]}")
    for f in glob.glob("/tmp/run_2*.json") + glob.glob("/tmp/run_2*.csv"): os.remove(f)
    print(f"\n{len(CASES) + 1 - len(fails) - bool(u)} of {len(CASES) + 1} passed"); sys.exit(bool(fails or u))


if __name__ == "__main__":
    main()

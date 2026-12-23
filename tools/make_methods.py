#!/usr/bin/env python3
"""Create or refresh the PI_*.M methods in ChemStation, reload each from disk and compare every value.

  make_methods.py            show the settings, send nothing
  make_methods.py --write    write them (instrument idle; nothing is switched on, nothing is injected)
  make_methods.py --verify [NAME.M ...]   read-only: check methods that exist on the PC, so hplc_run accepts them

ChemStation edits a copy of each module's settings: UploadRCMethod fills the copy from the loaded method, and
DownloadRCMethod puts it back. Without them, SaveMethod saves the old values and reading shows the last edit.

Besides the fixed names, any scan can be named by its wavelength: PI_FIA_EM280.M (emission scan, excitation 280 nm),
PI_FIA_EX340.M (excitation scan, emission 340 nm), PI_SEC_EM280.M (with column), and _G8 for PMT gain 8: PI_FIA_EM280_G8.M.
Methods verified on the PC are remembered in methods_on_pc.json.

Column: Superdex 200 Increase 10/300 GL, 24 mL. Only methods whose names start with PI_ are ever saved.
"""
import json, os, re, sys
P = "C:\\Chem32\\1\\METHODS\\"
FLOW = 0.8                     # mL/min
# Column limits (Cytiva instruction 29-0272-71 AE, 10/300): hardware 50 bar, packed bed below 40 bar (individual for each
# column, can be lower), flow 0.75 recommended, 1.8 maximum in water at room temperature. The pump reads the sum of
# tubing, bed and detectors, so 40 bar at the pump keeps both below their limits.
MAX_BAR = 40
RUN_MIN = 40                   # 32 mL = 1.3 column volumes, so salt and small molecules leave the column too
EX_MODE = "MultiExcitation"    # same pattern as the "MultiEmission" that ChemStation reports; proven only by reading a saved method back
BASE = "PI_BACKUP_1223.M"      # copy of the method that was loaded on 2026-12-23; every method starts from it

COMMON = {
    "PMP": {"Flow": FLOW, "MaximumFlowRamp": 1, "HighPressureLimit": MAX_BAR},
    "DAD": {"Signal_IsUsed": 1, "Signal_Wavelength": 280, "Signal_Bandwidth": 4, "Signal_UseReference": 0,
            "Signal2_IsUsed": 1, "Signal2_Wavelength": 260, "Signal2_Bandwidth": 4, "Signal2_UseReference": 0,
            "Signal3_IsUsed": 1, "Signal3_Wavelength": 350, "Signal3_Bandwidth": 4, "Signal3_UseReference": 0},
    "FLD": {"Signal_Excitation_Wavelength": 280, "Signal_Emission_Wavelength": 340},
}
METHODS = {
    "PI_SEC_RUN.M": {"PMP": {"StopTime_Time": RUN_MIN}},
    "PI_SEC_FLSPEC.M": {"PMP": {"StopTime_Time": RUN_MIN},
                        "FLD": {"Spectra_Emission_From": 300, "Spectra_Emission_To": 450, "Spectra_Emission_Step": 5}},
    # flow injection without a column: fluorescein absorbs near 490 nm and emits near 515 nm at pH 7.4
    "PI_FIA_FLUOR.M": {"PMP": {"StopTime_Time": 5, "Flow": 0.4},
                       "DAD": {"Signal_Wavelength": 490, "SpectraAcquisition_Mode": "All", "SpectraAcquisition_From": 220,
                               "SpectraAcquisition_To": 600, "SpectraAcquisition_Step": 2},
                       "FLD": {"Signal_Excitation_Wavelength": 490, "Signal_Emission_Wavelength": 515, "PMTGain": 5,
                               "Spectra_Emission_Mode": "All",
                               "Spectra_Emission_From": 500, "Spectra_Emission_To": 650, "Spectra_Emission_Step": 5}},
    # flow injection of protein without a column: tryptophan fluorescence (295 nm excites Trp, hardly Tyr), 350 nm shows turbidity
    "PI_FIA_TRP.M": {"PMP": {"StopTime_Time": 3, "Flow": 0.4},
                     "DAD": {"SpectraAcquisition_Mode": "All", "SpectraAcquisition_From": 230,
                             "SpectraAcquisition_To": 400, "SpectraAcquisition_Step": 2},
                     "FLD": {"Signal_Excitation_Wavelength": 295, "Signal_Emission_Wavelength": 340, "PMTGain": 10,
                             "Spectra_Emission_Mode": "All",
                             "Spectra_Emission_From": 305, "Spectra_Emission_To": 450, "Spectra_Emission_Step": 5}},
    # the same with 280 nm: Trp and Tyr together. Tyr emits near 303 nm; the detector's filter blocks light below 280 nm
    "PI_FIA_PROT.M": {"PMP": {"StopTime_Time": 3, "Flow": 0.4},
                      "DAD": {"SpectraAcquisition_Mode": "All", "SpectraAcquisition_From": 230,
                              "SpectraAcquisition_To": 400, "SpectraAcquisition_Step": 2},
                      "FLD": {"Signal_Excitation_Wavelength": 280, "Signal_Emission_Wavelength": 340, "PMTGain": 10,
                              "Spectra_Emission_Mode": "All",
                              "Spectra_Emission_From": 295, "Spectra_Emission_To": 450, "Spectra_Emission_Step": 5}},
    "PI_PURGE.M": {"PMP": {"HighPressureLimit": 20, "StopTime_Time": 10}},   # only for purge.py, purge valve open
    "PI_SEC_PRIME.M": {"PMP": {"StopTime_Time": 10}},      # 8 mL
}


REG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "methods_on_pc.json")


def scan(name):
    """Settings for a method named by its wavelength, or None. Ranges stay clear of scattered light (1st and 2nd order)."""
    m = re.fullmatch(r"PI_(FIA|SEC)_(EM|EX)(\d{3})(?:_G(\d{1,2}))?(?:_F(\d{2}))?(?:_T(\d{2}))?\.M", name)
    if not m: return None
    fia, kind, nm, gain = m[1] == "FIA", m[2], int(m[3]), int(m[4] or 10)
    flow, stop = (int(m[5]) / 10 if m[5] else None), (int(m[6]) / 10 if m[6] else None)     # _F08 = 0.8 mL/min, _T15 = 1.5 min
    if (flow or stop) and not fia: return None                                 # fast kinetics: no column only
    if flow is not None and not 0.2 <= flow <= 0.8: return None               # about 27 bar at 0.8 mL/min with the thin tubing, the scheduler stops at 30
    if stop is not None and not 0.5 <= stop <= 3: return None
    if not (230 <= nm <= 600 if kind == "EM" else 290 <= nm <= 700) or gain > 18: return None
    up = lambda v: int(-(-v // 5) * 5)
    if kind == "EM":
        lo = max(up(nm + 12), 290); hi = min(lo + 160, 700, 2 * nm - 20)
        fld = {"MultiWavelengthMode": "MultiEmission", "Spectra_Excitation_Mode": "None", "Signal_Excitation_Wavelength": nm, "Signal_Emission_Wavelength": max(340, lo) if nm < 310 else lo + 15,
               "Spectra_Emission_Mode": "All", "Spectra_Emission_From": lo, "Spectra_Emission_To": hi, "Spectra_Emission_Step": 5}
    else:
        lo, hi = max(230, up(nm / 2 + 20)), nm // 5 * 5 - 20
        fld = {"MultiWavelengthMode": EX_MODE, "Spectra_Emission_Mode": "None", "Signal_Excitation_Wavelength": max(280, lo) if hi >= 280 else hi, "Signal_Emission_Wavelength": nm,
               "Spectra_Excitation_Mode": "All", "Spectra_Excitation_From": lo, "Spectra_Excitation_To": hi, "Spectra_Excitation_Step": 5}
    top = max(400, min(600, (hi if kind == "EX" else nm) + 60))
    return {"PMP": {"StopTime_Time": stop or (3 if fia else RUN_MIN), "Flow": flow or (0.4 if fia else FLOW)},
            "DAD": {"SpectraAcquisition_Mode": "All", "SpectraAcquisition_From": 230, "SpectraAcquisition_To": top, "SpectraAcquisition_Step": 2},
            "FLD": {**fld, "PMTGain": gain}}


def on_pc(name):
    """True if this method was written with exactly these settings and read back."""
    try: return json.load(open(REG)).get(name) == {f"{m}.{k}": v for (m, k), v in settings(name).items()}
    except (OSError, ValueError): return False


def remember(name):
    try: d = json.load(open(REG))
    except (OSError, ValueError): d = {}
    d[name] = {f"{m}.{k}": v for (m, k), v in settings(name).items()}
    json.dump(d, open(REG, "w"), indent=1)


def settings(name):
    out = {}
    own = METHODS.get(name) or scan(name)
    if own is None: raise KeyError(name)
    for src in (COMMON, own):
        for m, kv in src.items():
            out.update({(m, k): v if isinstance(v, str) else float(v) for k, v in kv.items()})
    return out


def show(v):
    return v if isinstance(v, str) else f"{v:g}"


def read(link, m, k, like):
    """Read one setting as text or number, whichever `like` is."""
    if isinstance(like, str):
        r = link.ask(f'response$ = ObjHdrText$(RC{m}1Method[1], "{k}")')
        return r[0] if r else None
    r = link.ask(f'response_num = ObjHdrVal(RC{m}1Method[1], "{k}")')
    return float(r[1]) if r else None


def verify(names):
    """Read-only: load each method that exists on the PC, compare it with its definition, remember the ones that match."""
    import time
    from hplc_health import Link
    link = Link(); text = lambda e: (link.ask("response$ = " + e) or [None])[0]
    if text("VAL$(_MethodOn)") != "0" or text("VAL$(_SequenceOn)") != "0": sys.exit("a run or sequence is active: nothing sent")
    data = "/srv/hplc/data"; out = data + "/methods_list.txt"
    if os.path.exists(out): os.remove(out)
    if not link.ask('ExecNoWait "cmd /c Z:\\macros\\list_methods.bat"'): sys.exit("ChemStation refused the list command")
    end = time.time() + 40
    while not os.path.exists(out) and time.time() < end: time.sleep(1)
    if not os.path.exists(out): sys.exit("the list of methods on the PC did not appear")
    have = {l.strip().upper() for l in open(out, errors="replace") if l.strip()}
    bad = 0
    for name in names:
        if name.upper() not in have: print(f"{name}: not created on the PC"); bad += 1; continue
        if not link.ask(f'LoadMethod "{P}", "{name}"', wait=60) or (text("_MethFile$") or "").upper() != name.upper():
            print(f"{name}: could not be loaded"); bad += 1; continue
        for m in COMMON: link.ask(f"UploadRCMethod {m}1")
        diff = {f"{m}.{k}": (v, g) for (m, k), v in settings(name).items() if (g := read(link, m, k, v)) != v}
        if diff: print(name, "DIFFERENT (wanted, found):", diff); bad += 1
        else: remember(name); print(f"{name}: verified, {len(settings(name))} settings")
    link.ask(f'LoadMethod "{P}", "{BASE}"', wait=60)
    sys.exit(bool(bad))


def main():
    if "--verify" in sys.argv:
        return verify([a for a in sys.argv[1:] if a.endswith(".M")] or list(METHODS))
    if "--write" not in sys.argv:
        for n in METHODS:
            print(n, *(f"  {m}.{k} = {show(v)}" for (m, k), v in settings(n).items()), sep="\n")
        return
    from hplc_health import Link
    link = Link()
    text = lambda e: (link.ask("response$ = " + e) or [None])[0]

    def do(cmd, wait=60):
        if not link.ask(cmd, wait=wait):
            sys.exit(f"ChemStation refused: {cmd}\n{text('_ErrMsg$')}")

    def load(name):
        do(f'LoadMethod "{P}", "{name}"')
        if (text("_MethFile$") or "").upper() != name.upper():
            sys.exit(f"{name} did not load")
        for m in COMMON:
            do(f"UploadRCMethod {m}1")

    if text("VAL$(_MethodOn)") != "0" or text("VAL$(_SequenceOn)") != "0":
        sys.exit("a run or sequence is active: nothing changed")
    names = [a for a in sys.argv[1:] if a.endswith(".M")] or list(METHODS)
    for n in names:
        if n not in METHODS and not scan(n): sys.exit(f"unknown method name: {n}")
    bad = 0
    for name in names:
        want = settings(name)
        load(BASE)
        do(f'SaveMethod "{P}", "{name}", "Created by make_methods.py"')      # from here on the copy is active
        if (text("_MethFile$") or "").upper() != name.upper():
            sys.exit("the copy is not active: stopped before changing anything")
        changed = set()
        for (m, k), v in want.items():
            cur = read(link, m, k, v)
            if cur is None: sys.exit(f"{m}.{k} does not exist in ChemStation (it would be invented, not set): stopped, the copy {name} is unfinished")
            if cur != v:
                changed.add(m)
                do(f'SetObjHdrText RC{m}1Method[1], "{k}", "{v}"' if isinstance(v, str) else
                   f'SetObjHdrVal RC{m}1Method[1], "{k}", {v:g}')
        for m in sorted(changed):
            do(f"DownloadRCMethod {m}1")
        print(f"saving {name}: click OK if ChemStation shows a parameter mismatch box", flush=True)
        do(f'SaveMethod "{P}", "{name}", "Settings from make_methods.py"', wait=900)
        load(BASE)
        if all(read(link, m, k, v) == v for (m, k), v in want.items()):
            sys.exit("the base method shows the new values: the read-back cannot be trusted, stopped")
        load(name)
        diff = {f"{m}.{k}": (v, g) for (m, k), v in want.items() if (g := read(link, m, k, v)) != v}
        bad += bool(diff)
        if not diff: remember(name)
        print(name, "DIFFERENT (wanted, found): " + str(diff) if diff else f"saved and verified, {len(want)} settings", flush=True)
    load(BASE)
    print("loaded now:", BASE, "| pump:", text('ObjHdrText$(RCPMP1Status[1], "RunState")'))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

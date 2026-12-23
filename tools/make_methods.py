#!/usr/bin/env python3
"""Create or refresh the PI_*.M methods in ChemStation, reload each from disk and compare every value.

  make_methods.py            show the settings, send nothing
  make_methods.py --write    write them (instrument idle; nothing is switched on, nothing is injected)

ChemStation edits a copy of each module's settings: UploadRCMethod fills the copy from the loaded method, and
DownloadRCMethod puts it back. Without them, SaveMethod saves the old values and reading shows the last edit.

Column: Superdex 200 Increase 10/300 GL, 24 mL. Only methods whose names start with PI_ are ever saved.
"""
import sys
P = "C:\\Chem32\\1\\METHODS\\"
FLOW = 0.8                     # mL/min
# Column limits (Cytiva instruction 29-0272-71 AE, 10/300): hardware 50 bar, packed bed below 40 bar (individual for each
# column, can be lower), flow 0.75 recommended, 1.8 maximum in water at room temperature. The pump reads the sum of
# tubing, bed and detectors, so 40 bar at the pump keeps both below their limits.
MAX_BAR = 40
RUN_MIN = 40                   # 32 mL = 1.3 column volumes, so salt and small molecules leave the column too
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
    "PI_SEC_PRIME.M": {"PMP": {"StopTime_Time": 10}},      # 8 mL
}


def settings(name):
    out = {}
    for src in (COMMON, METHODS[name]):
        for m, kv in src.items():
            out.update({(m, k): float(v) for k, v in kv.items()})
    return out


def main():
    if "--write" not in sys.argv:
        for n in METHODS:
            print(n, *(f"  {m}.{k} = {v:g}" for (m, k), v in settings(n).items()), sep="\n")
        return
    from hplc_health import Link
    link = Link()
    text = lambda e: (link.ask("response$ = " + e) or [None])[0]

    def get(m, k):
        r = link.ask(f'response_num = ObjHdrVal(RC{m}1Method[1], "{k}")')
        return float(r[1]) if r else None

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
    names = [a for a in sys.argv[1:] if a in METHODS] or list(METHODS)
    bad = 0
    for name in names:
        want = settings(name)
        load(BASE)
        do(f'SaveMethod "{P}", "{name}", "Created by make_methods.py"')      # from here on the copy is active
        if (text("_MethFile$") or "").upper() != name.upper():
            sys.exit("the copy is not active: stopped before changing anything")
        changed = set()
        for (m, k), v in want.items():
            if get(m, k) != v:
                changed.add(m)
                do(f'SetObjHdrVal RC{m}1Method[1], "{k}", {v:g}')
        for m in sorted(changed):
            do(f"DownloadRCMethod {m}1")
        print(f"saving {name}: click OK if ChemStation shows a parameter mismatch box", flush=True)
        do(f'SaveMethod "{P}", "{name}", "Settings from make_methods.py"', wait=900)
        load(BASE)
        if all(get(m, k) == v for (m, k), v in want.items()):
            sys.exit("the base method shows the new values: the read-back cannot be trusted, stopped")
        load(name)
        diff = {f"{m}.{k}": (v, g) for (m, k), v in want.items() if (g := get(m, k)) != v}
        bad += bool(diff)
        print(name, "DIFFERENT (wanted, found): " + str(diff) if diff else f"saved and verified, {len(want)} settings", flush=True)
    load(BASE)
    print("loaded now:", BASE, "| pump:", text('ObjHdrText$(RCPMP1Status[1], "RunState")'))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

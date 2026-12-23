#!/usr/bin/env python3
"""Measure the tubing pressure, so the pressure ON THE COLUMN can be calculated from the pump reading. NO COLUMN FITTED.

  pressure_test.py before    the tube that feeds the column is open and drips into a beaker
  pressure_test.py total     that tube is joined to the detector side with a zero-volume union (no loop, no column)

Runs 0.2, 0.4, 0.6 and 0.8 mL/min with the method PI_FIA_FLUOR and stops above 45 bar. Results go to pressure.json, which
hplc_run.py uses:  column inlet = pump - before;   gel bed = pump - total.
Follows Cytiva instruction 29-0272-71 for systems with a pressure sensor in the pump only.
"""
import json, os, sys, time
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pressure.json")
FLOWS = (0.2, 0.4, 0.6, 0.8)


def slope(points):
    """bar per mL/min, straight line through zero"""
    return sum(f * p for f, p in points) / sum(f * f for f, _ in points)


def load():
    try:
        d = json.load(open(FILE))
        return slope(d["before"]["points"]), slope(d["total"]["points"])
    except (OSError, KeyError, ValueError):
        return None


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("before", "total"): sys.exit(__doc__)
    from hplc_health import Link
    import make_methods as mm
    k = Link()

    def text(e): return (k.ask("response$ = " + e) or [""])[0]
    def num(e):
        r = k.ask("response_num = " + e)
        if not r: raise RuntimeError("cannot read " + e)
        return float(r[1])
    def do(c):
        if not k.ask(c, wait=60): raise RuntimeError(f"refused: {c}: {text('_ErrMsg$')}")
    def pf():
        if text('ObjHdrText$(RCPMP1Status[1], "ErrorState_State")') != "NoError": raise RuntimeError("pump error")
        p, f = num('ObjHdrVal(RCPMP1Status[1], "Pressure")'), num('ObjHdrVal(RCPMP1Status[1], "Flow")')
        if p > 45: raise RuntimeError(f"{p:.0f} bar at {f:.2f} mL/min")
        return p, f

    pts = []; on = False; code = 0
    try:
        if text("VAL$(_MethodOn) + VAL$(_SequenceOn)") != "00": raise RuntimeError("a run is active")
        do(f'LoadMethod "{mm.P}", "PI_FIA_FLUOR.M"')
        if text("_MethFile$") != "PI_FIA_FLUOR.M": raise RuntimeError("the method did not load")
        do("UploadRCMethod PMP1")
        for flow in FLOWS:
            do(f'SetObjHdrVal RCPMP1Method[1], "Flow", {flow}'); do("DownloadRCMethod PMP1")
            if not on: on = True; do("PumpAll ON")
            end = time.time() + 60
            while abs(pf()[1] - flow) > 0.01:
                if time.time() > end: raise RuntimeError(f"flow does not reach {flow}")
                time.sleep(1)
            seen = []                                  # steady: the last 5 readings within 1 bar
            while time.time() < end + 60:
                seen.append(pf()[0]); time.sleep(1.5)
                if len(seen) >= 8 and max(seen[-5:]) - min(seen[-5:]) < 1: break
            pts.append((flow, round(sum(seen[-5:]) / 5, 1))); print(f"{flow} mL/min: {pts[-1][1]} bar", flush=True)
    except (RuntimeError, SystemExit, KeyboardInterrupt) as e:
        code = 1; print("STOPPED:", e)
    finally:
        if on:
            try: do("PumpAll OFF"); time.sleep(4); print("pump off, flow", num('ObjHdrVal(RCPMP1Status[1], "Flow")'))
            except (RuntimeError, SystemExit) as e: code = 2; print("!!! SWITCH THE PUMP OFF AT THE INSTRUMENT:", e)
    if len(pts) == len(FLOWS):
        d = json.load(open(FILE)) if os.path.exists(FILE) else {}
        d[sys.argv[1]] = {"points": pts, "date": time.strftime("%Y-%m-%d %H:%M")}
        json.dump(d, open(FILE, "w"), indent=1); print(f"{sys.argv[1]}: {slope(pts):.1f} bar per mL/min, saved")
    sys.exit(code)


if __name__ == "__main__":
    main()

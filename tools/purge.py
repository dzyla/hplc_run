#!/usr/bin/env python3
"""Wash the solvent line of channel A with the PURGE VALVE OPEN (flow goes to waste, not to the column).

  purge.py --valve-open [--flow 5] [--minutes 5]

Starts at 0.5 mL/min and goes up only if the pressure stays near zero, which shows that the valve is open. Any higher
pressure stops the pump. The pump's own limit is set to 20 bar for the wash. It uses its own method, PI_PURGE.M, because
ChemStation may offer to save the wash settings (5 mL/min) into whatever method is loaded.
"""
import argparse, sys, time
from hplc_health import Link
import make_methods as mm

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--valve-open", action="store_true", required=True)
ap.add_argument("--flow", type=float, default=5); ap.add_argument("--minutes", type=float, default=5)
a = ap.parse_args()
if not 0.5 <= a.flow <= 5 or not 0 < a.minutes <= 15: sys.exit("flow 0.5 to 5, minutes up to 15")
k = Link()
say = lambda *x: print(time.strftime("%H:%M:%S"), *x, flush=True)
text = lambda e: (k.ask("response$ = " + e) or [""])[0]


def num(e):
    r = k.ask("response_num = " + e)
    if not r: raise RuntimeError("cannot read " + e)
    return float(r[1])


def do(c):
    if not k.ask(c, wait=30): raise RuntimeError(f"refused: {c}: {text('_ErrMsg$')}")


def state():
    return (num('ObjHdrVal(RCPMP1Status[1], "Pressure")'), num('ObjHdrVal(RCPMP1Status[1], "Flow")'),
            text('ObjHdrText$(RCPMP1Status[1], "ErrorState_State")'))


def setp(**kv):
    for f, v in kv.items(): do(f'SetObjHdrVal RCPMP1Method[1], "{f}", {v:g}')
    do("DownloadRCMethod PMP1")


def hold(seconds, limit, flow):
    end = time.time() + seconds; last = 0; top = 0
    while time.time() < end:
        p, f, e = state(); top = max(top, p)
        if e != "NoError": raise RuntimeError("pump error")
        if p > limit: raise RuntimeError(f"pressure {p:.1f} bar at {f:.2f} mL/min is above {limit}: the purge valve may not be open")
        if time.time() - last > 30: say(f"flow {f:.2f} mL/min, pressure {p:.1f} bar"); last = time.time()
        time.sleep(0.5)
    if f < 0.8 * flow: raise RuntimeError(f"flow is {f:.2f}, expected {flow:g}")
    say(f"step {flow:g} mL/min done, highest pressure {top:.1f} bar")


code = 0; begun = False
try:
    if text("VAL$(_MethodOn) + VAL$(_SequenceOn)") != "00": raise RuntimeError("a run is active")
    do(f'LoadMethod "{mm.P}", "PI_PURGE.M"')
    if text("_MethFile$") != "PI_PURGE.M": raise RuntimeError("method did not load")
    do("UploadRCMethod PMP1")
    if num('ObjHdrVal(RCPMP1Method[1], "PumpChannel_CompositionPercentage")') != 100: raise RuntimeError("channel A is not 100 %")
    setp(HighPressureLimit=20, MaximumFlowRamp=20, Flow=0.5)
    do("UploadRCMethod PMP1")
    got = num('ObjHdrVal(RCPMP1Method[1], "HighPressureLimit")'), num('ObjHdrVal(RCPMP1Method[1], "Flow")')
    if got != (20, 0.5): raise RuntimeError(f"pump settings not accepted: {got}")
    begun = True
    do("PumpAll ON"); say("pump on at 0.5 mL/min")
    time.sleep(5); hold(25, 5, 0.5)
    if a.flow > 2: setp(Flow=2); time.sleep(4); hold(15, 8, 2)
    setp(Flow=a.flow); time.sleep(4); hold(a.minutes * 60, 15, a.flow)
except (RuntimeError, SystemExit, KeyboardInterrupt) as e:
    code = 1; say("STOPPED:", e)
finally:
    if begun:
        for i in range(3):
            try:
                do("PumpAll OFF"); time.sleep(4); p, f, e = state()
                if f < 0.05: say(f"pump off, flow {f:.2f}, pressure {p:.1f}"); break
            except (RuntimeError, SystemExit) as e: say("pump off failed:", e)
        else: say("!!! PUMP MAY STILL BE ON: switch it off at the instrument"); code = 2
        try:
            do(f'LoadMethod "{mm.P}", "PI_PURGE.M"'); do("UploadRCMethod PMP1")
            say("settings now:", num('ObjHdrVal(RCPMP1Method[1], "Flow")'), "mL/min, limit", num('ObjHdrVal(RCPMP1Method[1], "HighPressureLimit")'))
        except (RuntimeError, SystemExit) as e: say("!!! wash settings are still loaded:", e); code = 2
sys.exit(code)

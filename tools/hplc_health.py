#!/usr/bin/env python3
"""Read-only health report of the HPLC, through the ChemStation macro hplc_talk.mac (HPLCTalk_Run must be running).

  hplc_health.py            report for people
  hplc_health.py --json     same values as JSON (for logging)
  hplc_health.py --method   settings of the method loaded in ChemStation now
  hplc_health.py --fields PMP|ALS|THM|DAD|FLD    names of all status fields of one module

Only reads status registers (ObjHdrText$ / ObjHdrVal). It never switches anything.
--method first refreshes ChemStation's readable copy of the settings (UploadRCMethod).
Do not run it at the same time as hplc_gate.py: there is one command file, so one client at a time.
"""
import argparse, fcntl, json, os, re, sys, time

DIR = "/srv/hplc/comm"
NAMES = {"PMP": "Pump", "ALS": "Autosampler", "THM": "Column oven", "DAD": "DAD detector", "FLD": "Fluorescence det."}
STATE = ["ConnectionState_State", "RunState", "NotReadyState_State", "NotReadyState_Description", "ErrorState_State",
         "ErrorState_Description", "EMFState_State", "EMFState_Description", "FirmwareVersion"]
TEXT = {"DAD": ["UVLampState", "LampTag_ProductNumber", "LampTag_SerialNumber", "LampTag_ProductionDate",
                "LampTag_LastPassedTestDate", "CellTag_CellName", "CellTag_SerialNumber"],
        "FLD": ["Lamp_State"], "ALS": ["Injection_State", "Sample_Location"], "PMP": [], "THM": []}
NUM = {"PMP": ["Pressure", "MaxPressureMethodLimit", "Flow", "Ripple", "PumpChannel_CompositionPercentage",
               "PumpChannel2_CompositionPercentage", "BottleFilling_CurrentPercent", "BottleFilling2_CurrentPercent",
               "BottleFilling3_CurrentPercent", "BottleFilling4_CurrentPercent"],
       "THM": ["TemperatureControl_Actual", "TemperatureControl_Setpoint", "TemperatureControl2_Actual",
               "TemperatureControl2_Setpoint"],
       "DAD": ["LampTag_BurnTime", "LampTag_NumberOfIgnitions", "LampTag_MinimumLifeTime"], "ALS": [], "FLD": []}

METHOD = {"PMP": ["Flow", "MaximumFlowRamp", "LowPressureLimit", "HighPressureLimit", "StopTime_Time", "PostTime_Time",
                  "PumpChannel_IsUsed", "PumpChannel_CompositionPercentage", "PumpChannel2_IsUsed",
                  "PumpChannel2_CompositionPercentage", "PumpChannel3_IsUsed", "PumpChannel4_IsUsed"],
          "ALS": ["Injection_Volume", "StopTime_Time"],
          "THM": ["TemperatureControl_Temperature", "TemperatureControl2_Temperature"],
          "DAD": ["UVLampRequired"] + [f"Signal{i}_{k}" for i in ("", 2, 3) for k in ("IsUsed", "Wavelength")],
          "FLD": ["Lamp_IsRequired", "Signal_Excitation_Wavelength", "Signal_Emission_Wavelength"]}
METHOD_TEXT = {"PMP": ["StopTime_Mode", "PumpChannel_Position1_UserName", "PumpChannel2_Position1_UserName"],
               "ALS": ["Injection_Mode", "StopTime_Mode"], "THM": ["TemperatureControl_Mode", "TemperatureControl2_Mode"],
               "DAD": ["StopTime_Mode", "SpectraAcquisition_Mode"], "FLD": ["StopTime_Mode", "AcquisitionMode"]}


class Link:
    def __init__(self):
        self.lock = open(f"/tmp/hplc_health.{os.getuid()}.lock", "w")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit("another hplc_health.py is running")
        self.n = 255
        self.ask("last_cmd_no = 0")       # restart the numbering, as pychemstation does
        self.n = 0

    def ask(self, cmd, wait=15):
        """Send one command; return (text, number), or None if ChemStation reports an error."""
        if self.n == 255 and cmd != "last_cmd_no = 0":
            self.ask("last_cmd_no = 0")   # stay below 256, or the next program's restart (256) would be ignored
            self.n = 0
        self.n += 1
        with open(f"{DIR}/cmd", "w", encoding="utf8") as f:
            f.write(f"{self.n} {cmd}")
        end = time.time() + wait
        while time.time() < end:
            time.sleep(0.1)
            try:
                reply = open(f"{DIR}/reply", encoding="utf_16").read()
            except (OSError, UnicodeError):
                continue
            if not re.search(rf"(?m)^\s*{self.n}\b.*DONE", reply):
                continue
            m = re.search(r"String Responses:(.*?)Numerical Responses:\s*(\S+)", reply, re.S)
            return None if "ERROR:" in reply or not m else (m[1].strip(), m[2])
        sys.exit("No answer from ChemStation. Is HPLCTalk_Run running, and is Z: connected on the PC?")

    def texts(self, reg, fields):
        out = {}
        for i in range(0, len(fields), 5):
            part = fields[i:i + 5]
            a = self.ask("response$ = " + ' + "|" + '.join(f'ObjHdrText$({reg}, "{f}")' for f in part))
            v = a[0].split("|") if a else []
            out.update(zip(part, (x.strip() for x in v)) if len(v) == len(part) else {f: None for f in part})
        return out

    def nums(self, reg, fields):
        out = {}
        for f in fields:
            a = self.ask(f'response_num = ObjHdrVal({reg}, "{f}")')
            out[f] = float(a[1]) if a else None
        return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--method", action="store_true")
    ap.add_argument("--fields", choices=list(NAMES))
    a = ap.parse_args()
    link = Link()
    if a.fields:
        for i in range(1, 200, 5):
            r = link.ask("response$ = " + ' + "|" + '.join(f"ObjHdrName$(RC{a.fields}1Status[1], {k})" for k in range(i, i + 5)))
            got = [x.strip() for x in r[0].split("|")] if r else [""]
            print("\n".join(x for x in got if x))
            if "" in got:
                return
        return
    if a.method:
        r = link.ask("response$ = _MethPath$ + _MethFile$")
        out = {"method": r[0] if r else None}
        for m in NAMES:
            reg = f"RC{m}1Method[1]"
            link.ask(f"UploadRCMethod {m}1")      # refresh ChemStation's readable copy from the loaded method
            out[m] = {**link.texts(reg, METHOD_TEXT[m]), **link.nums(reg, METHOD[m])}
        r = link.ask('response_num = TabHdrVal(RCPMP1Method[1], "Timetable", "NumberOfRows")')
        out["PMP"]["gradient_rows"] = float(r[1]) if r else None
        if a.json:
            print(json.dumps(out))
            return
        for k, v in out.items():
            print(f"{k}: {v}" if k == "method" else f"\n{NAMES[k]}\n" + "\n".join(f"  {x}: {y}" for x, y in v.items()))
        return
    top = {"time": time.strftime("%Y-%m-%d %H:%M:%S")}
    for k, e in (("status", "AcqStatus$"), ("method", "_MethFile$"), ("last_data_file", "_DataFile1$")):
        r = link.ask(f"response$ = {e}")
        top[k] = r[0] if r else None
    mods = {}
    for m in NAMES:
        reg = f"RC{m}1Status[1]"
        mods[m] = {**link.texts(reg, STATE + TEXT[m]), **link.nums(reg, NUM[m])}
    if a.json:
        print(json.dumps({**top, "modules": mods}))
        return
    print("  ".join(f"{k}: {v}" for k, v in top.items()))
    for m, v in mods.items():
        print(f"\n{NAMES[m]} ({m}), firmware {v['FirmwareVersion']}")
        print(f"  {v['ConnectionState_State']}, {v['RunState']}, {v['NotReadyState_State']}"
              + (f" ({v['NotReadyState_Description']})" if v["NotReadyState_Description"] else ""))
        print(f"  errors: {v['ErrorState_State']} {v['ErrorState_Description'] or ''}")
        print(f"  maintenance: {v['EMFState_State']} {v['EMFState_Description'] or ''}")
        for f in TEXT[m] + NUM[m]:
            print(f"  {f}: {v[f]}")


if __name__ == "__main__":
    main()

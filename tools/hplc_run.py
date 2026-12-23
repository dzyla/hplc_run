#!/usr/bin/env python3
"""Run Superdex SEC injections through ChemStation: a list of vials, or one vial over time.

  hplc_run.py vials  --vials 11:lysozyme 12:bsa:2 --method PI_SEC_RUN      (vial:name[:injections])
  hplc_run.py vials  --vials 11-20:refold --method PI_FIA_TRP --every 8    (vials 11 to 20, one injection every 8 min)
  hplc_run.py course --vial 11 --name mysample --hours 0 0.75 1.5 2.25 4 8 12 16 --method PI_SEC_RUN
  experiment.py ...                      samples x measurements x timing, see experiment.py --help
  hplc_run.py course --vial 11 --name mysample --waits 30 60 120           (standby minutes BETWEEN runs, then wash and inject)

Two setups:  --setup column    (PI_SEC_ methods) the next injection follows when the previous run is over; --every is refused
             --setup nocolumn  (PI_FIA_ methods) runs of minutes; --every sets the interval; wash 5 min instead of 10
Without --setup it follows from the method.

--hours counts from the first injection. --waits counts from the end of each run: pump off for that time, lamps also off
if the wait is at least --lamp-off-after, then warm-up (only if the lamps were off), prime, inject.
--start 22:30 makes the first injection at that time (tomorrow if it has passed). After each run the data is copied to
/srv/hplc/data and plotted (--no-fetch to skip).

Without --go it only prints the plan. --simulate plays the whole plan in seconds, without the instrument.
--check prepares the first injection in the real ChemStation but switches nothing on and injects nothing.
--go runs it on the instrument. Every injection is a one-row sequence (PI_RUN.S),
started once and never repeated automatically.

Before an injection after a pause: lamps on (warm-up), then pump on for the prime, then inject. In pauses that are long
enough, pump and lamps are off. At the end, and after any fault, pump and lamps are switched off.
"""
import argparse, csv, json, os, re, shutil, subprocess, sys, time
from make_methods import on_pc, settings
import pressure_test

P = "C:\\Chem32\\1\\METHODS\\"
SEQ = "C:\\Chem32\\1\\SEQUENCE\\"
ROW = '_SEQUENCE[1], "SeqTable1"'
DATA = "/srv/hplc/data"
WASH_VIAL = 2         # needle wash, set in the methods
TURNAROUND = 3        # min allowed for needle wash, injection, saving data and getting ready
BUSY = ("PREPARING", "INJECTING", "RUN", "POSTRUN", "RAWDATA")
MODS = ("PMP", "ALS", "THM", "DAD", "FLD")


def pause(gap, a):
    """What to switch off in a wait of `gap` minutes: (pump, lamps)."""
    return gap > a.prime + 5, gap > a.warmup + a.prime + a.lamp_off_after


class Fault(Exception):
    pass


class RealClock:
    now = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class SimClock:
    def __init__(self): self.t = time.time()
    def now(self): return self.t
    def sleep(self, s): self.t += s


class SimLink:
    """Behaves like ChemStation for the commands used here. fail='pressure' raises the pressure in the second run."""
    def __init__(self, clock, fail=None, run_min=40):
        self.run_min = run_min; self.c, self.fail, self.end, self.runs = clock, fail, 0, []
        self.pump = self.lamp = False; self.vial = 1; self.meth = "OTHER.M"; self.seq = "DEF_LC.S"; self.row = {}; self.pump_min = 0; self.tp = 0

    def ask(self, cmd, wait=15):
        self.c.sleep(0.5)
        busy = self.c.now() < self.end
        if cmd == "RunSequence":
            assert self.pump and self.lamp and not busy, "injected while not ready"
            self.runs.append((self.c.now(), self.vial, cmd)); self.end = self.c.now() + (20 if self.fail == "abort" and len(self.runs) == 1 else settings(self.row["Method"] + ".M")[("PMP", "StopTime_Time")] * 60 + 110)
        elif cmd.startswith("LoadMethod"): self.meth = re.findall(r'"([^"]*)"', cmd)[1]
        elif cmd == "PumpAll ON": self.pump, self.tp = True, self.c.now()
        elif cmd == "PumpAll OFF":
            if self.pump: self.pump_min += (self.c.now() - self.tp) / 60
            self.pump = False
        elif cmd == "LampAll ON": self.lamp = True
        elif cmd == "LampAll OFF": self.lamp = False
        elif cmd.startswith("SetTabVal") and '"Vial"' in cmd: self.vial = int(cmd.split()[-1])
        elif cmd.startswith("SetTabText"): self.row[cmd.split('"')[3]] = cmd.split('"')[5]
        elif "TabText$" in cmd: return ("|".join(self.row.get(c, "") for c in ("Method", "SampleName")), "0")
        elif '1, "Vial")' in cmd: return ("", str(self.vial))
        elif "NumberOfRows" in cmd: return ("", "1")
        elif cmd.startswith("LoadSequence"): self.seq = re.findall(r'"([^"]*)"', cmd)[1]
        elif "_SeqFile$" in cmd: return (self.seq, "0")
        elif "AcqStatus$" in cmd: return ("RUN" if busy else "PRERUN" if self.pump and self.lamp else "NOTREADY", "0")
        elif "_MethodOn" in cmd: return ("1|0" if busy else "0|0", "0")
        elif "_MethFile$" in cmd: return (self.meth, "0")
        elif "StopTime_Time" in cmd: return ("", str(settings(self.meth)[("PMP", "StopTime_Time")]))
        elif "HighPressureLimit" in cmd: return ("", "40")
        elif 'Status[1], "Flow"' in cmd: return ("", "0.8" if self.pump else "0")
        elif '"Pressure"' in cmd:
            return ("", "49" if self.fail and len(self.runs) == 2 and busy else "20" if self.pump else "0")
        elif "UVLampState" in cmd: return ("On|On" if self.lamp else "Off|Off", "0")
        elif "NotReadyState_State" in cmd:
            return ("Ready" if (self.pump and self.lamp) else "NotReady", "0")
        elif "ErrorState_State" in cmd: return ("|".join(["NoError"] * 5), "0")
        return ("", "0")


class Runner:
    def __init__(self, link, clock, args, jobs):
        self.k, self.c, self.a, self.jobs = link, clock, args, jobs
        self.t0 = None; self.on = {"pump": False, "lamp": False}; self.rows = []; self.cal = args.cal; self.stop_min = 40.0; self.last = 0; self.group_t = 0; self.events = []; self.trace = []

    def say(self, msg):
        rel = "" if self.t0 is None else f" (t = {(self.c.now() - self.t0) / 60:.1f} min)"
        line = time.strftime("%m-%d %H:%M:%S", time.localtime(self.c.now())) + rel + " " + msg
        self.events.append(line); print(line, flush=True)

    def ask(self, cmd, wait=20):
        try:
            return self.k.ask(cmd, wait=wait)
        except SystemExit as e:
            raise Fault(f"no answer to: {cmd}") from e

    def text(self, e):
        r = self.ask("response$ = " + e)
        if not r: raise Fault(f"cannot read {e}")
        return r[0]

    def num(self, e):
        r = self.ask("response_num = " + e)
        if not r: raise Fault(f"cannot read {e}")
        return float(r[1])

    def do(self, cmd):
        if not self.ask(cmd, wait=60): raise Fault(f"ChemStation refused: {cmd}")

    def active(self):
        return self.text('VAL$(_MethodOn) + "|" + VAL$(_SequenceOn)') != "0|0" or self.text("AcqStatus$") in BUSY

    def check(self):
        mods = [m for m in MODS if not (m == "THM" and getattr(self.a, "ignore_oven", False))]   # the oven only, and only when asked
        errs = self.text(' + "|" + '.join(f'ObjHdrText$(RC{m}1Status[1], "ErrorState_State")' for m in mods)).split("|")
        bad = [m for m, e in zip(mods, errs) if e != "NoError"]
        if bad: raise Fault("module error: " + ", ".join(bad))
        p = self.num('ObjHdrVal(RCPMP1Status[1], "Pressure")')
        if self.on["pump"]: self.trace.append((self.c.now(), p))
        if self.cal:
            f = self.num('ObjHdrVal(RCPMP1Status[1], "Flow")'); inlet, bed = p - self.cal[0] * f, p - self.cal[1] * f
            if inlet > self.a.max_inlet: raise Fault(f"column inlet at {inlet:.0f} bar (pump {p:.0f}), limit {self.a.max_inlet:g}")
            if bed > self.a.max_bed: raise Fault(f"gel bed at {bed:.0f} bar (pump {p:.0f}), limit {self.a.max_bed:g}")
        elif p > self.a.max_pressure: raise Fault(f"pressure {p:.0f} is above {self.a.max_pressure:g}")
        return p

    def switch(self, what, on):
        if self.on[what] != on:
            self.do(f"{'PumpAll' if what == 'pump' else 'LampAll'} {'ON' if on else 'OFF'}")
            self.on[what] = on; self.say(f"{what} {'on' if on else 'off'}")
            if what == "lamp": self.c.sleep(8); self.say(f"lamp state (UV|fluorescence): {self.lamps()}")

    def lamps(self):
        return self.text('ObjHdrText$(RCDAD1Status[1], "UVLampState") + "|" + ObjHdrText$(RCFLD1Status[1], "Lamp_State")')

    def fetch(self):
        """Copy the newest run to the Pi and plot it. A failure here never stops the series: the data stays on the PC."""
        if self.a.simulate or self.a.no_fetch: return
        done = f"{DATA}/copy_done.txt"
        try:
            time.sleep(10)
            if os.path.exists(done): os.remove(done)
            self.do('ExecNoWait "cmd /c Z:\\macros\\copy_data.bat"')
            end = time.time() + 90
            while not os.path.exists(done) and time.time() < end: time.sleep(1)
            if not os.path.exists(done) or "exit 0" not in open(done).read(): raise OSError("the copy did not finish")
            d = max(x for x in os.listdir(DATA) if x.startswith("PI_RUN ")); here = os.path.dirname(os.path.abspath(__file__))
            p = subprocess.run([here + "/venv/bin/python", here + "/plot_run.py", f"{DATA}/{d}/001-0101.D"], capture_output=True, text=True, timeout=90)
            if p.returncode == 0:                      # one folder with every figure: a copy, the original stays with its run
                os.makedirs(f"{DATA}/figures", exist_ok=True)
                shutil.copy(f"{DATA}/{d}/001-0101_plots.png", f"{DATA}/figures/{getattr(self, 'last_name', d)}.png")
            self.say(f"data copied: {DATA}/{d}" + (", plotted, copy in figures/" if p.returncode == 0 else ", PLOT FAILED: " + p.stderr[-200:]))
            return f"{DATA}/{d}/001-0101.D"
        except (OSError, ValueError, subprocess.SubprocessError, Fault) as e:
            self.say(f"data NOT copied ({e}); it is still on the PC")

    def fetch_all(self):
        """After a fast series: copy every run folder that is not on the Pi yet, then plot each into figures/. Never raises."""
        if self.a.simulate or self.a.no_fetch: return
        done = f"{DATA}/copy_done.txt"
        try:
            if os.path.exists(done): os.remove(done)
            self.do('ExecNoWait "cmd /c Z:\\macros\\copy_all.bat"')
            end = time.time() + 600
            while not os.path.exists(done) and time.time() < end: time.sleep(2)
            if not os.path.exists(done) or "exit 0" not in open(done).read(): raise OSError("the copy did not finish")
            here = os.path.dirname(os.path.abspath(__file__)); n = bad = 0
            for d in sorted(x for x in os.listdir(DATA) if x.startswith("PI_RUN ")):
                if os.path.exists(f"{DATA}/{d}/001-0101_plots.png"): continue
                p = subprocess.run([here + "/venv/bin/python", here + "/plot_run.py", f"{DATA}/{d}/001-0101.D", "--figures", f"{DATA}/figures"], capture_output=True, text=True, timeout=120)
                n += 1; bad += p.returncode != 0
            self.say(f"{n} run(s) copied and plotted into {DATA}/figures" + (f", {bad} PLOT(S) FAILED" if bad else ""))
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            self.say(f"data NOT copied ({e}); it is still on the PC")

    def wait_until(self, t):
        while (left := t - self.c.now()) > 0:
            self.c.sleep(min(left, 30))
            if self.on["pump"]: self.check()

    def ready(self):
        end = self.c.now() + 15 * 60
        while self.c.now() < end:
            if all(self.text(f'ObjHdrText$(RC{m}1Status[1], "NotReadyState_State")') == "Ready" for m in ("PMP", "ALS", "DAD", "FLD")):
                return
            self.c.sleep(10)
        raise Fault("modules not ready after 15 min")

    def fill_row(self, vial, name, method):
        """Put one injection in PI_RUN.S and read it back."""
        self.do(f'LoadSequence "{SEQ}", "PI_RUN.S"')
        if self.text("_SeqFile$").upper() != "PI_RUN.S": raise Fault("PI_RUN.S did not load")
        if self.num(f'TabHdrVal({ROW}, "NumberOfRows")') != 1: raise Fault("PI_RUN.S must have exactly one row")
        self.do(f'SetTabVal {ROW}, 1, "InjVial", 1')
        self.do(f'SetTabVal {ROW}, 1, "Vial", {vial}')
        self.do(f'SetTabText {ROW}, 1, "Method", "{method}"')
        self.do(f'SetTabText {ROW}, 1, "SampleName", "{name}"')
        self.do(f'SaveSequence "{SEQ}", "PI_RUN.S"')
        got = self.num(f'TabVal({ROW}, 1, "Vial")'), self.text(f'TabText$({ROW}, 1, "Method") + "|" + TabText$({ROW}, 1, "SampleName")')
        if got != (vial, f"{method}|{name}"): raise Fault(f"the sequence row is not what was written: {got}")

    def load_methods(self):
        """Load every method of the plan once and compare it with its definition, before anything is switched on."""
        names = list(dict.fromkeys(getattr(self.a, "extra_methods", []) + [j["method"] for j in self.jobs[1:]]))
        for m in names + [self.jobs[0]["method"]]: self.load_method(m)      # the first one stays loaded

    def load_method(self, method):
        if not self.a.simulate and not on_pc(method + ".M"): raise Fault(f"{method} is not on the PC yet: python3 make_methods.py --write {method}.M")
        self.do(f'LoadMethod "{P}", "{method}.M"')
        if self.text("_MethFile$").upper() != f"{method}.M".upper(): raise Fault("the method did not load")
        for m in ("PMP", "DAD", "FLD"): self.do(f"UploadRCMethod {m}1")      # otherwise old values are read
        from make_methods import read, show
        for (m, k), v in settings(method + ".M").items():
            if not self.a.simulate and (g := read(self, m, k, v)) != v:
                raise Fault(f"{m}.{k} is {g} in the method, expected {show(v)}")

    def try_out(self):
        """Everything up to the first injection, without switching anything on."""
        seq, meth = self.text("_SeqFile$"), self.text("_MethFile$")
        self.load_methods(); self.fill_row(self.jobs[0]["vial"], self.jobs[0]["name"] + "_check", self.jobs[0]["method"])
        p = self.check()
        self.say(f"check passed: {len(set([j["method"] for j in self.jobs] + getattr(self.a, "extra_methods", [])))} method(s) load and match their definitions, vial {self.jobs[0]['vial']} set, no module errors, pressure {p:.0f}")
        self.do(f'LoadSequence "{SEQ}", "{seq}"'); self.do(f'LoadMethod "{P}", "{meth}"')
        self.say(f"put back: {self.text('_MethFile$')}, {self.text('_SeqFile$')}; pump {self.text('ObjHdrText$(RCPMP1Status[1], "RunState")')}")

    def inject(self, job, due):
        now = self.c.now()
        name = f'{job["name"]}_v{job["vial"]}_{time.strftime("%y%m%d-%H%M", time.localtime(now))}'
        self.stop_min = settings(job["method"] + ".M")[("PMP", "StopTime_Time")]
        self.fill_row(job["vial"], name, job["method"])
        self.ready(); p = self.check()
        lamps = self.lamps()
        if lamps != "On|On": raise Fault(f"lamps are not both on (UV|fluorescence: {lamps})")
        now = self.c.now()
        self.t0 = self.t0 or now
        if job.get("grp"): self.group_t = now
        self.last_name = name
        self.say(f'injecting vial {job["vial"]} as {name} ({job["method"]}), pressure {p:.0f}')
        # sent once; a missing answer must never lead to a second injection
        r = self.ask("RunSequence", wait=(self.stop_min + 20) * 60)
        if r is None: raise Fault("ChemStation refused to start the run")
        end = self.c.now() + 5 * 60; started = self.c.now() - now > 120       # it may answer only when the run is over
        while not started and self.c.now() < end:
            started = self.active(); self.c.sleep(5)
        if not started: raise Fault("the run did not start; check the ChemStation screen")
        end = now + (self.stop_min + 15) * 60
        while self.active():
            if self.c.now() > end: raise Fault("the run did not finish in time")
            self.check(); self.c.sleep(15)
        if self.c.now() - now < self.stop_min * 60:       # a real run takes about 90 s of preparation plus its stop time: this one was aborted
            raise Fault(f"the run ended after {self.c.now() - now:.0f} s, less than its stop time of {self.stop_min:g} min: ChemStation aborted it (see its RUN.LOG); nothing more was sent")
        self.rows.append([name, job["vial"], job["name"], "" if due is None else round((due - self.t0) / 60, 1),
                          round((now - self.t0) / 60, 1), time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))])
        self.say("run finished"); self.last = now; job["data_name"] = name

    def run(self):
        a = self.a
        if self.active(): raise Fault("a run or sequence is active already")
        self.load_methods()
        lead = (a.warmup + a.prime) * 60
        start = max(self.c.now() + lead, a.first or 0)
        for i, job in enumerate(self.jobs):          # the list may grow while it runs (see "then")
            due = None if job["at"] is None else (start if self.t0 is None else self.t0 + job["at"] * 60)
            if i == 0: due = start
            if due is not None and not self.on["pump"]:
                if not self.on["lamp"]:
                    self.wait_until(due - lead); self.switch("lamp", True)
                self.wait_until(due - a.prime * 60)
                self.switch("pump", True); self.say(f"prime: {a.prime} min, {a.prime * settings(job["method"] + ".M")[("PMP", "Flow")]:g} mL at most")
            if due is not None: self.wait_until(due)
            self.inject(job, due)
            if "then" in job:                         # needs the data first: decides what to inject next
                more = job["then"](self, self.fetch(), job)
                for j in more:
                    if not self.a.simulate and not on_pc(j["method"] + ".M"): raise Fault(f"{j['method']} is not on the PC")
                self.jobs[i + 1:i + 1] = more
            nxt = self.jobs[i + 1] if i + 1 < len(self.jobs) else None
            if nxt and "wait" in nxt:
                self.switch("pump", False)
                lamp_off = nxt["wait"] >= a.lamp_off_after
                if lamp_off: self.switch("lamp", False)
                nxt["at"] = (self.c.now() - self.t0) / 60 + nxt["wait"] + a.prime + (a.warmup if lamp_off else 0)
                self.say(f"standby {nxt['wait']:g} min")
            if nxt and "every" in nxt: nxt["at"] = max((self.group_t - self.t0) / 60 + nxt["every"], (self.c.now() - self.t0) / 60)
            if nxt and "wait" not in nxt and nxt["at"] is not None:
                pump_off, lamp_off = pause((self.t0 + nxt["at"] * 60 - self.c.now()) / 60, a)
                if pump_off: self.switch("pump", False)
                if lamp_off: self.switch("lamp", False)
            if "then" not in job and not a.fetch_at_end: self.fetch()

    def off(self):
        for w, cmd in (("pump", "PumpAll OFF"), ("lamp", "LampAll OFF")):
            if w == "lamp" and self.a.keep_lamps:
                self.say("lamps left on"); continue
            try:
                self.do(cmd); self.on[w] = False; self.say(f"{w} off")
            except Fault as e:
                self.say(f"!!! COULD NOT SWITCH {w.upper()} OFF ({e}). Go to the instrument.")

    def log(self):
        d = DATA if not self.a.simulate else "/tmp"
        f = f"{d}/run_{time.strftime('%Y%m%d-%H%M%S')}.csv"
        with open(f, "w", newline="") as h:
            csv.writer(h).writerows([["data_name", "vial", "sample", "planned_min", "actual_min", "injected_at"], *self.rows])
        self.say(f"log: {f}")
        used = list(dict.fromkeys([j["method"] for j in self.jobs] + getattr(self.a, "extra_methods", [])))
        keep = {k: v for k, v in vars(self.a).items() if isinstance(v, (str, int, float, bool, list, tuple, type(None)))}
        with open(f[:-4] + ".json", "w") as h:        # everything needed to repeat or to question this run
            json.dump({"written": time.strftime("%Y-%m-%d %H:%M:%S"), "options": keep, "tubing_calibration": self.a.cal,
                       "injections": [dict(zip(("data_name", "vial", "sample", "planned_min", "actual_min", "injected_at"), r)) for r in self.rows],
                       "method_settings": {m: {f"{a}.{b}": v for (a, b), v in settings(m + ".M").items()} for m in used if _defined(m)},
                       "pressure_bar": {"n": len(self.trace), "max": max((p for _, p in self.trace), default=None)}, "events": self.events}, h, indent=1, default=str)
        with open(f[:-4] + "_pressure.csv", "w", newline="") as h:
            csv.writer(h).writerows([["time", "bar"], *[(time.strftime("%H:%M:%S", time.localtime(t)), round(p, 2)) for t, p in self.trace]])


def plan(a, jobs):
    print("setup:", "COLUMN fitted" if a.setup == "column" else "NO column fitted")
    print("methods:", ", ".join(dict.fromkeys(j["method"] for j in jobs)))
    extra = getattr(a, "extra_methods", [])
    if extra: print("one of these is chosen from the result:", ", ".join(extra))
    of = lambda j, k: settings(j["method"] + ".M")[("PMP", k)]
    t = None; gt = 0; ml = a.prime * of(jobs[0], "Flow")
    print(f" inject at   vial  name\n          lamps on, warm up {a.warmup:g} min, then wash {ml:g} mL")
    for n, j in enumerate(jobs):
        late = ""
        if t is None: at = 0
        else:
            p = jobs[n - 1]; run = of(p, "StopTime_Time"); flow = of(j, "Flow"); free = t + run + TURNAROUND
            if "wait" in j:
                pump_off, lamp_off = True, j["wait"] >= a.lamp_off_after
                at = free - 1 + j["wait"] + a.prime + (a.warmup if lamp_off else 0); gap = j["wait"]
            else:
                want = gt + j["every"] if "every" in j else j["at"]
                at = free if want is None else max(want, free); gap = at - t - run; pump_off, lamp_off = pause(gap, a) if want is not None else (False, False)
                if want is not None and at > want: late = f"   (wanted {want:g} min; the previous run is still busy)"
            if lamp_off: print(f"          standby {gap:.0f} min: pump and lamps off, then warm up {a.warmup:g} min and wash {a.prime * flow:g} mL")
            elif pump_off: print(f"          standby {gap:.0f} min: pump off, lamps stay on, then wash {a.prime * flow:g} mL")
            ml += (a.prime if pump_off else gap) * flow
        if j.get("grp"): gt = at
        print(f"{at:7.1f} min {j['vial']:4d}  {j['name']}{late}" + ("   -> then chosen from the result" if "then" in j else ""))
        ml += of(j, "StopTime_Time") * of(j, "Flow"); t = at
    if a.ignore_oven: print("          column oven errors are IGNORED (--ignore-oven)")
    print("          end: pump off, lamps stay on" if a.keep_lamps else "          end: pump and lamps off")
    if a.first: print("first injection planned at", time.strftime("%a %H:%M", time.localtime(max(a.first, time.time() + (a.warmup + a.prime) * 60))))
    print(f"total {(t + of(jobs[-1], 'StopTime_Time')) / 60:.1f} h after the first injection, about {ml:.0f} mL buffer, {len(jobs)} injections. "
          f"First injection {a.warmup + a.prime:g} min after starting{' at the earliest' if a.first else ''}.")
    new = [m + ".M" for m in dict.fromkeys([j["method"] for j in jobs] + extra) if not on_pc(m + ".M")]
    if new: print("NOT ON THE PC YET (one OK click each): python3 make_methods.py --write", *new)


def options(ap):
    """Options shared with experiment.py"""
    ap.add_argument("--start", help="HH:MM, Pi clock: time of the first injection")
    ap.add_argument("--no-fetch", action="store_true", help="do not copy and plot the data after each run")
    ap.add_argument("--prime", type=float, help="min of flow before an injection after a pause (default 10 with column = 8 mL, 5 without)")
    ap.add_argument("--warmup", type=float, default=45, help="min of lamp warm-up before the prime")
    ap.add_argument("--lamp-off-after", type=float, default=30, help="lamps go off if they would stay off at least this many min")
    ap.add_argument("--max-pressure", type=float, default=30, help="bar at the pump, used only while the tubing has not been measured")
    ap.add_argument("--max-inlet", type=float, default=45, help="bar at the column inlet (column hardware limit 50)")
    ap.add_argument("--max-bed", type=float, default=25, help="bar across the gel bed (Cytiva: below 40, can be much lower)")
    ap.add_argument("--ignore-oven", action="store_true", help="do not stop for an error of the column oven (a column oven that is not used)")
    ap.add_argument("--fetch-at-end", action="store_true", help="fast series: copy and plot nothing between runs, copy every new run when the series is over")
    ap.add_argument("--keep-lamps", action="store_true", help="leave the lamps on at the end")
    ap.add_argument("--go", action="store_true"); ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sim-fault", choices=["pressure", "bed", "crash", "abort"])


def _defined(m):
    try: settings(m + ".M"); return True
    except KeyError: return False


def clean(s, n=30): return re.sub(r"[^A-Za-z0-9-]+", "-", s)[:n]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["vials", "course"])
    ap.add_argument("--vials", nargs="+", default=[], help="vial:name[:injections]")
    ap.add_argument("--vial", type=int); ap.add_argument("--name", default="sample")
    ap.add_argument("--hours", nargs="+", type=float, default=[0, 0.75, 1.5, 2.25, 4, 8, 12, 16])
    ap.add_argument("--waits", nargs="+", type=float, help="course: standby minutes between runs, instead of --hours")
    ap.add_argument("--method", help="PI_SEC_RUN, PI_FIA_TRP, or a scan such as PI_FIA_EM280, PI_FIA_EX340")
    ap.add_argument("--every", type=float, help="vials: minutes from one injection to the next (default: as fast as possible)")
    ap.add_argument("--setup", choices=["column", "nocolumn"], help="what is fitted now; default method PI_SEC_RUN or PI_FIA_TRP")
    options(ap)
    a = ap.parse_args()
    if a.method and not a.method.startswith("PI_"): a.method = "PI_" + a.method
    try: settings((a.method or "PI_SEC_RUN") + ".M")
    except KeyError: ap.error(f"unknown method {a.method}")
    a.setup = a.setup or ("nocolumn" if (a.method or "").startswith("PI_FIA") else "column")
    a.method = a.method or ("PI_SEC_RUN" if a.setup == "column" else "PI_FIA_TRP")
    if a.method.startswith("PI_FIA") != (a.setup == "nocolumn"): ap.error(f"{a.method} does not fit --setup {a.setup}")
    if a.every and a.setup == "column": ap.error("--every is for runs without a column; with one, the next injection follows when the run is over")
    if a.every and a.mode != "vials": ap.error("--every goes with vials; for one vial over time use course --hours or --waits")
    if a.prime is None: a.prime = 10 if a.setup == "column" else 5
    if a.mode == "vials":
        jobs = []
        for v in a.vials:
            x = v.split(":")
            if len(x) not in (2, 3): ap.error(f"use vial:name[:injections], not {v}")
            lo, _, hi = x[0].partition("-")
            for vial in range(int(lo), int(hi or lo) + 1):
                for i in range(int(x[2]) if len(x) == 3 else 1):
                    jobs.append({"vial": vial, "name": clean(x[1]) + (f"-{i + 1}" if len(x) == 3 else ""), "at": None})
        if a.every:
            need = settings(a.method + ".M")[("PMP", "StopTime_Time")] + TURNAROUND
            if a.every < need: ap.error(f"--every must be at least {need:g} min with {a.method}")
            for i, j in enumerate(jobs): j["at"] = i * a.every
    else:
        if a.vial is None: ap.error("course needs --vial")
        if a.waits:
            if min(a.waits) <= 0: ap.error("--waits must be above 0")
            a.hours = [0]
        if a.hours != sorted(a.hours) or a.hours[0] != 0: ap.error("--hours must start at 0 and go up")
        jobs = [{"vial": a.vial, "name": f"{clean(a.name)}-{h:g}h".replace(".", "p"), "at": h * 60} for h in a.hours]
        for i, w in enumerate(a.waits or []): jobs.append({"vial": a.vial, "name": f"{clean(a.name)}-{i + 2}-wait{w:g}m".replace(".", "p"), "at": None, "wait": w})
    if not jobs or any(not 1 <= j["vial"] <= 100 for j in jobs): ap.error("vials must be 1 to 100")
    for j in jobs: j["method"] = a.method
    execute(a, jobs, ap)


def execute(a, jobs, ap):
    """Check the plan, print it, and simulate, check or run it. Ends the program."""
    if a.prime is None: a.prime = 10 if a.setup == "column" else 5
    if any(j["method"].startswith("PI_FIA") != (a.setup == "nocolumn") for j in jobs): ap.error(f"a method does not fit --setup {a.setup}")
    a.first = None
    if a.start:
        try: h = time.strptime(a.start, "%H:%M")
        except ValueError: ap.error("--start must look like 22:30")
        n = time.localtime(); a.first = time.mktime((n.tm_year, n.tm_mon, n.tm_mday, h.tm_hour, h.tm_min, 0, 0, 0, -1))
        if a.first < time.time(): a.first = time.mktime((n.tm_year, n.tm_mon, n.tm_mday + 1, h.tm_hour, h.tm_min, 0, 0, 0, -1))
    if any(j["vial"] == WASH_VIAL for j in jobs): ap.error(f"vial {WASH_VIAL} is the needle wash vial, not a sample")
    a.cal = pressure_test.load()
    if a.sim_fault == "bed": a.cal = (10.0, 20.0)
    plan(a, jobs)
    print(f"pressure: tubing {a.cal[0]:.0f} bar per mL/min before the column, {a.cal[1]:.0f} in total; stops at {a.max_inlet:g} bar inlet or {a.max_bed:g} bar bed"
          if a.cal else f"pressure: tubing not measured (pressure_test.py), stops at {a.max_pressure:g} bar at the pump")
    if not (a.go or a.simulate or a.check): return print("Plan only. Add --simulate or --check to test it, --go to run it.")
    if a.simulate: clock = SimClock(); link = SimLink(clock, a.sim_fault)
    else:
        from hplc_health import Link
        clock = RealClock(); link = Link()
    if a.sim_fault == "crash": jobs[0]["then"] = lambda r, p, j: 1 / 0     # test: an unplanned error after the first run
    r = Runner(link, clock, a, jobs); code = 0; begun = False
    try:
        if r.active(): raise Fault("a run or sequence is active already: nothing was sent")
        if a.check: return r.try_out()
        begun = True; r.run()
    except (Fault, KeyboardInterrupt, AssertionError) as e:
        code = 1; r.say(f"STOPPED: {e or 'interrupted'}")
    except Exception as e:                                  # anything unplanned must still switch the pump and lamps off
        import traceback; traceback.print_exc()
        code = 1; r.say(f"STOPPED: unexpected {type(e).__name__}: {e}")
    if begun: r.off(); r.log()
    if begun and a.fetch_at_end: r.fetch_all()
    if a.simulate:
        print(f"simulated: {len(link.runs)} injections, pump {link.pump_min:.0f} min, pump on: {link.pump}, lamp on: {link.lamp}")
    sys.exit(code)


if __name__ == "__main__":
    main()

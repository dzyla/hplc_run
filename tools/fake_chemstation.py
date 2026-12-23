#!/usr/bin/env python3
"""Stand-in for the ChemStation macro (same file protocol), to test the Pi side without the instrument."""
import sys, time, os
d = sys.argv[1] if len(sys.argv) > 1 else "/srv/hplc/comm"
cmdf, rep = os.path.join(d, "cmd"), os.path.join(d, "reply")
last = 0
open(rep, "w", encoding="utf_16").close()
while True:
    time.sleep(0.3)
    try:
        s = open(cmdf, encoding="utf8").read().strip()
    except OSError:
        continue
    if not s:
        continue
    n, _, cmd = s.partition(" ")
    n = int(n)
    if n <= last and not cmd.startswith("last_cmd_no"):
        continue
    last = 0 if cmd.startswith("last_cmd_no") else n
    out = f"{n} ACK\r\n"
    resp, num = "", 0
    if "AcqStatus$" in cmd:
        resp = "STANDBY"
    elif cmd.startswith("response_num"):
        num = 12.5
    out += f"{n} String Responses: {resp} Numerical Responses: {num}\r\n{n} DONE\r\n"
    open(rep, "w", encoding="utf_16").write(out)
    print("served", n, cmd, flush=True)
    if cmd == "Exit":
        break

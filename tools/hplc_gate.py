#!/usr/bin/env python3
"""Pi side of the ChemStation link: sends commands through the shared folder (cmd / reply files that the macro
hplc_talk.mac on the Windows PC watches) and prints what ChemStation answers.

  hplc_gate.py status                 instrument status (AcqStatus$)
  hplc_gate.py num  "<expression>"    numeric value, e.g. "_Pressure"   (not used blind: names depend on the module)
  hplc_gate.py text "<expression>"    text value
  hplc_gate.py raw  "<command>" --yes any ChemStation command (the macro runs it as typed: be sure of it)
"""
import argparse, sys
from pychemstation.control.controllers.comm import CommunicationController

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("what", choices=["status", "num", "text", "raw"])
ap.add_argument("arg", nargs="?")
ap.add_argument("--dir", default="/srv/hplc/comm")
ap.add_argument("--yes", action="store_true", help="needed for raw: the command is run on the Windows PC")
a = ap.parse_args()
c = CommunicationController(a.dir)
if a.what == "status":
    print(c.get_status())
elif a.arg is None:
    sys.exit("this needs an argument")
elif a.what == "num":
    print(c.get_num_val(a.arg))
elif a.what == "text":
    print(c.get_text_val(a.arg))
else:
    if not a.yes:
        sys.exit("raw runs the command on the instrument PC; add --yes to send it")
    c.send(a.arg)
    print(c.receive())

#!/usr/bin/env python3
"""Drive a running 86Box by hand, one command per call, for working out recipes.

  ctl.py VMDIR start                 start 86Box (held) in the background
  ctl.py VMDIR step MS | screen | shot LABEL | key NAME... | type TEXT | line TEXT
  ctl.py VMDIR fdd N PATH|- | cd N PATH|- | wait TEXT [MS] | raw CMD... | quit
Several commands can be chained with ' ; '.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib import config
from lib.emu import Emu

EXE, ROMS = config.EXE, config.ROMS

vmdir = os.path.abspath(sys.argv[1])
args = " ".join(sys.argv[2:])
e = Emu(EXE, vmdir, rompath=ROMS)
if args.strip() == "start":
    e.start(detach=True); print("started"); sys.exit(0)
e.attach()
for c in [x.strip() for x in args.split(" ; ") if x.strip()]:
    op, _, rest = c.partition(" ")
    if op == "step": e.step(int(rest))
    elif op == "screen": print(e.screen_text() or "(graphics mode)")
    elif op == "shot": print(e.shot(rest or "manual"))
    elif op == "key": e.press(*rest.split())
    elif op == "keys":
        for k in rest.split(): e.press(k)
    elif op == "type": e.type(rest)
    elif op == "line": e.line(rest)
    elif op == "fdd":
        n, _, pth = rest.partition(" "); e.fdd(int(n), None if pth == "-" else pth)
    elif op == "cd":
        n, _, pth = rest.partition(" "); e.cd(int(n), None if pth == "-" else pth)
    elif op == "wait":
        txt, _, ms = rest.rpartition(" ")
        if not ms.isdigit(): txt, ms = rest, "60000"
        print("matched" if e.wait_text(txt, int(ms), fail=False) else "TIMEOUT")
    elif op == "raw": print(e.cmd(rest, check=False))
    elif op == "quit": e.cmd("quit", check=False); break
    else: print("unknown op", op)

#!/usr/bin/env python3
"""Show highlighted runs of the text screen (cells whose attribute differs from the row's usual one)."""
import os, sys, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib.emu import Emu
e = Emu("", os.path.abspath(sys.argv[1])).attach()
r = e.cmd("text")
for i, (c, a) in enumerate(zip(r["chars"], r["attrs"])):
    a = bytes.fromhex(a); c = bytes.fromhex(c).decode("cp437")
    common = collections.Counter(a).most_common(1)[0][0]
    runs, j = [], 0
    while j < len(a):
        if a[j] != common:
            k = j
            while k < len(a) and a[k] == a[j]: k += 1
            if c[j:k].strip(): runs.append((a[j], c[j:k].strip()))
            j = k
        else: j += 1
    if runs: print(i, runs)

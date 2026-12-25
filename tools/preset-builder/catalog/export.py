import importlib.util, json, sys
def load(n):
    spec=importlib.util.spec_from_file_location(n,f"{n}.py");m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
pm, sm = load("presets"), load("systems")
S = {s["id"]: s for s in sm.S}
json.dump({"version": 1, "eras": [dict(id=a, range=b, title=c) for a, b, c in pm.ERAS], "presets": pm.P, "systems": sm.S},
          open("catalog.json", "w"), indent=1, ensure_ascii=False)
out = ["# Wizard preset catalog (draft)", "",
       f"{len(pm.P)} presets, {len(sm.S)} operating systems. Tier 1 is the high end of its era and 5 the budget end; "
       "popularity 1 is iconic and 5 obscure. ★ marks a preset tuned for that OS.", ""]
for eid, rng, title in pm.ERAS:
    ps = sorted([p for p in pm.P if p["era"] == eid], key=lambda p: (p["tier"], p["pop"]))
    out += [f"## {rng}: {title}", "", "| Preset | Tier | Pop. | Hardware | Operating systems |", "|---|---|---|---|---|"]
    for p in ps:
        hw = [p["machine"], f'{p["cpu"][0]} {p["cpu"][1]/1e6:.0f} MHz', f'{p["ram_kb"]//1024 if p["ram_kb"]>=1024 else p["ram_kb"]} {"MB" if p["ram_kb"]>=1024 else "KB"}',
              p["video"] + (f' + {p["voodoo"]}{" SLI" if p.get("voodoo_sli") else ""}' if p.get("voodoo") else "")]
        for k in ("sound", "midi", "scsi", "net"):
            if p.get(k): hw.append(p[k])
        oses = ", ".join(("★ " if o in p.get("tuned", []) else "") + S[o]["name"] for o in p["os"])
        if p.get("avoid"): oses += "; not: " + ", ".join(S[o]["name"] for o in p["avoid"])
        out.append(f'| **{p["name"]}** ({p["year"]})<br>{p["blurb"]} | {p["tier"]} | {p["pop"]} | {", ".join(f"`{h}`" for h in hw)} | {oses} |')
    out.append("")
out += ["## Operating systems", "", "| OS | Year | Min. CPU | Min. RAM | Media | Source |", "|---|---|---|---|---|---|"]
cpu = ["8088", "286", "386", "486", "Pentium", "PMMX/PPro", "PII"]
for s in sm.S:
    src = "; ".join(k for k, _ in s["sources"])
    out.append(f'| {s["name"]} | {s["year"]} | {cpu[s["cpu"]]} | {s["ram"]//1024 if s["ram"]>=1024 else s["ram"]} {"MB" if s["ram"]>=1024 else "KB"} | {s["media"]} | {src} |')
open("catalog.md", "w").write("\n".join(out) + "\n")
print("ok")

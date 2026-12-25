import csv, json, os, sys, importlib.util
inv = os.path.dirname(os.path.abspath(__file__)) + "/"
spec = importlib.util.spec_from_file_location("presets", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
machines = {r["internal_name"]: r for r in csv.DictReader(open(inv + "machines.csv"))}
dev = json.load(open(inv + "devices.json"))
cpus = json.load(open(inv + "cpus.json"))
names = lambda cat: {d["internal_name"] for d in dev[cat]}
fams = {f.get("internal_name"): f for f in (cpus if isinstance(cpus, list) else cpus.get("families", []))}
cats = {"video": names("video") | {"internal"}, "sound": names("sound") | {"internal"}, "midi": names("midi_out"),
        "hdc": names("hdc"), "scsi": names("scsi"), "net": names("network"), "isamem": names("isamem")}
voodoo_types = {"voodoo", "diamond_monster_3d", "obsidian_sb50", "voodoo_2", "diamond_monster_3d_2"}
bad = 0
for p in m.P:
    errs = []
    mc = machines.get(p["machine"])
    if not mc: errs.append("machine " + p["machine"])
    fam = p["cpu"][0]
    if fam not in fams: errs.append("cpu family " + fam)
    elif mc and not (fams[fam]["package"] == "CPU_PKG_SOCKET1" and "SOCKET3" in mc["cpu_package"]) and fams[fam].get("package") and mc["cpu_package"] and fams[fam]["package"] not in mc["cpu_package"] and mc["cpu_package"] not in fams[fam]["package"]:
        errs.append(f"cpu pkg {fams[fam]['package']} vs board {mc['cpu_package']}")
    if mc and not (int(mc["ram_min_kb"] or 0) <= p["ram_kb"] <= int(mc["ram_max_kb"] or 1 << 30)):
        errs.append(f"ram {p['ram_kb']} outside {mc['ram_min_kb']}-{mc['ram_max_kb']}")
    for k in cats:
        v = p.get(k)
        if v and v.split(":")[0] not in cats[k]: errs.append(f"{k} {v}")
    if p.get("voodoo") and p["voodoo"] not in voodoo_types: errs.append("voodoo type " + p["voodoo"])
    if errs:
        bad += 1; print(p["id"], "->", "; ".join(errs))
print(len(m.P), "presets,", bad, "with problems")

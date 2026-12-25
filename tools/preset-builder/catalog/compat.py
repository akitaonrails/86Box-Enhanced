import importlib.util
def load(n):
    spec=importlib.util.spec_from_file_location(n,f"{n}.py");m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
P, S = load("presets").P, {s["id"]: s for s in load("systems").S}
TIER = {"8088":0,"8086":0,"necv20":0,"80186":0,"286":1,"i386sx":2,"i386dx":2,"am386dx":2,"i386dx_deskpro386":2,
        "i486sx":3,"i486dx":3,"i486dx2":3,"am486dx4":3,"pentium_p54c":4,"cx6x86":4,"pentium_p55c":5,"pentiumpro":5,"mediagxm":5,
        "k6_2":5,"pentium2_klamath":6,"pentium2_deschutes":6,"celeron_covington":6,"celeron_mendocino":6,"c3_samuel":6}
bad = 0
for p in P:
    t = TIER[p["cpu"][0]]; ram = p["ram_kb"] + p.get("isamem_kb", 0)
    for o in p["os"] + p.get("tuned", []):
        s = S[o]; why = []
        if t < s["cpu"]: why.append(f"cpu tier {t}<{s['cpu']}")
        if "max_cpu" in s and t > s["max_cpu"]: why.append(f"cpu tier {t}>{s['max_cpu']}")
        if ram < s["ram"]: why.append(f"ram {ram}<{s['ram']}")
        if "max_ram" in s and ram > s["max_ram"]: why.append(f"ram {ram}>{s['max_ram']}")
        if p["machine"] in s.get("avoid_machine", []): why.append("machine blacklisted")
        if p["video"] in s.get("avoid_video", []): why.append("video card blacklisted")
        if why: bad += 1; print(p["id"], o, "; ".join(why))
print(bad, "conflicts")

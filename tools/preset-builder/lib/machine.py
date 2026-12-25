"""Turn a catalog preset into an 86Box VM directory (86box.cfg + disk images)."""
import re
import csv
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.join(HERE, "..", "catalog")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(CAT, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PRESETS = {p["id"]: p for p in _load("presets").P}
SYSTEMS = {s["id"]: s for s in _load("systems").S}
MACHINES = {r["internal_name"]: r for r in csv.DictReader(open(os.path.join(CAT, "machines.csv")))}
DEVICES = json.load(open(os.path.join(CAT, "devices.json")))


# Devices 86Box adds with device_add_inst(): their config section is "<name> #<instance>".
INSTANCED = {"sound", "network", "scsi", "hdc", "isamem"}
# SCSI cards whose BIOS 86Box leaves off by default, and the option that turns it on: the
# AIC-7xxx cards' "Enable BIOS" (scsi_aic7xxx.c), the AHA-154x's BIOS address (scsi_aha154x.c),
# set to Adaptec's factory jumpers, DC000h.
SCSI_BIOS_OFF = {"aha2940": ("bios", 1), "aha2940u": ("bios", 1), "aha154xcf": ("bios_addr", "DC000")}


def device_name(cat, internal, inst=1):
    for d in DEVICES[cat]:
        if d["internal_name"] == internal:
            return f"{d['name']} #{inst}" if cat in INSTANCED else d["name"]
    raise KeyError(f"{cat} device {internal}")


def chs_for(size_mb):
    """Cylinders/heads/sectors for an IDE-style translated geometry of about size_mb."""
    hpc, spt = 16, 63
    cyl = max(1, min(16383, size_mb * 1024 * 1024 // (hpc * spt * 512)))
    return cyl, hpc, spt


# Controllers that only take the drive types of IBM's table (the PS/1 and PS/2 XTA interface,
# src/disk/hdc_xta_ps1.c): any other geometry is type 47, which the BIOS's table doesn't have
# (the Model 30 then fails its disk). They get the 20 MB type 2, 615/4/17, the size they came with.
# The Toshiba T3100e's BIOS has a drive type table and no user type either; its type 11 is the
# same 20 MB drive.
FIXED_GEOMETRY = {"xta": (615, 4, 17), "t3100e": (615, 4, 17)}


def fixed_chs(p):
    """The one geometry the preset's disk controller or BIOS takes, or None."""
    return FIXED_GEOMETRY.get(p["machine"]) or FIXED_GEOMETRY.get(disk_bus(p))


def disk_chs(p, size_mb):
    """The geometry of the preset's hard disk of about size_mb: fixed_chs(), or chs_for()."""
    return fixed_chs(p) or chs_for(size_mb)


def create_raw_disk(path, size_mb, preset=None):
    cyl, hpc, spt = disk_chs(preset, size_mb) if preset else chs_for(size_mb)
    with open(path, "wb") as f:
        f.truncate(cyl * hpc * spt * 512)
    return cyl, hpc, spt


def cpu_bus(preset):
    """(MHz, front-side bus MHz) of the preset's CPU from 86Box's multiplier table, or None."""
    fam, speed = preset["cpu"]
    for f in json.load(open(os.path.join(CAT, "cpus.json"))):
        if f["internal_name"] == fam:
            for c in f["speeds"]:
                if c["rspeed"] == speed:
                    multi = float(c["multi"])
                    return int(speed / 1e6), int(speed / 1e6 / multi)        # as BIOSes print them: 366(66)
    return None             # a speed only the machine's own CPU table has (the T3100e's 286)


def xt_class(machine):
    """8088/8086 machines: no CD-ROM, no floppy turbo, CuteMouse 1.9."""
    return MACHINES[machine]["type"] in ("MACHINE_TYPE_8088", "MACHINE_TYPE_8086")


def has_onboard(machine, what):
    r = MACHINES[machine]
    return what in r["onboard"].split()


_FDD_RE = re.compile(r'(Two )?(?:5\.25"|3\.5")?\s*(1\.44 MB|1\.2 MB|720 KB|360 KB)')
_FDD_KIND = {"1.44 MB": "35_2hd", "1.2 MB": "525_2hd", "720 KB": "35_2dd", "360 KB": "525_2dd"}
# The drive added as B: when a preset lists only one: the other common size of its time.
_FDD_PARTNER = {"35_2hd": "525_2hd", "525_2hd": "35_2hd", "35_2dd": "525_2dd", "525_2dd": "525_2dd"}


def period_fdds(p):
    """Floppy drives for A: and B:, from the preset's "fdd" or else its storage text.

    "5.25\" 1.2 MB + 3.5\" 1.44 MB floppies" gives ["525_2hd", "35_2hd"]. With one drive listed,
    B: gets the other common size of the time so either kind of install disk can be read; a
    preset with no room for one (PCjr, laptops) says "fdd": [..., ""]. "" means no drive.
    """
    if "fdd" in p:
        return list(p["fdd"])
    drives = []
    for two, size in _FDD_RE.findall(p.get("storage", "")):
        drives += [_FDD_KIND[size]] * (2 if two else 1)
    if not drives:
        drives = ["35_2hd"] if p["year"] >= 1987 else ["525_2dd"]
    if len(drives) == 1:
        drives.append(_FDD_PARTNER[drives[0]])
    return drives[:2]


# I/O port and IRQ of the ISA network cards net_card() gives, as write_vm() sets them (86Box's
# defaults, src/network/net_ne2000.c and net_3c503.c, but the NE1000 moved off the XT-IDE's 300h
# and the 3C503 off IRQ 3, COM2's: Windows for Workgroups' network hung on a board with two serial
# ports).
NIC_RESOURCES = {"ne2k": (0x300, 10), "ne1k": (0x320, 3), "3c503": (0x300, 2),
                 # Where the PS/2 Reference Diskette's automatic configuration puts it: the first
                 # choices of its ADF (@611F.ADF), I/O 300h and IRQ 3 (IRQ 4 is the serial port's).
                 "ethernextmc": (0x300, 3)}


def nic_resources(p):
    """(I/O port, IRQ) of the preset's ISA network card, or None (PCI and onboard cards): its
    NIC_RESOURCES, but an NE1000 at 340h on a board whose XTA disk interface is at 320h-324h."""
    card = net_card(p)
    if card not in NIC_RESOURCES:
        return None
    io, irq = NIC_RESOURCES[card]
    if card == "ne1k" and disk_bus(p) == "xta":
        io = 0x340
    return io, irq


def net_card(p):
    """The preset's network card: its own "net", else the board's onboard NIC ("internal"), else
    a period card for its bus: AMD PCnet-PCI II on PCI, an NE2000 on 16-bit ISA, an NE1000 on 8-bit
    ISA (at 320h, clear of the XT-IDE card at 300h; 86Box's 8-bit NE2000 passes no packets on an
    XT). "net": None in a preset means none.
    Every OS that can network gets it working on this card (lib/dosextras.py, the recipes)."""
    if "net" in p:
        return p["net"]
    m = MACHINES[p["machine"]]
    buses = m["buses"].split()
    if m["net_device"]:
        return "internal"
    if "MCA" in buses:
        # NetWorth's NE2000-compatible EtherNext/MC: its ADF comes with the patched Reference
        # Diskette (ps2-reference-50-60), and Crynwr's NE2000.COM drives it at its resources.
        return "ethernextmc"
    if "PCI" in buses:
        return "pcnetpci"
    if "ISA16" in buses:
        return "ne2k"
    if "ISA8" in buses:
        return "ne1k"
    return None


def hdc_of(p):
    """The hdc_1 the preset's VM gets: its card, "internal" for an onboard controller, or None."""
    if p.get("hdc"):
        return p["hdc"]
    m = MACHINES[p["machine"]]
    if any(x in m["onboard"].split() for x in ("IDE1", "MFM", "ESDI", "XTA")) or m["type"] in ("MACHINE_TYPE_SOCKET7", "MACHINE_TYPE_SLOT1"):
        return "internal"
    return None


def mca(p):
    """Whether the preset's board is Micro Channel (an IBM PS/2 Model 50 and up)."""
    return "MCA" in MACHINES[p["machine"]]["buses"].split()


def disk_bus(p):
    """The bus of the preset's hard disk in 86Box: SCSI on a SCSI card, ESDI on a Micro Channel
    PS/2 (its onboard IBM ESDI controller, or the ESDI adapter), else IDE."""
    if p.get("scsi"):
        return "scsi"
    if mca(p) and hdc_of(p) in ("internal", "esdi_mca"):
        return "esdi"
    if hdc_of(p) == "internal" and has_onboard(p["machine"], "XTA"):
        return "xta"
    return "ide"


def has_hdd(p):
    """Whether the preset's VM has a hard disk controller (the PCjr has none)."""
    return bool(hdc_of(p) or p.get("scsi"))


# Machines that run wrongly under the dynamic recompiler, both 386SX boards with Phoenix's 386
# BIOS 1.10: MS-DOS hangs booting with DOS=HIGH, and the next program after any mTCP program
# (PING, DHCP) hangs. Under the interpreter neither does, and a 386SX doesn't need the speed.
NO_DYNAREC = {"dells333sl", "tandy1000rsx"}

# Machines whose XT-IDE (AT) keeps its variables at 0030h instead of the top KB of conventional
# memory (the fork's "ramvars" option). Windows/386 2.11 caps its DOS VM's 0:413 at 256 KB and
# leaves that top KB unmapped, so the BIOS's next disk call searches memory forever and WIN386
# hangs at start. DOS gets its full 640 KB too.
XTIDE_LOW_RAMVARS = {"deskpro386"}

# One-channel boards whose BIOS hangs at POST with an ATAPI drive as the primary slave (the Dell
# 333s/L's 1991 Phoenix BIOS stops at its banner): their CD-ROM goes on a quaternary ISA IDE
# controller (1E8h, IRQ 11), which the BIOS doesn't look at and OAKCDROM.SYS finds.
CD_ON_QUATERNARY = {"dells333sl"}
# Two-channel boards where DOS's ATAPI driver (OAKCDROM.SYS) finds no drive on the secondary
# channel (the Dell Dimension XPS's Hannibal BIOS): their CD-ROM is the primary slave.
CD_ON_PRIMARY_SLAVE = {"dellhannibalp"}


def ide_channels(p):
    """IDE channels the preset's disk controller has: 1 for the one-channel ISA/VLB/PCI cards and
    for onboard IDE with no second channel, else 2."""
    hdc = p.get("hdc") or "internal"
    if hdc in ("ide_isa", "ide_vlb", "ide_pci"):
        return 1
    if hdc == "internal":
        onboard = MACHINES[p["machine"]]["onboard"].split()
        if "IDE1" in onboard and "IDE2" not in onboard:
            return 1
    return 2


def write_vm(vmdir, preset, disk=None, cdrom=True, fdd_types=None, overrides=None, roms_have_mt32=False,
             time_sync="local"):
    """Write <vmdir>/86box.cfg for a preset.

    disk: dict(path, cyl, hpc, spt, bus) or None.
    fdd_types: list of floppy drive types for A: and B:; defaults from the era.
    overrides: {section: {key: value}} merged last.
    """
    os.makedirs(vmdir, exist_ok=True)
    p = preset
    m = MACHINES[p["machine"]]
    sec = {}

    def put(section, key, value):
        sec.setdefault(section, {})[key] = value

    fam, speed = p["cpu"]
    put("Machine", "machine", p["machine"])
    put("Machine", "cpu_family", fam)
    put("Machine", "cpu_speed", speed)
    put("Machine", "cpu_use_dynarec", 0 if p["machine"] in NO_DYNAREC else 1)
    put("Machine", "mem_size", p["ram_kb"])
    # "disabled" puts the RTC on emulated time: build.py uses it for the machines in
    # cmos.RTC_EMULATED. VMs for people use "local".
    put("Machine", "time_sync", time_sync)
    if fam in ("i386dx", "i386dx_deskpro386", "am386dx", "i386sx", "286"):
        put("Machine", "fpu_type", "none")

    def card(section, key, value, cat):
        if not value:
            return
        dev, _, variant = value.partition(":")
        put(section, key, dev)
        if variant:
            put(device_name(cat, dev), "bios", variant)

    # 86Box's default is no mouse. A PS/2 mouse where the board has the port (a board BIOS
    # with one reports "8602 PS/2 Mouse error" without it), else a Microsoft serial mouse on COM1.
    put("Input devices", "mouse_type", p.get("mouse") or ("ps2" if "PS2ports" in m["buses"].split() else "msserial"))
    card("Video", "gfxcard", p["video"], "video")
    if p.get("voodoo"):
        put("Video", "voodoo", 1)
        put("3Dfx Voodoo Graphics", "type", p["voodoo"])
        if p.get("voodoo_sli"):
            put("3Dfx Voodoo Graphics", "sli", 1)
    card("Sound", "sndcard", p.get("sound"), "sound")
    midi = p.get("midi")
    if midi == "mt32" and not roms_have_mt32:
        midi = None          # MT-32 control/PCM ROMs are not in the 86Box ROM set
    if midi == "soundcanvas":
        midi = None          # needs a host CLAP plugin; left to the user
    if midi:
        put("Sound", "midi_device", midi)
        if not p.get("sound") or p["sound"] in ("adlib", "internal"):
            put("Sound", "mpu401_standalone", 1)
    if net_card(p):
        card("Network", "net_01_card", net_card(p), "network")
        if net_card(p) == "ne1k":
            # 300h is the XT-IDE card's (nic_resources())
            put(device_name("network", "ne1k"), "base", f"{nic_resources(p)[0]:04X}")
        if net_card(p) == "3c503":
            put(device_name("network", "3c503"), "irq", 2)        # 86Box's 3 is COM2's
        put("Network", "net_01_net_type", "slirp")
        put("Network", "net_01_link", 0)

    # Storage controllers
    if hdc_of(p):
        put("Storage controllers", "hdc_1", hdc_of(p))
        if hdc_of(p) == "xtide_at" and p["machine"] in XTIDE_LOW_RAMVARS:
            put("PC/AT XTIDE #1", "ramvars", 1)
    if p.get("scsi"):
        put("Storage controllers", "scsicard_1", p["scsi"])
        if p["scsi"] in SCSI_BIOS_OFF:
            # Without its BIOS the card's disk can't be booted, or seen by DOS.
            key, value = SCSI_BIOS_OFF[p["scsi"]]
            put(device_name("scsi", p["scsi"]), key, value)
    if p.get("isamem"):
        put("Other peripherals", "isamem0_type", p["isamem"])
        sec_name = device_name("isamem", p["isamem"])
        if p["isamem"] == "ibmat":
            # IBM AT card: tops base memory up to 640 KB and adds isamem_kb of extended memory at 1 MB.
            put(sec_name, "basemem", min(640, p["ram_kb"]))   # what the motherboard has
            put(sec_name, "start", 1024)
            put(sec_name, "size", p.get("isamem_kb", 512))
        else:
            # Generic XT card: conventional memory from the end of the motherboard's RAM.
            put(sec_name, "start", p["ram_kb"])
            put(sec_name, "size", p.get("isamem_kb", 640 - p["ram_kb"]))

    scsi = bool(p.get("scsi"))
    # A Micro Channel PS/2 has no IDE for an ATAPI drive (and its OSes come on floppies).
    ide_like = not scsi and not mca(p) and (p.get("hdc", "") or "internal").startswith(("ide", "xtide", "internal"))
    if disk:
        bus = disk.get("bus") or disk_bus(p)
        put("Hard disks", "hdd_01_parameters", f"{disk['spt']}, {disk['hpc']}, {disk['cyl']}, 0, {bus}")
        put("Hard disks", "hdd_01_fn", disk["path"])
        if bus == "scsi":
            put("Hard disks", "hdd_01_scsi_location", "0:00")
        elif bus == "ide":
            put("Hard disks", "hdd_01_ide_channel", "0:0")
        elif bus == "esdi":
            put("Hard disks", "hdd_01_esdi_channel", "0")
        elif bus == "mfm":
            put("Hard disks", "hdd_01_mfm_channel", "0")
        elif bus == "xta":
            put("Hard disks", "hdd_01_xta_channel", "0")

    if fdd_types is None:
        fdd_types = period_fdds(p)
    # Turbo floppies speed up installs, but the IBM PC/XT BIOS diskette test fails with them ("601").
    for i, t in enumerate(fdd_types[:2]):
        put("Floppy and CD-ROM drives", f"fdd_{i+1:02d}_type", t or "none")
        put("Floppy and CD-ROM drives", f"fdd_{i+1:02d}_turbo", 0 if xt_class(p["machine"]) else 1)
    if len(fdd_types) < 2:
        put("Floppy and CD-ROM drives", "fdd_02_type", "none")
    # 8-bit XT-IDE cards have one channel: an ATAPI drive on 1:0 leaves the XT BIOS failing POST
    # with "601" (seen on the IBM XT). CD-ROMs aren't period-correct there anyway.
    if (preset.get("hdc") or "") in ("xtide", "xtide_rev2") or xt_class(preset["machine"]):
        cdrom = False
    if cdrom:
        if scsi:
            put("Floppy and CD-ROM drives", "cdrom_01_parameters", "1, scsi")
            put("Floppy and CD-ROM drives", "cdrom_01_scsi_location", "0:03")
        elif ide_like:
            put("Floppy and CD-ROM drives", "cdrom_01_parameters", "1, atapi")
            # The secondary master, or the primary slave on one-channel controllers (an ISA IDE
            # card, or onboard IDE1 only), where a drive on 1:0 is attached to nothing.
            if p["machine"] in CD_ON_QUATERNARY:
                put("Storage controllers", "hdc_2", "ide_qua")      # hdc_1 is the onboard IDE
                put("Floppy and CD-ROM drives", "cdrom_01_ide_channel", "3:0")
            else:
                put("Floppy and CD-ROM drives", "cdrom_01_ide_channel", "0:1" if ide_channels(p) == 1 or p["machine"] in CD_ON_PRIMARY_SLAVE else "1:0")
        put("Floppy and CD-ROM drives", "cdrom_01_speed", 24)

    for s, kv in (overrides or {}).items():
        for k, v in kv.items():
            if v is None:
                sec.get(s, {}).pop(k, None)
            else:
                put(s, k, v)

    with open(os.path.join(vmdir, "86box.cfg"), "w") as f:
        for s, kv in sec.items():
            f.write(f"[{s}]\n")
            for k, v in kv.items():
                f.write(f"{k} = {v}\n")
            f.write("\n")
    return sec

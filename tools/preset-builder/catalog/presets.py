# Draft preset catalog for the 86Box-Enhanced wizard.
# tier: 1 = high end of its era ... 5 = budget/low end. pop: 1 = most popular/iconic ... 5 = obscure.
# Hardware values are 86Box internal names; check_catalog.py verifies them against the source inventory.

ERAS = [
    ("1981", "1981–1984", "The original PC"),
    ("1984", "1984–1988", "The AT, the 286 and the first 386"),
    ("1989", "1989–1992", "386, 486 and Windows 3"),
    ("1993", "1993–1995", "Doom, VESA Local Bus and Windows 95"),
    ("1996", "1996–1997", "Pentium MMX and the first 3D cards"),
    ("1998", "1998–1999", "Pentium II, Voodoo2 and Windows 98"),
    ("2000", "2000–2001", "Windows 2000, ME and XP"),
]

P = []
def preset(**kw):
    P.append(kw)

# ---------------------------------------------------------------- 1981–1984
preset(id="ibm-pc-xt", era="1981", tier=1, pop=2, year=1983, name="IBM Personal Computer XT",
       machine="ibmxt86", cpu=("8088", 4772728), ram_kb=640, video="cga", sound=None,
       storage="XT-IDE 20 MB hard disk, 5.25\" 360 KB + 3.5\" 720 KB floppies", hdc="xtide_rev2",
       blurb="The PC grows up: eight slots and IBM's first hard disk made it the business standard of the 1980s.",
       os=["pcdos-200", "pcdos-330", "msdos-330", "msdos-500", "win-101", "freedos"])
preset(id="olivetti-m24", era="1981", tier=1, pop=3, year=1984, name="Olivetti M24 / AT&T 6300",
       machine="m24", cpu=("8086", 8000000), ram_kb=640, video="internal", sound=None,
       storage="5.25\" 360 KB floppies, 20 MB hard disk", hdc="xtide_rev2",
       blurb="A faster 8086 with crisp 640×400 graphics; Europe's favourite business PC, sold in the US by AT&T.",
       os=["msdos-330", "win-101", "freedos"])
preset(id="compaq-portable", era="1981", tier=2, pop=2, year=1983, name="Compaq Portable",
       machine="portable", cpu=("8088", 4772728), ram_kb=640, video="compaq_cga", sound=None,
       hdc="xtide_rev2", storage="XT-IDE hard disk; Two 5.25\" 360 KB floppies",
       blurb="The first truly 100% IBM-compatible clone, in a 28-pound suitcase. It founded Compaq and the clone industry.",
       os=["pcdos-200", "msdos-330", "freedos"])
preset(id="ibm-pc-5150", era="1981", tier=3, pop=1, year=1981, name="IBM Personal Computer 5150",
       machine="ibmpc82", cpu=("8088", 4772728), ram_kb=256, video="cga", sound=None,
       storage="Two 5.25\" 360 KB floppies; XT-IDE 20 MB hard disk added", hdc="xtide_rev2", isamem="genericxt", isamem_kb=384,
       blurb="The machine that started it all. Every PC since descends from this beige box and its open design.",
       os=["pcdos-100", "pcdos-110", "pcdos-200", "msdos-330", "freedos"])
preset(id="tandy-1000", era="1981", tier=3, pop=2, year=1985, name="Tandy 1000 SX",
       machine="tandy1000sx", cpu=("8088", 7159092), ram_kb=640, video="internal", sound="internal",
       hdc="xtide_rev2", storage="XT-IDE hard disk; Two 5.25\" 360 KB floppies",
       blurb="America's best-selling home PC. Its 16-colour graphics and 3-voice sound made Sierra adventures shine.",
       os=["msdos-330", "freedos"])
preset(id="turbo-xt", era="1981", tier=4, pop=3, year=1986, name="Turbo XT clone",
       # The AMI XT clone rather than 86Box's V20 XT: that one's BIOS is German (Y and Z swapped,
       # which FreeDOS's KEYB US doesn't undo).
       machine="amixt", cpu=("necv20", 9545456), ram_kb=640, video="hercules", sound=None,
       storage="XT-IDE 20 MB hard disk, 5.25\" 360 KB floppy", hdc="xtide_rev2",
       blurb="What most people really bought: a no-name XT with a 10 MHz NEC V20, a turbo button and amber Hercules graphics.",
       os=["msdos-330", "msdos-500", "freedos"])
preset(id="ibm-pcjr", fdd=["525_2dd", ""], era="1981", tier=5, pop=4, year=1984, name="IBM PCjr",
       machine="ibmpcjr", cpu=("8088", 4772728), ram_kb=128, video="internal", sound="internal",
       storage="5.25\" 360 KB floppy, cartridge slots",
       blurb="IBM's famous home-computer flop, yet its 16-colour, 3-voice design became the standard Tandy cloned.",
       os=["pcdos-200"])
preset(id="mindset", era="1981", tier=5, pop=5, year=1984, name="Mindset Personal Computer",
       machine="mindset", cpu=("80186", 6000000), ram_kb=256, video="internal", sound="internal",
       storage="5.25\" 360 KB floppies",
       blurb="An obscure 80186 graphics workstation from ex-Atari engineers, with custom video years ahead of its time.",
       os=["msdos-330"])

# ---------------------------------------------------------------- 1984–1988
preset(id="compaq-deskpro-386", era="1984", tier=1, pop=2, year=1986, name="Compaq Deskpro 386",
       machine="deskpro386", cpu=("i386dx_deskpro386", 16000000), ram_kb=4096, video="vga", sound="adlib",
       storage="40 MB hard disk (XT-IDE AT), 5.25\" 1.2 MB + 3.5\" 1.44 MB floppies", hdc="xtide_at",
       blurb="The first 386 PC, beating IBM to it. Compaq took over leadership of the PC platform overnight.",
       os=["msdos-330", "msdos-500", "win-386", "win-30", "freedos"])
preset(id="ibm-ps2-model-80", fdd=["35_2hd", "35_2hd"], era="1984", tier=1, pop=3, year=1987, name="IBM PS/2 Model 80",
       machine="ibmps2_m80_type3", cpu=("i386dx", 33333333), ram_kb=4096, video="internal", sound=None,
       storage="Micro Channel ESDI hard disk, two 3.5\" 1.44 MB floppies", hdc="esdi_mca",
       blurb="IBM's Micro Channel flagship and the reference machine for OS/2 1.x.",
       os=["os2-13", "pcdos-330", "msdos-500", "win-30"], tuned=["os2-13"])
preset(id="ibm-pc-at", era="1984", tier=2, pop=1, year=1984, name="IBM Personal Computer AT",
       machine="ibmat", cpu=("286", 8000000), ram_kb=512, video="ega", sound=None,
       storage="XT-IDE 30 MB hard disk, 5.25\" 1.2 MB floppy", hdc="xtide_at", isamem="ibmat", isamem_kb=640,
       blurb="The 286 standard. Its 16-bit 'AT bus' became ISA, the slot every PC used for the next 15 years.",
       os=["pcdos-330", "msdos-330", "msdos-500", "win-203", "win-30", "freedos"])
preset(id="ibm-ps2-model-50", fdd=["35_2hd", "35_2hd"], era="1984", tier=2, pop=3, year=1987, name="IBM PS/2 Model 50",
       machine="ibmps2_m50", cpu=("286", 10000000), ram_kb=2048, video="internal", sound=None,
       storage="ESDI hard disk, two 3.5\" 1.44 MB floppies",
       blurb="Debuted VGA and the 1.44 MB floppy, two standards that outlived IBM's own Micro Channel bus.",
       os=["pcdos-330", "msdos-500", "win-30", "os2-13"])
preset(id="sierra-286", era="1984", tier=3, pop=2, year=1988, name="286 AT clone with MT-32",
       machine="ami286", cpu=("286", 16000000), ram_kb=1024, video="tvga8900:tvga8900d", sound="adlib", midi="mt32",
       storage="40 MB IDE hard disk, 5.25\" 1.2 MB + 3.5\" 1.44 MB floppies", hdc="ide_isa",
       blurb="The classic Taiwanese 286-16 clone, dressed up like a Sierra fan's rig with AdLib and a Roland MT-32.",
       os=["msdos-330", "msdos-500", "win-203", "win-30", "freedos"])
preset(id="amstrad-pc1512", era="1984", tier=4, pop=2, year=1986, name="Amstrad PC1512",
       machine="pc1512", cpu=("8086", 8000000), ram_kb=640, video="internal", sound=None,
       storage="Two 5.25\" 360 KB floppies; XT-IDE 20 MB hard disk added", hdc="xtide_rev2",
       blurb="Europe's home PC, sold for £399 with GEM and a mouse. It put a PC in millions of British homes.",
       os=["msdos-330", "gem", "freedos"])
preset(id="amstrad-pc1640", era="1984", tier=4, pop=3, year=1987, name="Amstrad PC1640",
       machine="pc1640", cpu=("8086", 8000000), ram_kb=640, video="internal", sound=None,
       hdc="xtide_rev2", storage="XT-IDE hard disk; 20 MB hard disk, 5.25\" 360 KB floppy",
       blurb="The EGA follow-up to the PC1512 and a UK best seller through the late 1980s.",
       os=["msdos-330", "gem", "win-203", "freedos"])
preset(id="ibm-ps2-model-30", era="1984", tier=5, pop=3, year=1987, name="IBM PS/2 Model 30",
       machine="ibmps2_m30", cpu=("8086", 8000000), ram_kb=640, video="internal", sound=None,
       storage="20 MB hard disk, 3.5\" 720 KB floppy",
       blurb="The budget PS/2, with IBM's MCGA graphics and the new 3.5-inch floppies.",
       os=["pcdos-330", "msdos-330"])
preset(id="toshiba-t3100e", fdd=["35_2hd", ""], era="1984", tier=5, pop=5, year=1987, name="Toshiba T3100e",
       machine="t3100e", cpu=("286", 12000000), ram_kb=1024, video="internal", sound=None,
       storage="20 MB hard disk, 3.5\" 1.44 MB floppy",
       blurb="A 286 laptop with an orange gas-plasma screen, the executive's portable of 1987.",
       os=["msdos-330", "win-203"])

# ---------------------------------------------------------------- 1989–1992
preset(id="486dx-isa", era="1989", tier=1, pop=3, year=1990, name="486DX-33 dream machine",
       machine="isa486", cpu=("i486dx", 33333333), ram_kb=8192, video="et4000ax", sound="sbprov2", midi="mt32",
       storage="240 MB IDE hard disk, 1.44 MB + 1.2 MB floppies", hdc="ide_isa",
       blurb="The top of 1990–92: a 486 with a fast Tseng ET4000 card and Sound Blaster Pro, made for Wing Commander II.",
       os=["msdos-500", "msdos-622", "win-30", "win-31", "os2-21", "freedos"])
preset(id="ibm-ps2-model-70-486", fdd=["35_2hd", "35_2hd"], era="1989", tier=1, pop=4, year=1990, name="IBM PS/2 Model 70 486",
       machine="ibmps2_m70_type4", cpu=("i486dx", 25000000), ram_kb=8192, video="internal", sound=None,
       storage="Micro Channel ESDI hard disk, two 3.5\" 1.44 MB floppies",
       blurb="IBM's corporate 486 on Micro Channel, the natural home of OS/2 2.0 and 2.1.",
       os=["os2-21", "msdos-500", "win-30", "win-31"], tuned=["os2-21"])
preset(id="386dx-40", era="1989", tier=2, pop=2, year=1991, name="AMD 386DX-40 clone",
       machine="ami495", cpu=("am386dx", 40000000), ram_kb=4096, video="et4000ax", sound="sbprov2",
       storage="120 MB IDE hard disk, 1.44 MB + 1.2 MB floppies", hdc="ide_isa",
       blurb="The gamer's sweet spot of the early '90s: AMD's 40 MHz 386 ran almost every DOS game at a bargain price.",
       os=["msdos-500", "msdos-622", "win-30", "win-31", "freedos"])
preset(id="ibm-ps1-2121", era="1989", tier=3, pop=3, year=1991, name="IBM PS/1 Model 2121",
       machine="ibmps1_2121", cpu=("i386sx", 20000000), ram_kb=2048, video="internal", sound=None,
       storage="80 MB hard disk, 3.5\" 1.44 MB floppy",
       blurb="IBM's retail home PC, sold in department stores with Prodigy online service and DOS in ROM.",
       os=["msdos-500", "win-30", "win-31"])
preset(id="packard-bell-pb300", era="1989", tier=3, pop=2, year=1991, name="Packard Bell PB300",
       machine="pbl300sx", cpu=("i386sx", 16000000), ram_kb=2048, video="internal", sound="sb2.0",
       storage="80 MB hard disk, 3.5\" 1.44 MB floppy",
       blurb="The PC from Sears and Walmart. Packard Bell became America's #1 home PC brand selling these.",
       os=["msdos-500", "win-30", "win-31"])
preset(id="386sx-family", era="1989", tier=4, pop=2, year=1990, name="386SX-16 family PC",
       machine="dtk386", cpu=("i386sx", 16000000), ram_kb=2048, video="tvga8900:tvga8900d", sound="sb2.0",
       storage="40 MB IDE hard disk, 3.5\" 1.44 MB floppy", hdc="ide_isa",
       blurb="The mass-market entry ticket to Windows 3.0: a modest 386SX with Trident VGA and a Sound Blaster.",
       os=["msdos-500", "win-30", "win-31", "freedos"])
preset(id="dell-333sl", era="1989", tier=4, pop=4, year=1991, name="Dell System 333s/L",
       machine="dells333sl", cpu=("i386sx", 33333333), ram_kb=4096, video="internal", sound=None,
       storage="120 MB hard disk, 3.5\" 1.44 MB floppy",
       blurb="Dell's direct-sale desktop from the years when mail order was beating retail on price.",
       os=["msdos-500", "win-31"])
preset(id="tandy-1000-rsx", era="1989", tier=4, pop=4, year=1991, name="Tandy 1000 RSX",
       machine="tandy1000rsx", cpu=("i386sx", 25000000), ram_kb=2048, video="internal", sound="internal",
       storage="3.5\" 1.44 MB floppy, 52 MB hard disk",
       blurb="The last of Tandy's home line: a 386SX with SVGA and Tandy sound, sold at Radio Shack.",
       os=["msdos-500", "win-31"])
preset(id="amstrad-megapc", fdd=["35_2hd", ""], era="1989", tier=5, pop=5, year=1993, name="Amstrad MegaPC",
       machine="megapc", cpu=("i386sx", 25000000), ram_kb=4096, video="internal", sound=None,
       storage="3.5\" 1.44 MB floppy, 80 MB hard disk",
       blurb="A UK oddity: a 386SX PC with a Sega Mega Drive built into the case (the console half isn't emulated).",
       os=["msdos-500", "win-31"])

# ---------------------------------------------------------------- 1993–1995
preset(id="pentium-133-win95", era="1993", tier=1, pop=2, year=1995, name="Pentium 133 Windows 95 PC",
       machine="endeavor", cpu=("pentium_p54c", 133333333), ram_kb=32768, video="internal", sound="sbawe32",
       storage="1.2 GB IDE hard disk, 4× CD-ROM, 1.44 MB floppy",
       blurb="The machine Windows 95 launched on: Intel's Triton board with onboard S3 Trio64V+, EDO RAM and an AWE32.",
       os=["msdos-622", "win-311", "win95", "winnt-351", "winnt-40", "os2-warp3", "freedos"])
preset(id="gateway-p5-90", era="1993", tier=1, pop=3, year=1994, name="Gateway 2000 P5-90",
       machine="plato", cpu=("pentium_p54c", 90000000), ram_kb=16384, video="mach64gx_pci", sound="sb16",
       storage="540 MB IDE hard disk, 2× CD-ROM, 1.44 MB floppy",
       blurb="The $3,999 mail-order Pentium in the cow-spotted box, built on Intel's Premiere/PCI II board.",
       os=["msdos-622", "win-311", "win95", "winnt-351", "os2-warp3"])
preset(id="os2-warp3-workstation", era="1993", tier=2, pop=4, year=1994, name="OS/2 Warp 3 workstation",
       machine="greenb", cpu=("i486dx2", 66666666), ram_kb=32768, video="s3_vision864_vlb", sound="sbawe32",
       storage="Adaptec AHA-1542CF SCSI: 500 MB disk + CD-ROM", scsi="aha154xcf", net="3c503",
       blurb="A 486DX2-66 VLB build set up the way three separate guides got Warp 3 running.",
       os=["os2-warp3", "msdos-622", "win-311"], tuned=["os2-warp3"])
preset(id="doom-486dx2-66", era="1993", tier=2, pop=1, year=1993, name="486DX2-66 VLB Doom machine",
       machine="vli486sv2g", cpu=("i486dx2", 66666666), ram_kb=16384, video="et4000w32p_migrated_vlb:et4000w32p_revc_vlb", sound="sb16", midi="soundcanvas",
       storage="500 MB IDE hard disk, 2× CD-ROM, 1.44 MB + 1.2 MB floppies", hdc="ide_vlb_2ch",
       blurb="THE machine of 1993: a DX2-66 with a VESA Local Bus card, Sound Blaster 16 and a Roland Sound Canvas. Doom at full speed.",
       os=["msdos-622", "win-31", "win-311", "win95", "os2-warp3", "freedos"])
preset(id="packard-bell-legend", era="1993", tier=3, pop=1, year=1995, name="Packard Bell Legend",
       machine="pb640", cpu=("pentium_p54c", 75000000), ram_kb=8192, video="internal", sound="azt2316a",
       storage="850 MB IDE hard disk, 4× CD-ROM, 1.44 MB floppy",
       blurb="The #1 family PC in America, sold at every electronics store with Navigator and an Aztech sound card.",
       os=["msdos-622", "win-311", "win95"])
preset(id="compaq-presario-7100", era="1993", tier=3, pop=2, year=1994, name="Compaq Presario 7100",
       machine="pl4600c", cpu=("i486dx2", 66666666), ram_kb=8192, video="internal", sound="sb16",
       storage="420 MB IDE hard disk, 2× CD-ROM, 1.44 MB floppy",
       blurb="Compaq's retail comeback: the all-in-one-looking multimedia 486 for the family room.",
       os=["msdos-622", "win-311", "win95"])
preset(id="ibm-ps1-2133", era="1993", tier=4, pop=3, year=1993, name="IBM PS/1 Model 2133",
       machine="ibmps1_2133", cpu=("i486sx", 25000000), ram_kb=4096, video="internal", sound=None,
       storage="170 MB hard disk, 3.5\" 1.44 MB floppy",
       blurb="IBM's mainstream 486 home PC, the last of the PS/1 line.",
       os=["msdos-622", "win-31"])
preset(id="budget-dx4-100", era="1993", tier=4, pop=3, year=1995, name="AMD 486DX4-100 budget PCI box",
       machine="486sp3c", cpu=("am486dx4", 100000000), ram_kb=8192, video="s3_trio64_pci", sound="sb16",
       storage="540 MB IDE hard disk, 4× CD-ROM, 1.44 MB floppy",
       blurb="The cheap Doom box of 1995: a fast 486 on a PCI board, for people who couldn't stretch to a Pentium.",
       os=["msdos-622", "win-311", "win95", "os2-warp3", "freedos"])
preset(id="tandy-sensation-2", era="1993", tier=5, pop=5, year=1994, name="Tandy Sensation! II",
       machine="sensation2", cpu=("i486dx2", 66666666), ram_kb=8192, video="internal", sound="sb16",
       storage="420 MB hard disk, 2× CD-ROM, 1.44 MB floppy",
       blurb="An obscure Radio Shack multimedia PC with built-in voice-mail and fax, from Tandy's final PC years.",
       os=["msdos-622", "win-31"])

# ---------------------------------------------------------------- 1996–1997
preset(id="pentium-ii-300-voodoo", era="1996", tier=1, pop=3, year=1997, name="Pentium II 300 + Voodoo dream machine",
       machine="al440lx", cpu=("pentium2_klamath", 300000000), ram_kb=65536, video="millennium_ii", voodoo="diamond_monster_3d",
       sound="sbawe64_gold", storage="6.4 GB UDMA hard disk, 24× CD-ROM, 1.44 MB floppy",
       blurb="Boot magazine's 1997 dream machine: the new Slot 1 Pentium II with a Matrox Millennium II and a Voodoo for 3D.",
       os=["win95", "win98se", "winnt-40", "win2000", "linux-90s"])
preset(id="pentium-pro-200", era="1996", tier=1, pop=4, year=1996, name="Pentium Pro 200 workstation",
       machine="vs440fx", cpu=("pentiumpro", 200000000), ram_kb=131072, video="s3_vision964_pci:stealth64v_pci", sound="sb16_pnp",
       storage="2 GB IDE hard disk, 8× CD-ROM, 1.44 MB floppy", net="pcnetfast",
       blurb="The fastest 32-bit CPU of 1996 on Intel's VS440FX, and the best-tested home for OS/2 Warp 4, NT 4 and NeXTSTEP.",
       os=["os2-warp4", "winnt-40", "nextstep-33", "win95", "linux-90s"], untested=["openstep-42"],
       tuned=["os2-warp4", "winnt-40", "nextstep-33"])
preset(id="glquake-p233", era="1996", tier=2, pop=2, year=1997, name="Pentium MMX 233 + Voodoo gaming PC",
       machine="p55t2p4", cpu=("pentium_p55c", 233333333), ram_kb=65536, video="millennium", voodoo="diamond_monster_3d",
       sound="sbawe64_gold", storage="4 GB UDMA hard disk, 24× CD-ROM, 1.44 MB floppy",
       blurb="The GLQuake and Tomb Raider machine: ASUS's legendary P55T2P4, a Matrox Millennium and a Diamond Monster 3D.",
       os=["msdos-622", "win95", "win98se", "winnt-40", "linux-90s"])   # no BeOS: Matrox (systems.py)
preset(id="gateway-g5", era="1996", tier=2, pop=2, year=1996, name="Gateway 2000 G5-200",
       machine="gw2kte", cpu=("pentium_p55c", 200000000), ram_kb=32768, video="s3_trio64vplus_pci", sound="sb16",
       storage="2.5 GB IDE hard disk, 8× CD-ROM, 1.44 MB floppy",
       blurb="Gateway's best-selling direct-mail family and power PC, shipped in the famous cow-spotted boxes.",
       os=["win95", "win98se", "winnt-40"])
preset(id="dell-dimension-xps", era="1996", tier=2, pop=3, year=1997, name="Dell Dimension XPS P200s",
       machine="dellhannibalp", cpu=("pentium_p55c", 200000000), ram_kb=32768, video="s3_trio64vplus_pci", sound="sbawe32",
       storage="3 GB IDE hard disk, 8× CD-ROM, 1.44 MB floppy",
       blurb="Dell's enthusiast-grade direct line, the start of the XPS name.",
       os=["win95", "win98se", "winnt-40"])
preset(id="beos-multimedia", era="1996", tier=3, pop=5, year=1998, name="BeOS multimedia PC",
       machine="tx97", cpu=("pentium_p55c", 200000000), ram_kb=65536, video="virge_dx_pci", sound="sb16_pnp",
       storage="4 GB IDE hard disk, 24× CD-ROM, 1.44 MB floppy",
       blurb="A Pentium MMX tuned for Be's media OS: S3 ViRGE video and a Plug-and-Play Sound Blaster, as BeOS expects.",
       os=["beos", "win95", "win98se", "linux-90s"], tuned=["beos"])
preset(id="packard-bell-multimedia", era="1996", tier=3, pop=1, year=1996, name="Packard Bell Multimedia",
       machine="pb680", cpu=("pentium_p54c", 166666666), ram_kb=16384, video="internal", sound="azt2316a",
       storage="1.6 GB IDE hard disk, 8× CD-ROM, 1.44 MB floppy",
       blurb="Still America's #1 home PC in 1996, the one in countless living rooms running Windows 95.",
       os=["win95", "win98se"])
preset(id="compaq-presario-4500", era="1996", tier=3, pop=1, year=1997, name="Compaq Presario 4500",
       machine="presario4500", cpu=("pentium_p55c", 200000000), ram_kb=32768, video="internal", sound="internal",
       storage="2.5 GB IDE hard disk, 16× CD-ROM, 1.44 MB floppy",
       blurb="The family PC that let Compaq overtake Packard Bell as America's top home brand.",
       os=["win95", "win98se"])
preset(id="sony-vaio-pcv90", era="1996", tier=3, pop=4, year=1997, name="Sony VAIO PCV-90",
       machine="pcv90", cpu=("pentium_p54c", 200000000), ram_kb=32768, video="internal", sound="internal",
       storage="2.5 GB IDE hard disk, 8× CD-ROM, 1.44 MB floppy",
       blurb="Sony's design-led debut in PCs, with an ATI Rage II and audio on the board.",
       os=["win95", "win98se"])
preset(id="cyrix-6x86-budget", era="1996", tier=4, pop=3, year=1996, name="Cyrix 6x86 budget PC",
       machine="ficva502", cpu=("cx6x86", 150000000), ram_kb=16384, video="virge_pci", sound="sb16",
       storage="1.2 GB IDE hard disk, 8× CD-ROM, 1.44 MB floppy",
       blurb="The cheap 'Pentium-class' PC: a Cyrix P166+ with an S3 ViRGE, the bargain-bin choice of 1996.",
       os=["msdos-622", "win95", "win98se"], avoid=["linux-90s"])
preset(id="cyrix-mediagx", era="1996", tier=5, pop=4, year=1997, name="Cyrix MediaGX PC",
       machine="p5gxm", cpu=("mediagxm", 200000000), ram_kb=32768, video="internal", sound="internal",
       storage="2 GB IDE hard disk, 16× CD-ROM, 1.44 MB floppy",
       blurb="The first 'PC on a chip', with graphics and sound built into the CPU. It powered the first sub-$1,000 Compaqs.",
       os=["win95", "win98se"])

# ---------------------------------------------------------------- 1998–1999
preset(id="pii-450-voodoo2-sli", era="1998", tier=1, pop=2, year=1999, name="Pentium II 450 + Voodoo2 SLI",
       machine="p2bls", cpu=("pentium2_deschutes", 450000000), ram_kb=262144, video="millennium_ii", voodoo="voodoo_2", voodoo_sli=True,
       sound="vortex2", storage="17 GB UDMA hard disk, DVD-ROM, 1.44 MB floppy",
       blurb="The ultimate late-'90s rig: two Voodoo2 cards in SLI for Quake II and Unreal, an ASUS P2B-LS and Aureal 3D sound.",
       os=["win98se", "winme", "winnt-40", "win2000", "linux-90s"])
preset(id="gateway-g6-450", era="1998", tier=1, pop=2, year=1999, name="Gateway G6-450",
       machine="se440bx2", cpu=("pentium2_deschutes", 450000000), ram_kb=131072, video="voodoo3_3k_agp", sound="es1371",
       storage="13 GB UDMA hard disk, DVD-ROM, 1.44 MB floppy",
       blurb="The top direct-mail seller of 1999 on Intel's SE440BX-2 board, with an Ensoniq AudioPCI.",
       os=["win98se", "winme", "win2000", "winxp"])
preset(id="celeron-300a", era="1998", tier=2, pop=2, year=1998, name="Celeron 300A overclocker",
       machine="bx6", cpu=("celeron_covington", 300000000), ram_kb=131072, video="voodoo3_2k_agp", sound="es1371",
       storage="8 GB UDMA hard disk, 32× CD-ROM, 1.44 MB floppy",
       blurb="The legendary value build: an ABIT BX6 board and a cheap Celeron that hobbyists pushed to Pentium II speeds.",
       os=["win98se", "winme", "win2000", "linux-90s"])
preset(id="k6-2-super7", era="1998", tier=2, pop=2, year=1998, name="AMD K6-2 Super Socket 7 gamer",
       machine="ficva503p", cpu=("k6_2", 350000000), ram_kb=65536, video="voodoo3_2k_agp", sound="sbawe64_gold",
       storage="10 GB UDMA hard disk, 32× CD-ROM, 1.44 MB floppy",
       # A Voodoo3 2000 rather than the Banshee these were often built with: no Banshee driver
       # for Windows 9x can be fetched on its own (only inside a 4.7 GB archive.org zip).
       blurb="AMD's 3DNow! comeback and the do-it-yourself favourite, with 3dfx's Voodoo3 2000.",
       os=["win98se", "winme", "win2000", "linux-90s"], avoid=["win95"])
preset(id="hp-pavilion-8500", era="1998", tier=3, pop=2, year=1999, name="HP Pavilion 8500",
       machine="pavilion85xx", cpu=("pentium2_deschutes", 400000000), ram_kb=65536, video="voodoo3_2k_agp", sound="es1371",
       storage="10 GB UDMA hard disk, DVD-ROM, 1.44 MB floppy",
       blurb="HP's strong-selling family PC. Its onboard NVIDIA chip isn't emulated, so a Voodoo3 stands in.",
       os=["win98se", "winme", "win2000"])
preset(id="sony-vaio-pcv-r", era="1998", tier=3, pop=4, year=1999, name="Sony VAIO PCV-R",
       machine="p2bae", cpu=("pentium2_deschutes", 450000000), ram_kb=131072, video="voodoo3_2k_agp", sound="internal",
       storage="13 GB UDMA hard disk, DVD-ROM, 1.44 MB floppy",
       blurb="Sony's slim purple-and-silver multimedia tower, with Aureal Vortex 2 sound on the board.",
       os=["win98se", "winme", "win2000"])
preset(id="compaq-presario-k6-2", era="1998", tier=4, pop=1, year=1998, name="Compaq Presario 5000 (K6-2)",
       machine="compaqms", cpu=("k6_2", 333333333), ram_kb=65536, video="internal", sound="internal",
       storage="6 GB UDMA hard disk, 32× CD-ROM, 1.44 MB floppy",
       blurb="The sub-$1,000 PC that made Compaq #1 in retail: AMD inside, graphics and sound on the board.",
       os=["win98se", "winme"], avoid=["win95"])
preset(id="ibm-aptiva", era="1998", tier=4, pop=3, year=1998, name="IBM Aptiva E-series",
       machine="aptiva2187", cpu=("k6_2", 300000000), ram_kb=65536, video="internal", sound="internal",
       storage="6 GB UDMA hard disk, 32× CD-ROM, 1.44 MB floppy",
       blurb="IBM's budget home PC of the K6-2 era.",
       os=["win98se", "winme"], avoid=["win95"])
preset(id="budget-500", era="1998", tier=5, pop=2, year=1999, name="Sub-$500 budget PC",
       machine="me99", cpu=("celeron_mendocino", 366666666), ram_kb=65536, video="internal", sound="internal",
       storage="6 GB UDMA hard disk, 40× CD-ROM, 1.44 MB floppy",
       blurb="The eMachines-class $499 box that broke the price barrier, with shared-memory graphics on the board.",
       os=["win98se", "winme", "win2000"])
preset(id="abit-bp6-dual", era="1998", tier=5, pop=5, year=1999, name="ABIT BP6 dual Celeron",
       machine="bp6", cpu=("celeron_mendocino", 433333333), ram_kb=262144, video="voodoo3_3k_agp", sound="ymf744",
       storage="13 GB UDMA hard disk, 40× CD-ROM, 1.44 MB floppy",
       blurb="The cheap two-processor board that every NT, Linux and BeOS enthusiast wanted in 1999.",
       os=["winnt-40", "win2000", "beos", "linux-90s", "win98se"])

# ---------------------------------------------------------------- 2000–2001
preset(id="xp-celeron-533", era="2000", tier=1, pop=2, year=2001, name="Windows XP-ready Celeron 533",
       machine="cubx", cpu=("celeron_mendocino", 533333333), ram_kb=262144, video="voodoo3_3k_agp", sound="es1371",
       storage="20 GB UDMA hard disk, DVD-ROM, 1.44 MB floppy", net="pcnetfast",
       blurb="The fastest XP-capable combination 86Box offers: ASUS's BX board with ATA/66, a Voodoo3 and an AudioPCI.",
       os=["winxp", "win2000", "winme", "win98se"], tuned=["winxp"])
preset(id="best-2000-rig", era="2000", tier=1, pop=3, year=2000, name="Best of 2000 gaming rig",
       machine="p3bf", cpu=("pentium2_deschutes", 450000000), ram_kb=262144, video="voodoo3_3500_agp", sound="vortex2",
       storage="30 GB UDMA hard disk, DVD-ROM, CD-RW, 1.44 MB floppy",
       blurb="The highest tier 86Box can emulate for the era: a Voodoo3 3500 TV and Aureal 3D on ASUS's P3B-F.",
       os=["win98se", "winme", "win2000"])
preset(id="dual-celeron-win2000", era="2000", tier=2, pop=4, year=2000, name="Dual Celeron Windows 2000 workstation",
       machine="bp6", cpu=("celeron_mendocino", 533333333), ram_kb=262144, video="voodoo3_3k_agp", sound="ymf744",
       storage="20 GB UDMA hard disk, DVD-ROM, 1.44 MB floppy",
       blurb="Two Celerons on the ABIT BP6 running Windows 2000, the SMP cult classic.",
       os=["win2000", "winnt-40", "linux-90s"])
preset(id="dell-optiplex-gx1", era="2000", tier=3, pop=1, year=1999, name="Dell OptiPlex GX1",
       machine="optiplexgx1", cpu=("pentium2_deschutes", 450000000), ram_kb=131072, video="internal", sound="internal",
       storage="10 GB UDMA hard disk, 32× CD-ROM, 1.44 MB floppy",
       blurb="The office PC of the millennium: corporate fleets ran Windows NT 4 and 2000 on thousands of these.",
       os=["win2000", "winnt-40", "win98se", "winxp"])
preset(id="apollo-pro-133a", era="2000", tier=3, pop=3, year=2000, name="VIA Apollo Pro 133A desktop",
       machine="cuv4xls", cpu=("celeron_mendocino", 533333333), ram_kb=131072, video="savage4_agp", sound="internal",
       storage="20 GB UDMA hard disk, 48× CD-ROM, 1.44 MB floppy",
       blurb="VIA chipsets won a big share while Intel stumbled with RDRAM; this was the mainstream Socket 370 PC of 2000.",
       os=["win98se", "winme", "win2000"], avoid=["winxp"])
preset(id="budget-celeron-440zx", era="2000", tier=4, pop=2, year=2000, name="Budget Celeron family PC",
       machine="bl440zx", cpu=("celeron_mendocino", 466666666), ram_kb=65536, video="internal", sound="internal",
       storage="15 GB UDMA hard disk, 48× CD-ROM, 1.44 MB floppy",
       blurb="The retail family PC of 2000 in miniature: Intel's 440ZX board with graphics and sound built in.",
       os=["win98se", "winme", "win2000"])
preset(id="via-cyrix-iii", era="2000", tier=5, pop=5, year=2001, name="VIA Cyrix III low-power PC",
       machine="m790mr", cpu=("c3_samuel", 600000000), ram_kb=131072, video="savage4_agp", sound="internal",
       storage="10 GB UDMA hard disk, 48× CD-ROM, 1.44 MB floppy",
       blurb="The obscure low-power x86 that became the VIA C3, on a PC Chips board, at the bottom of the 2001 market.",
       os=["win98se", "winme", "win2000"], avoid=["winxp"])
preset(id="virtual-pc-2007", era="2000", tier=5, pop=4, year=2007, name="Microsoft Virtual PC 2007",
       machine="vpc2007", cpu=("pentium2_deschutes", 450000000), ram_kb=262144, video="s3_trio32_pci", sound="sb16", net="dec_21140_tulip_migrate:dec_21140_tulip_vpc",
       storage="20 GB hard disk, CD-ROM, 1.44 MB floppy",
       blurb="Not a real PC but Microsoft's own virtual machine hardware: the target that Windows XP Mode images were made for.",
       os=["winxp", "win2000", "win98se"])

# ---------------------------------------------------------------- OS-tuned extras
preset(id="ibm-pc-at-xenix", era="1984", tier=5, pop=5, year=1985, name="IBM PC AT for Xenix",
       machine="ibmat", cpu=("286", 8000000), ram_kb=512, video="hercules", sound=None,
       storage="XT-IDE 30 MB hard disk, 5.25\" 1.2 MB floppy", hdc="xtide_at", isamem="ibmat", isamem_kb=1024,
       blurb="Microsoft's own Unix on IBM's 286, with the monochrome Hercules display Xenix needs.",
       os=["xenix", "msdos-330"], tuned=["xenix"])
preset(id="unix-workstation", era="1996", tier=1, pop=5, year=1997, name="Pentium Pro SCSI Unix workstation",
       machine="vs440fx", cpu=("pentiumpro", 200000000), ram_kb=131072, video="s3_trio64_pci", sound="sb16",
       storage="Adaptec AHA-2940 SCSI: 4 GB disk + CD-ROM, 1.44 MB floppy", scsi="aha2940", net="pcnetfast",
       blurb="A SCSI-only Pentium Pro for the Unixes of the late '90s: Solaris 7 refuses IDE, and the BSDs and Linux love it.",
       os=["solaris", "linux-90s", "freebsd-90s", "winnt-40"], tuned=["solaris"], untested=["openstep-42"])
preset(id="os2-warp452-workstation", era="1998", tier=4, pop=5, year=1999, name="OS/2 Warp 4.52 workstation",
       machine="5sg100", cpu=("pentium_p55c", 166666666), ram_kb=131072, video="cl_gd5434_pci", sound="sb16_pnp",
       storage="2 GB IDE hard disk (HPFS), CD-ROM, 1.44 MB floppy",
       blurb="The last IBM OS/2, on a Gigabyte board with Cirrus video, as tested by the OS/2 community in 86Box.",
       os=["os2-warp452", "os2-warp4", "win98se"], tuned=["os2-warp452"])

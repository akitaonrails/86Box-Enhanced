# Draft OS catalog for the 86Box-Enhanced wizard.
# cpu tier: 0 8088/8086, 1 286, 2 386, 3 486, 4 Pentium, 5 Pentium MMX / Pentium Pro, 6 Pentium II / Celeron.
# drive: the slowest floppy drive type that reads the media WinWorld distributes ("525_2dd" 360K, "525_2hd" 1.2M,
# "35_2dd" 720K, "35_2hd" 1.44M), or "cd" for CD-only installs. ram in KB.
# source kinds: winworld (link out, user downloads), official (direct download allowed), byo (bring your own media).

WW = "https://winworldpc.com/product/"
S = []
def system(**kw):
    S.append(kw)

# ------------------------------------------------------------------ DOS
system(id="pcdos-100", name="IBM PC DOS 1.00", year=1981, family="DOS", cpu=0, ram=64, media="525_1dd", disks=1,
       sources=[("winworld", WW + "pc-dos/1x")], no_master="DOS 1.x has no hard disk support: it boots from its floppy", note="Single-sided 160 KB disks; no subdirectories or hard disk support.")
system(id="pcdos-110", name="IBM PC DOS 1.10", year=1982, family="DOS", cpu=0, ram=64, media="525_2dd", disks=1,
       sources=[("winworld", WW + "pc-dos/1x")], no_master="DOS 1.x has no hard disk support: it boots from its floppy", note="Adds double-sided 320 KB disks.")
system(id="pcdos-200", name="IBM PC DOS 2.00", year=1983, family="DOS", cpu=0, ram=128, media="525_2dd", disks=2,
       sources=[("winworld", WW + "pc-dos/2x")], max_hdd_mb=10, note="Launched with the XT: subdirectories and hard disk support.")
system(id="pcdos-330", name="IBM PC DOS 3.30", year=1987, family="DOS", cpu=0, ram=256, media="35_2dd", disks=2,
       sources=[("winworld", WW + "pc-dos/3x")])
system(id="msdos-330", name="MS-DOS 3.30", year=1987, family="DOS", cpu=0, ram=256, media="525_2dd", disks=2,
       sources=[("winworld", WW + "ms-dos/3x")])
system(id="msdos-500", name="MS-DOS 5.00", year=1991, family="DOS", cpu=0, ram=512, media="35_2dd", disks=3,
       sources=[("winworld", WW + "ms-dos/50")], note="First DOS with a full-screen installer, EDIT and QBasic; loads itself into high memory.")
system(id="msdos-622", name="MS-DOS 6.22", year=1994, family="DOS", cpu=0, ram=512, media="35_2hd", disks=3,
       sources=[("winworld", WW + "ms-dos/622")], note="The final standalone MS-DOS and the usual base for Windows 3.1.")
system(id="pcdos-2000", name="IBM PC DOS 2000", year=1998, family="DOS", cpu=0, ram=512, media="35_2hd", disks=4,
       sources=[("winworld", WW + "pc-dos/2000")])
system(id="drdos-70", name="Novell DOS 7 / DR-DOS 7", year=1994, family="DOS", cpu=0, ram=512, media="35_2hd", disks=5,
       sources=[("winworld", WW + "dr-dos")], note="Digital Research's rival DOS, with multitasking and networking built in.")
system(id="freedos", name="FreeDOS 1.4", year=2025, family="DOS", cpu=0, ram=640, media="35_2dd", disks=1,
       sources=[("official", "https://download.freedos.org/1.4/")],
       note="Free and open source. The only DOS the wizard can download for you directly.")

# ------------------------------------------------------------------ DOS-era graphical environments
system(id="gem", name="GEM Desktop (FreeGEM)", year=1985, family="Other", cpu=0, ram=512, media="35_2dd", disks=1,
       requires_os="dos", sources=[("official", "https://www.ibiblio.org/pub/micro/pc-stuff/freedos/files/repositories/1.4/pkg-html/opengem.html")],
       note="Digital Research's GUI, bundled with the Amstrad PC1512, in its open source (GPL) OpenGEM form. "
            "The pre-installed disk is FreeDOS with OpenGEM, started at boot, and a serial mouse on COM1.")
system(id="win-101", name="Windows 1.01", year=1985, family="Windows", cpu=0, ram=256, media="525_2dd", disks=4,
       requires_os="dos", sources=[("winworld", WW + "windows-10/101")])
system(id="win-203", name="Windows 2.03", year=1987, family="Windows", cpu=0, ram=512, media="35_2dd", disks=5,
       requires_os="dos", sources=[("winworld", WW + "windows-20/20")], note="Overlapping windows arrive.")
system(id="win-386", name="Windows/386 2.11", year=1989, family="Windows", cpu=2, ram=1024, media="35_2dd", disks=5,
       requires_os="dos", sources=[("winworld", WW + "windows-20/windows-386")], note="Pre-emptive DOS boxes on the 386.")
system(id="win-30", name="Windows 3.0a", year=1990, family="Windows", cpu=0, ram=640, media="35_2dd", disks=7,
       requires_os="dos", sources=[("winworld", WW + "windows-3/30")], note="The first hit Windows: Program Manager and real, standard and 386 enhanced modes.")
system(id="win-31", name="Windows 3.1", year=1992, family="Windows", cpu=1, ram=1024, media="35_2hd", disks=6,
       requires_os="dos", sources=[("winworld", WW + "windows-3/31")], note="Install MS-DOS 6.22 first.")
system(id="win-311", name="Windows for Workgroups 3.11", year=1993, family="Windows", cpu=2, ram=3072, media="35_2hd", disks=8,
       requires_os="dos", sources=[("winworld", WW + "windows-3/wfw-311")], note="Networking and 32-bit disk access; needs a 386.")

# ------------------------------------------------------------------ Windows 9x
system(id="win95", name="Windows 95 OSR2", year=1996, family="Windows", cpu=2, ram=8192, media="cd", boot="floppy",
       sources=[("winworld", WW + "windows-95/osr-2"), ("winworld-bootdisk", WW + "microsoft-windows-boot-disk/95-osr2x")],
       max_ram=491520, avoid_cpu=["k6_2>=350"], serial=True,
       note="The CD isn't bootable: the wizard mounts the boot floppy as well. Partition with FDISK, then run SETUP from the CD.")
system(id="win98se", name="Windows 98 Second Edition", year=1999, family="Windows", cpu=3, ram=16384, media="cd", boot="cd",
       sources=[("winworld", WW + "windows-98/98-second-edition")], max_ram=524288, serial=True)
system(id="winme", name="Windows Millennium Edition", year=2000, family="Windows", cpu=4, ram=32768, media="cd", boot="cd",
       sources=[("winworld", WW + "windows-me/final")], max_ram=524288, serial=True)

# ------------------------------------------------------------------ Windows NT
system(id="winnt-351", name="Windows NT 3.51 Workstation", year=1995, family="Windows NT", cpu=2, ram=12288, media="cd", boot="floppy",
       sources=[("winworld", WW + "windows-nt-3x")])
system(id="winnt-40", name="Windows NT 4.0 Workstation", year=1996, family="Windows NT", cpu=3, ram=16384, media="cd", boot="cd",
       sources=[("winworld", WW + "windows-nt-40/40")], note="Apply Service Pack 6a afterwards (WinWorld lists the patches).")
system(id="win2000", name="Windows 2000 Professional", year=2000, family="Windows NT", cpu=4, ram=65536, media="cd", boot="cd",
       sources=[("winworld", WW + "windows-nt-2000/final")], serial=True,
       note="On some boards with buggy ACPI, press F7 at Setup's F6 prompt.")
system(id="winxp", name="Windows XP Professional", year=2001, family="Windows NT", cpu=5, ram=131072, media="cd", boot="cd",
       sources=[("byo-iso", "Your own XP CD image, checked against the SHA-1 of genuine Microsoft discs"),
                ("official", "https://download.microsoft.com/download/6/3/6/636E5B38-EA04-4F25-A059-CA6EDF773F79/POSready2009_CD.iso"),
                ("byo-xpmode", "Your own WindowsXPMode_en-us.exe (licensed to Windows 7 Pro/Enterprise/Ultimate owners)")],
       avoid_machine=["cuv4xls", "ms6318", "m790mr", "6via90ap", "p3v4x"],
       note="WinWorld doesn't host XP. Microsoft still hosts the POSReady 2009 evaluation, an XP SP3-based edition that runs for 120 days. "
            "XP is slow in 86Box even at 533 MHz; expect a long first boot.")

# ------------------------------------------------------------------ OS/2
system(id="os2-13", name="IBM OS/2 1.30", year=1991, family="OS/2", cpu=1, ram=2048, media="35_2hd", disks=8,
       sources=[("winworld", WW + "os-2-1x")], max_cpu=3,
       note="Use 1.30.2. Crashes on CPUs newer than a 486 unless patched.")
system(id="os2-21", name="IBM OS/2 2.1", year=1993, family="OS/2", cpu=2, ram=4096, media="35_2hd", disks=20,
       sources=[("winworld", WW + "os-2-20")], max_hdd_mb=504,
       note="Avoid ATI Mach32 and EISA AHA-1740A. Keep the boot disk at 504 MB or less.")
system(id="os2-warp3", name="IBM OS/2 Warp 3", year=1994, family="OS/2", cpu=2, ram=8192, media="cd", boot="floppy",
       sources=[("winworld", WW + "os-2-3x/os-2-30")], max_hdd_mb=504,
       note="Install at plain VGA, pick 'S3 864' by hand, use 800×600 in 65K colours. Avoid XDF floppy images.")
system(id="os2-warp4", name="IBM OS/2 Warp 4", year=1996, family="OS/2", cpu=3, ram=16384, media="cd", boot="floppy",
       sources=[("winworld", WW + "os-2-warp-4/os-2-warp-40")], max_hdd_mb=2048,
       note="Install at VGA; apply FixPak 5 or later before switching to GENGRADD. PCnet networking and DHCP are built in.")
system(id="os2-warp452", name="IBM OS/2 Warp 4.52", year=2001, family="OS/2", cpu=4, ram=65536, media="cd", boot="cd",
       sources=[("winworld", WW + "os-2-warp-4/os-2-warp-452")], max_hdd_mb=2048)

# ------------------------------------------------------------------ Unix and others
system(id="xenix", name="Microsoft/SCO Xenix", year=1985, family="Unix", cpu=1, ram=1024, media="525_2hd", disks=9,
       sources=[("winworld", WW + "xenix")], video_only=["mda", "hercules"],
       note="Xenix 1.0 hangs with EGA; needs MDA or Hercules video. No current preset qualifies.")
system(id="nextstep-33", name="NeXTSTEP 3.3 for Intel", year=1995, family="Unix", cpu=3, ram=16384, media="cd", boot="floppy",
       sources=[("winworld", WW + "nextstep")], note="Use the 'Diamond Stealth 64 PCI' display driver.")
system(id="openstep-42", name="OPENSTEP 4.2", year=1997, family="Unix", cpu=4, ram=24576, media="cd", boot="floppy",
       sources=[("winworld", WW + "nextstep")], note="Reported working with a Matrox Millennium; not yet tested with an S3 card.")
system(id="solaris", name="Solaris 7 for x86", year=1998, family="Unix", cpu=4, ram=32768, media="cd", boot="floppy",
       sources=[("winworld", WW + "sun-solaris")], needs_scsi=True,
       note="Panics on any IDE controller: needs a SCSI disk (Adaptec AHA-2940). No current preset qualifies.")
system(id="beos", name="BeOS R5 Personal Edition", year=2000, family="Other", cpu=4, ram=32768, media="cd", boot="cd",
       sources=[("winworld", WW + "beos")], avoid_video=["millennium"],
       note="No Matrox video: on 86Box's Millennium BeOS shows only greys, from the installer on. "
            "Personal Edition was free.")
system(id="linux-90s", name="Red Hat Linux 5.2 / Slackware 3.x", year=1998, family="Unix", cpu=2, ram=8192, media="cd", boot="floppy",
       sources=[("winworld", WW + "red-hat-linux"), ("official", "https://mirrors.slackware.com/slackware/slackware-3.x/")],
       avoid_cpu=["cx6x86mx", "mii"], note="Hangs at 'Booting the kernel' on Cyrix 6x86MX/MII CPUs in 86Box.")
system(id="freebsd-90s", name="FreeBSD 2.x–4.x", year=1997, family="Unix", cpu=2, ram=8192, media="cd", boot="floppy",
       sources=[("official", "http://ftp-archive.freebsd.org/pub/FreeBSD-Archive/old-releases/i386/")])

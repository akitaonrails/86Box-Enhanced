"""OpenGEM release 6 (FreeGEM, GPL) on top of the preset's FreeDOS master.

The PC1512 shipped with DOS Plus and GEM Desktop; this is the free continuation of that GEM. The
files come from the FreeDOS 1.4 package repository (manifest id "gem"), are copied in from a
transfer disk, and GEM starts at the end of FDAUTO.BAT. Notes: recipes/notes/gem.md.
"""
import os
import shutil
import subprocess

from lib import config, machine as M

OS_ID = "gem"
BASE = "freedos"          # built on images/hdd/<preset>/freedos/
DISK_MB = None            # the base's disk
MEDIA = "gem"
TRANSFER_MB = 16

# The GEM screen driver for each machine's own video; anything else gets OpenGEM's default VGA one.
# The PC1512's 640x200 16-colour mode has no OpenGEM driver; its CGA-compatible 640x200 mode does.
VIDEO = {"pc1512": "SDCGA8.CGA", "pc1640": "SDEHF8.EGA", "pc200": "SDCGA8.CGA", "ppc512": "SDCGA8.CGA"}
DEFAULT_VIDEO = "SDPSC9.VGA"


def vm_shape(preset):
    # GEM wants a mouse, and CuteMouse (bundled with OpenGEM) doesn't drive the Amstrad's own mouse
    # port: a Microsoft serial mouse on COM1 stands in for it.
    return dict(overrides={"Input devices": {"mouse_type": "msserial"}})


def transfer(preset, tdir):
    src = os.path.join(config.MEDIA, MEDIA, "GUI", "OPENGEM")
    shutil.copytree(os.path.join(src, "GEMAPPS"), os.path.join(tdir, "GEMAPPS"))
    shutil.copy(os.path.join(src, "GEM.BAT"), tdir)
    gemsys = os.path.join(tdir, "GEMAPPS", "GEMSYS")
    # Exactly one screen driver in GEMSYS: that is how OpenGEM's own SETUP picks one.
    for f in os.listdir(gemsys):
        if f.upper().startswith("SD") and f.upper().endswith((".CGA", ".EGA", ".VGA")):
            os.remove(os.path.join(gemsys, f))
    driver = VIDEO.get(preset["machine"], DEFAULT_VIDEO)
    shutil.copy(os.path.join(gemsys, "SETUP", "VIDEO", driver), gemsys)
    # OpenGEM's CuteMouse 2.1b4 hangs an 8088/8086 as soon as it goes resident; 1.9 is 8086 code.
    if M.xt_class(preset["machine"]):
        shutil.copy(os.path.join(config.MEDIA, "ctmouse19", "CTMOUSE.EXE"), gemsys)

    # FDAUTO.BAT from the base disk, with the mouse driver and GEM before its last label (":END",
    # which emergency mode jumps to, so that mode still gives a plain prompt).
    base = os.path.join(config.IMAGES, preset["id"], BASE, "disk.img")
    auto = subprocess.run(["7z", "e", "-so", base, "FDAUTO.BAT"], capture_output=True, check=True).stdout
    lines = auto.decode("cp437").replace("\r\n", "\n").split("\n")
    end = max(i for i, l in enumerate(lines) if l.strip().upper() == ":END")
    lines[end:end] = ["REM - OpenGEM (added by the image builder)",
                      "C:\\GEMAPPS\\GEMSYS\\CTMOUSE.EXE",
                      "C:",
                      "CD \\",
                      "CALL C:\\GEM.BAT",
                      ""]
    open(os.path.join(tdir, "FDAUTO.BAT"), "wb").write("\r\n".join(lines).encode("cp437"))


def install(e, ctx):
    e.wait_any([r"C:\\>"], 180000)
    e.line("XCOPY D:\\*.* C:\\ /S /E /Y", after_ms=2000)
    e.wait_any([r"(\d+) file\(s\) copied"], 600000)
    e.wait_any([r"C:\\>\s*$"], 60000)
    e.shot("copied")


def verify(e, ctx):
    """Boot from C: and wait for a graphics screen that stays up for 15 s: GEM's desktop.

    The BIOS and the FreeDOS boot menu switch modes briefly, so one graphics frame proves nothing.
    """
    e.cmd("reset hard")
    steady = waited = 0
    while steady < 15000:
        if waited > 300000:
            e.shot("timeout")
            raise RuntimeError("GEM didn't start; screen:\n" + e.screen_text())
        steady = steady + 1000 if e.screen() is None else 0
        e.step(1000)
        waited += 1000
    # The pointer has to follow the mouse: the screen changes after a move.
    before = open(e.shot("desktop"), "rb").read()
    for _ in range(10):
        e.cmd("mouse -12 -8 0")
        e.step(100)
    e.step(1000)
    if open(e.shot("mouse-moved"), "rb").read() == before:
        raise RuntimeError("the GEM pointer didn't move: no working mouse driver")

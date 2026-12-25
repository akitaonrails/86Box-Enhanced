# GEM (OpenGEM release 6) on FreeDOS: notes

Reference preset: `amstrad-pc1512`. Worked out with a copy of its FreeDOS master on 2026-12-23,
then scripted as `recipes/gem.py`.

## Source
- `manifest.json` id `gem`: `opengem.zip` from the FreeDOS 1.4 package repository (GUI group). The
  page in the old catalog (deltasoft.com) is gone.
- Installing is copying: OpenGEM runs from `\GEMAPPS` at the root of a drive, started by `GEM.BAT`
  (`CD \GEMAPPS\GEMSYS`, `GEMVDI`). Its own SETUP only swaps files, so the recipe doesn't run it.
- About 4.2 MB unpacked (2.3 MB zipped): too big for any floppy an XT reads, hence the transfer disk.

## Screen driver
- OpenGEM picks the one `SD*.CGA/.EGA/.VGA` file in `GEMSYS`. The default is `SDPSC9.VGA`.
- PC1512: `SDCGA8.CGA` (640x200 mono; no OpenGEM driver for the 1512's own 16-colour mode).
- PC1640: `SDEHF8.EGA` (640x350, 16 colours).
- Other machines get the VGA default (`gem.VIDEO` in the recipe).

## Mouse
- GEM's `MDGEM9.SYS` talks to an INT 33h driver. With none, the desktop comes up and the pointer
  never moves.
- The Amstrad's own mouse port needs Amstrad's driver, which isn't free. The master gets a Microsoft
  serial mouse on COM1 (`mouse_type = msserial`) and CuteMouse.
- **CuteMouse 2.1b4** (the one in OpenGEM and in FreeDOS 1.4) **hangs an 8088/8086** as soon as it
  goes resident: no prompt comes back. Seen on the PC1512 and the IBM XT. FreeDOS doesn't install
  it on 8086 machines either. **CuteMouse 1.9** (2002, manifest id `ctmouse19`) is 8086 code and
  works; the recipe uses it on 8088/8086 machines.

## Startup
- GEM starts from FDAUTO.BAT, inserted before its last `:END`. Emergency mode (boot menu choice 2)
  jumps there, so it still gives a plain prompt.
- This depends on FDAUTO.BAT running to the end, which the FreeDOS 1.4 8086 flavour didn't (see
  `freedos.md`). Rebuild old pre-386 FreeDOS masters before building GEM on them.
- In real time the PC1512 reaches the desktop about 60 s after power-on. MEM, near the end of
  FDAUTO.BAT, takes about 20 s at 8 MHz.

## Verify
- The BIOS and the FreeDOS menu switch video modes briefly, so `verify` waits for 15 s of steady
  graphics, then moves the mouse and checks that the screen changed.
- When debugging by hand under automation, keep `time_sync = disabled` on the Amstrads. With
  `local`, the BIOS stops with "Faulty real time clock" (README, "Things the builder does").

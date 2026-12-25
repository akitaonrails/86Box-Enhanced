# FreeDOS 1.4 (Floppy Edition): manual walkthrough notes

Reference preset: `doom-486dx2-66` (ASUS VL/I-486SV2GX4, Award Modular BIOS 4.51G). Walked through
with `tools/ctl.py` on 2026-12-23, then scripted as `recipes/freedos.py`.

## BIOS (blank CMOS)
- First boot stops at "CMOS checksum error - Defaults loaded / Press F1 to continue, DEL to enter SETUP".
- Award 4.51G has no "Auto" drive type. Use IDE HDD AUTO DETECTION: each drive's prompt is
  "Select <drive> Option (N=Skip) : N". Type Y or N, **then Enter**; the key alone isn't accepted.
  Absent drives take a few seconds each to time out.
- The defaults boot C,A. Once FDISK writes a partition table, the machine boots the unformatted C:
  ("No active partition... PRESS A KEY TO REBOOT"). Set Boot Sequence to A,C.
- Boot Up NumLock defaults to On. Set it Off so keypad arrows stay arrows in DOS programs.
- The setup program ignores E0-prefixed (grey) arrow and page keys. Use keypad scancodes.
- The highlighted item is attribute 0x4F (white on red). `tools/hl.py` shows it.
- F10, then Y, then Enter saves. 86Box writes the CMOS to `nvr/<machine>.nvr`.

## Installer
The installer runs as plain text prompts on the cursor line, not full-screen dialogs:
1. "Do you want to proceed [Y,N]?" Y, Enter.
2. "Automatically partition drive C:", then "Do you want to reboot now [Y,N]?" Y. After the reboot
   it starts over at step 1.
3. "Drive C: does not appear to be formatted. Do you want to format your drive [Y,N]?" Y.
4. "We are now ready to install FreeDOS 1.4. Do you want to proceed [Y,N]?" Y.
5. "Insert diskette #2 (x86-DSK1) in A:\. Press a key to continue."
6. After that, "Insert diskette containing file A:\FREEDOS.0NN in drive A:". The packages are one
   archive split across disks (FREEDOS.001 to .1xx), so the next disk is the one that holds that
   file (`lib/media.floppy_index`). **Don't swap disks before the prompt appears:** swapping while
   the previous disk is still being read corrupts the copy (seen as garbage "Path of file
   FDISK.PI..." errors).
7. At the end it asks "reboot now [Y,N]?" again. Eject the floppy first, or the machine tries to
   boot the last data disk ("This is not a bootable disk").

## Result
- About 825 s emulated, about 60 s wall time on a 7950X3D.
- The CD-ROM driver (UDVD2 + SHSUCDX) is set up by the installer as D:.
- About 17 MB used on a 500 MB disk.

## Pre-386 presets (added during the rollout)
- The installer picks its package tags from `SETUP.BAT BOOT <cpu>` (FDAUTO.BAT calls
  `SETUP.BAT BOOT`). It still chooses the kernel (`if errorlevel 3 set KERNL=...KERNL386.SYS`) and
  the CONFIG/AUTOEXEC flavour (`if errorlevel N set FEXT=...`) from the real CPU (`vinfo /m`).
  An install made on a 486 therefore stops on a 286 with "FreeDOS load error: An 80386 processor or
  higher is required by this build."
- `recipes/freedos.py:boot_disk` patches a copy of the boot floppy. It adds the CPU to the SETUP
  call and comments out (`if e` → `rem `) the errorlevel lines above the target's level. Every patch
  keeps the length, so the FAT is untouched. Each patched string occurs exactly once in all three
  disk sets. The patch checks that and fails loudly if a new FreeDOS release changes them.
- On a real 4.77 MHz XT the install would take hours of emulated time; it stalls at "Transfer new
  system files" for minutes. Installing on the 486 donor takes about 90 s of wall time.
- XT-IDE boots C: first. After FDISK's reboot the recipe picks A: from the XT-IDE boot menu
  ("A»FDD").
- FreeDOS 1.4 bug: `FREEDOS/CONFIGS/AUTOEXEC.086` and `.186` on the boot floppy check
  `"%CONFIG%"=="1"` for emergency mode, but their FDCONFIG.SYS menu has emergency mode as choice 2,
  and 1 is the default. Every boot therefore skipped the rest of FDAUTO.BAT (MEM, aliases,
  BLASTER, DIRCMD, and anything added later, such as GEM). `boot_disk` changes both checks to "2".
  `verify` now types SET and waits for DIRCMD, which only the end of FDAUTO.BAT sets.

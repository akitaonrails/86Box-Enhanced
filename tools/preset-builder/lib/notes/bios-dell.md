# Dell setup (OptiPlex GX1, Phoenix core, 1998)

Reached with F2 ("Press <F2> to enter setup"). A two-page form, no menu bar.

- The current field is shown by a highlighted value; there is no text cursor. Only the grey
  arrow keys move (keypad codes are ignored). Left/right change the value in place.
- Changes take effect immediately. Esc leaves setup and reboots; there is no save prompt.
- Diskette Drive A/B: Not Installed, 5.25 inch 360 KB / 1.2 MB, 3.5 inch 720 KB / 1.44 MB /
  2.88 MB. A fresh CMOS has both Not Installed, which is why the first boot stops.
- Drives (Primary/Secondary Drive 0/1): a numbered type table (1-47); typing `a` on the field
  sets it to Auto, which detects IDE disks and ATAPI CD-ROMs at every boot.
- With a blank disk the boot ends at "No boot device available - strike F1 to retry boot, F2
  for setup utility", which counts as a boot attempt.
- A blank CMOS has page 2's Integrated Devices all Off: Sound, Mouse, serial and parallel ports,
  IDE Hard Disk and Diskette. The boot then still ends at "No boot device available", with
  "Diskette drive 0 seek failure" and "Primary hard disk drive 0 not found" before it, even with
  a disk and a floppy present. Alt-F loads the defaults (devices on or Auto, A: 1.44 MB, B: Not
  Installed, Primary Drive 0 Auto, Secondary Drive 0 None, Num Lock On); `dell_setup` presses
  it first and then sets the drives. `tools/bios_nvr.py` boots a probe floppy afterwards
  (lib/probe.asm) to catch this kind of setup.


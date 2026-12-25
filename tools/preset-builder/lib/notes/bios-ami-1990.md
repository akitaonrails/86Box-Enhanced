# AMI BIOS 1990-91 ("BIOS SETUP PROGRAM - AMI BIOS SETUP UTILITIES")

Seen on `isa486` (AMI 486 ISA, 1990 BIOS 40-0102-001292). Walked through by hand on 2026-12-23,
scripted as `lib/bios.ami_classic_setup`.

- Blank CMOS: "CMOS battery state low / CMOS display type mismatch / RUN SETUP UTILITY / Press <F1>
  to RESUME". F1 opens setup directly.
- Opening a setup screen first shows a WARNING page: "Hit <ESC> to Stop now, Any other Key to
  Continue". Press Space.
- **Keys:** the grey (E0) arrows move. NumLock is on by default, so the keypad arrows type digits.
  The keypad PgUp/PgDn change values. This is the opposite of Award 4.51G, which ignores E0 keys.
- **The selection:** in Standard CMOS it's the text cursor; in Advanced CMOS it's a highlight bar
  (attribute 0x06 against 0x60) and the cursor sits at 0,0. `bios.where()` handles both.
- **Hard disk:** there's no auto-detect. On "Hard disk C: type", PgUp from "Not Installed" reaches
  "47 = USER TYPE". Then type Cyln, Head, WPcom (65535 = none), LZone (cylinders - 1) and Sect, each
  followed by Enter.
- **Floppies:** the defaults are A: 1.2 MB and B: Not Installed. Cycle with PgUp to "1.44 MB, 3½"
  and so on.
- **Advanced CMOS:** "System Boot Up Num Lock: On" becomes Off. "System Boot Up Sequence: C:, A:"
  becomes "A:, C:".
- **Saving:** F10, then "Write to CMOS and Exit (Y/N) ? N". Type Y, then Enter.
- **Text rows:** `text` row indexes count from 0; `sed -n Np` counts from 1. Don't mix them up when
  reading the screen by hand.

## The 1989 variant (`ami286`, "286-BIOS (C)1989 American Megatrends", ENET-1107-040990)
- The blank CMOS error also reads "XCMOS checksum failure". F1 opens a small menu: EXIT FOR BOOT /
  RUN CMOS SETUP / RUN XCMOS SETUP. Its highlight is attribute 0x70. Grey Down, then Enter, opens
  CMOS SETUP.
- There's no warning page. The fields are the same, but floppies come before hard disks. "Primary
  display" and "Keyboard" start as "Not Installed" and must be set ("VGA or EGA", "Installed").
- Esc gives "Write data into CMOS and exit (Y/N)?". Type Y, then Enter; the machine reboots. The
  XCMOS error didn't come back after that.

## SCSI presets

With the disk on a SCSI card (the OS/2 Warp 3 workstation's AHA-1542CF), leave "Hard disk C:
type" as Not Installed: a user type with no IDE controller stops every boot at "HDD controller
failure / Press <F1> to RESUME". `bios.setup` passes no disk for SCSI and XT-IDE presets.

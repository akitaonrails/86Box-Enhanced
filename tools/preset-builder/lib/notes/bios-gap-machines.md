# PS/2 Model 30, PS/1 2121, Toshiba T3100e, Mindset

## IBM PS/2 Model 30 (8086, XTA disk)

- No CMOS: an XT-class board. Its disk is on the onboard XTA interface (src/disk/hdc_xta_ps1.c),
  `hdc internal`, `hdd_01_bus = xta`. On IDE the BIOS finds no controller: 1790/1701.
- The XTA interface takes only the drive types of IBM's table (`ibm_type_table`); any other
  geometry is type 47, which the BIOS doesn't know. `machine.FIXED_GEOMETRY["xta"]` is type 2,
  615/4/17 (20 MB), the drive the machine shipped with.
- The XTA ports are 320h-324h, where the builder put the NE1000: the BIOS then read the network
  card back for the disk. `machine.nic_resources()` moves the NE1000 to 340h on this board, and
  the packet driver (lib/dosextras.py) follows it.
- The diskette controller here is double density only: DOS 3.30's 360 KB disks install from a
  5.25" DD drive on the machine itself (lib/dossetup.install_shape); the XT donor can't read XTA.

## IBM PS/1 2121 (386SX, no ROM drive)

- "103" at every boot was an emulator bug: machine.c keeps an IRQ0 tick that came while IRQ0 was
  masked (upstream's DataExpert EXP4349 fix), and POST's timer test (F000:151B: mask IRQ0, mode
  0, unmask, wait for the count) got that stale tick at the unmask. On a real 8259 reprogramming
  counter 0 drops OUT0 and withdraws it; src/pit.c now does the same.
- Then 161/162/163: the BIOS checks IBM's PS/2-style CRC over CMOS 10h-33h, stored at 32h-33h
  (routine F000:E0D3, called at F000:0DF4), not the AT checksum at 2Eh. Its Customize program is
  on the ROM drive this ROM set lacks. `bios.ps1_2121_setup` lets POST fill the CMOS past F1
  (memory, equipment), sets the diskette types, clears 0Eh and writes the CRC
  (`cmos.ps_crc`, `cmos.set_ps_crc`) through ports 70h/71h. An AT CMOS from `cmos.at_cmos` with
  a valid CRC hung in the memory test: keep the BIOS's own values.

## Toshiba T3100e (286, plasma)

- Its setup is in ROM and runs when Fn is held through POST. 86Box's KBC command BBh ("read Fn")
  tested PCem's old scancodes; it reads Right Alt (138h) or Right Ctrl (11Dh) now
  (src/device/kbc_at_ctrl.c). `bios.t3100e_setup` holds Right Alt across a hard reset, F1 past
  "Error in CMOS" / "Check system", F10 and Y (ARE YOU SURE?) record, and the machine restarts.
- The BIOS has a drive type table (ROM E401h, types 1-12) and no user type: type 11 is
  615/4/17, 20 MB, `machine.FIXED_GEOMETRY["t3100e"]`.
- Its setup leaves the century register (32h) at 19h; DOS then reads 1926 from the RTC and
  starts at 1-01-1980. The setup writes 20h there.
- Its BIOS doesn't boot a 360 KB disk in a 1.2 MB drive ("Insert system disk"): DOS installs
  from a 360 KB drive (`dossetup.MEDIA_KIND_DRIVE`).

## Mindset (80186, graphics)

- With blank battery-backed registers ("Power Fail") the BIOS shows its configuration screen in
  graphics. Space picks Monitor (not TV) on the first item, Alt-Reset (Alt+F12 in 86Box)
  saves and restarts. `bios.mindset_setup` finds the screen by OCR.
- With nothing to boot it shows its logo and waits, with no message: `bios.NO_BOOT_MESSAGE`
  makes tools/bios_nvr.py wait 30 s and check the configuration screen is gone, and its probe
  floppy result is read by OCR (Tesseract misreads "86PROBE" in its font, not "HD OK").
- The preset has no hard disk controller, so no master: it boots from floppies.

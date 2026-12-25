# Phoenix SETUP Utility 1.00 (1990): Packard Bell PB300

POST: "Phoenix 80386 ROM BIOS PLUS Version 1.10", then on a fresh CMOS "Invalid configuration
information - please run SETUP program / Strike the F1 key to continue, F2 to run the setup
utility".

- One page. The current sub-field is highlighted; there is no text cursor. The grey arrow keys
  move (with NumLock on, the keypad ones type digits). +/- (keypad) change a value. The setup
  reacts slowly: allow about 2 s per key.
- Hard Disk 1: Not Installed, types 1-47, then 48 and 49 with editable Cyl, Hd, Pre, LZ, Sec.
  Type 48, then walk right with the grey down arrow and type the numbers.
- Video Card: CGA80 on a fresh CMOS. With a VGA it has to be VGA/EGA, or POST reports the
  invalid configuration again.
- Base and extended memory are shown but cannot be selected.
- Esc opens "Exiting SETUP": F4 saves and reboots, F6 aborts.

The PB300 still rejects its own configuration after a save: setup stores 1280 KB of extended
memory at CMOS 0x17-0x18 while POST counts 1408 KB (2 MB fitted) into 0x30-0x31. The builder
copies 0x30-0x31 over 0x17-0x18 and redoes the checksum (`cmos.sync_ext_memory`); then the
machine boots.

The Dell 333SL has the same POST but Dell's own setup (see bios-dell.md).

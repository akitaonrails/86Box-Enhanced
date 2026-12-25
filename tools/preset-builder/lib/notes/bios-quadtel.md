# Quadtel (Phoenix) Extended BIOS Setup, 1989-91: Amstrad MegaPC

Setup opens on a menu, "Extended BIOS Software" (Setup, Extended BIOS Features, System
Information, ...); Enter on the first item opens the form "Extended BIOS Setup".

- A fresh CMOS has the onboard floppy and IDE Disabled and 0 KB of memory. F9 "Automatic
  Configuration" enables them and counts memory ("Configuration complete", any key).
- The text cursor marks the field. The grey down arrow steps through every field in turn
  (it wraps); right moves along a row. F5/F6 step a value back/forward.
- Fixed Disk 0: Type None; F5 once gives User, with CY, HD, ST, LZ, WP fields to the right
  (grey right moves into them; typing replaces the value).
- F10 saves ("Changes have been saved", any key); Esc leaves the form, Esc again the menu,
  and the boot goes on.
- With nothing bootable in A: or on C:, the BIOS prints "Diskette error - Press any key": that is
  its INT 18h (F000:F60C), not a diskette fault (those read "Diskette drive A error"); a key
  starts the boot loop over.

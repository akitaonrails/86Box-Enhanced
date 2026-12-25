# Intel setup on AMI-based boards (1995: `endeavor`, BIOS 1.00.06.CB0)

- POST shows "AMIBIOS (C)1992 American Megatrends" and "Press <F1> Key if you want to run SETUP".
  It auto-detects IDE disks and ATAPI CD-ROMs ("Hard Disk 0 Installed 86B_HD00").
- Blank CMOS: "NVRAM Checksum Error, NVRAM Cleared / CMOS Checksum Invalid / CMOS Time & Date Not
  Set / Press <F1> for Setup, <ESC> to Boot".
- F1 opens a menu-bar setup (Main / Advanced / Security / Exit). The defaults are right: floppy A:
  is 1.44 MB and the drives are auto-detected. The boot order tried A: first.
- F10 shows "Exit Saving Changes? Press Enter to Continue". Enter saves.
- The date shows 1926: the 1995 BIOS keeps the century as 19. DOS and Windows 9x don't mind.

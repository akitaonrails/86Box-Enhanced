# Phoenix Setup 1995 (PhoenixBIOS 4.04): Compaq Presario 7100 (pl4600c)

POST: "PhoenixBIOS Version 4.04 (PL4600C-II R0.09)", "Press <DEL> to enter SETUP". A blank CMOS
boots on without stopping, so nothing in POST says the setup is wrong.

- A Main Menu of pages (System Setup, Fixed Disk Setup, Advanced System Setup, Boot Options,
  Security, Power Management, Load/Save). The selected item is drawn bright white (1Fh), the
  others grey (17h); arrow keys move, Enter opens, Esc goes back.
- On a page, [value] fields change with PgDn/PgUp.
- Fixed Disk Setup lists IDE Adapter 0/1 Master/Slave. A blank CMOS has all four at None and
  POST does not detect drives by itself: INT 13h for 80h then fails every read and write with
  AH=01, so MS-DOS Setup says "An error was detected while trying to read or write to your hard
  disk" and Windows 95 fails too. On a drive's page, Enter on "Autotype Fixed Disk" reads the
  drive's identify data: Type [User] and its geometry. LBA Mode Control is there too.
- Asked with a type of None, INT 13h AH=08 answers CF=0, DL=1, CX=0, so a probe must also check
  the sectors per track (lib/probe.asm does).
- F10 asks "Save before exiting? [Yes] [No]" with No selected: Space moves to Yes, Enter accepts.
  An Enter alone exits without saving.

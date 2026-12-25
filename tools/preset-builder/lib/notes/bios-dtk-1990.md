# DTK / Datatech 386sx BIOS 4.26 (`dtk386`), ROM SETUP PROGRAM 2.0 (1990)

- Blank CMOS: "System memory mismatch / Display card mismatch, run SETUP / Press F1 key to enter
  SETUP program or press any other key to continue".
- The setup is numbered menus with a "CHOOSE ITEM NUMBER : [n]" field. A typed digit replaces the
  value (Backspace first is harmless), and Enter accepts.
- Main menu: 1 system configuration, 2 preformat, 3 utility, 4 password, 5 user-defined disk
  type, 6 NEAT chipset, 9 quit.
- Type 5, then 1: USER TYPE 48. Enter cylinders, heads, pre-comp, landing zone and sectors, each
  followed by Enter. That returns to the SELECTION menu; 3 exits.
- Type 1 for SYSTEM CONFIGURATION:
  - 6 asks "SELECT DRIVE A:", then B:, as digits: 0 none, 1 360K, 2 1.2M, 3 720K, 4 1.44M.
  - 7 asks "HOW MANY FIXED DISKS?" (1), then MFM/RLL coding (Enter skips it for a user type),
    then "SELECT DRIVE C TYPE": type 48, Enter shows the values, Enter accepts.
  - 9 asks "IS ALL THIS CORRECT? (Y/N) Y". Enter saves and reboots.
- After that, POST is clean.
